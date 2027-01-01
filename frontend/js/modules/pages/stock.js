/**
 * صفحة استلام البضاعة والمخزون
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">📦 استلام بضاعة</h2>
    </div>

    <div style="display:flex;gap:.5rem;margin-bottom:1rem">
      <button class="btn btn-primary stock-tab active" data-tab="receive">استلام بضاعة جديدة</button>
      <button class="btn btn-secondary stock-tab" data-tab="adjust">تعديل يدوي</button>
      <button class="btn btn-secondary stock-tab" data-tab="movements">حركات المخزون</button>
    </div>

    <div id="stock-content"></div>
  `;

  document.querySelectorAll(".stock-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".stock-tab").forEach(b => b.className = "btn btn-secondary stock-tab");
      btn.className = "btn btn-primary stock-tab";
      _loadTab(btn.dataset.tab);
    });
  });

  _loadTab("receive");
}

function _loadTab(tab) {
  const content = document.getElementById("stock-content");
  if (tab === "receive")   _renderReceive(content);
  if (tab === "adjust")    _renderAdjust(content);
  if (tab === "movements") _renderMovements(content);
}

function _renderReceive(content) {
  content.innerHTML = `
    <div class="card" style="max-width:800px">
      <div class="form-group">
        <label class="form-label">المورد (اختياري)</label>
        <input id="supplier-name" class="form-input" placeholder="اسم المورد" />
      </div>
      <div class="form-group">
        <label class="form-label">ملاحظات</label>
        <input id="po-notes" class="form-input" />
      </div>

      <div class="card-header mt-2">
        <span>البضاعة المستلمة</span>
        <div class="d-flex gap-1">
          <input id="recv-barcode" class="form-input" placeholder="مسح الباركود..." style="width:200px" />
          <button class="btn btn-primary btn-sm" id="btn-recv-scan">إضافة</button>
        </div>
      </div>

      <div class="table-wrapper" style="margin-top:.5rem">
        <table class="data-table">
          <thead><tr><th>المنتج</th><th>مقاس/لون</th><th>الكمية</th><th>سعر الشراء (ج)</th><th></th></tr></thead>
          <tbody id="recv-tbody"></tbody>
        </table>
      </div>

      <div style="margin-top:1rem;text-align:left">
        <button class="btn btn-primary btn-lg" id="btn-save-po">✅ تأكيد الاستلام</button>
      </div>
    </div>
  `;

  let items = [];

  const addItem = async () => {
    const barcode = document.getElementById("recv-barcode").value.trim();
    if (!barcode) return;
    try {
      const v = await api.getByBarcode(barcode);
      const existing = items.find(i => i.variant_id === v.id);
      if (existing) { existing.qty++; }
      else {
        items.push({ variant_id: v.id, product_name: v.product_name,
                     size: v.size, color: v.color, qty: 1, cost_per_unit: 0 });
      }
      document.getElementById("recv-barcode").value = "";
      renderRecvTable();
    } catch (err) { toast(err.message, "error"); }
  };

  function renderRecvTable() {
    const tbody = document.getElementById("recv-tbody");
    tbody.innerHTML = items.map((item, idx) => `
      <tr>
        <td>${item.product_name}</td>
        <td>${item.size} / ${item.color}</td>
        <td><input class="cart-qty-input" type="number" min="1" value="${item.qty}"
                   onchange="window._recvQty(${idx}, this.value)" style="width:60px" /></td>
        <td><input class="form-input" type="number" min="0" step="0.01"
                   value="${(item.cost_per_unit/100).toFixed(2)}"
                   onchange="window._recvCost(${idx}, this.value)" style="width:90px" /></td>
        <td><button class="btn btn-sm btn-danger" onclick="window._recvRemove(${idx})">✕</button></td>
      </tr>
    `).join("") || `<tr><td colspan="5" class="text-center text-muted">أضف أصنافاً بالمسح</td></tr>`;

    window._recvQty    = (i, v) => { items[i].qty = parseInt(v) || 1; renderRecvTable(); };
    window._recvCost   = (i, v) => { items[i].cost_per_unit = Math.round(parseFloat(v) * 100); };
    window._recvRemove = (i) => { items.splice(i, 1); renderRecvTable(); };
  }

  document.getElementById("btn-recv-scan").addEventListener("click", addItem);
  document.getElementById("recv-barcode").addEventListener("keydown", e => {
    if (e.key === "Enter") addItem();
  });

  document.getElementById("btn-save-po").addEventListener("click", async () => {
    if (!items.length) { toast("لا توجد أصناف", "warning"); return; }
    try {
      const result = await api.receiveStock({
        supplier_name: document.getElementById("supplier-name").value || null,
        notes:         document.getElementById("po-notes").value || null,
        items: items.map(i => ({ variant_id: i.variant_id, qty: i.qty, cost_per_unit: i.cost_per_unit })),
      });
      toast(result.message, "success");
      items = [];
      renderRecvTable();
    } catch (err) { toast(err.message, "error"); }
  });

  renderRecvTable();
}

function _renderAdjust(content) {
  content.innerHTML = `
    <div class="card" style="max-width:500px">
      <div class="form-group">
        <label class="form-label">الباركود</label>
        <div class="d-flex gap-1">
          <input id="adj-barcode" class="form-input" placeholder="مسح الباركود..." />
          <button class="btn btn-primary" id="btn-find-var">بحث</button>
        </div>
      </div>
      <div id="adj-variant-info"></div>
    </div>
  `;

  document.getElementById("btn-find-var").addEventListener("click", async () => {
    const bc = document.getElementById("adj-barcode").value.trim();
    if (!bc) return;
    try {
      const v = await api.getByBarcode(bc);
      document.getElementById("adj-variant-info").innerHTML = `
        <div class="card" style="margin-top:.5rem">
          <div class="font-bold">${v.product_name} — ${v.size}/${v.color}</div>
          <div class="text-muted">الرصيد الحالي: ${v.stock_qty}</div>
          <div class="form-group mt-2">
            <label class="form-label">الكمية الجديدة</label>
            <input id="adj-new-qty" class="form-input" type="number" min="0" value="${v.stock_qty}" style="max-width:150px" />
          </div>
          <div class="form-group">
            <label class="form-label">السبب *</label>
            <input id="adj-reason" class="form-input" placeholder="مثال: تصحيح خطأ في الجرد" />
          </div>
          <button class="btn btn-warning" id="btn-do-adjust">تأكيد التعديل</button>
        </div>
      `;
      document.getElementById("btn-do-adjust").addEventListener("click", async () => {
        const qty    = parseInt(document.getElementById("adj-new-qty").value);
        const reason = document.getElementById("adj-reason").value.trim();
        if (!reason) { toast("السبب مطلوب", "warning"); return; }
        try {
          await api.adjustStock({ variant_id: v.id, new_qty: qty, reason });
          toast("تم التعديل بنجاح", "success");
          document.getElementById("adj-variant-info").innerHTML = "";
          document.getElementById("adj-barcode").value = "";
        } catch (err) { toast(err.message, "error"); }
      });
    } catch (err) { toast(err.message, "error"); }
  });
}

async function _renderMovements(content) {
  content.innerHTML = `<div class="spinner" style="margin:2rem auto"></div>`;
  try {
    const data = await api.stockMovements({ limit: 100 });
    const typeMap = {
      purchase: "استلام", opening: "افتتاحي", sale: "بيع",
      return_in: "مرتجع", exchange_out: "استبدال خرج",
      exchange_in: "استبدال دخل", adjustment: "تعديل", void_return: "إلغاء مرتجع",
    };
    content.innerHTML = `
      <div class="card">
        <div class="table-wrapper">
          <table class="data-table">
            <thead><tr><th>التاريخ</th><th>المنتج</th><th>النوع</th><th>التغيير</th><th>قبل</th><th>بعد</th><th>بواسطة</th></tr></thead>
            <tbody>
              ${data.map(m => `
                <tr>
                  <td class="text-muted">${m.created_at?.slice(0,16)}</td>
                  <td>${m.product_name} — ${m.size}/${m.color}</td>
                  <td><span class="badge badge-info">${typeMap[m.movement_type]||m.movement_type}</span></td>
                  <td class="${m.qty_change > 0 ? 'text-success' : 'text-danger'} font-mono font-bold">
                    ${m.qty_change > 0 ? '+' : ''}${m.qty_change}
                  </td>
                  <td class="font-mono">${m.qty_before}</td>
                  <td class="font-mono">${m.qty_after}</td>
                  <td>${m.user_name}</td>
                </tr>
              `).join("") || '<tr><td colspan="7" class="text-center text-muted">لا بيانات</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  } catch (err) {
    content.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}
