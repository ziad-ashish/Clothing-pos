/**
 * صفحة الإعدادات — للمالك فقط
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">⚙️ الإعدادات</h2>
      <button class="btn btn-primary" id="btn-save-settings">💾 حفظ التغييرات</button>
    </div>

    <div id="settings-content">
      <div class="spinner" style="margin:3rem auto"></div>
    </div>
  `;

  _loadSettings();
  document.getElementById("btn-save-settings").addEventListener("click", _saveSettings);
}

async function _loadSettings() {
  try {
    const settings = await api.getSettings();
    _renderSettings(settings);
  } catch (err) {
    document.getElementById("settings-content").innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

function _renderSettings(settings) {
  const groups = {
    "معلومات المحل": [
      { key: "shop_name",    label: "اسم المحل",   type: "text" },
      { key: "shop_address", label: "العنوان",     type: "text" },
      { key: "shop_phone",   label: "رقم التليفون", type: "text" },
      { key: "currency_name",   label: "اسم العملة (جنيه/ريال...)", type: "text" },
      { key: "currency_subunit",label: "وحدات صغيرة في الكبيرة (100)", type: "number" },
    ],
    "قواعد البيع": [
      { key: "worker_max_discount_pct", label: "أقصى خصم للعامل (%)", type: "number" },
      { key: "allow_sell_below_cost",   label: "السماح بالبيع تحت التكلفة (0=لا، 1=نعم)", type: "number" },
      { key: "allow_negative_stock",    label: "السماح بالبيع عند نفاد الرصيد (0=لا، 1=نعم)", type: "number" },
      { key: "return_days_limit",       label: "مدة المرتجع (أيام)", type: "number" },
      { key: "exchange_days_limit",     label: "مدة الاستبدال (أيام)", type: "number" },
    ],
    "موافقة PIN": [
      { key: "require_pin_for_discount",            label: "PIN للخصم فوق الحد (0/1)", type: "number" },
      { key: "require_pin_for_return_no_invoice",   label: "PIN للمرتجع بدون فاتورة (0/1)", type: "number" },
      { key: "require_pin_for_negative_stock",      label: "PIN للبيع بدون رصيد (0/1)", type: "number" },
      { key: "require_pin_for_cancel_invoice",      label: "PIN لإلغاء الفاتورة (0/1)", type: "number" },
    ],
    "طابعة الفواتير": [
      { key: "receipt_printer_name",     label: "اسم الطابعة", type: "text" },
      { key: "receipt_printer_width_mm", label: "عرض الورق (mm)", type: "number" },
      { key: "receipt_printer_dpi",      label: "الدقة (DPI)", type: "number" },
    ],
    "طابعة الملصقات": [
      { key: "label_printer_name", label: "اسم الطابعة",   type: "text" },
      { key: "label_printer_lang", label: "اللغة (TSPL/ZPL)", type: "text" },
      { key: "label_printer_dpi",  label: "الدقة (DPI)",    type: "number" },
      { key: "label_width_mm",     label: "عرض الملصق (mm)",type: "number" },
      { key: "label_height_mm",    label: "ارتفاع الملصق (mm)", type: "number" },
    ],
    "المحاكاة والنسخ الاحتياطي": [
      { key: "printer_simulator", label: "وضع المحاكاة (1=مفعّل، 0=طابعة حقيقية)", type: "number" },
      { key: "backup_path",       label: "مسار النسخ الاحتياطي الخارجي", type: "text" },
      { key: "backup_keep_days",  label: "أيام الاحتفاظ بالنسخ الاحتياطية", type: "number" },
    ],
  };

  const html = Object.entries(groups).map(([groupName, fields]) => `
    <div class="card" style="margin-bottom:1rem">
      <div class="card-header"><span class="card-title">${groupName}</span></div>
      <div class="grid-2">
        ${fields.map(f => {
          const val = settings[f.key]?.value || "";
          return `
            <div class="form-group">
              <label class="form-label">${f.label}</label>
              <input class="form-input setting-field" data-key="${f.key}"
                     type="${f.type}" value="${val}" />
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `).join("");

  document.getElementById("settings-content").innerHTML = html + `
    <div class="card">
      <div class="card-header"><span class="card-title">النسخ الاحتياطي</span></div>
      <div class="d-flex gap-1">
        <button class="btn btn-secondary" id="btn-create-backup">💾 إنشاء نسخة الآن</button>
        <button class="btn btn-secondary" id="btn-list-backups">📋 قائمة النسخ</button>
      </div>
      <div id="backup-list" style="margin-top:1rem"></div>
    </div>
  `;

  document.getElementById("btn-create-backup").addEventListener("click", _createBackup);
  document.getElementById("btn-list-backups").addEventListener("click", _listBackups);
}

async function _saveSettings() {
  const fields = document.querySelectorAll(".setting-field");
  const data = {};
  fields.forEach(f => { data[f.dataset.key] = f.value; });

  try {
    await api.bulkSettings(data);
    toast("تم حفظ الإعدادات بنجاح", "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function _createBackup() {
  try {
    const result = await api.createBackup();
    toast(`✅ تم إنشاء النسخة: ${result.filename}`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function _listBackups() {
  try {
    const list = await api.listBackups();
    const container = document.getElementById("backup-list");

    if (!list.length) {
      container.innerHTML = `<div class="text-muted">لا توجد نسخ احتياطية</div>`;
      return;
    }

    container.innerHTML = `
      <table class="data-table">
        <thead><tr><th>الملف</th><th>الحجم</th><th>التاريخ</th><th></th></tr></thead>
        <tbody>
          ${list.map(b => `
            <tr>
              <td class="font-mono">${b.filename}</td>
              <td>${(b.size_bytes/1024/1024).toFixed(1)} MB</td>
              <td>${b.created_at?.slice(0,16)}</td>
              <td>
                <a class="btn btn-sm btn-secondary" href="/api/v1/backup/download/${b.filename}" download>⬇</a>
                <button class="btn btn-sm btn-danger" onclick="window._restoreBackup('${b.filename}')">🔄 استعادة</button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;

    window._restoreBackup = async (filename) => {
      const ok = await import("../ui.js").then(m => m.confirm(
        `هل أنت متأكد من استعادة النسخة: ${filename}?\nسيتم استبدال قاعدة البيانات الحالية!`,
        "تحذير: استعادة قاعدة البيانات"
      ));
      if (!ok) return;
      try {
        await api.restoreBackup(filename);
        toast("تمت الاستعادة — يُنصح بإعادة التشغيل", "warning");
      } catch (err) {
        toast(err.message, "error");
      }
    };
  } catch (err) {
    toast(err.message, "error");
  }
}
