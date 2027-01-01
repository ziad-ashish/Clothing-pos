/**
 * صفحة المرتجعات والاستبدال
 */
import { api } from "../api.js";
import { toast, showPinDialog } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">↩️ المرتجعات والاستبدال</h2>
    </div>

    <div class="card" style="max-width:700px">
      <div class="form-group">
        <label class="form-label">رقم الفاتورة</label>
        <div class="d-flex gap-1">
          <input id="inv-num-input" class="form-input" placeholder="مثال: INV-20270101-0001" />
          <button class="btn btn-primary" id="btn-find-inv">بحث</button>
        </div>
      </div>

      <div id="invoice-details" style="margin-top:1rem"></div>
    </div>
  `;

  document.getElementById("btn-find-inv").addEventListener("click", _findInvoice);
  document.getElementById("inv-num-input").addEventListener("keydown", e => {
    if (e.key === "Enter") _findInvoice();
  });
}

async function _findInvoice() {
  const num = document.getElementById("inv-num-input").value.trim();
  if (!num) { toast("أدخل رقم الفاتورة", "warning"); return; }

  const details = document.getElementById("invoice-details");
  details.innerHTML = `<div class="spinner" style="margin:2rem auto"></div>`;

  try {
    const inv = await api.getByInvNumber(num);
    _renderInvoiceDetails(inv);
  } catch (err) {
    details.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

function _renderInvoiceDetails(inv) {
  const details = document.getElementById("invoice-details");
  const returnable = inv.items.filter(i => i.qty - i.returned_qty > 0);

  if (inv.status === "cancelled") {
    details.innerHTML = `<div class="badge badge-danger">الفاتورة ملغاة</div>`;
    return;
  }

  details.innerHTML = `
    <div class="card-header">
      <span>فاتورة: <strong>${inv.invoice_number}</strong></span>
      <span class="badge badge-success">${inv.created_at?.slice(0,10)}</span>
    </div>

    <table class="data-table" style="margin-top:.75rem">
      <thead>
        <tr>
          <th></th><th>المنتج</th><th>مقاس/لون</th>
          <th>الكمية</th><th>المُرجَع</th><th>المتاح</th><th>السعر</th>
          <th>كمية الإرجاع</th>
        </tr>
      </thead>
      <tbody>
        ${returnable.map(item => `
          <tr>
            <td><input type="checkbox" class="ret-check" data-id="${item.id}"
                       data-max="${item.qty - item.returned_qty}"
                       data-price="${item.unit_price}" /></td>
            <td>${item.product_name}</td>
            <td>${item.size} / ${item.color}</td>
            <td>${item.qty}</td>
            <td>${item.returned_qty}</td>
            <td>${item.qty - item.returned_qty}</td>
            <td class="font-mono">${(item.unit_price/100).toFixed(2)}</td>
            <td>
              <input type="number" class="cart-qty-input ret-qty" data-id="${item.id}"
                     min="1" max="${item.qty - item.returned_qty}"
                     value="${item.qty - item.returned_qty}" style="width:60px" />
            </td>
          </tr>
        `).join("")}
      </tbody>
    </table>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:.75rem;margin-top:1rem">
      <button class="btn btn-warning btn-lg" id="btn-return">↩ إرجاع</button>
      <button class="btn btn-info btn-lg"    id="btn-exchange">🔄 استبدال</button>
    </div>
  `;

  document.getElementById("btn-return").addEventListener("click",   () => _doReturn(inv, false));
  document.getElementById("btn-exchange").addEventListener("click", () => _doExchange(inv));
}

function _getCheckedItems() {
  const items = [];
  document.querySelectorAll(".ret-check:checked").forEach(cb => {
    const id  = parseInt(cb.dataset.id);
    const qty = parseInt(document.querySelector(`.ret-qty[data-id="${id}"]`)?.value || 1);
    items.push({ invoice_item_id: id, qty });
  });
  return items;
}

async function _doReturn(inv, exchangeMode = false) {
  const items = _getCheckedItems();
  if (!items.length) { toast("اختر الأصناف المراد إرجاعها", "warning"); return; }

  const payload = {
    original_invoice_id: inv.id,
    return_items: items,
    exchange_items: [],
  };

  try {
    const result = await api.createReturn(payload);
    toast(`✅ تم الإرجاع — الاسترداد: ${(result.net_refund/100).toFixed(2)} ج`, "success");
    document.getElementById("invoice-details").innerHTML = `
      <div class="badge badge-success">تم الإرجاع بنجاح — رقم: ${result.return_id}</div>
    `;
  } catch (err) {
    if (err.requiresPin) {
      try {
        const ownerInfo = await api.ownerUsername();
        const pin = await showPinDialog(err.message);
        const verified = await api.verifyPin({ owner_username: ownerInfo.username, pin });
        if (verified.verified) {
          payload.owner_approved = true;
          payload.approved_by_id = verified.owner_id;
          const result = await api.createReturn(payload);
          toast(`✅ تم الإرجاع بموافقة المالك`, "success");
        }
      } catch (pinErr) {
        if (pinErr.message !== "تم الإلغاء") toast(pinErr.message, "error");
      }
    } else {
      toast(err.message, "error");
    }
  }
}

async function _doExchange(inv) {
  const items = _getCheckedItems();
  if (!items.length) { toast("اختر الأصناف المراد استبدالها", "warning"); return; }

  // نافذة اختيار المنتج الجديد
  const newBarcodes = prompt("أدخل باركود المنتج الجديد (أو أكثر مفصولة بفاصلة):");
  if (!newBarcodes) return;

  const exchangeItems = [];
  for (const bc of newBarcodes.split(",")) {
    const barcode = bc.trim();
    if (!barcode) continue;
    try {
      const v = await api.getByBarcode(barcode);
      exchangeItems.push({ variant_id: v.id, qty: 1, unit_price: v.sell_price });
    } catch (err) {
      toast(`الباركود غير موجود: ${barcode}`, "error");
      return;
    }
  }

  const payload = {
    original_invoice_id: inv.id,
    return_items: items,
    exchange_items: exchangeItems,
  };

  try {
    const result = await api.createReturn(payload);
    const net = result.net_refund;
    if (net > 0)
      toast(`✅ استبدال — فرق لصالح العميل: ${(net/100).toFixed(2)} ج`, "success");
    else if (net < 0)
      toast(`✅ استبدال — فرق على العميل: ${(Math.abs(net)/100).toFixed(2)} ج`, "warning");
    else
      toast("✅ تم الاستبدال بدون فرق", "success");
  } catch (err) {
    if (err.requiresPin) {
      try {
        const ownerInfo = await api.ownerUsername();
        const pin = await showPinDialog(err.message);
        const verified = await api.verifyPin({ owner_username: ownerInfo.username, pin });
        if (verified.verified) {
          payload.owner_approved = true;
          payload.approved_by_id = verified.owner_id;
          await api.createReturn(payload);
          toast("✅ تم الاستبدال بموافقة المالك", "success");
        }
      } catch (pinErr) {
        if (pinErr.message !== "تم الإلغاء") toast(pinErr.message, "error");
      }
    } else {
      toast(err.message, "error");
    }
  }
}
