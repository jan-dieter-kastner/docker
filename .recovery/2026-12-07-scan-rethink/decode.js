import {
  BarcodeFormat,
  BinaryBitmap,
  DecodeHintType,
  GlobalHistogramBinarizer,
  HybridBinarizer,
  MultiFormatReader,
  RGBLuminanceSource,
} from "./zxing.js";

function gtinOk(digits) {
  if (!/^\d{8}$|^\d{12}$|^\d{13}$|^\d{14}$/.test(digits)) return false;
  const body = digits.slice(0, -1);
  const check = Number(digits.slice(-1));
  let total = 0;
  for (let index = 0; index < body.length; index += 1) {
    const weight = (body.length - 1 - index) % 2 === 0 ? 3 : 1;
    total += Number(body[index]) * weight;
  }
  return (10 - (total % 10)) % 10 === check;
}

function acceptedBarcode(value) {
  const text = String(value || "").trim();
  if (!text || text.length > 48) return "";
  if (/^FI:/i.test(text)) return text;
  if (/^\][A-Za-z]\d/.test(text)) return acceptedBarcode(text.slice(3)) ? text : "";
  const compact = text.replace(/[\s.]+/g, "").toUpperCase();
  if (/^F-SL(?:-[A-Z0-9]+)+$/.test(compact)) return compact;
  if (/^X00[A-Z0-9]{7,10}$/.test(compact)) return compact;
  const digits = compact.replace(/\D/g, "");
  if (digits === compact && /^34\d{3}$/.test(digits)) return digits;
  if (digits === compact && (/^\d{12}$/.test(digits) || /^\d{13}$/.test(digits) || /^\d{14}$/.test(digits))) return digits;
  if (digits === compact && /^\d{8}$/.test(digits) && gtinOk(digits)) return digits;
  return "";
}

const FORMATS = [
  BarcodeFormat.EAN_13,
  BarcodeFormat.EAN_8,
  BarcodeFormat.UPC_A,
  BarcodeFormat.CODE_128,
  BarcodeFormat.QR_CODE,
];

function readerFor(tryHarder) {
  const hints = new Map();
  hints.set(DecodeHintType.POSSIBLE_FORMATS, FORMATS);
  if (tryHarder) hints.set(DecodeHintType.TRY_HARDER, true);
  const reader = new MultiFormatReader();
  reader.setHints(hints);
  return reader;
}

const quickReader = readerFor(false);
const thoroughReader = readerFor(true);
const scratch = {};

export function decodeBarcodeFromRGBA(rgba, width, height, tryHarder = true) {
  if (!width || !height || !rgba) return "";
  const pixels = new Int32Array(width * height);
  for (let i = 0, p = 0; i < rgba.length; i += 4, p++) {
    pixels[p] = (rgba[i] << 16) | (rgba[i + 1] << 8) | rgba[i + 2];
  }
  const reader = tryHarder ? thoroughReader : quickReader;
  const source = new RGBLuminanceSource(pixels, width, height);
  const binarizers = [new HybridBinarizer(source), new GlobalHistogramBinarizer(source)];
  try {
    for (const binarizer of binarizers) {
      try {
        const result = reader.decodeWithState(new BinaryBitmap(binarizer));
        const text = acceptedBarcode(String(result.getText() || "").trim());
        if (text) return text;
      } catch {
        /* try the other binarizer */
      } finally {
        reader.reset();
      }
    }
    return "";
  } catch {
    return "";
  }
}

function sourceSize(source) {
  return {
    width: source.videoWidth || source.naturalWidth || source.width || 0,
    height: source.videoHeight || source.naturalHeight || source.height || 0,
  };
}

function paint(source, { maxEdge, rotate = 0, crop = 1, slot }) {
  const { width: srcW, height: srcH } = sourceSize(source);
  if (!srcW || !srcH) return null;
  const cropW = Math.max(1, Math.round(srcW * crop));
  const cropH = Math.max(1, Math.round(srcH * crop));
  const sx = Math.round((srcW - cropW) / 2);
  const sy = Math.round((srcH - cropH) / 2);
  const scale = Math.min(1, maxEdge / Math.max(cropW, cropH));
  const dw = Math.max(1, Math.round(cropW * scale));
  const dh = Math.max(1, Math.round(cropH * scale));
  const turned = rotate % 180 !== 0;
  const canvas = slot ? scratch[slot] || (scratch[slot] = document.createElement("canvas")) : document.createElement("canvas");
  canvas.width = turned ? dh : dw;
  canvas.height = turned ? dw : dh;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.save();
  ctx.translate(canvas.width / 2, canvas.height / 2);
  if (rotate) ctx.rotate((rotate * Math.PI) / 180);
  ctx.drawImage(source, sx, sy, cropW, cropH, -dw / 2, -dh / 2, dw, dh);
  ctx.restore();
  return canvas;
}

function readCanvas(canvas, tryHarder) {
  if (!canvas || !canvas.width || !canvas.height) return "";
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
  return decodeBarcodeFromRGBA(image.data, image.width, image.height, tryHarder);
}

export function decodeBarcodeFromVideo(video) {
  if (!video || video.readyState < 2 || !video.videoWidth) return "";
  const full = readCanvas(paint(video, { maxEdge: 900, rotate: 0, crop: 1, slot: "full" }), false);
  if (full) return full;
  return readCanvas(paint(video, { maxEdge: 900, rotate: 0, crop: 0.7, slot: "crop" }), false);
}

async function loadImage(file) {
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

export async function decodeBarcodeFromFile(file) {
  const image = await loadImage(file);
  try {
    const passes = [
      { maxEdge: 1800, rotate: 0, crop: 1 },
      { maxEdge: 1800, rotate: 0, crop: 0.72 },
      { maxEdge: 1400, rotate: 90, crop: 1 },
      { maxEdge: 1400, rotate: 270, crop: 1 },
      { maxEdge: 1400, rotate: 180, crop: 1 },
    ];
    for (const pass of passes) {
      const text = readCanvas(paint(image, pass), true);
      if (text) return text;
    }
    return "";
  } finally {
    if (image.close) image.close();
  }
}
