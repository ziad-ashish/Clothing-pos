/**
 * صفحة نقطة البيع (POS)
 * تشغيل كامل بالكيبورد + دعم اللمس
 */
import { api } from "../api.js";
import { state } from "../state.js";
import { toast, formatMoney, parseMoney, showPinDialog, confirm } from "../ui.js";
import { attachBarcodeInput, normalizeBarcode } from "../scanner.js";

// ─── حالة الـ Cart ─────────────────────────────────────────────
let cart = [];      // [{variant_id, product_name, size, color, barcode, qty, unit_price, line_discount}]
let selectedIdx = -1;
let payments = [{ type: "cash", amount: 0 }];
let invoiceDiscount = 0;
let selectedCustomer = null;

const SUBUNIT = 100;

// ─── Render ────────────────────────────────────────────────────

export function render() {
  const el = document.getElementById("main-content");
  el.innerHTML = `
    <div class="pos-layout">

      <!-- عمود الكارت -->
      <div class="pos-cart-col">
        <div class="barcode-input-row">
          <input id="barcode-input" class="form-input" type="text"
                 placeholder="🔍 مسح الباركود أو ابحث بالاسم..." autocomplete="off"
                 style="font-size:1.1rem" />
          <button class="btn btn-secondary" id="btn-search" title="بحث (F2)">🔍</button>
          
          <div class="customer-select-wrapper" style="margin-right:auto;display:flex;gap:.5rem;align-items:center">
             <span id="selected-customer-name" class="text-muted" style="font-size:.85rem">عميل نقدي</span>
             <button class="btn btn-sm btn-secondary" id="btn-select-customer">👤 عملاء</button>
          </div>

          <button class="btn btn-secondary" id="btn-hold"   title="تعليق (F4)">⏸</button>
          <button class="btn btn-secondary" id="btn-recall" title="استرجاع (F5)">▶</button>
        </div>

        <!-- جدول الكارت -->
        <div class="card" style="flex:1;overflow:hidden;display:flex;flex-direction:column">
          <div class="table-wrapper cart-table" style="flex:1">
            <table class="data-table" id="cart-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>المنتج</th>
                  <th>مقاس/لون</th>
                  <th>الكمية</th>
                  <th>السعر</th>
                  <th>الخصم</th>
                  <th>الإجمالي</th>
                  <th></th>
                </tr>
              </thead>
              <tbody id="cart-body">
                <tr><td colspan="8" class="text-center text-muted" style="padding:2rem">
                  امسح باركود أو ابحث عن منتج
                </td></tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- عمود المجاميع والدفع -->
      <div class="pos-total-col">

        <!-- المجاميع -->
        <div class="card totals-card">
          <div class="total-row">
            <span>الإجمالي قبل الخصم</span>
            <span id="t-subtotal" class="font-mono">0.00</span>
          </div>
          <div class="total-row">
            <span>خصم الفاتورة
              <button class="btn btn-sm btn-ghost" id="btn-inv-discount" style="padding:2px 6px">✏️</button>
            </span>
            <span id="t-discount" class="font-mono text-warning">0.00</span>
          </div>
          <div class="total-row grand">
            <span>الإجمالي</span>
            <span id="t-total" class="font-mono">0.00</span>
          </div>
        </div>

        <!-- طريقة الدفع -->
        <div class="card">
          <div style="font-size:.85rem;color:var(--text-secondary);margin-bottom:.5rem">طريقة الدفع</div>
          <div class="payment-methods" id="payment-methods">
            <button class="pay-method-btn active" data-type="cash">💵 كاش</button>
            <button class="pay-method-btn" data-type="card">💳 فيزا</button>
            <button class="pay-method-btn" data-type="wallet">📱 محفظة</button>
          </div>
          <div id="payment-inputs" style="margin-top:.75rem">
            <!-- تُولَّد ديناميكياً -->
          </div>
          <div class="total-row" style="margin-top:.5rem">
            <span>المدفوع</span>
            <span id="t-paid" class="font-mono text-success">0.00</span>
          </div>
          <div class="total-row">
            <span>الباقي / الفكة</span>
            <span id="t-change" class="font-mono text-accent">0.00</span>
          </div>
        </div>

        <!-- أزرار الإجراءات -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:.5rem">
          <button class="btn btn-danger btn-lg" id="btn-clear">🗑 مسح</button>
          <button class="btn btn-primary btn-lg" id="btn-pay" style="font-size:1.1rem">
            💳 إتمام البيع (F12)
          </button>
        </div>

        <!-- وردية -->
        <div id="shift-status-box" class="card" style="font-size:.85rem"></div>

      </div>
    </div>

    <!-- Search Modal -->
    <div id="search-modal" class="modal-overlay" style="display:none">
      <div class="modal-box" style="width:600px;max-width:95vw">
        <div class="d-flex justify-between align-center mb-1">
          <h3>بحث عن منتج</h3>
          <button class="btn btn-ghost btn-sm" id="search-close">✕</button>
        </div>
        <input id="search-input" class="form-input" placeholder="اسم المنتج..." style="margin-bottom:.75rem" />
        <div id="search-results" style="max-height:400px;overflow-y:auto"></div>
      </div>
    </div>

    <!-- Hold Recall Modal -->
    <div id="recall-modal" class="modal-overlay" style="display:none">
      <div class="modal-box" style="width:480px">
        <div class="d-flex justify-between align-center mb-2">
          <h3>الفواتير المعلقة</h3>
          <button class="btn btn-ghost btn-sm" id="recall-close">✕</button>
        </div>
        <div id="held-list"></div>
      </div>
    </div>

    <!-- Customer Select Modal -->
    <div id="cust-select-modal" class="modal-overlay" style="display:none">
      <div class="modal-box" style="width:400px">
        <div class="d-flex justify-between align-center mb-2">
          <h3>اختيار عميل</h3>
          <button class="btn btn-ghost btn-sm" id="cust-select-close">✕</button>
        </div>
        <div class="form-group">
          <input type="text" id="cust-search-input" class="form-input" placeholder="بحث بالاسم أو الهاتف..." />
        </div>
        <div id="cust-list" style="max-height:300px;overflow-y:auto;margin-top:1rem"></div>
        <div style="margin-top:1rem;border-top:1px solid var(--border);padding-top:1rem">
           <button class="btn btn-secondary btn-block" id="btn-cash-customer">👤 عميل نقدي (بدون نقاط)</button>
        </div>
      </div>
    </div>
  `;

  _bindEvents();
  _loadShiftStatus();
  _renderPayments();
  _updateTotals();

  // Focus الـ barcode input
  setTimeout(() => document.getElementById("barcode-input")?.focus(), 100);
}

// ─── Events ────────────────────────────────────────────────────

function _bindEvents() {
  const barcodeInput = document.getElementById("barcode-input");

  // مسح الباركود
  attachBarcodeInput(barcodeInput, async (code) => {
    const normalized = normalizeBarcode(code);
    await _addByBarcode(normalized);
  });

  // Enter في الـ barcode input
  barcodeInput.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const val = barcodeInput.value.trim();
      if (!val) return;
      const normalized = normalizeBarcode(val);
      await _addByBarcode(normalized);
      barcodeInput.value = "";
    }
  });

  // أزرار
  document.getElementById("btn-search").addEventListener("click", _openSearch);
  document.getElementById("btn-hold").addEventListener("click", _holdInvoice);
  document.getElementById("btn-recall").addEventListener("click", _openRecall);
  document.getElementById("btn-clear").addEventListener("click", _clearCart);
  document.getElementById("btn-pay").addEventListener("click", _processPayment);
  document.getElementById("btn-inv-discount").addEventListener("click", _editInvoiceDiscount);
  document.getElementById("btn-select-customer").addEventListener("click", _openCustomerSelect);
  document.getElementById("cust-select-close").addEventListener("click", () => _closeModal("cust-select-modal"));
  document.getElementById("btn-cash-customer").addEventListener("click", () => _selectCustomer(null));
  document.getElementById("cust-search-input").addEventListener("input", (e) => _filterCustomers(e.target.value));

  // طرق الدفع
  document.querySelectorAll(".pay-method-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      // Toggle
      const type = btn.dataset.type;
      const exists = payments.find(p => p.type === type);
      if (exists) {
        if (payments.length > 1) payments = payments.filter(p => p.type !== type);
      } else {
        payments.push({ type, amount: 0 });
      }
      _syncPaymentButtons();
      _renderPayments();
    });
  });

  // مفاتيح الاختصار
  document.addEventListener("keydown", _handleShortcuts);

  // Search modal
  document.getElementById("search-close").addEventListener("click", _closeSearch);
  document.getElementById("search-input").addEventListener("input", _doSearch);
  document.getElementById("recall-close").addEventListener("click", () => {
    document.getElementById("recall-modal").style.display = "none";
  });
}

async function _addByBarcode(barcode) {
  try {
    const v = await api.getByBarcode(barcode);
    _addToCart(v);
  } catch (err) {
    toast(`الباركود غير موجود: ${barcode}`, "error");
  }
}

function _addToCart(variant) {
  const existing = cart.find(i => i.variant_id === variant.id);
  if (existing) {
    existing.qty++;
  } else {
    cart.push({
      variant_id:   variant.id,
      product_name: variant.product_name,
      size:         variant.size,
      color:        variant.color,
      barcode:      variant.barcode,
      qty:          1,
      unit_price:   variant.sell_price,
      line_discount:0,
      stock_qty:    variant.stock_qty,
    });
  }
  _renderCart();
  _updateTotals();
  toast(`✓ ${variant.product_name} — ${variant.size}/${variant.color}`, "success", 1500);
}

function _renderCart() {
  const tbody = document.getElementById("cart-body");
  if (!cart.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center text-muted" style="padding:2rem">
      امسح باركود أو ابحث عن منتج</td></tr>`;
    return;
  }

  tbody.innerHTML = cart.map((item, idx) => `
    <tr class="cart-item-row ${selectedIdx === idx ? "selected" : ""}"
        onclick="window._cartSelect(${idx})">
      <td>${idx + 1}</td>
      <td>${item.product_name}</td>
      <td><span class="badge badge-muted">${item.size}</span> ${item.color}</td>
      <td>
        <input class="cart-qty-input" type="number" min="1"
               value="${item.qty}"
               data-idx="${idx}"
               onchange="window._cartQtyChange(${idx}, this.value)" />
      </td>
      <td class="font-mono">${_fmt(item.unit_price)}</td>
      <td>
        <span class="font-mono text-warning">${item.line_discount > 0 ? _fmt(item.line_discount) : "—"}</span>
        <button class="btn btn-sm btn-ghost" onclick="window._editLineDiscount(${idx})" title="تعديل الخصم">✏️</button>
      </td>
      <td class="font-mono font-bold">${_fmt(_lineTotal(item))}</td>
      <td>
        <button class="btn btn-sm btn-danger" onclick="window._removeCartItem(${idx})">✕</button>
      </td>
    </tr>
  `).join("");

  // expose helpers
  window._cartSelect     = _cartSelect;
  window._cartQtyChange  = _cartQtyChange;
  window._removeCartItem = _removeCartItem;
  window._editLineDiscount = _editLineDiscount;
}

window._cartSelect = (idx) => { selectedIdx = idx; _renderCart(); };
window._cartQtyChange = (idx, val) => {
  const qty = parseInt(val) || 1;
  cart[idx].qty = Math.max(1, qty);
  _renderCart();
  _updateTotals();
};
window._removeCartItem = (idx) => {
  cart.splice(idx, 1);
  selectedIdx = -1;
  _renderCart();
  _updateTotals();
};
window._editLineDiscount = async (idx) => {
  const item = cart[idx];
  const val = prompt(`خصم السطر (بالجنيه) للـ: ${item.product_name}`, (item.line_discount / SUBUNIT).toFixed(2));
  if (val === null) return;
  const disc = parseMoney(val, SUBUNIT);
  if (disc < 0) { toast("الخصم لا يمكن أن يكون سالبًا", "error"); return; }
  if (disc > item.unit_price * item.qty) { toast("الخصم أكبر من قيمة السطر", "error"); return; }
  cart[idx].line_discount = disc;
  _renderCart();
  _updateTotals();
};

function _lineTotal(item) {
  return item.unit_price * item.qty - item.line_discount;
}

function _fmt(piasters) {
  const p = Math.floor(piasters / SUBUNIT);
  const r = piasters % SUBUNIT;
  return `${p.toLocaleString()}.${String(r).padStart(2, "0")}`;
}

function _updateTotals() {
  const subtotal = cart.reduce((s, i) => s + _lineTotal(i), 0);
  const total    = subtotal - invoiceDiscount;

  document.getElementById("t-subtotal").textContent = _fmt(subtotal);
  document.getElementById("t-discount").textContent = _fmt(invoiceDiscount);
  document.getElementById("t-total").textContent    = _fmt(Math.max(0, total));

  // تحديث المدفوع الكاش تلقائياً
  const cashPay = payments.find(p => p.type === "cash");
  if (cashPay && payments.length === 1) {
    cashPay.amount = Math.max(0, total);
    _renderPayments();
  }

  const totalPaid = payments.reduce((s, p) => s + p.amount, 0);
  const change = totalPaid - Math.max(0, total);
  document.getElementById("t-paid").textContent   = _fmt(totalPaid);
  document.getElementById("t-change").textContent = _fmt(Math.max(0, change));
}

function _renderPayments() {
  const container = document.getElementById("payment-inputs");
  const total = _getTotal();

  container.innerHTML = payments.map(p => `
    <div class="d-flex align-center gap-1" style="margin-bottom:.4rem">
      <label style="width:70px;font-size:.85rem;color:var(--text-secondary)">
        ${p.type === "cash" ? "كاش" : p.type === "card" ? "فيزا" : "محفظة"}
      </label>
      <input class="form-input" type="number" min="0" step="0.01"
             value="${(p.amount / SUBUNIT).toFixed(2)}"
             data-ptype="${p.type}"
             onchange="window._updatePaymentAmount('${p.type}', this.value)"
             style="flex:1" />
    </div>
  `).join("");

  window._updatePaymentAmount = (type, val) => {
    const pay = payments.find(p => p.type === type);
    if (pay) pay.amount = parseMoney(val, SUBUNIT);
    _refreshChange();
  };
}

function _refreshChange() {
  const total     = _getTotal();
  const totalPaid = payments.reduce((s, p) => s + p.amount, 0);
  const change    = totalPaid - total;
  document.getElementById("t-paid").textContent   = _fmt(totalPaid);
  document.getElementById("t-change").textContent = _fmt(Math.max(0, change));
}

function _getTotal() {
  const subtotal = cart.reduce((s, i) => s + _lineTotal(i), 0);
  return Math.max(0, subtotal - invoiceDiscount);
}

function _syncPaymentButtons() {
  document.querySelectorAll(".pay-method-btn").forEach(btn => {
    const active = payments.some(p => p.type === btn.dataset.type);
    btn.classList.toggle("active", active);
  });
}

async function _editInvoiceDiscount() {
  const val = prompt("خصم على الفاتورة كلها (بالجنيه):", (invoiceDiscount / SUBUNIT).toFixed(2));
  if (val === null) return;
  const disc = parseMoney(val, SUBUNIT);
  if (disc < 0) { toast("الخصم لا يمكن أن يكون سالبًا", "error"); return; }
  invoiceDiscount = disc;
  _updateTotals();
}

async function _processPayment() {
  if (!cart.length) { toast("الكارت فارغ", "warning"); return; }

  const total = _getTotal();
  const totalPaid = payments.reduce((s, p) => s + p.amount, 0);

  if (totalPaid < total) {
    toast(`المدفوع (${_fmt(totalPaid)}) أقل من الإجمالي (${_fmt(total)})`, "error");
    return;
  }

  const payload = {
    items: cart.map(i => ({
      variant_id:   i.variant_id,
      qty:          i.qty,
      unit_price:   i.unit_price,
      line_discount:i.line_discount,
    })),
    payments: payments.filter(p => p.amount > 0).map(p => ({
      payment_type: p.type,
      amount:       p.amount,
    })),
    customer_id: selectedCustomer?.id,
    invoice_discount: invoiceDiscount,
  };

  const btn = document.getElementById("btn-pay");
  btn.disabled = true;
  btn.textContent = "جارٍ الحفظ...";

  try {
    const result = await api.createInvoice(payload);

    // طباعة تلقائية
    try { await api.printReceipt(result.invoice_id); } catch {}

    toast(`✅ تم البيع — ${result.invoice_number}`, "success");

    // عرض الفكة
    if (result.change > 0) {
      const change = _fmt(result.change);
      toast(`💵 الفكة: ${change} جنيه`, "info", 6000);
    }

    _clearCart();
  } catch (err) {
    if (err.requiresPin) {
      await _handlePinRequired(err.message, payload);
    } else {
      toast(err.message, "error");
    }
  } finally {
    btn.disabled = false;
    btn.textContent = "💳 إتمام البيع (F12)";
  }
}

async function _handlePinRequired(reason, payload) {
  try {
    const ownerInfo = await api.ownerUsername();
    const pin = await showPinDialog(reason);

    const verified = await api.verifyPin({
      owner_username: ownerInfo.username,
      pin,
    });

    if (verified.verified) {
      payload.owner_approved = true;
      const result = await api.createInvoice(payload);
      try { await api.printReceipt(result.invoice_id); } catch {}
      toast(`✅ تم البيع بموافقة المالك — ${result.invoice_number}`, "success");
      _clearCart();
    }
  } catch (pinErr) {
    if (pinErr.message !== "تم الإلغاء") {
      toast(pinErr.message, "error");
    }
  }
}

function _clearCart() {
  cart = [];
  selectedIdx = -1;
  invoiceDiscount = 0;
  payments = [{ type: "cash", amount: 0 }];
  _renderCart();
  _updateTotals();
  _syncPaymentButtons();
  _renderPayments();
  document.getElementById("barcode-input")?.focus();
}

async function _holdInvoice() {
  if (!cart.length) { toast("الكارت فارغ", "warning"); return; }
  const label = prompt("وصف مختصر للفاتورة المعلقة (اختياري):");
  if (label === null) return;
  try {
    const result = await api.holdInvoice({
      items: cart.map(i => ({
        variant_id: i.variant_id, qty: i.qty,
        unit_price: i.unit_price, line_discount: i.line_discount,
      })),
      label: label || undefined,
    });
    toast("تم تعليق الفاتورة", "info");
    _clearCart();
  } catch (err) {
    toast(err.message, "error");
  }
}

async function _openRecall() {
  const modal = document.getElementById("recall-modal");
  const list  = document.getElementById("held-list");
  list.innerHTML = `<div class="spinner" style="margin:2rem auto"></div>`;
  modal.style.display = "flex";

  try {
    const held = await api.listHeld();
    if (!held.length) {
      list.innerHTML = `<div class="empty-state"><p>لا توجد فواتير معلقة</p></div>`;
      return;
    }
    list.innerHTML = held.map(h => `
      <div class="d-flex align-center gap-1" style="padding:.5rem;border-bottom:1px solid var(--border-color)">
        <span style="flex:1">${h.label || "بدون وصف"} <small class="text-muted">${h.created_at?.slice(0,16)}</small></span>
        <button class="btn btn-sm btn-primary" onclick="window._recallInvoice(${h.id})">استرجاع</button>
        <button class="btn btn-sm btn-danger"  onclick="window._deleteHeld(${h.id})">حذف</button>
      </div>
    `).join("");
  } catch (err) {
    list.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }

  window._recallInvoice = async (id) => {
    try {
      const h = await api.getHeld(id);
      const snap = h.snapshot;

      // استرجاع الكارت من الـ snapshot
      for (const item of snap.items) {
        try {
          const v = await api.getProduct(`/products/barcode/${item.variant_id}`) || {};
          // نضيف مباشرة من الـ snapshot
          cart.push({
            variant_id:   item.variant_id,
            product_name: "—", size: "—", color: "—", barcode: "—",
            qty:          item.qty,
            unit_price:   item.unit_price,
            line_discount:item.line_discount || 0,
            stock_qty:    9999,
          });
        } catch {}
      }
      await api.deleteHeld(id);
      modal.style.display = "none";
      _renderCart();
      _updateTotals();
      toast("تم استرجاع الفاتورة", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  };

  window._deleteHeld = async (id) => {
    await api.deleteHeld(id);
    await _openRecall();
  };
}

// ─── Search Modal ──────────────────────────────────────────────

function _openSearch() {
  document.getElementById("search-modal").style.display = "flex";
  setTimeout(() => document.getElementById("search-input")?.focus(), 100);
}
function _closeSearch() {
  document.getElementById("search-modal").style.display = "none";
}

// ─── Customer Selection ──────────────────────────────────────────

let _allCustomers = [];

async function _openCustomerSelect() {
  const modal = document.getElementById("cust-select-modal");
  const list = document.getElementById("cust-list");
  list.innerHTML = `<div class="spinner" style="margin:2rem auto"></div>`;
  modal.style.display = "flex";
  document.getElementById("cust-search-input").value = "";

  try {
    _allCustomers = await api.get("/customers");
    _renderCustomerList(_allCustomers);
    setTimeout(() => document.getElementById("cust-search-input")?.focus(), 100);
  } catch (err) {
    list.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

function _renderCustomerList(customers) {
  const list = document.getElementById("cust-list");
  if (!customers.length) {
    list.innerHTML = `<div class="empty-state">لا يوجد عملاء بهذا البحث</div>`;
    return;
  }
  list.innerHTML = customers.map(c => `
    <div class="customer-item d-flex justify-between align-center" 
         style="padding:.75rem;border-bottom:1px solid var(--border);cursor:pointer"
         onclick="window._selectCustomerFromList(${c.id})">
      <div>
        <div style="font-weight:600">${c.name}</div>
        <div class="text-muted" style="font-size:.8rem">${c.phone || "بدون هاتف"}</div>
      </div>
      <div>
        <span class="badge badge-accent">${c.points} نقطة</span>
      </div>
    </div>
  `).join("");

  window._selectCustomerFromList = (id) => {
    const customer = _allCustomers.find(c => c.id === id);
    _selectCustomer(customer);
  };
}

function _filterCustomers(q) {
  const filtered = _allCustomers.filter(c => 
    c.name.includes(q) || (c.phone && c.phone.includes(q))
  );
  _renderCustomerList(filtered);
}

function _selectCustomer(customer) {
  selectedCustomer = customer;
  const nameEl = document.getElementById("selected-customer-name");
  if (customer) {
    nameEl.innerText = customer.name;
    nameEl.classList.remove("text-muted");
    nameEl.style.color = "var(--accent-color)";
    toast(`تم اختيار العميل: ${customer.name}`, "info");
  } else {
    nameEl.innerText = "عميل نقدي";
    nameEl.classList.add("text-muted");
    nameEl.style.color = "";
  }
  _closeModal("cust-select-modal");
}

function _closeModal(id) {
  document.getElementById(id).style.display = "none";
}

let _searchTimeout;
async function _doSearch(e) {
  clearTimeout(_searchTimeout);
  const q = e.target.value.trim();
  if (!q) { 
    document.getElementById("search-results").innerHTML = ""; 
    return; 
  }

  _searchTimeout = setTimeout(async () => {
    try {
      const results = await api.listProducts({ search: q });
      const container = document.getElementById("search-results");

      if (!results.length) {
        container.innerHTML = `<div class="empty-state"><p>لا توجد نتائج مطابقة لـ "${q}"</p></div>`;
        return;
      }

      container.innerHTML = `
        <div class="search-results-grid">
          ${results.map(p => `
            <div class="search-item" onclick="window._selectProduct(${p.id})">
              <div class="d-flex justify-between align-center">
                <div class="font-bold" style="font-size:1.1rem">${p.name}</div>
                <div class="text-accent font-bold">${formatMoney(p.base_sell_price, SUBUNIT)}</div>
              </div>
              <div class="text-muted" style="font-size:0.85rem;margin-top:0.3rem">
                ${p.category_name || "بدون قسم"} · ${p.brand_name || "بدون ماركة"} · إجمالي المخزون: ${p.total_stock}
              </div>
            </div>
          `).join("")}
        </div>
      `;

      window._selectProduct = async (id) => {
        const product = await api.getProduct(id);
        _showVariantPicker(product);
      };
    } catch (err) {
      toast("حدث خطأ أثناء البحث", "error");
    }
  }, 200);
}

function _showVariantPicker(product) {
  const container = document.getElementById("search-results");
  container.innerHTML = `
    <div style="padding:1rem;background:var(--bg-secondary);border-radius:var(--border-radius)">
      <div class="d-flex align-center gap-1 mb-2">
        <button class="btn btn-sm btn-ghost" onclick="document.getElementById('search-input').dispatchEvent(new Event('input'))">🔙 رجوع</button>
        <div class="font-bold" style="font-size:1.1rem">${product.name}</div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:0.75rem">
        ${product.variants.filter(v => v.is_active).map(v => `
          <button class="variant-btn" 
                  onclick='window._pickVariant(${JSON.stringify(v)})'
                  ${v.stock_qty <= 0 ? 'disabled' : ''}>
            <div style="text-align:right">
              <div style="font-weight:700">${v.size} / ${v.color}</div>
              <div style="font-size:0.75rem;color:var(--text-muted)">الرصيد: ${v.stock_qty}</div>
            </div>
          </button>
        `).join("")}
      </div>
    </div>
  `;

  window._pickVariant = (v) => {
    v.product_name = product.name;
    _addToCart(v);
    _closeSearch();
  };
}

// ─── Shift Status ──────────────────────────────────────────────

async function _loadShiftStatus() {
  try {
    const res = await api.currentShift();
    const box = document.getElementById("shift-status-box");
    if (res.shift) {
      const s = res.shift;
      box.innerHTML = `
        <div class="d-flex justify-between align-center">
          <span class="badge badge-success">وردية مفتوحة</span>
          <span class="text-muted">${s.opened_at?.slice(0,16)}</span>
        </div>
        <div class="text-muted mt-1">فُتحت بواسطة: ${s.user_name}</div>
      `;
    } else {
      box.innerHTML = `
        <div class="d-flex justify-between align-center">
          <span class="badge badge-warning">لا توجد وردية مفتوحة</span>
          <button class="btn btn-sm btn-primary" id="btn-quick-open-shift">فتح وردية</button>
        </div>
      `;
      document.getElementById("btn-quick-open-shift")?.addEventListener("click", async () => {
        try {
          await api.openShift({ opening_cash: 0 });
          toast("تم فتح الوردية", "success");
          _loadShiftStatus();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    }
  } catch {}
}

// ─── Keyboard Shortcuts ────────────────────────────────────────

function _handleShortcuts(e) {
  // فقط في صفحة POS
  if (state.currentPage !== "pos") return;

  if (e.key === "F12") { e.preventDefault(); _processPayment(); }
  if (e.key === "F2")  { e.preventDefault(); _openSearch(); }
  if (e.key === "F4")  { e.preventDefault(); _holdInvoice(); }
  if (e.key === "F5")  { e.preventDefault(); _openRecall(); }
  if (e.key === "Delete" && selectedIdx >= 0) {
    e.preventDefault();
    _removeCartItem(selectedIdx);
  }
  if (e.key === "Escape") {
    document.getElementById("search-modal").style.display = "none";
    document.getElementById("recall-modal").style.display = "none";
  }
}

export function cleanup() {
  document.removeEventListener("keydown", _handleShortcuts);
}
