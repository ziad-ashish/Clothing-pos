/**
 * مكونات واجهة المستخدم: Toast، PIN Dialog، Confirm، Money
 */

// ─── Money Formatting ──────────────────────────────────────────
const SUBUNIT = 100; // يُحدَّث من الإعدادات

export function formatMoney(piasters, unit = "جنيه", subunit = SUBUNIT) {
  if (piasters == null) return "—";
  const pounds    = Math.floor(piasters / subunit);
  const remaining = piasters % subunit;
  return `${pounds.toLocaleString("ar-EG")}.${String(remaining).padStart(2, "0")} ${unit}`;
}

export function parseMoney(str, subunit = SUBUNIT) {
  /** تحويل "25.50" أو "25" للقروش */
  const n = parseFloat(str.replace(/,/g, ""));
  if (isNaN(n)) return 0;
  return Math.round(n * subunit);
}

// ─── Toast ─────────────────────────────────────────────────────
export function toast(message, type = "success", duration = null) {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast toast-${type}`;

  const icons = { success: "✅", error: "❌", warning: "⚠️", info: "ℹ️" };
  el.innerHTML = `<span>${icons[type] || ""}</span><span>${message}</span>`;
  container.appendChild(el);

  const d = duration ?? (type === "error" ? 7000 : 4000);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity .3s";
    setTimeout(() => el.remove(), 300);
  }, d);
}

// ─── PIN Dialog ────────────────────────────────────────────────
let _pinResolve = null;
let _pinReject  = null;

export function showPinDialog(reason = "") {
  return new Promise((resolve, reject) => {
    _pinResolve = resolve;
    _pinReject  = reject;

    const dialog = document.getElementById("pin-dialog");
    const reasonEl = document.getElementById("pin-reason");
    const input = document.getElementById("pin-input");

    reasonEl.textContent = reason;
    input.value = "";
    dialog.style.display = "flex";
    setTimeout(() => input.focus(), 100);
  });
}

function _closePinDialog() {
  document.getElementById("pin-dialog").style.display = "none";
  document.getElementById("pin-input").value = "";
}

document.addEventListener("DOMContentLoaded", () => {
  const confirmBtn = document.getElementById("pin-confirm");
  const cancelBtn  = document.getElementById("pin-cancel");
  const pinInput   = document.getElementById("pin-input");

  confirmBtn?.addEventListener("click", async () => {
    const pin = document.getElementById("pin-input").value.trim();
    if (!pin) { toast("أدخل الـ PIN", "warning"); return; }
    _closePinDialog();
    if (_pinResolve) _pinResolve(pin);
  });

  cancelBtn?.addEventListener("click", () => {
    _closePinDialog();
    if (_pinReject) _pinReject(new Error("تم الإلغاء"));
  });

  pinInput?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") confirmBtn?.click();
    if (e.key === "Escape") cancelBtn?.click();
  });
});

// ─── Confirm Dialog ────────────────────────────────────────────
let _confirmResolve = null;

export function confirm(message, title = "تأكيد العملية") {
  return new Promise((resolve) => {
    _confirmResolve = resolve;
    document.getElementById("confirm-title").textContent = title;
    document.getElementById("confirm-message").textContent = message;
    document.getElementById("confirm-dialog").style.display = "flex";
  });
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("confirm-ok")?.addEventListener("click", () => {
    document.getElementById("confirm-dialog").style.display = "none";
    if (_confirmResolve) _confirmResolve(true);
  });
  document.getElementById("confirm-cancel")?.addEventListener("click", () => {
    document.getElementById("confirm-dialog").style.display = "none";
    if (_confirmResolve) _confirmResolve(false);
  });
});

// ─── Loading State ─────────────────────────────────────────────
export function setLoading(btn, loading) {
  if (!btn) return;
  if (loading) {
    btn._origText = btn.innerHTML;
    btn.innerHTML = `<span class="spinner" style="width:18px;height:18px;border-width:2px"></span>`;
    btn.disabled = true;
  } else {
    btn.innerHTML = btn._origText || btn.innerHTML;
    btn.disabled = false;
  }
}

// ─── Render Helpers ────────────────────────────────────────────
export function el(tag, attrs = {}, ...children) {
  const element = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") element.className = v;
    else if (k.startsWith("on")) element.addEventListener(k.slice(2), v);
    else element.setAttribute(k, v);
  }
  for (const child of children) {
    if (child == null) continue;
    element.append(typeof child === "string" ? document.createTextNode(child) : child);
  }
  return element;
}

export function statusBadge(status) {
  const map = {
    completed:          ["badge-success", "مكتملة"],
    cancelled:          ["badge-danger",  "ملغاة"],
    returned:           ["badge-warning", "مُرجَعة"],
    partially_returned: ["badge-info",    "مُرجَعة جزئياً"],
    open:               ["badge-success", "مفتوحة"],
    closed:             ["badge-muted",   "مغلقة"],
  };
  const [cls, label] = map[status] || ["badge-muted", status];
  return `<span class="badge ${cls}">${label}</span>`;
}
