/** On-device label reading, and the filament type shared by every brand. */

import { decodeBarcodeFromFile, decodeBarcodeFromRGBA } from "./decode.js";

const PREFIXES = [
  ["Matte", /\bmatte?\b/i],
  ["Silk", /silk|seide/i],
  ["Glow", /glow|leucht|luminous|phosphores/i],
  ["Translucent", /translucent|transparent|transluz|durchsichtig|\bclear\b/i],
];
const CF = /\bcf\b|carbon\s*-?\s*fib(?:er|re)/i;
const HF = /\bhf\b|high[\s-]*flow/i;
const BASES = [
  ["pctg", "PCTG"],
  ["petg", "PETG"],
  ["pla", "PLA"],
  ["abs", "ABS"],
  ["asa", "ASA"],
  ["tpu", "TPU"],
  ["nylon", "Nylon"],
  ["pva", "PVA"],
  ["pp", "PP"],
  ["pc", "PC"],
];

export const TYPE_ORDER = [
  "PLA",
  "Matte PLA",
  "Silk PLA",
  "Translucent PLA",
  "Glow PLA",
  "PLA-CF",
  "PETG",
  "Matte PETG",
  "Silk PETG",
  "Translucent PETG",
  "Glow PETG",
  "PETG HF",
  "PETG-CF",
  "ABS",
  "ASA",
  "TPU",
  "Nylon",
  "PCTG",
  "PVA",
  "PP",
  "PC",
];

function baseMaterial(text) {
  const folded = String(text || "");
  for (const [token, label] of BASES) {
    if (new RegExp(`\\b${token}\\b`, "i").test(folded)) return label;
  }
  if (/\bpa\d*\b/i.test(folded)) return "Nylon";
  return "";
}

export function filamentType(line, material) {
  const lineText = String(line || "");
  const materialText = String(material || "");
  const base = baseMaterial(materialText) || baseMaterial(lineText);
  if (!base) {
    const cleaned = materialText.trim() || lineText.trim();
    return cleaned || "Filament";
  }
  const hay = `${lineText} ${materialText}`;
  const prefixes = PREFIXES.filter(([, pattern]) => pattern.test(hay)).map(([label]) => label);
  let name = prefixes.length ? `${prefixes.join(" ")} ${base}` : base;
  if (CF.test(hay) && !name.endsWith("-CF")) name = `${name}-CF`;
  if (HF.test(hay) && !/\bHF\b/.test(name)) name = `${name} HF`;
  return name;
}

export function codeKey(value) {
  const text = String(value || "").replace(/[\s-]/g, "");
  if (/^\d+$/.test(text)) return text.replace(/^0+/, "") || "0";
  return text.toUpperCase();
}

function branded(row) {
  const copy = { ...row };
  copy.brand = copy.carton === "blue" ? "Sunlu" : "Snapmaker";
  return copy;
}

export function productFromRow(row) {
  const item = branded(row);
  return {
    barcode: item.sku,
    brand: item.brand,
    line: item.line,
    material: item.material,
    color: item.color,
    color_hex: item.color_hex,
    diameter: item.diameter,
    nominal_weight: item.nominal_weight,
    density: item.density,
    remaining_weight: item.remaining_weight,
    note: item.note || "",
    source: "manual",
  };
}

const LINE_WORD = /snapspeed\s*pla|matte\s*pla|pla\s*silk|silk\s*pla|glow\s*pla|pla[\s-]*translucent|pla[\s-]*cf|petg\s*hf|\babs\b/i;
const SKU_WORD = /(?<!\d)34\d{3}(?!\d)/;
const LABEL_WORD = /sunlu|snapmaker|\bpetg\b|\bpla\b|\babs\b|\btpu\b|F[\s.\-]*SL|薄荷|樱|瓷白|天空|香芋|mint ice|(?<!\d)\d{12}(?!\d)/i;

let workerPromise = null;

function labelUseful(text) {
  return SKU_WORD.test(text || "") || LINE_WORD.test(text || "") || LABEL_WORD.test(text || "");
}

function labelSettled(text) {
  const value = text || "";
  // A lone 12-digit run is not enough. OCR invents those in the teal box, and
  // stopping there hid the white sticker on the boxes scanned after sakura pink.
  return /F[\s.\-]*SL/i.test(value) || SKU_WORD.test(value);
}

async function loadBitmap(file) {
  if (typeof createImageBitmap === "function") {
    try {
      return await createImageBitmap(file);
    } catch {
      /* Image() still handles a normal JPEG from the camera */
    }
  }
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    await new Promise((resolve, reject) => {
      img.onload = () => resolve();
      img.onerror = () => reject(new Error("unreadable image"));
      img.src = url;
    });
    return img;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function sourceSize(source) {
  return {
    width: source.videoWidth || source.naturalWidth || source.width || 0,
    height: source.videoHeight || source.naturalHeight || source.height || 0,
  };
}

function boostContrast(canvas) {
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const data = image.data;
  let min = 255;
  let max = 0;
  const gray = new Uint8Array(data.length / 4);
  for (let pixel = 0, index = 0; pixel < gray.length; pixel += 1, index += 4) {
    const tone = data[index] * 0.299 + data[index + 1] * 0.587 + data[index + 2] * 0.114;
    gray[pixel] = tone;
    if (tone < min) min = tone;
    if (tone > max) max = tone;
  }
  const span = Math.max(1, max - min);
  for (let pixel = 0, index = 0; pixel < gray.length; pixel += 1, index += 4) {
    let value = ((gray[pixel] - min) * 255) / span;
    if (value < 0) value = 0;
    if (value > 255) value = 255;
    data[index] = value;
    data[index + 1] = value;
    data[index + 2] = value;
  }
  ctx.putImageData(image, 0, 0);
  return canvas;
}

function drawRegion(source, region, rotate, plain) {
  const { width: srcW, height: srcH } = sourceSize(source);
  const originX = Math.max(0, Math.min(srcW - 1, Math.round(region.x)));
  const originY = Math.max(0, Math.min(srcH - 1, Math.round(region.y)));
  const cropW = Math.max(1, Math.min(srcW - originX, Math.round(region.w)));
  const cropH = Math.max(1, Math.min(srcH - originY, Math.round(region.h)));
  const long = Math.max(cropW, cropH);
  const scale = Math.max(1, 1400 / long);
  const dw = Math.max(1, Math.round(cropW * scale));
  const dh = Math.max(1, Math.round(cropH * scale));
  const turned = rotate % 180 !== 0;
  const canvas = document.createElement("canvas");
  canvas.width = turned ? dh : dw;
  canvas.height = turned ? dw : dh;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.save();
  ctx.translate(canvas.width / 2, canvas.height / 2);
  if (rotate) ctx.rotate((rotate * Math.PI) / 180);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(source, originX, originY, cropW, cropH, -dw / 2, -dh / 2, dw, dh);
  ctx.restore();
  return plain ? canvas : boostContrast(canvas);
}

function barcodeSticker(source, width, height) {
  const long = Math.max(width, height);
  const gridLong = Math.min(480, long);
  const gridW = Math.max(1, Math.round(width * (gridLong / long)));
  const gridH = Math.max(1, Math.round(height * (gridLong / long)));
  const scaleX = width / gridW;
  const scaleY = height / gridH;
  const sample = document.createElement("canvas");
  sample.width = gridW;
  sample.height = gridH;
  const ctx = sample.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(source, 0, 0, gridW, gridH);
  const data = ctx.getImageData(0, 0, gridW, gridH).data;
  const bits = new Uint8Array(gridW * gridH);
  for (let index = 0, pixel = 0; index < data.length; index += 4, pixel += 1) {
    const tone = (data[index] + data[index + 1] + data[index + 2]) / 3;
    bits[pixel] = tone < 105 ? 1 : 0;
  }
  const win = Math.max(28, Math.min(96, Math.round(gridW * 0.22)));
  let best = -1;
  let bestY = 0;
  let bestX = 0;
  for (let y = 0; y < gridH; y += 1) {
    const row = y * gridW;
    for (let x = 0; x + win < gridW; x += 2) {
      let transitions = 0;
      for (let offset = 1; offset < win; offset += 1) {
        if (bits[row + x + offset] !== bits[row + x + offset - 1]) transitions += 1;
      }
      if (transitions > best) {
        best = transitions;
        bestY = y;
        bestX = x;
      }
    }
  }
  if (best < 18) return null;
  const pad = Math.max(2, Math.round(win * 0.15));
  const gridX0 = Math.max(0, bestX - pad);
  const gridX1 = Math.min(gridW - 1, bestX + win + pad);
  let originX = Math.max(0, Math.round(gridX0 * scaleX));
  let originY = Math.max(0, Math.round(bestY * scaleY));
  let endX = Math.min(width - 1, Math.round(gridX1 * scaleX));
  const paper = document.createElement("canvas");
  paper.width = Math.max(1, endX - originX + 1);
  paper.height = height;
  const paperCtx = paper.getContext("2d", { willReadFrequently: true });
  paperCtx.drawImage(source, originX, 0, paper.width, height, 0, 0, paper.width, height);
  const column = paperCtx.getImageData(0, 0, paper.width, height).data;

  function stickerRow(y) {
    if (y < 0 || y >= height) return false;
    let paperPixels = 0;
    let teal = 0;
    const samples = Math.max(1, Math.ceil(paper.width / 2));
    for (let x = 0; x < paper.width; x += 2) {
      const index = (y * paper.width + x) * 4;
      const red = column[index];
      const green = column[index + 1];
      const blue = column[index + 2];
      if (green > red + 25 && blue > red + 15) teal += 1;
      else if (red > 130) paperPixels += 1;
    }
    return paperPixels / samples > 0.5 && teal / samples < 0.35;
  }

  let top = originY;
  let bottom = originY;
  while (stickerRow(top - 1)) top -= 1;
  while (stickerRow(bottom + 1)) bottom += 1;
  if (bottom - top < 12) return null;
  return { x: originX, y: top, w: Math.max(1, endX - originX), h: bottom - top + 1 };
}

function stickerBoxes(source, width, height) {
  const long = Math.max(width, height);
  const gridLong = Math.min(480, long);
  const gridW = Math.max(1, Math.round(width * (gridLong / long)));
  const gridH = Math.max(1, Math.round(height * (gridLong / long)));
  const scaleX = width / gridW;
  const scaleY = height / gridH;
  const sample = document.createElement("canvas");
  sample.width = gridW;
  sample.height = gridH;
  const ctx = sample.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(source, 0, 0, gridW, gridH);
  const data = ctx.getImageData(0, 0, gridW, gridH).data;
  const mask = new Uint8Array(gridW * gridH);
  for (let index = 0, pixel = 0; index < data.length; index += 4, pixel += 1) {
    const red = data[index];
    const green = data[index + 1];
    const blue = data[index + 2];
    const tone = (red + green + blue) / 3;
    if (tone < 125 || tone > 248) continue;
    if (blue > green + 10) continue;
    if (red + 20 < green) continue;
    if (red - blue > 12) mask[pixel] = 1;
  }
  const seen = new Uint8Array(mask.length);
  const boxes = [];
  const queueX = new Int32Array(mask.length);
  const queueY = new Int32Array(mask.length);
  for (let y = 0; y < gridH; y += 1) {
    for (let x = 0; x < gridW; x += 1) {
      const start = y * gridW + x;
      if (!mask[start] || seen[start]) continue;
      let head = 0;
      let tail = 0;
      queueX[tail] = x;
      queueY[tail] = y;
      tail += 1;
      seen[start] = 1;
      let minX = x;
      let maxX = x;
      let minY = y;
      let maxY = y;
      let count = 0;
      while (head < tail) {
        const currentX = queueX[head];
        const currentY = queueY[head];
        head += 1;
        count += 1;
        if (currentX < minX) minX = currentX;
        if (currentX > maxX) maxX = currentX;
        if (currentY < minY) minY = currentY;
        if (currentY > maxY) maxY = currentY;
        const neighbors = [1, 0, -1, 0, 0, 1, 0, -1];
        for (let side = 0; side < neighbors.length; side += 2) {
          const nextX = currentX + neighbors[side];
          const nextY = currentY + neighbors[side + 1];
          if (nextX < 0 || nextY < 0 || nextX >= gridW || nextY >= gridH) continue;
          const next = nextY * gridW + nextX;
          if (!mask[next] || seen[next]) continue;
          seen[next] = 1;
          queueX[tail] = nextX;
          queueY[tail] = nextY;
          tail += 1;
        }
      }
      const boxW = (maxX - minX + 1) * scaleX;
      const boxH = (maxY - minY + 1) * scaleY;
      const ratio = boxW / boxH;
      if (count > 40 && boxW > 60 && boxH > 40 && boxW < width * 0.5 && boxH < height * 0.55 && ratio > 0.6 && ratio < 3.4) {
        boxes.push({
          x: Math.max(0, Math.round(minX * scaleX)),
          y: Math.max(0, Math.round(minY * scaleY)),
          w: Math.round(boxW),
          h: Math.round(boxH),
        });
      }
    }
  }
  boxes.sort((left, right) => right.w * right.h - left.w * left.h);
  return boxes.slice(0, 4);
}

async function readCanvas(worker, canvas) {
  const result = await worker.recognize(canvas);
  return (result && result.data && result.data.text) || "";
}

async function ensureWorker() {
  if (!workerPromise) {
    const base = new URL("./ocr/", import.meta.url);
    workerPromise = import("./ocr/tesseract.esm.min.js")
      .then((mod) => {
        const api = mod.default || mod;
        const options = {
          workerPath: new URL("worker.min.js", base).href,
          corePath: new URL("tesseract-core-simd-lstm.wasm.js", base).href,
          langPath: base.href,
          workerBlobURL: false,
          gzip: true,
          cacheMethod: "none",
        };
        return api.createWorker("eng+chi_sim", 1, options).catch(() => api.createWorker("eng", 1, options));
      })
      .catch((err) => {
        workerPromise = null;
        throw err;
      });
  }
  return workerPromise;
}

async function readRegions(worker, image, width, height) {
  const paper = stickerBoxes(image, width, height);
  const bars = barcodeSticker(image, width, height);
  const targets = paper.slice(0, 2);
  if (bars) targets.push(bars);
  let text = "";
  let canvas = null;
  for (const region of targets) {
    canvas = drawRegion(image, region, 0);
    let piece = await readCanvas(worker, canvas);
    if (!labelUseful(piece)) {
      const turned = drawRegion(image, region, 180);
      piece = `${piece}\n${await readCanvas(worker, turned)}`;
      if (labelUseful(piece)) canvas = turned;
    }
    text = `${text}\n${piece}`;
    const hasCode = /(?<!\d)\d{12}(?!\d)/.test(text);
    if (labelSettled(text) || (hasCode && labelUseful(text))) break;
  }
  if (!labelUseful(text)) {
    const full = { x: 0, y: 0, w: width, h: height };
    canvas = drawRegion(image, full, 0);
    text = `${text}\n${await readCanvas(worker, canvas)}`;
  }
  return { text: text.trim(), canvas };
}

export async function recognizeLabel(file) {
  const read = await readLabelFile(file);
  return read.text;
}

export async function readLabelFile(file) {
  const worker = await ensureWorker();
  try {
    const image = await loadBitmap(file);
    try {
      const { width, height } = sourceSize(image);
      if (!width || !height) throw new Error("empty image");
      const top = drawRegion(image, { x: 0, y: 0, w: width, h: Math.max(1, Math.round(height * 0.42)) }, 0, true);
      let text = await readCanvas(worker, top);
      let barcode = "";
      const topCtx = top.getContext("2d", { willReadFrequently: true });
      const topPixels = topCtx.getImageData(0, 0, top.width, top.height);
      barcode = decodeBarcodeFromRGBA(topPixels.data, topPixels.width, topPixels.height, true) || "";
      if (!labelSettled(text)) {
        const read = await readRegions(worker, image, width, height);
        text = `${text}\n${read.text}`;
        if (!barcode && read.canvas) {
          const ctx = read.canvas.getContext("2d", { willReadFrequently: true });
          const pixels = ctx.getImageData(0, 0, read.canvas.width, read.canvas.height);
          barcode = decodeBarcodeFromRGBA(pixels.data, pixels.width, pixels.height, true) || "";
        }
      }
      if (!barcode) barcode = (await decodeBarcodeFromFile(file)) || "";
      if (labelUseful(text) && !/sunlu/i.test(text) && !/F[\s.\-]*SL/i.test(text)) {
        const brandWord = /s\s*u\s*n\s*l\s*u|5unlu/i;
        const bottom = drawRegion(
          image,
          { x: 0, y: Math.round(height * 0.7), w: width, h: Math.max(1, Math.round(height * 0.3)) },
          0,
        );
        const bottomText = await readCanvas(worker, bottom);
        if (brandWord.test(bottomText)) {
          text = `${text}\nSUNLU`;
        } else {
          const full = await readCanvas(worker, drawRegion(image, { x: 0, y: 0, w: width, h: height }, 0));
          if (brandWord.test(full)) text = `${text}\nSUNLU`;
        }
      }
      if (!barcode) {
        const digits = String(text).match(/(?<!\d)\d{12}(?!\d)/);
        if (digits) barcode = digits[0];
      }
      return { text, barcode };
    } finally {
      if (image.close) image.close();
    }
  } catch {
    const result = await worker.recognize(file);
    const text = (result && result.data && result.data.text) || "";
    let barcode = "";
    try {
      barcode = (await decodeBarcodeFromFile(file)) || "";
    } catch {
      barcode = "";
    }
    return { text, barcode };
  }
}
