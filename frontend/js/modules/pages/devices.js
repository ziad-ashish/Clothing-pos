/**
 * صفحة الأجهزة — Device Cards + اختبار الطباعة + Scanner Test
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">🖨️ الأجهزة والطباعة</h2>
    </div>

    <div class="grid-2">

      <!-- طابعة الفواتير -->
      <div class="card">
        <div class="card-header">
          <span class="card-title">🖨️ طابعة الفواتير (ESC/POS)</span>
          <span id="receipt-status-dot" class="badge badge-muted">غير معروف</span>
        </div>
        <div id="receipt-printer-info" style="margin:.75rem 0;font-size:.85rem;color:var(--text-secondary)">
          جارٍ التحميل...
        </div>
        <div class="d-flex gap-1">
          <button class="btn btn-secondary btn-sm" id="btn-test-receipt">طباعة تجريبية</button>
          <button class="btn btn-secondary btn-sm" id="btn-refresh-printers">🔄 تحديث القائمة</button>
        </div>
        <div style="margin-top:.75rem">
          <label class="form-label" style="font-size:.8rem">اختر الطابعة</label>
          <select id="receipt-printer-select" class="form-select" style="margin-top:.3rem">
            <option value="">— اختر الطابعة —</option>
          </select>
          <button class="btn btn-primary btn-sm" style="margin-top:.5rem" id="btn-save-receipt-printer">حفظ</button>
        </div>
      </div>

      <!-- طابعة الملصقات -->
      <div class="card">
        <div class="card-header">
          <span class="card-title">🏷️ طابعة الملصقات (TSPL/ZPL)</span>
          <span id="label-status-dot" class="badge badge-muted">غير معروف</span>
        </div>
        <div id="label-printer-info" style="margin:.75rem 0;font-size:.85rem;color:var(--text-secondary)">
          جارٍ التحميل...
        </div>
        <div class="d-flex gap-1">
          <button class="btn btn-secondary btn-sm" id="btn-test-label">طباعة تجريبية</button>
        </div>
        <div style="margin-top:.75rem">
          <label class="form-label" style="font-size:.8rem">اختر الطابعة</label>
          <select id="label-printer-select" class="form-select" style="margin-top:.3rem">
            <option value="">— اختر الطابعة —</option>
          </select>
          <div class="d-flex gap-1" style="margin-top:.5rem">
            <select id="label-lang-select" class="form-select">
              <option value="TSPL">TSPL</option>
              <option value="ZPL">ZPL</option>
            </select>
            <button class="btn btn-primary btn-sm" id="btn-save-label-printer">حفظ</button>
          </div>
        </div>
      </div>

      <!-- Scanner Test -->
      <div class="card">
        <div class="card-header">
          <span class="card-title">📷 اختبار الـ Scanner</span>
          <span class="badge badge-success">HID Keyboard</span>
        </div>
        <p style="font-size:.85rem;color:var(--text-secondary);margin-bottom:.75rem">
          امسح باركود في الحقل التالي للتأكد من عمل الـ Scanner:
        </p>
        <input id="scanner-test-input" class="form-input"
               placeholder="امسح هنا..." autocomplete="off" />
        <div id="scanner-test-result" style="margin-top:.5rem;font-size:.9rem"></div>
      </div>

      <!-- وضع المحاكاة -->
      <div class="card">
        <div class="card-header">
          <span class="card-title">🔬 وضع المحاكاة</span>
          <span id="sim-badge" class="badge">—</span>
        </div>
        <p style="font-size:.85rem;color:var(--text-secondary);margin-bottom:.75rem">
          في وضع المحاكاة، تُحفَظ أوامر الطباعة في مجلد <code>simulator_output</code>
          بدلاً من إرسالها للطابعة.
        </p>
        <div class="d-flex gap-1">
          <button class="btn btn-success btn-sm" id="btn-sim-on">تفعيل المحاكاة</button>
          <button class="btn btn-danger  btn-sm" id="btn-sim-off">إيقاف المحاكاة (طباعة حقيقية)</button>
        </div>
      </div>

    </div>
  `;

  _loadPrinterInfo();
  _bindEvents();
}

async function _loadPrinterInfo() {
  try {
    const settings = await api.getSettings();
    const printers = await api.listPrinters();

    // Receipt
    const receiptName = settings["receipt_printer_name"]?.value || "";
    document.getElementById("receipt-printer-info").innerHTML = `
      <div>الطابعة: <strong>${receiptName || "لم تُحدَّد"}</strong></div>
      <div>العرض: ${settings["receipt_printer_width_mm"]?.value || 80}mm | DPI: ${settings["receipt_printer_dpi"]?.value || 203}</div>
    `;

    // Label
    const labelName = settings["label_printer_name"]?.value || "";
    document.getElementById("label-printer-info").innerHTML = `
      <div>الطابعة: <strong>${labelName || "لم تُحدَّد"}</strong></div>
      <div>اللغة: ${settings["label_printer_lang"]?.value || "TSPL"} | DPI: ${settings["label_printer_dpi"]?.value || 203}</div>
      <div>مقاس الملصق: ${settings["label_width_mm"]?.value}×${settings["label_height_mm"]?.value} mm</div>
    `;

    // Simulator
    const simOn = settings["printer_simulator"]?.value === "1";
    document.getElementById("sim-badge").className = `badge ${simOn ? "badge-warning" : "badge-success"}`;
    document.getElementById("sim-badge").textContent = simOn ? "محاكاة مفعّلة" : "طباعة حقيقية";

    // Populate selects
    const rSelect = document.getElementById("receipt-printer-select");
    const lSelect = document.getElementById("label-printer-select");
    printers.printers.forEach(p => {
      rSelect.add(new Option(p, p));
      lSelect.add(new Option(p, p));
    });
    if (receiptName) rSelect.value = receiptName;
    if (labelName)   lSelect.value = labelName;

    const langSelect = document.getElementById("label-lang-select");
    langSelect.value = settings["label_printer_lang"]?.value || "TSPL";

    // Status dots
    document.getElementById("receipt-status-dot").className =
      `badge ${receiptName ? "badge-success" : "badge-warning"}`;
    document.getElementById("receipt-status-dot").textContent =
      receiptName ? "محددة" : "لم تُحدَّد";

    document.getElementById("label-status-dot").className =
      `badge ${labelName ? "badge-success" : "badge-warning"}`;
    document.getElementById("label-status-dot").textContent =
      labelName ? "محددة" : "لم تُحدَّد";

  } catch (err) {
    toast(err.message, "error");
  }
}

function _bindEvents() {
  document.getElementById("btn-test-receipt").addEventListener("click", async () => {
    try {
      const r = await api.testReceipt();
      toast(r.message, "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("btn-test-label").addEventListener("click", async () => {
    try {
      const r = await api.testLabel();
      toast(r.message, "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("btn-refresh-printers").addEventListener("click", _loadPrinterInfo);

  document.getElementById("btn-save-receipt-printer").addEventListener("click", async () => {
    const name = document.getElementById("receipt-printer-select").value;
    await api.updateSetting("receipt_printer_name", name);
    toast("تم حفظ طابعة الفواتير", "success");
  });

  document.getElementById("btn-save-label-printer").addEventListener("click", async () => {
    const name = document.getElementById("label-printer-select").value;
    const lang = document.getElementById("label-lang-select").value;
    await api.updateSetting("label_printer_name", name);
    await api.updateSetting("label_printer_lang", lang);
    toast("تم حفظ طابعة الملصقات", "success");
  });

  document.getElementById("btn-sim-on").addEventListener("click", async () => {
    await api.updateSetting("printer_simulator", "1");
    toast("تم تفعيل وضع المحاكاة", "warning");
    _loadPrinterInfo();
  });

  document.getElementById("btn-sim-off").addEventListener("click", async () => {
    await api.updateSetting("printer_simulator", "0");
    toast("تم إيقاف المحاكاة — الطباعة الحقيقية مفعّلة", "info");
    _loadPrinterInfo();
  });

  // Scanner test
  const scanInput = document.getElementById("scanner-test-input");
  let scanTimer;
  scanInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const val = scanInput.value.trim();
      const result = document.getElementById("scanner-test-result");
      result.innerHTML = `
        <div class="badge badge-success">✅ تم الكشف: <strong>${val}</strong></div>
        <div class="text-muted" style="font-size:.8rem;margin-top:.3rem">الطول: ${val.length} حرف</div>
      `;
      scanInput.value = "";
    }
  });
}
