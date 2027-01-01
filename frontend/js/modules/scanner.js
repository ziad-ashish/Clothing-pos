/**
 * كاشف الـ Barcode Scanner
 * يميز بين المسح الآلي (< 50ms بين الأحرف) والكتابة اليدوية
 */

const SCANNER_THRESHOLD_MS = 50;  // الوقت بين الأحرف
const SCANNER_MIN_LENGTH   = 4;   // أقل طول باركود

export class BarcodeScanner {
  constructor(onScan) {
    this._onScan     = onScan;
    this._buffer     = "";
    this._lastTime   = 0;
    this._active     = false;

    this._handler = this._onKeydown.bind(this);
  }

  start() {
    if (this._active) return;
    this._active = true;
    document.addEventListener("keydown", this._handler);
  }

  stop() {
    this._active = false;
    document.removeEventListener("keydown", this._handler);
    this._buffer = "";
  }

  _onKeydown(e) {
    // تجاهل إذا كان الـ focus في input/textarea
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

    const now = Date.now();

    if (e.key === "Enter") {
      if (this._buffer.length >= SCANNER_MIN_LENGTH) {
        const code = this._buffer.trim();
        this._buffer = "";
        this._onScan(code);
      } else {
        this._buffer = "";
      }
      return;
    }

    if (e.key.length === 1) {
      const elapsed = now - this._lastTime;
      if (elapsed > 200 && this._buffer.length > 0) {
        // توقف طويل — بداية جديدة
        this._buffer = "";
      }
      this._buffer += e.key;
      this._lastTime = now;
    }
  }
}

/**
 * للـ input المخصص للباركود (يعمل دائمًا)
 * يكتشف السرعة ويميز المسح عن الكتابة
 */
export function attachBarcodeInput(inputEl, onScan) {
  let lastKeyTime = 0;
  let isScanning  = false;
  let buffer      = "";

  inputEl.addEventListener("keydown", (e) => {
    const now = Date.now();
    const elapsed = now - lastKeyTime;

    if (e.key === "Enter") {
      e.preventDefault();
      const val = inputEl.value.trim();
      if (val.length >= SCANNER_MIN_LENGTH) {
        onScan(val);
        inputEl.value = "";
      }
      return;
    }

    // إذا الأحرف تأتي بسرعة → scanner
    if (elapsed < SCANNER_THRESHOLD_MS) {
      isScanning = true;
    }

    lastKeyTime = now;
  });

  // reset scanning flag بعد توقف
  inputEl.addEventListener("keyup", () => {
    setTimeout(() => { isScanning = false; }, 100);
  });
}

/**
 * تحويل باركود من Arabic keyboard layout لـ English
 * مثلاً: الـ scanner يرسل أحرف عربية بدلاً من إنجليزية
 */
const AR_TO_EN_MAP = {
  "ص": "a","ذ": "b","ط": "c","د": "d","ش": "e","ز": "f","ع": "g",
  "ح": "h","ى": "i","ر": "j","ل": "k","ى": "l","ة": "m","ب": "n",
  "ه": "o","ي": "p","ض": "q","س": "r","ن": "s","ف": "t","أ": "u",
  "ؤ": "v","و": "w","ئ": "x","غ": "y","ظ": "z",
};

export function normalizeBarcode(code) {
  return code.split("").map(c => AR_TO_EN_MAP[c] || c).join("").toUpperCase();
}
