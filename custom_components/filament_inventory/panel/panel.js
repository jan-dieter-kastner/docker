import { decodeBarcodeFromFile, decodeBarcodeFromVideo } from "./decode.js";
import { codeKey, filamentType, productFromRow, readLabelFile, recognizeLabel, TYPE_ORDER } from "./label.js?v=0.1.16";
import { qrcode } from "./qrcode.js";

const COPY = {
  en: {
    title: "Filament",
    subtitle: "Scan a label, or search the shelf",
    scanTitle: "Scan a label",
    scanAction: "Scan label",
    unread: "The label could not be read",
    unreadHint: "Try another photo, or type the code.",
    newSpool: "New spool",
    onShelf: "This spool is on the shelf.",
    addLead: "Not on the shelf yet. Add spool puts it in stock.",
    notFound: "This code is not in the inventory",
    notFoundHint: "Nothing on the shelf or in the catalog uses it. Nothing was saved.",
    nearMiss: "The nearest code is {code}, {n} digits off. That one has no product either.",
    corrected: "Read as {from}. This is {code}.",
    noShelf: "No spool of this filament is on the shelf yet.",
    candidateHint: "Several rolls fit. Pick the name, material, and color.",
    otherColors: "Other colors of this filament",
    otherColorsHint: "This color is not on the shelf. These are the same brand and material.",
    identity: "Read from the label",
    code: "Code",
    codeHint: "Type or correct a code",
    lookup: "Look up",
    searchTitle: "Search",
    searchHint: "Brand, color, or material",
    searchMiss: "Nothing on the shelf matches that.",
    shelfPick: "These rolls are already on the shelf. Pick the one on the label.",
    scan: "Look up",
    camera: "Open camera",
    photo: "Open camera",
    importStock: "Import photographed Snapmaker/Sunlu set",
    live: "Live view",
    stop: "Stop camera",
    reading: "Reading…",
    spools: "On the shelf",
    grams: "Grams left",
    order: "To order",
    orderHint: "No spool of these is still heavy enough to print.",
    buy: "Buy a full spool",
    all: "All",
    archived: "Archived",
    empty: "No spools yet. Photograph a label, or scan a code.",
    remaining: "left",
    loaded: "On the printer",
    load: "Load",
    set: "Set grams",
    label: "Label",
    archive: "Archive",
    restore: "Restore",
    add: "Add spool",
    askColor: "Which color is this?",
    retake: "Take another photo",
    tools: "PrinterBitch",
    printerModel: "Snapmaker U1",
    emptySlot: "not loaded",
    detach: "Detach",
    attach: "Put on the printer",
    editSpool: "Edit",
    saveEdit: "Save",
    manualLead: "Search the Open Filament Database, or type the spool yourself.",
    fromCatalog: "From the catalog",
    unassigned: "Not assigned",
    variant: "Variant",
    addAnother: "Add another spool",
    existing: "Already on the shelf",
    unknown: "This barcode is not in the catalog",
    unknownHint: "No catalog row matched this code. Pick a candidate, or enter the spool by hand. The code stays on this spool. Nothing is uploaded.",
    confirm: "Confirm the filament",
    confirmHint: "Pick the row that matches the label. The scanned code is saved on it, and the next scan finds it here.",
    scannedCode: "Scanned code",
    catalogSearch: "Search catalog",
    catalogSearchHint: "Brand and color, for example Prusament orange",
    type: "Type",
    manufacturer: "Manufacturer",
    catalogEmpty: "Nothing in the catalog matches that.",
    catalogMore: "There are more matches. Add a color or a material.",
    byHand: "Or enter it by hand",
    attached: "The scanned code is saved on this filament. The next scan finds it here.",
    brand: "Brand",
    line: "Product line",
    material: "Material",
    color: "Color",
    weight: "Full spool (g)",
    left: "Remaining (g)",
    location: "Location",
    save: "Save spool",
    cancel: "Cancel",
    missing: "This label is not in the inventory.",
    catalogWait: "Looking up the filament…",
    catalogOff: "The catalog is unavailable. You can still enter the spool by hand.",
    used: "Used (g)",
    apply: "Subtract",
    close: "Close",
    stick: "Stick this label on the spool. Scanning it changes this roll, not a new one.",
    noCode: "No barcode found. Hold it closer and keep it sharp.",
    noLabel: "The SKU or the product line could not be read. Hold the printed label steady.",
    read: "Read from the label",
    imported: "The photographed rolls are on the shelf.",
    cameraDenied: "Live view is blocked. The Camera button still opens the camera.",
    low: "Low",
    of: "of",
    roll: "roll",
    rolls: "rolls",
  },
  de: {
    title: "Filament",
    subtitle: "Etikett scannen oder im Regal suchen",
    scanTitle: "Etikett scannen",
    scanAction: "Etikett scannen",
    unread: "Das Etikett konnte nicht gelesen werden",
    unreadHint: "Versuch es mit einem anderen Foto oder tippe den Code ein.",
    newSpool: "Neue Rolle",
    onShelf: "Diese Rolle liegt im Regal.",
    addLead: "Noch nicht im Regal. Rolle anlegen legt sie in den Bestand.",
    notFound: "Dieser Code steht nicht im Bestand",
    notFoundHint: "Weder im Regal noch im Katalog. Es wurde nichts gespeichert.",
    nearMiss: "Am nächsten liegt {code}, {n} Stellen daneben. Auch dazu gibt es kein Produkt.",
    corrected: "Gelesen als {from}. Gemeint ist {code}.",
    noShelf: "Von diesem Filament liegt noch keine Rolle im Regal.",
    candidateHint: "Mehrere Rollen passen. Wähle Name, Material und Farbe.",
    otherColors: "Andere Farben dieses Filaments",
    otherColorsHint: "Diese Farbe liegt nicht im Regal. Das sind dieselbe Marke und dasselbe Material.",
    identity: "Vom Etikett",
    code: "Code",
    codeHint: "Code eintippen oder korrigieren",
    lookup: "Nachschlagen",
    searchTitle: "Suche",
    searchHint: "Hersteller, Farbe oder Material",
    searchMiss: "Nichts im Regal passt dazu.",
    shelfPick: "Diese Rollen liegen schon im Regal. Wähle die zum Etikett.",
    scan: "Nachschlagen",
    camera: "Kamera öffnen",
    photo: "Kamera öffnen",
    importStock: "Fotografiertes Snapmaker/Sunlu-Set importieren",
    live: "Live-Vorschau",
    stop: "Kamera aus",
    reading: "Wird gelesen…",
    spools: "Im Regal",
    grams: "Gramm übrig",
    order: "Nachbestellen",
    orderHint: "Von diesen Farben ist keine Rolle mehr schwer genug zum Drucken.",
    buy: "Volle Rolle kaufen",
    all: "Alle",
    archived: "Archiv",
    empty: "Noch keine Rollen. Fotografiere ein Etikett oder scanne einen Code.",
    remaining: "übrig",
    loaded: "Im Drucker",
    load: "Einlegen",
    set: "Gramm setzen",
    label: "Etikett",
    archive: "Archivieren",
    restore: "Zurückholen",
    add: "Rolle anlegen",
    askColor: "Welche Farbe?",
    retake: "Nochmal fotografieren",
    tools: "PrinterBitch",
    printerModel: "Snapmaker U1",
    emptySlot: "nicht eingelegt",
    detach: "Herausnehmen",
    attach: "In den Drucker",
    editSpool: "Bearbeiten",
    saveEdit: "Speichern",
    manualLead: "Suche in der Open Filament Database, oder trage die Rolle selbst ein.",
    fromCatalog: "Aus dem Katalog",
    unassigned: "Nicht zugeordnet",
    variant: "Variante",
    addAnother: "Weitere Rolle",
    existing: "Schon im Regal",
    unknown: "Dieser Barcode steht nicht im Katalog",
    unknownHint: "Keine Katalogzeile passt zu diesem Code. Wähle einen Treffer oder trage die Rolle von Hand ein. Der Code bleibt an dieser Rolle. Es wird nichts hochgeladen.",
    confirm: "Filament bestätigen",
    confirmHint: "Wähle die Zeile, die zum Etikett passt. Der gescannte Code wird gespeichert, der nächste Scan findet ihn hier.",
    scannedCode: "Gescannter Code",
    catalogSearch: "Katalog suchen",
    catalogSearchHint: "Hersteller und Farbe, zum Beispiel Prusament Orange",
    type: "Typ",
    manufacturer: "Hersteller",
    catalogEmpty: "Nichts im Katalog passt dazu.",
    catalogMore: "Es gibt weitere Treffer. Ergänze eine Farbe oder ein Material.",
    byHand: "Oder von Hand eintragen",
    attached: "Der gescannte Code wird an diesem Filament gespeichert. Der nächste Scan findet ihn hier.",
    brand: "Hersteller",
    line: "Produktlinie",
    material: "Material",
    color: "Farbe",
    weight: "Volle Rolle (g)",
    left: "Rest (g)",
    location: "Ort",
    save: "Rolle speichern",
    cancel: "Abbrechen",
    missing: "Dieses Etikett ist nicht im Bestand.",
    catalogWait: "Filament wird gesucht…",
    catalogOff: "Der Katalog ist nicht erreichbar. Die Rolle kann trotzdem von Hand angelegt werden.",
    used: "Verbraucht (g)",
    apply: "Abziehen",
    close: "Schließen",
    stick: "Dieses Etikett auf die Rolle kleben. Ein Scan ändert dann diese Rolle und legt keine neue an.",
    noCode: "Kein Barcode erkannt. Halte ihn näher und scharf in die Kamera.",
    noLabel: "SKU oder Produktlinie waren nicht lesbar. Halte das gedruckte Etikett ruhig.",
    read: "Vom Etikett gelesen",
    imported: "Die fotografierten Rollen liegen im Regal.",
    cameraDenied: "Die Live-Vorschau ist blockiert. Die Taste Kamera öffnet die Kamera trotzdem.",
    low: "Wenig",
    of: "von",
    roll: "Rolle",
    rolls: "Rollen",
  },
};

const MATERIALS = ["PLA", "PETG", "ABS", "ASA", "TPU", "Nylon", "PC", "PVA", "PP", "PCTG"];

function copyFor(hass) {
  const language = (hass && hass.language) || "en";
  return language.toLowerCase().startsWith("de") ? COPY.de : COPY.en;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function typingIn(node) {
  if (!node) return false;
  const tag = node.tagName;
  if (tag === "TEXTAREA") return true;
  if (tag !== "INPUT") return false;
  const type = String(node.type || "text").toLowerCase();
  return !["button", "checkbox", "file", "color", "range", "submit", "reset"].includes(type);
}

function qrSvg(text) {
  const qr = qrcode(0, "M");
  qr.addData(text);
  qr.make();
  return qr.createSvgTag(4, 2);
}

function fineKind(product) {
  if (product && product.kind) return String(product.kind);
  return filamentType(product && product.line, product && product.material);
}

function discCaptions(members) {
  return members.map((group) => {
    const brand = String((group.product && group.product.brand) || "").trim();
    const product = group.product || {};
    const color = String(product.variant || product.color || "").trim() || "—";
    const line = String((group.product && group.product.line) || "").trim();
    const stamp = `${color.toLowerCase()}\u0000${brand.toLowerCase()}`;
    const shared = members.filter((other) => {
      const otherBrand = String((other.product && other.product.brand) || "").trim().toLowerCase();
      const otherColor = String((other.product && other.product.color) || "").trim().toLowerCase();
      return `${otherColor}\u0000${otherBrand}` === stamp;
    });
    const detail = shared.length > 1 && line ? `${brand} · ${line}` : brand;
    return { kind: color, detail };
  });
}

function numericColor(value) {
  return /^\d{1,3}$/.test(String(value || "").trim());
}

function identityReady(fields, materialOpen) {
  if (materialOpen) return false;
  if (!String(fields.material || "").trim()) return false;
  const color = String(fields.color || "").trim();
  if (!color || numericColor(color)) return false;
  return true;
}

function productKey(product) {
  const fields = ["brand", "line", "material", "color", "variant", "diameter"];
  return fields.map((field) => String(product && product[field] != null ? product[field] : "").trim().toLowerCase()).join("\u0000");
}

function hexColor(value) {
  const match = String(value || "").match(/#?([0-9a-fA-F]{6})/);
  const text = match ? match[1] : "9E9E9E";
  const n = parseInt(text, 16);
  return { hex: `#${text.toUpperCase()}`, r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
}

function fillRatio(spools) {
  let remaining = 0;
  let nominal = 0;
  for (const spool of spools) {
    remaining += Number(spool.remaining_weight) || 0;
    nominal += Number(spool.product && spool.product.nominal_weight) || 0;
  }
  if (nominal <= 0) return 0;
  return Math.max(0, Math.min(1, remaining / nominal));
}

function rollGroups(spools) {
  const groups = new Map();
  for (const spool of spools) {
    const product = spool.product || {};
    const key = productKey(product);
    let group = groups.get(key);
    if (!group) {
      group = { key, product, color: hexColor(product.color_hex), spools: [] };
      groups.set(key, group);
    }
    group.spools.push(spool);
  }
  for (const group of groups.values()) {
    group.spools.sort((a, b) => (Number(b.remaining_weight) || 0) - (Number(a.remaining_weight) || 0));
  }
  return [...groups.values()];
}

class FilamentInventoryView extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._state = null;
    this._typeFilter = "all";
    this._colorFilter = "all";
    this._brandFilter = "all";
    this._showArchived = false;
    this._busy = false;
    this._dialog = null;
    this._stream = null;
    this._awaitingPhoto = false;
    this._catalog = { query: "", matches: [], truncated: false, error: "", searched: false };
    this._catalogBusy = false;
    this._mounted = false;
    this._manual = null;
    this._dialogKey = "";
    this._dialogNodes = null;
    this._dialogEpoch = 0;
    this._stockSignature = "";
    this._stockNodes = null;
    this._shelfDirty = false;
    this._shelfScroll = [];
    this._shelfQuery = "";
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this.refresh();
      return;
    }
    if (this._scanning || this._awaitingPhoto) return;
    this.render();
  }

  set panel(_) {}

  setConfig() {}

  getCardSize() {
    return 8;
  }

  connectedCallback() {
    if (this._onReturn) return;
    this._onReturn = () => {
      if (!this._awaitingPhoto || document.visibilityState === "hidden") return;
      setTimeout(() => {
        if (!this._awaitingPhoto || !this.isConnected) return;
        const inputs = this.shadowRoot ? [...this.shadowRoot.querySelectorAll('input[type="file"]')] : [];
        if (inputs.some((input) => input.files && input.files.length)) return;
        this._awaitingPhoto = false;
        this.render();
      }, 1500);
    };
    window.addEventListener("focus", this._onReturn);
    document.addEventListener("visibilitychange", this._onReturn);
  }

  disconnectedCallback() {
    this._awaitingPhoto = false;
    this.stopCamera();
    if (this._onReturn) {
      window.removeEventListener("focus", this._onReturn);
      document.removeEventListener("visibilitychange", this._onReturn);
      this._onReturn = null;
    }
  }

  async call(type, extra = {}) {
    return this._hass.callWS({ type, ...extra });
  }

  async refresh() {
    try {
      this._state = await this.call("filament_inventory/state");
    } catch (err) {
      this._error = err.message || String(err);
    }
    this.render();
  }

  photoSkus() {
    if (!this._skuTable) {
      this._skuTable = fetch(new URL("./skus.json", import.meta.url)).then((response) => {
        if (!response.ok) throw new Error("sku table");
        return response.json();
      }).catch((err) => {
        this._skuTable = null;
        throw err;
      });
    }
    return this._skuTable;
  }

  async scan(code, text = "") {
    const value = (code || "").trim();
    const body = typeof text === "string" ? text.trim() : "";
    if (!value && !body) return;
    this._busy = true;
    this._notice = "";
    this._error = "";
    this.render();
    try {
      const result = await this.call("filament_inventory/scan", { code: value, text: body });
      this.presentResolve(result);
    } catch (err) {
      this._error = err.message || String(err);
    } finally {
      this._busy = false;
      this.render();
    }
  }

  presentResolve(result) {
    if (result && result.spools) this._state = result;
    const stocked = (result && result.matching_spools) || [];
    if (result && result.status === "spool" && result.spool) {
      this._manual = null;
      this._dialogEpoch += 1;
      this._dialog = { kind: "weight", spool: result.spool };
      return;
    }
    if (result && result.status === "known" && result.source === "inventory" && stocked.length) {
      this._manual = null;
      this.openStock(stocked);
      return;
    }
    const product = (result && result.product) || {};
    const parsed = (result && result.parsed) || {};
    const questions = (result && result.questions) || [];
    const text = String((result && result.text) || "").trim();
    const brand = product.brand || parsed.brand || "";
    const material = product.material || parsed.material || "";
    const line = product.line || parsed.line || "";
    const color = product.color || parsed.color || "";
    const readable = !!(brand || material || line || color || questions.length);
    const ask = result && (result.status === "confirm" || result.status === "known" || result.status === "add");
    this._catalog = { query: "", matches: [], truncated: false, error: "", searched: false };
    this._dialogEpoch += 1;
    if (ask && readable) {
      this._dialog = {
        kind: "scan",
        result: {
          ...result,
          status: "add",
          text,
          questions,
          matches: [],
          other_colors: [],
        },
        epoch: this._dialogEpoch,
      };
      return;
    }
    this._manual = null;
    this._dialog = {
      kind: "scan",
      result: {
        status: "unread",
        code: (result && (result.scanned_code || result.code)) || "",
        text,
        parsed,
        matches: [],
      },
      epoch: this._dialogEpoch,
    };
  }

  openStock(spools) {
    const rows = (spools || []).filter((spool) => spool && !spool.archived);
    if (!rows.length) return;
    this._dialogEpoch += 1;
    if (rows.length === 1) {
      this._dialog = { kind: "weight", spool: rows[0] };
      return;
    }
    this._dialog = { kind: "rolls", productKey: productKey(rows[0].product || {}) };
  }

  stockFor(product, barcode) {
    const active = ((this._state && this._state.spools) || []).filter((spool) => spool && !spool.archived && spool.product);
    const key = codeKey(barcode);
    if (key && key !== "0") {
      const coded = active.filter((spool) => {
        const item = spool.product || {};
        if (codeKey(item.barcode) === key) return true;
        return (item.codes || []).some((extra) => codeKey(extra) === key);
      });
      if (coded.length) return coded;
    }
    const brand = String((product && product.brand) || "").trim().toLowerCase();
    const material = String((product && product.material) || "").trim().toLowerCase();
    const color = String((product && product.color) || "").trim().toLowerCase();
    const line = String((product && product.line) || "").trim().toLowerCase();
    if (!brand || !material || !color) return [];
    return active.filter((spool) => {
      const item = spool.product || {};
      if (String(item.brand || "").trim().toLowerCase() !== brand) return false;
      if (String(item.material || "").trim().toLowerCase() !== material) return false;
      if (String(item.color || "").trim().toLowerCase() !== color) return false;
      const otherLine = String(item.line || "").trim().toLowerCase();
      if (line && otherLine && line !== otherLine) return false;
      return true;
    });
  }

  manualFromParsed(parsed) {
    if (!parsed) return null;
    const read = parsed.brand || parsed.line || parsed.material || parsed.color || parsed.grams != null;
    if (!read) return null;
    return {
      brand: parsed.brand || "",
      line: parsed.line || "",
      material: MATERIALS.includes(parsed.material) ? parsed.material : "PLA",
      color: parsed.color || "",
      hex: "#9E9E9E",
      weight: "1000",
      left: parsed.grams != null ? String(parsed.grams) : "1000",
    };
  }

  async readLabel(file) {
    if (!file || this._busy) return;
    const t = copyFor(this._hass);
    this._awaitingPhoto = false;
    this.stopCamera();
    this._busy = true;
    this._error = "";
    this._notice = "";
    this.render();
    try {
      let barcode = "";
      let text = "";
      try {
        const read = await readLabelFile(file);
        barcode = (read && read.barcode) || "";
        text = (read && read.text) || "";
      } catch {
        barcode = "";
        text = "";
      }
      if (!barcode) {
        try {
          barcode = (await decodeBarcodeFromFile(file)) || "";
        } catch {
          barcode = "";
        }
      }
      if (!text) {
        try {
          text = await recognizeLabel(file);
        } catch {
          text = "";
        }
      }
      if (!barcode && !String(text || "").trim()) {
        this._error = t.noLabel;
        return;
      }
      this._busy = false;
      await this.scan(barcode, text);
    } catch (err) {
      this._error = err.message || String(err);
    } finally {
      this._busy = false;
      this.render();
    }
  }

  appendImport(t, body) {
    if (!this._photoRows) {
      this.photoSkus().then((rows) => {
        this._photoRows = rows;
        if (this.isConnected) this.render();
      }).catch(() => {});
      return;
    }
    if (!this._photoRows.some((row) => !this.stockedSku(row.sku))) return;
    const button = el("button", "import-stock", t.importStock);
    button.type = "button";
    button.disabled = !!this._busy;
    button.addEventListener("click", () => this.importPhotoStock());
    body.append(button);
  }

  stockedSku(sku) {
    const key = codeKey(sku);
    return ((this._state && this._state.spools) || []).some((spool) => codeKey(spool.product && spool.product.barcode) === key);
  }

  async importPhotoStock() {
    if (this._busy) return;
    this._busy = true;
    this._error = "";
    this._notice = "";
    this.render();
    try {
      const table = await this.photoSkus();
      let added = 0;
      let skipped = 0;
      for (const row of table) {
        if (this.stockedSku(row.sku)) {
          skipped += 1;
          continue;
        }
        const spool = productFromRow(row);
        const result = await this.call("filament_inventory/add", { spool });
        this._state = result;
        added += 1;
      }
      const german = ((this._hass && this._hass.language) || "").toLowerCase().startsWith("de");
      this._notice = german
        ? `${added} Rollen übernommen. ${skipped} waren schon im Regal.`
        : `Added ${added} rolls. ${skipped} were already on the shelf.`;
    } catch (err) {
      this._error = err.message || String(err);
    } finally {
      this._busy = false;
      this.render();
    }
  }

  async searchCatalog(query) {
    const value = (query || "").trim();
    const ticket = (this._catalogTicket || 0) + 1;
    this._catalogTicket = ticket;
    this._catalog = { query: value, matches: [], truncated: false, error: "", searched: false };
    if (value.length < 2) {
      this._catalog.searched = true;
      this._catalogBusy = false;
      this.render();
      return;
    }
    this._catalogBusy = true;
    this.render();
    try {
      const result = await this.call("filament_inventory/catalog_search", { query: value });
      if (this._catalogTicket !== ticket) return;
      this._catalog = {
        query: value,
        matches: (result && result.matches) || [],
        truncated: !!(result && result.truncated),
        error: "",
        searched: true,
      };
    } catch (err) {
      if (this._catalogTicket !== ticket) return;
      this._catalog = { query: value, matches: [], truncated: false, error: err.message || String(err), searched: true };
    } finally {
      if (this._catalogTicket === ticket) {
        this._catalogBusy = false;
        this.render();
      }
    }
  }

  chooseShelf(product) {
    const spools = ((this._state && this._state.spools) || []).filter((spool) => spool.product && spool.product.id === product.id);
    this._dialogEpoch += 1;
    this._dialog = {
      kind: "scan",
      result: {
        status: "known",
        source: "inventory",
        product,
        matching_spools: spools,
        code: product.barcode || "",
      },
      epoch: this._dialogEpoch,
    };
    this.render();
  }

  chooseCatalog(product, barcode) {
    const grams = this._manual && this._manual.left !== "" && this._manual.left != null ? Number(this._manual.left) : null;
    const stored = identifierCode(barcode);
    const code = stored || (product && product.barcode) || "";
    this._dialogEpoch += 1;
    this._dialog = {
      kind: "scan",
      result: {
        status: "known",
        source: "catalog",
        attached: !!stored,
        grams: Number.isFinite(grams) ? grams : null,
        product: { ...product, barcode: code, source: "catalog" },
        matching_spools: [],
      },
      epoch: this._dialogEpoch,
    };
    this.render();
  }

  async mutate(type, extra) {
    const dialog = this._dialog;
    const productKeyToReopen = dialog && (dialog.productKey || (dialog.returnTo && dialog.returnTo.productKey));
    const reopen = !!(productKeyToReopen && dialog && (dialog.kind === "rolls" || dialog.returnTo));
    const result = await this.call(type, extra);
    this._state = result;
    if (reopen) {
      const still = (result.spools || []).some((spool) => productKey(spool.product || {}) === productKeyToReopen && !!spool.archived === !!this._showArchived);
      this._dialog = still ? { kind: "rolls", productKey: productKeyToReopen } : null;
    } else {
      this._dialog = null;
    }
    this.render();
    return result;
  }

  closeDialog() {
    const back = this._dialog && this._dialog.returnTo;
    if (back && back.productKey && this.spoolsForKey(back.productKey).length) {
      this._dialog = { kind: "rolls", productKey: back.productKey };
    } else {
      this._dialog = null;
    }
    this.render();
  }

  canLivePreview() {
    return typeof navigator !== "undefined"
      && !!navigator.mediaDevices
      && typeof navigator.mediaDevices.getUserMedia === "function";
  }

  async startCamera() {
    const t = copyFor(this._hass);
    if (!this.canLivePreview() || this._busy) return;
    this._error = "";
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" } },
      });
    } catch {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: false, video: true });
      } catch {
        this._scanning = false;
        this._error = t.cameraDenied;
        this.render();
        return;
      }
    }
    if (!this.isConnected) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    this._stream = stream;
    this._scanning = true;
    this.render();
    const tick = () => {
      if (!this._scanning) return;
      const video = this.shadowRoot && this.shadowRoot.querySelector("video");
      try {
        const text = video ? decodeBarcodeFromVideo(video) : "";
        if (text) {
          this.stopCamera();
          this.scan(text);
          return;
        }
      } catch {
        /* keep the preview up and try the next frame */
      }
      if (this._scanning) this._timer = setTimeout(tick, 280);
    };
    this._timer = setTimeout(tick, 280);
  }

  stopCamera() {
    this._scanning = false;
    if (this._timer) {
      clearTimeout(this._timer);
      this._timer = 0;
    }
    if (this._stream) {
      this._stream.getTracks().forEach((track) => track.stop());
      this._stream = null;
    }
  }

  attachStream(video) {
    if (!video || !this._stream) return;
    video.srcObject = this._stream;
    video.muted = true;
    video.defaultMuted = true;
    video.autoplay = true;
    video.playsInline = true;
    video.setAttribute("playsinline", "");
    video.setAttribute("webkit-playsinline", "");
    const play = video.play();
    if (play && play.catch) play.catch(() => {});
  }

  armPhotoCapture() {
    this._awaitingPhoto = true;
    this.stopCamera();
  }

  async decodePhoto(file) {
    await this.readLabel(file);
  }

  render() {
    const t = copyFor(this._hass);
    if (!this._mounted) this.mount(t);
    this.updateChrome(t);
    this.updateBody(t);
    this.syncDialog(t);
  }

  mount(t) {
    this._mounted = true;
    const root = this.shadowRoot;
    const style = document.createElement("style");
    style.textContent = STYLES;
    const page = el("div", this.tagName === "FILAMENT-INVENTORY-CARD" ? "page card" : "page");
    this._page = page;

    this._title = el("h1", "", t.title);
    this._subtitle = el("p", "sub", t.subtitle);
    const head = el("header", "head");
    head.append(this._title, this._subtitle);

    const scanSection = el("section", "panel-scan");
    scanSection.append(el("h2", "", t.scanTitle));
    const capture = el("label", "capture");
    this._capture = capture;
    this._captureLabel = el("span", "", t.scanAction);
    const file = document.createElement("input");
    file.type = "file";
    file.accept = "image/*";
    file.setAttribute("accept", "image/*");
    file.setAttribute("capture", "environment");
    file.setAttribute("aria-label", t.scanAction);
    const takePhoto = () => this.armPhotoCapture();
    file.addEventListener("pointerdown", takePhoto);
    file.addEventListener("click", takePhoto);
    file.addEventListener("change", () => {
      this._awaitingPhoto = false;
      const picked = file.files && file.files[0];
      file.value = "";
      if (picked) this.readLabel(picked);
    });
    file.addEventListener("cancel", () => {
      this._awaitingPhoto = false;
      this.render();
    });
    this._file = file;
    capture.append(this._captureLabel, file);
    scanSection.append(capture);
    this._cameraBar = scanSection;

    const scanRow = el("form", "scan");
    const codeLabel = el("label", "code-line");
    codeLabel.append(el("span", "", t.code));
    const input = document.createElement("input");
    input.type = "text";
    input.className = "lookup";
    input.placeholder = t.codeHint;
    input.autocomplete = "off";
    input.autocapitalize = "off";
    input.autocorrect = "off";
    input.spellcheck = false;
    input.enterKeyHint = "done";
    input.inputMode = "text";
    input.setAttribute("aria-label", t.code);
    input.style.fontSize = "16px";
    this._codeInput = input;
    const go = el("button", "lookup-go", t.lookup);
    go.type = "button";
    go.setAttribute("aria-label", t.lookup);
    go.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      this.submitTypedCode();
    });
    this._scanButton = go;
    codeLabel.append(input);
    scanRow.append(codeLabel, go);
    scanRow.addEventListener("submit", (event) => {
      event.preventDefault();
      event.stopPropagation();
      this.submitTypedCode();
    });
    input.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      this.submitTypedCode();
    });
    scanSection.append(scanRow);
    const manualAdd = el("button", "primary manual-add", t.add);
    manualAdd.type = "button";
    manualAdd.addEventListener("click", () => this.openManual());
    this._manualAdd = manualAdd;
    scanSection.append(manualAdd);
    this._scanForm = scanRow;

    const searchSection = el("section", "panel-search");
    searchSection.append(el("h2", "", t.searchTitle));
    const searchLabel = el("label", "search-line");
    searchLabel.append(el("span", "", t.searchHint));
    const search = document.createElement("input");
    search.type = "search";
    search.placeholder = t.searchHint;
    search.autocomplete = "off";
    search.autocapitalize = "off";
    search.autocorrect = "off";
    search.spellcheck = false;
    search.enterKeyHint = "search";
    search.setAttribute("aria-label", t.searchTitle);
    search.style.fontSize = "16px";
    search.addEventListener("input", () => {
      this._shelfQuery = search.value;
      this.render();
    });
    this._searchInput = search;
    searchLabel.append(search);
    searchSection.append(searchLabel);

    this._videoSlot = el("div", "video-slot");
    this._errorSlot = el("div");
    this._body = el("div", "body");
    this._dialogHost = el("div", "dialog-host");
    page.append(head, scanSection, searchSection, this._videoSlot, this._errorSlot, this._body, this._dialogHost);
    root.replaceChildren(style, page);
    const coarse = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
    if (!coarse && !this._dialog && this.tagName !== "FILAMENT-INVENTORY-CARD") this.openCodeField();
  }

  openCodeField() {
    const field = this._codeInput;
    if (!field || !field.isConnected) return;
    field.focus();
  }

  submitTypedCode() {
    const field = this._codeInput;
    if (!field || this._busy) return;
    const value = (field.value || "").trim();
    if (!value) return;
    field.value = "";
    this.scan(value);
  }

  updateChrome(t) {
    this._title.textContent = t.title;
    this._subtitle.textContent = t.subtitle;
    this._codeInput.placeholder = t.codeHint;
    this._codeInput.setAttribute("aria-label", t.code);
    this._scanButton.textContent = this._busy ? "…" : t.lookup;
    this._scanButton.setAttribute("aria-label", t.lookup);
    this._captureLabel.textContent = this._busy ? t.reading : t.scanAction;
    this._capture.className = this._busy ? "capture off" : "capture";
    this._file.disabled = !!this._busy;
    this._file.setAttribute("aria-label", t.scanAction);
    if (this._searchInput) {
      this._searchInput.placeholder = t.searchHint;
      this._searchInput.setAttribute("aria-label", t.searchTitle);
    }
    const scanHeading = this._cameraBar && this._cameraBar.querySelector("h2");
    if (scanHeading) scanHeading.textContent = t.scanTitle;
    const searchHeading = this._searchInput && this._searchInput.closest("section") && this._searchInput.closest("section").querySelector("h2");
    if (searchHeading) searchHeading.textContent = t.searchTitle;
    if (this._manualAdd) {
      this._manualAdd.textContent = t.add;
      this._manualAdd.disabled = !!this._busy;
    }
    this.syncVideo();
    this._errorSlot.replaceChildren();
    if (this._error) this._errorSlot.append(el("p", "error", this._error));
    else if (this._notice) this._errorSlot.append(el("p", "sub", this._notice));
  }

  syncLiveButton(t) {
    if (!this.canLivePreview()) {
      if (this._liveButton) {
        this._liveButton.remove();
        this._liveButton = null;
      }
      return;
    }
    if (!this._liveButton) {
      const live = el("button", "ghost live", t.live);
      live.type = "button";
      live.addEventListener("click", () => {
        if (this._scanning) {
          this.stopCamera();
          this.render();
        } else {
          this.startCamera();
        }
      });
      this._liveButton = live;
      this._cameraBar.append(live);
    }
    this._liveButton.textContent = this._scanning ? t.stop : t.live;
    this._liveButton.disabled = !!this._busy;
  }

  syncVideo() {
    if (!this._scanning) {
      if (this._videoSlot.childElementCount) this._videoSlot.replaceChildren();
      this._video = null;
      return;
    }
    if (this._video && this._video.isConnected) return;
    const video = document.createElement("video");
    video.muted = true;
    video.autoplay = true;
    video.playsInline = true;
    video.setAttribute("playsinline", "");
    video.setAttribute("webkit-playsinline", "");
    this._video = video;
    this._videoSlot.replaceChildren(video);
    if (this._stream) this.attachStream(video);
  }

  updateBody(t) {
    this.normalizeFilters(this.archiveSpools());
    const body = this._body;
    const active = this.shadowRoot && this.shadowRoot.activeElement;
    const typing = typingIn(active);
    if (typing && body.contains(active)) return;
    const dialog = this._dialog;
    const sheetOpen = !!(dialog && (dialog.kind === "rolls" || dialog.returnTo));
    const typingDialog = typing && this._dialogHost && this._dialogHost.contains(active);
    const signature = this.stockSignature(t);
    const built = signature === this._stockSignature && this._stockNodes && this._stockNodes.root && this._stockNodes.root.isConnected;
    if (sheetOpen || typingDialog) {
      if (built) this.patchShelfValues(t);
      else this._shelfDirty = true;
      return;
    }
    if (!built || this._shelfDirty) {
      this._shelfDirty = false;
      this._stockSignature = signature;
      this.renderStock(t);
      return;
    }
    this.patchShelfValues(t);
  }

  stockSignature(t) {
    const state = this._state;
    if (!state) return `wait:${t.catalogWait}`;
    const rows = (state.spools || []).map((spool) => {
      const product = spool.product || {};
      return [
        spool.id,
        spool.archived ? 1 : 0,
        spool.location || "",
        product.brand,
        product.line,
        product.material,
        product.color,
        product.variant,
        product.color_hex,
        product.diameter,
        product.nominal_weight,
      ].join("|");
    });
    const photo = this._photoRows ? this._photoRows.filter((row) => !this.stockedSku(row.sku)).length : "wait";
    return [
      t.all,
      t.archived,
      t.empty,
      t.importStock,
      this._typeFilter,
      this._colorFilter,
      this._brandFilter,
      this._showArchived ? 1 : 0,
      this._shelfQuery || "",
      photo,
      ((state && state.tools) || []).map((slot) => `${slot.tool}:${slot.spool_id || ""}`).join(","),
      rows.join("\n"),
    ].join("\u0000");
  }

  archiveSpools() {
    const state = this._state;
    if (!state) return [];
    return (state.spools || []).filter((spool) => !!spool.archived === !!this._showArchived);
  }

  normalizeFilters(pool) {
    const types = new Set(pool.map((spool) => fineKind(spool.product)));
    const colors = new Set(pool.map((spool) => String((spool.product && spool.product.color) || "")));
    const brands = new Set(pool.map((spool) => String((spool.product && spool.product.brand) || "")));
    if (this._typeFilter !== "all" && !types.has(this._typeFilter)) this._typeFilter = "all";
    if (this._colorFilter !== "all" && !colors.has(this._colorFilter)) this._colorFilter = "all";
    if (this._brandFilter !== "all" && !brands.has(this._brandFilter)) this._brandFilter = "all";
  }

  visibleSpools() {
    const tokens = String(this._shelfQuery || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
    return this.archiveSpools().filter((spool) => {
      const product = spool.product || {};
      if (this._typeFilter !== "all" && fineKind(product) !== this._typeFilter) return false;
      if (this._colorFilter !== "all" && String(product.color || "") !== this._colorFilter) return false;
      if (this._brandFilter !== "all" && String(product.brand || "") !== this._brandFilter) return false;
      if (!tokens.length) return true;
      const haystack = [product.brand, product.line, product.material, product.color, product.barcode, spool.code]
        .join(" ")
        .toLowerCase();
      return tokens.every((token) => haystack.includes(token));
    });
  }

  spoolsForKey(key) {
    return (this._state && this._state.spools || [])
      .filter((spool) => productKey(spool.product || {}) === key && !!spool.archived === !!this._showArchived)
      .sort((a, b) => (Number(b.remaining_weight) || 0) - (Number(a.remaining_weight) || 0));
  }

  shelvesFor(spools) {
    const byType = new Map();
    for (const group of rollGroups(spools)) {
      const label = fineKind(group.product);
      if (!byType.has(label)) byType.set(label, []);
      byType.get(label).push(group);
    }
    return [...byType.entries()].map(([label, members]) => {
      members.sort((a, b) => {
        const color = String(a.product.color || "").localeCompare(String(b.product.color || ""), "de", { sensitivity: "base" });
        if (color) return color;
        return String(a.product.brand || "").localeCompare(String(b.product.brand || ""), "de", { sensitivity: "base" });
      });
      const captions = discCaptions(members);
      const order = TYPE_ORDER.indexOf(label);
      return {
        label,
        sort: order === -1 ? TYPE_ORDER.length : order,
        rolls: members.map((group, index) => ({ group, caption: captions[index] })),
      };
    }).sort((a, b) => a.sort - b.sort || a.label.localeCompare(b.label, "de", { sensitivity: "base" }));
  }

  filterBar(t, pool) {
    const bar = el("div", "filters");
    const types = this.sortedOptions(pool.map((spool) => fineKind(spool.product)), true);
    const colors = this.sortedOptions(pool.map((spool) => String((spool.product && spool.product.color) || "")), false);
    const brands = this.sortedOptions(pool.map((spool) => String((spool.product && spool.product.brand) || "")), false);
    bar.append(this.filterSelect(t.type, this._typeFilter, types, (value) => {
      this._typeFilter = value;
      this.render();
    }, t));
    bar.append(this.filterSelect(t.color, this._colorFilter, colors, (value) => {
      this._colorFilter = value;
      this.render();
    }, t));
    bar.append(this.filterSelect(t.manufacturer, this._brandFilter, brands, (value) => {
      this._brandFilter = value;
      this.render();
    }, t));
    const archived = el("button", this._showArchived ? "chip on" : "chip", t.archived);
    archived.type = "button";
    archived.addEventListener("click", () => {
      this._showArchived = !this._showArchived;
      this.render();
    });
    bar.append(archived);
    return bar;
  }

  sortedOptions(values, typed) {
    return [...new Set(values.filter(Boolean))].sort((a, b) => {
      if (typed) {
        const left = TYPE_ORDER.indexOf(a);
        const right = TYPE_ORDER.indexOf(b);
        const rank = (left === -1 ? TYPE_ORDER.length : left) - (right === -1 ? TYPE_ORDER.length : right);
        if (rank) return rank;
      }
      return String(a).localeCompare(String(b), "de", { sensitivity: "base" });
    });
  }

  filterSelect(label, current, options, onChange, t) {
    const wrap = el("label", "pick");
    const select = document.createElement("select");
    select.style.fontSize = "16px";
    const all = document.createElement("option");
    all.value = "all";
    all.textContent = t.all;
    select.append(all);
    for (const option of options) {
      const node = document.createElement("option");
      node.value = option;
      node.textContent = option;
      select.append(node);
    }
    select.value = options.includes(current) ? current : "all";
    select.addEventListener("change", () => onChange(select.value));
    wrap.append(el("span", "", label), select);
    return wrap;
  }

  renderStock(t) {
    const state = this._state;
    const body = this._body;
    const saved = [...body.querySelectorAll(".shelf-rolls")].map((node) => node.scrollLeft);
    body.replaceChildren();
    if (!state) {
      body.append(el("p", "sub", t.catalogWait));
      this._stockNodes = { root: body, rolls: new Map() };
      return;
    }
    const totals = state.totals || { spools: 0, remaining_grams: 0 };
    const spoolStat = stat(String(totals.spools), t.spools);
    const gramStat = stat(`${Math.round(totals.remaining_grams)} g`, t.grams);
    const orderStat = stat(String((state.to_order || []).length), t.order);
    const stats = el("div", "stats");
    stats.append(spoolStat, gramStat, orderStat);
    body.append(stats);
    body.append(this.printerSlots(t));

    const pool = this.archiveSpools();
    if (pool.length) body.append(this.filterBar(t, pool));
    this.appendImport(t, body);

    const visible = this.visibleSpools();
    const rollNodes = new Map();
    if (!pool.length) {
      body.append(el("p", "empty", t.empty));
    } else if (visible.length) {
      const board = el("div", "bookcase");
      for (const shelf of this.shelvesFor(visible)) board.append(this.shelfElement(shelf, t, state, rollNodes));
      body.append(board);
    } else if (String(this._shelfQuery || "").trim()) {
      body.append(el("p", "empty", t.searchMiss));
    }
    this._stockNodes = {
      root: body,
      spools: spoolStat.querySelector("strong"),
      grams: gramStat.querySelector("strong"),
      order: orderStat.querySelector("strong"),
      rolls: rollNodes,
    };
    const rows = body.querySelectorAll(".shelf-rolls");
    if (saved.length && saved.length === rows.length) {
      rows.forEach((node, index) => {
        node.scrollLeft = saved[index] || 0;
      });
    }
  }

  patchShelfValues(t) {
    const state = this._state;
    const nodes = this._stockNodes;
    if (!state || !nodes || !nodes.spools) return;
    const totals = state.totals || { spools: 0, remaining_grams: 0 };
    nodes.spools.textContent = String(totals.spools);
    nodes.grams.textContent = `${Math.round(totals.remaining_grams)} g`;
    nodes.order.textContent = String((state.to_order || []).length);
    const printer = nodes.root && nodes.root.querySelector(".printer");
    if (printer) printer.replaceWith(this.printerSlots(t));
    const groups = new Map(rollGroups(this.visibleSpools()).map((group) => [group.key, group]));
    for (const [key, node] of nodes.rolls) {
      const group = groups.get(key);
      if (!group) continue;
      const ratio = fillRatio(group.spools);
      node.querySelectorAll(".disc").forEach((disc) => disc.style.setProperty("--p", ratio.toFixed(3)));
      const meter = node.querySelector(".meter > i");
      if (meter) meter.style.width = `${Math.round(ratio * 100)}%`;
      const low = group.spools.some((spool) => !spool.archived && Number(spool.remaining_weight) < (state.low_stock_grams || 0));
      const mark = node.querySelector(".mark");
      const holder = node.querySelector(".spool");
      if (low && !mark && holder) holder.append(el("i", "mark", t.low));
      if (!low && mark) mark.remove();
      const loaded = group.spools.some((spool) => spool.id === state.loaded_spool_id);
      node.querySelectorAll(".disc:not(.back)").forEach((disc) => disc.classList.toggle("on-printer", loaded));
    }
  }

  shelfElement(shelf, t, state, rollNodes) {
    const section = el("section", "shelf");
    section.append(el("h2", "shelf-name", shelf.label));
    const row = el("div", "shelf-rolls");
    for (const item of shelf.rolls) {
      const node = this.rollButton(item.group, item.caption, t, state);
      rollNodes.set(item.group.key, node);
      row.append(node);
    }
    section.append(row);
    return section;
  }

  rollButton(group, caption, t, state) {
    const node = el("button", "roll");
    node.type = "button";
    const ratio = fillRatio(group.spools);
    const count = group.spools.length;
    const grams = Math.round(group.spools.reduce((sum, spool) => sum + (Number(spool.remaining_weight) || 0), 0));
    const low = group.spools.some((spool) => !spool.archived && Number(spool.remaining_weight) < (state.low_stock_grams || 0));
    const loaded = group.spools.some((spool) => spool.id === state.loaded_spool_id);
    const countLabel = count === 1 ? `1 ${t.roll}` : `${count} ${t.rolls}`;
    node.setAttribute("aria-label", [caption.kind, caption.detail, countLabel, `${grams} g`, low ? t.low : "", loaded ? t.loaded : ""].filter(Boolean).join(", "));
    const wrap = el("span", "disc-wrap");
    const holder = el("span", "spool");
    const disc = el("span", "disc");
    disc.style.setProperty("--ink", group.color.hex);
    if (loaded) disc.classList.add("on-printer");
    holder.append(disc);
    const meter = el("span", "meter");
    const fill = el("i");
    fill.style.width = `${Math.round(ratio * 100)}%`;
    fill.style.background = group.color.hex;
    meter.append(fill);
    holder.append(meter);
    if (count > 1) holder.append(el("em", "count", String(count)));
    if (low) holder.append(el("i", "mark", t.low));
    wrap.append(holder);
    const kind = el("span", "roll-kind");
    kind.append(el("span", "kind", caption.kind));
    if (caption.detail) kind.append(el("span", "detail", caption.detail));
    node.append(wrap, kind);
    node.addEventListener("click", () => {
      this._dialog = { kind: "rolls", productKey: group.key };
      this.render();
    });
    return node;
  }

  rollSheet(t, spools) {
    const state = this._state || {};
    const product = spools[0].product || {};
    const wrap = el("div", "roll-sheet");
    wrap.dataset.ids = spools.map((spool) => spool.id).join(",");
    const head = el("div", "spool-top");
    head.append(swatch(product.color_hex, true));
    const names = el("div");
    names.append(el("strong", "", `${product.brand || ""} ${product.color || ""}`.trim()));
    names.append(el("span", "meta", fineKind(product)));
    head.append(names);
    const count = spools.length === 1 ? `1 ${t.roll}` : `${spools.length} ${t.rolls}`;
    head.append(el("em", "badge", count));
    wrap.append(head);
    for (const spool of spools) wrap.append(this.rollLine(spool, t, state));
    return wrap;
  }

  rollLine(spool, t, state) {
    const row = el("div", "roll-line");
    row.dataset.spool = spool.id;
    const info = el("div", "roll-info");
    const grams = el("p", "grams");
    grams.dataset.grams = "1";
    this.paintRollGrams(grams, spool, t, state);
    info.append(grams);
    if (spool.location) info.append(el("p", "meta", spool.location));
    row.append(info);
    const actions = el("div", "actions");
    const key = productKey(spool.product || {});
    if (!spool.archived) {
      actions.append(button("−10", () => this.mutate("filament_inventory/use", { spool_id: spool.id, used_weight: 10 })));
      actions.append(button("−50", () => this.mutate("filament_inventory/use", { spool_id: spool.id, used_weight: 50 })));
      actions.append(button(t.set, () => {
        this._dialog = { kind: "weight", spool, returnTo: { kind: "rolls", productKey: key } };
        this.render();
      }));
      actions.append(button(t.editSpool, () => {
        this._dialog = { kind: "edit", spool };
        this.render();
      }));
      actions.append(button(t.attach, () => {
        this._dialog = { kind: "attach", spool };
        this.render();
      }));
      actions.append(button(t.load, () => this.mutate("filament_inventory/loaded", { spool_id: spool.id })));
      actions.append(button(t.label, () => {
        this._dialog = { kind: "label", spool, returnTo: { kind: "rolls", productKey: key } };
        this.render();
      }));
    }
    actions.append(button(spool.archived ? t.restore : t.archive, () => this.mutate("filament_inventory/archive", { spool_id: spool.id, archived: !spool.archived })));
    row.append(actions);
    return row;
  }

  paintRollGrams(grams, spool, t, state) {
    grams.replaceChildren(document.createTextNode(`${Math.round(Number(spool.remaining_weight) || 0)} g`));
    if (!spool.archived && Number(spool.remaining_weight) < (state.low_stock_grams || 0)) {
      grams.append(document.createTextNode(" "));
      grams.append(el("em", "badge warn", t.low));
    }
    if (state.loaded_spool_id === spool.id) {
      grams.append(document.createTextNode(" "));
      grams.append(el("em", "badge", t.loaded));
    }
    const slot = ((state.tools) || []).find((item) => item && item.spool_id === spool.id);
    if (slot) {
      grams.append(document.createTextNode(" "));
      grams.append(el("em", "badge", slot.tool));
    }
  }

  patchRollSheet(t) {
    const dialog = this._dialog;
    if (!dialog || dialog.kind !== "rolls") return;
    const spools = this.spoolsForKey(dialog.productKey);
    const box = this._dialogHost && this._dialogHost.querySelector(".dialog");
    if (!box) return;
    if (!spools.length) {
      this._dialog = null;
      this._dialogKey = "";
      this._dialogNodes = null;
      this._dialogHost.replaceChildren();
      return;
    }
    const existing = box.querySelector(".roll-sheet");
    const ids = spools.map((spool) => spool.id).join(",");
    if (!existing || existing.dataset.ids !== ids) {
      const sheet = this.rollSheet(t, spools);
      if (existing) existing.replaceWith(sheet);
      else box.insertBefore(sheet, box.firstChild);
      return;
    }
    const state = this._state || {};
    for (const spool of spools) {
      const row = existing.querySelector(`[data-spool="${spool.id}"]`);
      if (!row) continue;
      const grams = row.querySelector("[data-grams]");
      if (grams) this.paintRollGrams(grams, spool, t, state);
      const info = row.querySelector(".roll-info");
      const meta = info && info.querySelector(".meta");
      if (spool.location) {
        if (meta) meta.textContent = spool.location;
        else if (info) info.append(el("p", "meta", spool.location));
      } else if (meta) meta.remove();
    }
  }

  dialogKey(dialog) {
    if (!dialog) return "";
    if (dialog.kind === "label") return `label:${dialog.spool && dialog.spool.id}`;
    if (dialog.kind === "weight") return `weight:${dialog.spool && dialog.spool.id}`;
    if (dialog.kind === "rolls") return `rolls:${dialog.productKey}`;
    if (dialog.kind === "edit") return `edit:${dialog.spool && dialog.spool.id}`;
    if (dialog.kind === "attach") return `attach:${dialog.spool && dialog.spool.id}`;
    if (dialog.kind === "manual") return `manual:${dialog.epoch || 0}`;
    if (dialog.kind === "scan") {
      const result = dialog.result || {};
      const code = result.code || (result.product && (result.product.barcode || result.product.id)) || "";
      return `scan:${result.status}:${code}:${dialog.epoch || 0}`;
    }
    return dialog.kind || "";
  }

  syncDialog(t) {
    if (this._dialog && this._dialog.kind === "scan" && this._dialog.result && this._dialog.result.status === "spool") {
      this._dialog = { kind: "weight", spool: this._dialog.result.spool };
    }
    const key = this.dialogKey(this._dialog);
    if (!key) {
      if (this._dialogKey || this._dialogHost.childElementCount) {
        this._dialogKey = "";
        this._dialogNodes = null;
        this._manual = null;
        this._catalogPaint = "";
        this._dialogHost.replaceChildren();
      }
      return;
    }
    const host = this._dialogHost;
    const active = this.shadowRoot && this.shadowRoot.activeElement;
    const typing = typingIn(active) && host.contains(active);
    if (key === this._dialogKey && host.childElementCount) {
      this.patchDialog(t);
      return;
    }
    if (typing && host.childElementCount) {
      this.patchDialog(t);
      return;
    }
    this._dialogKey = key;
    this._dialogNodes = null;
    this._catalogPaint = "";
    host.replaceChildren(this.dialog(t));
    this.patchDialog(t);
  }

  patchDialog(t) {
    if (this._dialog && this._dialog.kind === "rolls") {
      this.patchRollSheet(t);
      return;
    }
    if (this._dialog && this._dialog.kind === "manual") {
      this.paintCatalogHits(t, (product) => this.applyCatalogMatch(product));
      return;
    }
    const nodes = this._dialogNodes;
    if (!nodes) return;
    const matches = this._catalog.matches || [];
    const signature = [
      this._catalogBusy ? "1" : "0",
      this._catalog.query || "",
      this._catalog.error || "",
      this._catalog.searched ? "1" : "0",
      this._catalog.truncated ? "1" : "0",
      t.catalogSearch,
      matches.map((product) => [product.brand, product.line, product.material, product.color, product.nominal_weight, product.color_hex].join("|")).join("\n"),
    ].join("\u0000");
    if (signature === this._catalogPaint) return;
    this._catalogPaint = signature;
    if (nodes.searchButton) nodes.searchButton.textContent = this._catalogBusy ? "…" : t.catalogSearch;
    if (nodes.status) {
      nodes.status.replaceChildren();
      if (this._catalog.error) nodes.status.append(el("p", "error", this._catalog.error));
      if (this._catalog.searched && !this._catalogBusy && !matches.length && !this._catalog.error) {
        nodes.status.append(el("p", "sub", t.catalogEmpty));
      }
      if (this._catalog.truncated) nodes.status.append(el("p", "sub", t.catalogMore));
    }
    if (!nodes.hits) return;
    nodes.hits.className = matches.length ? "hits" : "";
    nodes.hits.replaceChildren();
    const code = nodes.code || "";
    for (const product of matches) {
      const hit = el("button", "hit");
      hit.type = "button";
      const text = el("span");
      const weight = Math.round(Number(product.nominal_weight) || 0);
      const spools = product.id
        ? ((this._state && this._state.spools) || []).filter((spool) => spool.product && spool.product.id === product.id && !spool.archived)
        : [];
      const detail = spools.length
        ? `${spools.length} ${spools.length === 1 ? t.roll : t.rolls} · ${spools.map((spool) => `${Math.round(spool.remaining_weight)} g`).join(", ")}`
        : [product.line, product.material, `${weight} g`].filter(Boolean).join(" · ");
      text.append(el("strong", "", `${product.brand} ${product.color}`));
      text.append(el("span", "meta", detail));
      hit.append(swatch(product.color_hex), text);
      hit.addEventListener("click", () => {
        if (product.id) this.chooseShelf(product);
        else this.chooseCatalog(product, code);
      });
      nodes.hits.append(hit);
    }
  }

  ensureManual() {
    if (!this._manual) {
      this._manual = {
        brand: "",
        line: "",
        material: "PLA",
        color: "",
        hex: "#222222",
        weight: "1000",
        left: "1000",
      };
    }
    return this._manual;
  }

  dialog(t) {
    const overlay = el("div", "overlay");
    const box = el("div", "dialog");
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay) this.closeDialog();
    });
    const dialog = this._dialog;
    if (dialog.kind === "scan" && dialog.result.status === "spool") {
      return overlay;
    } else if (dialog.kind === "label") {
      box.append(el("h2", "", dialog.spool.code));
      box.append(el("p", "sub", t.stick));
      const holder = el("div", "qr");
      holder.innerHTML = qrSvg(dialog.spool.code);
      box.append(holder);
    } else if (dialog.kind === "weight") {
      const product = (dialog.spool && dialog.spool.product) || {};
      const heading = [product.brand, product.line, product.variant || product.color || product.material].filter(Boolean).join(" ");
      box.append(el("h2", "", heading || t.onShelf));
      const kind = [product.material, product.line].filter((part, index, all) => part && all.indexOf(part) === index).join(" · ");
      box.append(el("p", "sub", kind ? `${kind} · ${t.onShelf}` : t.onShelf));
      const form = document.createElement("form");
      const remaining = numberField(t.left, dialog.spool.remaining_weight);
      const used = numberField(t.used, "");
      form.append(remaining.label, used.label);
      const row = el("div", "actions");
      row.append(submit(t.save), button(t.apply, null));
      const subtract = row.querySelectorAll("button")[1];
      subtract.type = "button";
      form.append(row, textButton(t.cancel, () => this.closeDialog()));
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        await this.mutate("filament_inventory/remaining", {
          spool_id: dialog.spool.id,
          remaining_weight: Number(remaining.input.value),
        });
      });
      subtract.addEventListener("click", () => this.mutate("filament_inventory/use", {
        spool_id: dialog.spool.id,
        used_weight: Number(used.input.value),
      }));
      box.append(form);
    } else if (dialog.kind === "rolls") {
      overlay.classList.add("sheet");
      box.classList.add("sheet");
      const spools = this.spoolsForKey(dialog.productKey);
      if (!spools.length) box.append(el("h2", "", t.missing));
      else box.append(this.rollSheet(t, spools));
    } else if (dialog.kind === "scan") {
      const result = dialog.result;
      if (result.status === "spool") {
        this._dialog = { kind: "weight", spool: result.spool };
        queueMicrotask(() => this.render());
      } else if (result.status === "missing_spool") {
        box.append(el("h2", "", t.missing));
      } else if (result.status === "add" && (result.product || (result.questions || []).length)) {
        box.append(this.addScreen(t, result));
      } else {
        box.append(this.unreadScreen(t, result));
      }
    } else if (dialog.kind === "edit") {
      box.append(this.editScreen(t, dialog.spool));
    } else if (dialog.kind === "attach") {
      box.append(this.attachScreen(t, dialog.spool));
    } else if (dialog.kind === "manual") {
      box.append(this.manualScreen(t));
    }
    if (!box.childElementCount) return overlay;
    box.append(textButton(t.close, () => this.closeDialog()));
    overlay.append(box);
    return overlay;
  }

  identityLine(t, parsed) {
    const wrap = el("div", "spool-top");
    const names = el("div");
    const title = [parsed.brand, parsed.line || parsed.material].filter(Boolean).join(" ");
    names.append(el("strong", "", title));
    names.append(el("span", "meta", [parsed.material, parsed.color].filter(Boolean).join(" · ")));
    wrap.append(names);
    return wrap;
  }

  otherColorList(t, products) {
    const same = (products || []).filter((product) => product && product.brand);
    if (!same.length) return null;
    const wrap = el("div");
    wrap.append(el("h2", "", t.otherColors), el("p", "sub", t.otherColorsHint));
    for (const product of same) wrap.append(this.productHit(t, product));
    return wrap;
  }

  printerSlots(t) {
    const state = this._state || {};
    const byTool = new Map(((state.tools) || []).map((slot) => [slot.tool, slot]));
    const section = el("section", "printer");
    section.append(el("h2", "", t.tools));
    section.append(el("p", "sub", t.printerModel));
    const grid = el("div", "slots");
    for (const tool of ["T0", "T1", "T2", "T3"]) {
      const slot = byTool.get(tool) || { tool, spool: null };
      const card = el("article", "slot");
      card.append(el("strong", "slot-name", tool));
      const spool = slot.spool;
      if (!spool) {
        card.append(el("p", "empty-slot", t.emptySlot));
      } else {
        const product = spool.product || {};
        const title = [product.brand, product.line || product.material].filter(Boolean).join(" ");
        card.append(el("p", "slot-title", title));
        card.append(el("p", "meta", [product.material, product.color].filter(Boolean).join(" · ")));
        card.append(el("p", "grams", `${Math.round(Number(spool.remaining_weight) || 0)} g`));
        const detach = button(t.detach, () => this.mutate("filament_inventory/assign_tool", {
          tool,
          spool_id: "",
        }));
        detach.classList.add("detach");
        card.append(detach);
      }
      grid.append(card);
    }
    section.append(grid);
    return section;
  }

  openManual() {
    this._manual = {
      brand: "",
      line: "",
      material: "",
      color: "",
      hex: "#9E9E9E",
      weight: "1000",
      left: "1000",
      barcode: "",
      source: "manual",
      density: null,
      diameter: 1.75,
      variant: "",
    };
    this._catalog = { query: "", matches: [], truncated: false, error: "", searched: false };
    this._dialogEpoch = (this._dialogEpoch || 0) + 1;
    this._dialog = { kind: "manual", epoch: this._dialogEpoch };
    this.render();
  }

  applyCatalogMatch(product) {
    const draft = this.ensureManual();
    draft.brand = product.brand || "";
    draft.line = product.line || "";
    draft.material = product.material || "";
    draft.color = product.color || "";
    draft.hex = product.color_hex || "#9E9E9E";
    draft.barcode = product.barcode || "";
    draft.density = product.density;
    draft.diameter = product.diameter || 1.75;
    draft.nominal = product.nominal_weight || 1000;
    draft.variant = product.variant || "";
    draft.source = "catalog";
    if (draft.left == null || draft.left === "") draft.left = "1000";
    this._dialogEpoch = (this._dialogEpoch || 0) + 1;
    this._dialog = { kind: "manual", epoch: this._dialogEpoch };
    this.render();
  }

  paintCatalogHits(t, onPick) {
    const nodes = this._dialogNodes;
    if (!nodes) return;
    const matches = this._catalog.matches || [];
    const signature = [
      this._catalogBusy ? "1" : "0",
      this._catalog.query || "",
      this._catalog.error || "",
      this._catalog.searched ? "1" : "0",
      this._catalog.truncated ? "1" : "0",
      t.catalogSearch,
      matches.map((product) => [product.brand, product.line, product.material, product.color, product.barcode].join("|")).join("\n"),
    ].join("\u0000");
    if (signature === this._catalogPaint) return;
    this._catalogPaint = signature;
    if (nodes.searchButton) nodes.searchButton.textContent = this._catalogBusy ? "…" : t.catalogSearch;
    if (nodes.status) {
      nodes.status.replaceChildren();
      if (this._catalog.error) nodes.status.append(el("p", "error", this._catalog.error));
      else if (this._catalog.error === "" && this._catalog.searched && !this._catalogBusy && !matches.length) {
        nodes.status.append(el("p", "sub", t.catalogEmpty));
      }
      if (this._catalog.truncated) nodes.status.append(el("p", "sub", t.catalogMore));
    }
    if (!nodes.hits) return;
    nodes.hits.className = matches.length ? "hits" : "";
    nodes.hits.replaceChildren();
    for (const product of matches) {
      const hit = el("button", "hit");
      hit.type = "button";
      const text = el("span");
      text.append(el("strong", "", [product.brand, product.color || product.line].filter(Boolean).join(" ")));
      text.append(el("span", "meta", [product.material, product.line, product.barcode].filter(Boolean).join(" · ")));
      hit.append(swatch(product.color_hex), text);
      hit.addEventListener("click", () => onPick(product));
      nodes.hits.append(hit);
    }
  }

  unreadScreen(t, result) {
    const wrap = el("div");
    wrap.append(el("h2", "", t.unread), el("p", "sub", t.unreadHint));
    const text = String((result && result.text) || "").trim();
    if (text) {
      const quote = el("p", "read");
      quote.textContent = text;
      wrap.append(quote);
    }
    const form = document.createElement("form");
    const code = textField(t.code, (result && result.code) || "");
    const lookup = submit(t.lookup);
    form.append(code.label, lookup);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      this.scan(code.input.value, text);
    });
    wrap.append(form);
    const retake = button(t.retake, () => {
      if (this._file) this._file.click();
    });
    wrap.append(retake);
    return wrap;
  }

  addScreen(t, result) {
    const product = result.product || {};
    const parsed = result.parsed || {};
    const questions = result.questions || [];
    const materialQuestion = questions.find((item) => item && item.field === "material");
    const lineQuestion = questions.find((item) => item && item.field === "line");
    const wrap = el("div");
    const heading = el("h2", "");
    wrap.append(heading);
    let materialOpen = !!materialQuestion;
    let colorHex = product.color_hex || "#9E9E9E";
    let density = product.density;
    let variant = product.variant || result.variant || parsed.variant || "";
    const scanned = identifierCode(result.scanned_code || result.code);
    const barcode = scanned || product.barcode || "";
    const form = document.createElement("form");
    const brand = textField(t.brand, product.brand || parsed.brand || "");
    const material = document.createElement("select");
    const blank = document.createElement("option");
    blank.value = "";
    blank.textContent = "—";
    material.append(blank);
    for (const name of MATERIALS) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      material.append(option);
    }
    const initialMaterial = materialQuestion ? "" : (product.material || parsed.material || "");
    material.value = MATERIALS.includes(initialMaterial) ? initialMaterial : "";
    const materialField = el("label", "field");
    materialField.append(el("span", "", t.material), material);
    const line = textField(t.line, product.line || parsed.line || "");
    const color = textField(t.color, product.color || parsed.color || "");
    const suggested = result.grams != null ? result.grams : product.nominal_weight || 1000;
    const left = numberField(t.left, suggested || 1000);
    const location = textField(t.location, "");
    const add = submit(t.add);
    add.classList.add("add-spool");
    const fields = () => ({
      material: material.value,
      color: color.input.value,
    });
    const paint = () => {
      if (material.value) materialOpen = false;
      const title = [brand.input.value, line.input.value, color.input.value].map((part) => String(part || "").trim()).filter(Boolean);
      if (variant && !title.includes(variant)) title.push(variant);
      heading.textContent = title.join(" ") || t.newSpool;
      add.disabled = !identityReady(fields(), materialOpen);
    };
    if (materialQuestion) {
      const ask = el("div");
      ask.append(el("p", "", materialQuestion.prompt || "PLA+ oder PC?"));
      if (materialQuestion.quote) ask.append(el("p", "read", materialQuestion.quote));
      const choices = el("div", "choice");
      for (const option of materialQuestion.options || []) {
        const choice = button(option.label || option.value, () => {
          material.value = option.value;
          materialOpen = false;
          for (const node of choices.querySelectorAll("button")) node.setAttribute("aria-pressed", "false");
          choice.setAttribute("aria-pressed", "true");
          paint();
        });
        choice.setAttribute("aria-pressed", "false");
        choices.append(choice);
      }
      ask.append(choices);
      form.append(ask);
    }
    form.append(brand.label, materialField, line.label, color.label);
    if (!String(color.input.value || "").trim() || numericColor(color.input.value)) {
      form.append(el("p", "sub", t.askColor));
    }
    if (variant) form.append(el("p", "sub", `${t.variant}: ${variant}`));
    if (lineQuestion) {
      const offer = button(lineQuestion.prompt, () => {
        if (lineQuestion.line) line.input.value = lineQuestion.line;
        if (lineQuestion.color) color.input.value = lineQuestion.color;
        if (lineQuestion.material && MATERIALS.includes(lineQuestion.material)) material.value = lineQuestion.material;
        if (lineQuestion.color_hex) colorHex = lineQuestion.color_hex;
        if (lineQuestion.density != null && lineQuestion.density !== "") density = lineQuestion.density;
        if (lineQuestion.variant) variant = lineQuestion.variant;
        materialOpen = false;
        paint();
      });
      form.append(offer);
    }
    form.append(left.label, location.label, add);
    wrap.append(form);
    if (barcode) wrap.append(scannedCodeLine(t, barcode));
    for (const input of [brand.input, line.input, color.input, material]) {
      input.addEventListener("input", paint);
      input.addEventListener("change", paint);
    }
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!identityReady(fields(), materialOpen)) return;
      const chosen = {
        brand: brand.input.value.trim(),
        line: line.input.value.trim(),
        material: material.value,
        color: color.input.value.trim(),
        variant,
        barcode,
        color_hex: colorHex,
        density,
        diameter: product.diameter || 1.75,
        nominal_weight: product.nominal_weight || 1000,
        source: product.source === "catalog" ? "catalog" : "manual",
      };
      const already = this.stockFor(chosen, barcode);
      if (already.length) {
        this.openStock(already);
        this.render();
        return;
      }
      await this.mutate("filament_inventory/add", {
        spool: {
          ...chosen,
          remaining_weight: Number(left.input.value),
          location: location.input.value,
        },
      });
    });
    paint();
    return wrap;
  }

  productHit(t, product) {
    const hit = el("button", "hit");
    hit.type = "button";
    const text = el("span");
    const name = [product.brand, product.color || product.line || product.material].filter(Boolean).join(" ");
    text.append(el("strong", "", name));
    text.append(el("span", "meta", [product.material, product.line].filter(Boolean).join(" · ")));
    hit.append(swatch(product.color_hex), text);
    hit.addEventListener("click", () => {
      const rows = this.stockFor(product, product.barcode || "");
      if (rows.length) {
        this.openStock(rows);
        this.render();
      }
    });
    return hit;
  }

  async confirmShelf(product, result) {
    const parsed = (result && result.parsed) || {};
    const code = (result && (result.scanned_code || result.code)) || "";
    if (product.id && parsed.brand && parsed.material && code) {
      try {
        this._state = await this.call("filament_inventory/remember", {
          product_id: product.id,
          code,
          brand: parsed.brand,
          material: parsed.material,
        });
      } catch {
        /* A row of another material is not stored. */
      }
    }
    this.chooseShelf(product);
  }

  candidateList(t, result) {
    const wrap = el("div");
    const parsed = (result && result.parsed) || {};
    const named = !!(parsed.brand && (parsed.material || parsed.color));
    if (result && result.other_colors && named) {
      wrap.append(this.identityLine(t, parsed));
      wrap.append(el("p", "sub", t.noShelf));
      wrap.append(el("h2", "", t.otherColors), el("p", "sub", t.otherColorsHint));
    } else if (named) {
      wrap.append(this.identityLine(t, parsed));
      wrap.append(el("p", "sub", t.candidateHint));
    } else {
      wrap.append(el("h2", "", t.unread), el("p", "sub", t.unreadHint));
      if (result && result.text_useful) {
        const read = String(result.text || "").replace(/[ \t]+\n/g, "\n").trim();
        if (read) {
          const quote = el("p", "read");
          quote.append(el("span", "meta", t.read));
          quote.append(document.createTextNode(` ${read.slice(0, 160)}`));
          wrap.append(quote);
        }
      }
    }
    const scanned = (result && (result.scanned_code || result.code)) || "";
    if (scanned) wrap.append(scannedCodeLine(t, scanned));
    const brand = String((parsed && parsed.brand) || "").trim().toLowerCase();
    const matches = (result.matches || []).filter((product) => !brand || String(product.brand || "").trim().toLowerCase() === brand);
    for (const product of matches) wrap.append(this.productHit(t, product));
    return wrap;
  }

  unknownScan(t, result) {
    const wrap = el("div");
    const parsed = (result && result.parsed) || {};
    if (parsed.brand && (parsed.material || parsed.color)) {
      wrap.append(this.identityLine(t, parsed));
      wrap.append(el("p", "sub", t.noShelf));
      if (result.code) wrap.append(scannedCodeLine(t, result.code));
      return wrap;
    }
    wrap.append(el("h2", "", t.notFound), el("p", "sub", t.notFoundHint));
    if (result.code) wrap.append(scannedCodeLine(t, result.code));
    if (result.near_code) {
      const digits = Number(result.near_distance) || 0;
      wrap.append(el("p", "sub", t.nearMiss.replace("{code}", result.near_code).replace("{n}", String(digits))));
    }
    return wrap;
  }

  editScreen(t, spool) {
    const product = (spool && spool.product) || {};
    const wrap = el("div");
    wrap.append(el("h2", "", t.editSpool));
    const form = document.createElement("form");
    const brand = textField(t.brand, product.brand || "");
    const material = materialField(t.material, product.material || "");
    const line = textField(t.line, product.line || "");
    const color = textField(t.color, product.color || "");
    const left = numberField(t.left, spool.remaining_weight);
    const save = submit(t.saveEdit);
    save.classList.add("add-spool");
    const paint = () => {
      save.disabled = !identityReady({ material: material.input.value, color: color.input.value }, false);
    };
    for (const input of [brand.input, line.input, color.input, material.input]) {
      input.addEventListener("input", paint);
      input.addEventListener("change", paint);
    }
    form.append(brand.label, material.label, line.label, color.label, left.label, save);
    wrap.append(form);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!identityReady({ material: material.input.value, color: color.input.value }, false)) return;
      await this.mutate("filament_inventory/edit", {
        spool_id: spool.id,
        spool: {
          brand: brand.input.value.trim(),
          line: line.input.value.trim(),
          material: material.input.value,
          color: color.input.value.trim(),
          remaining_weight: Number(left.input.value),
        },
      });
    });
    paint();
    return wrap;
  }

  attachScreen(t, spool) {
    const product = (spool && spool.product) || {};
    const wrap = el("div");
    wrap.append(el("h2", "", t.attach));
    wrap.append(el("p", "sub", [product.brand, product.line || product.material, product.color].filter(Boolean).join(" · ")));
    const tools = (this._state && this._state.tools) || [];
    const current = tools.find((slot) => slot && slot.spool_id === spool.id);
    const choices = el("div", "choice");
    for (const tool of ["T0", "T1", "T2", "T3"]) {
      const choice = button(tool, () => this.mutate("filament_inventory/assign_tool", {
        tool,
        spool_id: spool.id,
      }));
      if (current && current.tool === tool) choice.setAttribute("aria-pressed", "true");
      choices.append(choice);
    }
    wrap.append(choices);
    return wrap;
  }

  manualScreen(t) {
    const draft = this.ensureManual();
    const wrap = el("div");
    wrap.append(el("h2", "", t.add));
    wrap.append(el("p", "sub", t.manualLead));
    const search = document.createElement("form");
    search.className = "scan";
    const query = textField(t.catalogSearchHint, (this._catalog && this._catalog.query) || "");
    const go = el("button", "lookup-go", this._catalogBusy ? "…" : t.catalogSearch);
    go.type = "submit";
    search.append(query.label, go);
    search.addEventListener("submit", (event) => {
      event.preventDefault();
      this.searchCatalog(query.input.value);
    });
    const status = el("div");
    const hits = el("div");
    wrap.append(search, status, hits);
    this._dialogNodes = { searchButton: go, status, hits, code: "" };
    const form = document.createElement("form");
    const brand = textField(t.brand, draft.brand || "");
    const material = materialField(t.material, draft.material || "");
    const line = textField(t.line, draft.line || "");
    const color = textField(t.color, draft.color || "");
    const left = numberField(t.left, draft.left || 1000);
    const add = submit(t.add);
    add.classList.add("add-spool");
    const remember = (input, key) => {
      const store = () => {
        this.ensureManual()[key] = input.value;
      };
      input.addEventListener("input", store);
      input.addEventListener("change", store);
    };
    remember(brand.input, "brand");
    remember(line.input, "line");
    remember(color.input, "color");
    remember(left.input, "left");
    material.input.addEventListener("change", () => {
      this.ensureManual().material = material.input.value;
    });
    const paint = () => {
      add.disabled = !identityReady({ material: material.input.value, color: color.input.value }, false);
    };
    for (const input of [brand.input, line.input, color.input, material.input]) {
      input.addEventListener("input", paint);
      input.addEventListener("change", paint);
    }
    if (draft.source === "catalog") {
      form.append(el("p", "sub", [t.fromCatalog, draft.brand, draft.color, draft.barcode].filter(Boolean).join(" · ")));
    }
    form.append(brand.label, material.label, line.label, color.label, left.label, add);
    wrap.append(form);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!identityReady({ material: material.input.value, color: color.input.value }, false)) return;
      const source = draft.source === "catalog" ? "catalog" : "manual";
      await this.mutate("filament_inventory/add", {
        spool: {
          brand: brand.input.value.trim(),
          line: line.input.value.trim(),
          material: material.input.value,
          color: color.input.value.trim(),
          variant: draft.variant || "",
          barcode: source === "catalog" ? (draft.barcode || "") : "",
          color_hex: draft.hex || "#9E9E9E",
          density: draft.density,
          diameter: draft.diameter || 1.75,
          nominal_weight: Number(draft.nominal) || 1000,
          remaining_weight: Number(left.input.value),
          source,
        },
      });
      this._manual = null;
    });
    paint();
    return wrap;
  }

  manualForm(t, barcode) {
    const draft = this.ensureManual();
    const form = document.createElement("form");
    const brand = textField(t.brand, draft.brand, true);
    const line = textField(t.line, draft.line);
    const material = document.createElement("select");
    for (const name of MATERIALS) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      material.append(option);
    }
    material.value = MATERIALS.includes(draft.material) ? draft.material : MATERIALS[0];
    const materialLabel = el("label", "field");
    materialLabel.append(el("span", "", t.material), material);
    const color = textField(t.color, draft.color, true);
    const hex = document.createElement("input");
    hex.type = "color";
    hex.value = draft.hex || "#222222";
    const weight = numberField(t.weight, draft.weight || 1000);
    const left = numberField(t.left, draft.left || 1000);
    const remember = (input, key) => {
      input.addEventListener("input", () => {
        this.ensureManual()[key] = input.value;
      });
      input.addEventListener("change", () => {
        this.ensureManual()[key] = input.value;
      });
    };
    remember(brand.input, "brand");
    remember(line.input, "line");
    remember(color.input, "color");
    remember(hex, "hex");
    remember(weight.input, "weight");
    remember(left.input, "left");
    material.addEventListener("change", () => {
      this.ensureManual().material = material.value;
    });
    form.append(brand.label, line.label, materialLabel, color.label, hex, weight.label, left.label, submit(t.save));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      await this.mutate("filament_inventory/add", {
        spool: {
          barcode,
          brand: brand.input.value,
          line: line.input.value,
          material: material.value,
          color: color.input.value,
          color_hex: hex.value,
          nominal_weight: Number(weight.input.value),
          remaining_weight: Number(left.input.value),
          source: "manual",
        },
      });
    });
    return form;
  }
}

function identifierCode(value) {
  const text = String(value || "").trim();
  if (!text || text.length > 48 || /\s/.test(text) || /^FI:/i.test(text)) return "";
  const compact = text.replace(/[\s.]+/g, "").toUpperCase();
  if (/^F-SL(?:-[A-Z0-9_]+)+$/.test(compact)) return compact;
  if (/^X00[A-Z0-9]{7,10}$/.test(compact)) return compact;
  const aim = text.replace(/^\][A-Za-z]\d/, "").trim();
  const digits = aim.replace(/\D/g, "");
  if (/^34\d{3}$/.test(digits) && digits.length === aim.replace(/\D/g, "").length) return digits;
  if ((/^(\d{12}|\d{13}|\d{14})$/.test(digits)) && digits === aim.replace(/\s/g, "")) return digits.replace(/^0+/, "") || digits;
  return "";
}

function scannedCodeLine(t, code) {
  const line = el("p", "code");
  line.append(el("span", "meta", t.scannedCode), document.createTextNode(" "), el("strong", "", code || ""));
  return line;
}

function stat(value, label) {
  const node = el("div", "stat");
  node.append(el("strong", "", value), el("span", "", label));
  return node;
}

function swatch(color, large) {
  const node = el("i", large ? "swatch big" : "swatch");
  node.style.background = color || "#9e9e9e";
  return node;
}

function button(label, action) {
  const node = el("button", "", label);
  node.type = "button";
  if (action) node.addEventListener("click", action);
  return node;
}

function submit(label) {
  const node = el("button", "primary", label);
  node.type = "submit";
  return node;
}

function textButton(label, action) {
  const node = el("button", "link", label);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

function textField(label, value, required = false) {
  const input = document.createElement("input");
  input.type = "text";
  input.value = value == null ? "" : String(value);
  input.required = required;
  input.autocomplete = "off";
  input.autocapitalize = "off";
  input.autocorrect = "off";
  input.spellcheck = false;
  input.style.fontSize = "16px";
  const wrap = el("label", "field");
  wrap.append(el("span", "", label), input);
  return { label: wrap, input };
}

function materialField(label, selected) {
  const material = document.createElement("select");
  const blank = document.createElement("option");
  blank.value = "";
  blank.textContent = "—";
  material.append(blank);
  const names = MATERIALS.slice();
  const current = String(selected || "").trim();
  if (current && !names.includes(current)) names.push(current);
  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    material.append(option);
  }
  material.value = names.includes(current) ? current : "";
  const wrap = el("label", "field");
  wrap.append(el("span", "", label), material);
  return { label: wrap, input: material };
}

function numberField(label, value) {
  const input = document.createElement("input");
  input.type = "number";
  input.min = "0";
  input.step = "1";
  input.inputMode = "numeric";
  input.value = value == null ? "" : String(value);
  input.required = true;
  input.autocomplete = "off";
  input.style.fontSize = "16px";
  const wrap = el("label", "field");
  wrap.append(el("span", "", label), input);
  return { label: wrap, input };
}

const STYLES = `
:host { display: block; color: var(--primary-text-color); background: var(--primary-background-color); min-height: 100%; }
.page { max-width: 1100px; margin: 0 auto; padding: 20px 16px 48px; }
.page.card { padding: 4px; }
h1 { font-size: 1.6rem; font-weight: 650; margin: 0; letter-spacing: -0.03em; }
h2 { font-size: 1rem; margin: 0 0 4px; }
.sub, .meta { color: var(--secondary-text-color); margin: 4px 0 0; font-size: 0.92rem; }
.head { margin-bottom: 14px; }
.panel-scan, .panel-search {
  background: var(--card-background-color);
  border-radius: 16px;
  padding: 14px;
  margin: 0 0 12px;
  box-shadow: var(--ha-card-box-shadow, none);
}
.panel-search { border: 1px solid var(--divider-color); box-shadow: none; }
.panel-scan h2, .panel-search h2 { margin-bottom: 8px; }
label.code-line, label.search-line { display: grid; gap: 4px; flex: 1; min-width: 0; }
label.code-line span, label.search-line span { font-size: 0.75rem; color: var(--secondary-text-color); }
label.search-line input, label.code-line input { width: 100%; box-sizing: border-box; }
button.lookup-go { min-height: 48px; align-self: end; }
.panel-scan .scan { margin: 10px 0 0; }
.scan, .actions, .filters, .order-row, .stats { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.scan input, .field input, .field select { flex: 1; min-width: 0; border-radius: 12px; border: 1px solid var(--divider-color); background: var(--card-background-color); color: inherit; padding: 12px 14px; font-family: inherit; font-size: 16px; line-height: 1.3; }
.scan { margin-bottom: 14px; }
button, label.capture { font: inherit; border-radius: 999px; border: 1px solid var(--divider-color); background: var(--card-background-color); color: inherit; padding: 8px 12px; cursor: pointer; }
button.primary, label.capture { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: transparent; }
label.capture.alt { background: transparent; color: inherit; border-color: var(--divider-color); }
button.import-stock {
  width: 100%;
  min-height: 44px;
  margin: 2px 0 10px;
  font-weight: 650;
  background: var(--primary-color);
  color: var(--text-primary-color, #fff);
  border-color: transparent;
}
button.ghost, button.link { background: transparent; }
.camera-bar { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 10px; }
label.capture { position: relative; flex: 1 1 100%; display: flex; align-items: center; justify-content: center; min-height: 52px; font-weight: 650; }
label.capture.off { opacity: 0.6; }
label.capture span { position: relative; z-index: 2; pointer-events: none; }
label.capture input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: pointer; font-size: 16px; z-index: 1; }
button.live { min-height: 44px; }
button.link { border: 0; color: var(--primary-color); padding-left: 0; }
.stats { margin: 8px 0 16px; }
.stat { background: var(--card-background-color); border-radius: 16px; padding: 12px 16px; min-width: 120px; box-shadow: var(--ha-card-box-shadow, none); }
.stat strong { display: block; font-size: 1.25rem; }
.stat span { color: var(--secondary-text-color); }
.chip.on { border-color: var(--primary-color); color: var(--primary-color); }
.filters { align-items: flex-end; }
label.pick { display: grid; gap: 4px; flex: 1 1 30%; min-width: 0; font-size: 0.75rem; color: var(--secondary-text-color); }
label.pick select { width: 100%; min-height: 44px; border-radius: 12px; border: 1px solid var(--divider-color); background: var(--card-background-color); color: var(--primary-text-color); padding: 8px 10px; font-family: inherit; font-size: 16px; }
.bookcase { display: flex; flex-direction: column; gap: 16px; margin-top: 12px; }
.shelf-name { font-size: 0.92rem; font-weight: 650; margin: 0 2px 2px; }
.shelf-rolls {
  display: flex;
  align-items: flex-end;
  gap: 2px;
  overflow-x: auto;
  padding: 8px 6px 4px;
  background-image: linear-gradient(#d7ccc8, #6d4c41 72%, #4e342e);
  background-size: 100% 8px;
  background-position: left bottom 30px;
  background-repeat: no-repeat;
}
button.roll {
  width: 68px;
  flex: 0 0 68px;
  display: grid;
  grid-template-rows: 58px auto;
  align-items: end;
  justify-items: center;
  gap: 0;
  margin: 0;
  padding: 0;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  color: inherit;
  scroll-snap-align: start;
}
button.roll:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
.shelf-rolls { scroll-snap-type: x proximity; }
.disc-wrap { position: relative; width: 100%; height: 100%; display: flex; align-items: flex-end; justify-content: center; padding-bottom: 8px; box-sizing: border-box; }
.spool { position: relative; z-index: 1; display: block; }
.disc {
  flex: none;
  display: block;
  width: 36px;
  height: 36px;
  margin: 0 auto;
  border-radius: 50%;
  background:
    radial-gradient(circle at 50% 50%,
      var(--primary-background-color, #111) 0 16%,
      color-mix(in srgb, var(--ink) 78%, white) 18% 24%,
      var(--ink) 26% 74%,
      color-mix(in srgb, var(--ink) 55%, var(--primary-text-color, #eee)) 78% 100%);
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--primary-text-color, #eee) 32%, transparent);
}
.disc.on-printer { box-shadow: 0 0 0 2px var(--primary-color); }
.meter {
  display: block;
  width: 36px;
  height: 4px;
  margin: 6px auto 0;
  border-radius: 999px;
  overflow: hidden;
  background: color-mix(in srgb, var(--primary-text-color, #222) 16%, transparent);
}
.meter > i { display: block; height: 100%; border-radius: inherit; }
.mark {
  position: absolute;
  top: -7px;
  right: -8px;
  z-index: 3;
  font-style: normal;
  font-size: 9px;
  line-height: 1;
  letter-spacing: 0.01em;
  padding: 2px 4px;
  border-radius: 999px;
  background: var(--warning-color, #ff9800);
  color: #1b1b1b;
}
.count {
  position: absolute;
  left: -8px;
  bottom: -2px;
  z-index: 3;
  font-style: normal;
  font-size: 10px;
  font-weight: 700;
  line-height: 1;
  min-width: 16px;
  padding: 2px 4px;
  text-align: center;
  border-radius: 999px;
  background: var(--card-background-color);
  color: var(--primary-text-color);
  box-shadow: 0 0 0 1px var(--divider-color);
}
.roll-kind {
  min-height: 28px;
  width: 100%;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 4px;
  text-align: center;
  font-size: 10px;
  line-height: 1.15;
}
.roll-kind .kind { font-weight: 650; }
.roll-kind .detail { color: var(--secondary-text-color); }
.spool-top { display: flex; gap: 10px; align-items: center; }
.spool-top > div { min-width: 0; }
.spool-top .meta { display: block; }
.swatch { width: 16px; height: 16px; border-radius: 50%; display: inline-block; border: 1px solid color-mix(in srgb, var(--primary-text-color) 25%, transparent); flex: none; }
.swatch.big { width: 36px; height: 36px; }
.badge { margin-left: auto; font-style: normal; font-size: 0.75rem; padding: 3px 8px; border-radius: 999px; background: color-mix(in srgb, var(--primary-color) 18%, transparent); }
.badge.warn { background: color-mix(in srgb, var(--warning-color, #ff9800) 25%, transparent); }
.grams { margin: 0; font-variant-numeric: tabular-nums; }
.roll-line { padding: 10px 0; border-top: 1px solid var(--divider-color); }
.roll-line .grams { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.roll-line .actions { margin-top: 6px; }
.overlay.sheet { place-items: end center; padding: 0; }
.dialog.sheet { width: min(640px, 100%); max-height: min(78dvh, 680px); border-radius: 18px 18px 0 0; padding-bottom: calc(18px + env(safe-area-inset-bottom)); }
.actions { margin-top: 8px; }
.empty, .error { margin-top: 16px; }
.error { color: var(--error-color, #f44336); }
video { width: 100%; max-height: 280px; border-radius: 16px; background: #000; margin-bottom: 12px; object-fit: contain; }
.overlay { position: fixed; inset: 0; background: color-mix(in srgb, #000 45%, transparent); display: grid; place-items: center; padding: 16px; z-index: 8; }
.dialog { width: min(460px, 100%); max-height: calc(100vh - 32px); max-height: calc(100dvh - 32px); overflow: auto; background: var(--card-background-color); color: var(--primary-text-color); border-radius: 20px; padding: 18px; }
button:disabled, button.primary:disabled, button.add-spool:disabled { opacity: 0.38; cursor: default; pointer-events: none; }
.choice { display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0; }
.choice button[aria-pressed="true"] { outline: 2px solid var(--primary-color); }
.manual-add { width: 100%; margin-top: 10px; min-height: 48px; }
.printer { margin: 0 0 16px; }
.printer h2, .printer .sub { margin: 0; }
.slots { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
.slot { display: grid; gap: 2px; align-content: start; min-width: 0; padding: 10px; border-radius: 14px; border: 1px solid var(--divider-color); }
.slot-name { font-size: 0.85rem; letter-spacing: 0.04em; }
.slot-title, .empty-slot, .slot .grams, .slot .meta { margin: 0; overflow-wrap: anywhere; }
.empty-slot, .slot .meta { color: var(--secondary-text-color); }
.slot .detach { justify-self: stretch; margin-top: 6px; }
@media (max-width: 420px) {
  .slots { grid-template-columns: 1fr; }
}
.dialog form { display: grid; }
.dialog .primary, .dialog .add-spool { width: 100%; min-height: 48px; font-size: 17px; }
.dialog input, .dialog select { font-size: 16px; }
.code { word-break: break-all; margin: 8px 0; }
.read { white-space: pre-wrap; word-break: break-word; margin: 8px 0; max-height: 9em; overflow: auto; }
.hits { display: grid; gap: 8px; margin: 8px 0; }
button.hit { width: 100%; border-radius: 14px; display: flex; gap: 10px; align-items: center; text-align: left; padding: 10px 12px; }
button.hit strong, button.hit .meta { display: block; }
.field { display: grid; gap: 4px; margin: 8px 0; }
.qr { background: white; border-radius: 12px; padding: 12px; margin: 12px 0; }
.qr svg { width: 100%; height: auto; }
`;

function defineOnce(name, constructor) {
  if (customElements.get(name)) return;
  customElements.define(name, constructor);
}

defineOnce("filament-inventory-panel", FilamentInventoryView);

class FilamentInventoryCard extends FilamentInventoryView {}
defineOnce("filament-inventory-card", FilamentInventoryCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "filament-inventory-card",
  name: "Filament inventory",
  description: "Shelf of filament spools, with barcode scan and remaining weight.",
});
