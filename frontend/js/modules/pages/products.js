/**
 * صفحة إدارة المنتجات — للمالك فقط
 */
import { api } from "../api.js";
import { toast, formatMoney, confirm } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">👕 المنتجات</h2>
      <div class="page-actions">
        <button class="btn btn-secondary" id="btn-import">📥 استيراد Excel</button>
        <button class="btn btn-primary" id="btn-add-product">＋ إضافة منتج</button>
      </div>
    </div>

    <div class="search-bar">
      <input id="product-search" class="form-input" placeholder="بحث بالاسم..." />
      <select id="cat-filter" class="form-select" style="width:180px">
        <option value="">كل الأقسام</option>
      </select>
    </div>

    <div id="low-stock-alert" style="display:none" class="card mb-2" style="border-color:var(--warning)">
    </div>

    <div class="card">
      <div class="table-wrapper">
        <table class="data-table">
          <thead>
            <tr>
              <th>#</th><th>الاسم</th><th>القسم</th><th>الماركة</th>
              <th>Variants</th><th>المخزون</th><th>سعر البيع</th><th>سعر الشراء</th>
              <th>الحالة</th><th></th>
            </tr>
          </thead>
          <tbody id="products-tbody">
            <tr><td colspan="10" class="text-center"><div class="spinner" style="margin:2rem auto"></div></td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Modal إضافة/تعديل منتج -->
    <div id="product-modal" class="modal-overlay" style="display:none">
      <div class="modal-box" style="width:700px;max-width:95vw;max-height:90vh;overflow-y:auto">
        <h3 id="product-modal-title">إضافة منتج جديد</h3>
        <form id="product-form" style="margin-top:1.25rem">
          <div class="grid-2">
            <div class="form-group">
              <label class="form-label">اسم المنتج *</label>
              <input class="form-input" name="name" required />
            </div>
            <div class="form-group">
              <label class="form-label">القسم</label>
              <select class="form-select" name="category_id" id="cat-select">
                <option value="">— بدون قسم —</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">الماركة</label>
              <select class="form-select" name="brand_id" id="brand-select">
                <option value="">— بدون ماركة —</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">سعر البيع الافتراضي (جنيه)</label>
              <input class="form-input" name="base_sell_price" type="number" step="0.01" min="0" value="0" />
            </div>
            <div class="form-group">
              <label class="form-label">سعر الشراء الافتراضي (جنيه)</label>
              <input class="form-input" name="base_buy_price" type="number" step="0.01" min="0" value="0" />
            </div>
            <div class="form-group">
              <label class="form-label">وصف (اختياري)</label>
              <input class="form-input" name="description" />
            </div>
          </div>

          <!-- جدول الـ variants -->
          <div class="card-header mt-2">
            <span style="font-weight:600">المقاسات والألوان</span>
            <button type="button" class="btn btn-sm btn-secondary" id="btn-add-row">＋ صف</button>
          </div>

          <div class="table-wrapper" style="margin-top:.5rem">
            <table class="data-table" id="variants-table">
              <thead>
                <tr>
                  <th>المقاس</th><th>اللون</th><th>الباركود</th>
                  <th>سعر البيع</th><th>سعر الشراء</th>
                  <th>الكمية</th><th>حد التنبيه</th><th></th>
                </tr>
              </thead>
              <tbody id="variants-tbody">
              </tbody>
            </table>
          </div>

          <!-- أزرار المقاسات السريعة -->
          <div style="margin-top:.5rem;display:flex;gap:.3rem;flex-wrap:wrap">
            <span style="font-size:.8rem;color:var(--text-secondary);align-self:center">إضافة سريعة:</span>
            ${["XS","S","M","L","XL","XXL","XXXL"].map(s =>
              `<button type="button" class="btn btn-sm btn-ghost" data-quick-size="${s}">${s}</button>`
            ).join("")}
          </div>

          <div class="modal-actions">
            <button type="submit" class="btn btn-primary" id="product-submit">حفظ</button>
            <button type="button" class="btn btn-ghost" id="product-cancel">إلغاء</button>
          </div>
        </form>
      </div>
    </div>
  `;

  _loadProducts();
  _loadFilters();
  _loadLowStock();
  _bindEvents();
}

let categories = [];
let brands     = [];
let editingId  = null;
let variantRows = [];

function _bindEvents() {
  document.getElementById("btn-add-product").addEventListener("click", () => _openModal());
  document.getElementById("product-cancel").addEventListener("click", _closeModal);
  document.getElementById("btn-add-row").addEventListener("click", _addVariantRow);
  document.getElementById("product-form").addEventListener("submit", _saveProduct);
  document.getElementById("product-search").addEventListener("input", _debounceSearch);
  document.getElementById("cat-filter").addEventListener("change", _loadProducts);
  document.getElementById("btn-import").addEventListener("click", _openImport);

  document.querySelectorAll("[data-quick-size]").forEach(btn => {
    btn.addEventListener("click", () => {
      const colors = ["أبيض", "أسود", "أزرق", "رمادي"];
      colors.forEach(c => _addVariantRow(btn.dataset.quickSize, c));
    });
  });
}

let _searchTimer;
function _debounceSearch() {
  clearTimeout(_searchTimer);
  _searchTimer = setTimeout(_loadProducts, 300);
}

async function _loadProducts() {
  const search    = document.getElementById("product-search")?.value || "";
  const catFilter = document.getElementById("cat-filter")?.value || "";

  const tbody = document.getElementById("products-tbody");
  try {
    const params = {};
    if (search) params.search = search;
    if (catFilter) params.category_id = catFilter;

    const products = await api.listProducts(params);
    if (!products.length) {
      tbody.innerHTML = `<tr><td colspan="10" class="text-center text-muted" style="padding:2rem">لا توجد منتجات</td></tr>`;
      return;
    }

    tbody.innerHTML = products.map((p, i) => `
      <tr>
        <td>${i + 1}</td>
        <td class="font-bold">${p.name}</td>
        <td>${p.category_name || "—"}</td>
        <td>${p.brand_name || "—"}</td>
        <td><span class="badge badge-info">${p.variant_count}</span></td>
        <td><span class="${p.total_stock === 0 ? 'text-danger' : ''}">${p.total_stock}</span></td>
        <td class="font-mono">${_fmtMoney(p.base_sell_price)}</td>
        <td class="font-mono">${_fmtMoney(p.base_buy_price)}</td>
        <td>${p.is_active ? '<span class="badge badge-success">فعّال</span>' : '<span class="badge badge-muted">معطّل</span>'}</td>
        <td>
          <button class="btn btn-sm btn-secondary" onclick="window._editProduct(${p.id})">✏️</button>
          <button class="btn btn-sm btn-secondary" onclick="window._printLabels(${p.id})">🏷️</button>
        </td>
      </tr>
    `).join("");

    window._editProduct  = _editProduct;
    window._printLabels  = _printLabels;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="10" class="text-danger">${err.message}</td></tr>`;
  }
}

function _fmtMoney(piasters) {
  if (piasters == null) return "—";
  return `${(piasters / 100).toLocaleString("ar-EG", { minimumFractionDigits: 2 })}`;
}

async function _loadFilters() {
  try {
    categories = await api.listCategories();
    brands     = await api.listBrands();

    const catFilter  = document.getElementById("cat-filter");
    const catSelect  = document.getElementById("cat-select");
    const brandSelect= document.getElementById("brand-select");

    categories.forEach(c => {
      catFilter.add(new Option(c.name, c.id));
      catSelect?.add(new Option(c.name, c.id));
    });
    brands.forEach(b => brandSelect?.add(new Option(b.name, b.id)));
  } catch {}
}

async function _loadLowStock() {
  try {
    const alerts = await api.lowStockAlerts();
    const box = document.getElementById("low-stock-alert");
    if (alerts.length) {
      box.style.display = "block";
      box.innerHTML = `
        <div style="color:var(--warning);font-weight:600;margin-bottom:.5rem">
          ⚠️ ${alerts.length} صنف تحت الحد الأدنى
        </div>
        ${alerts.slice(0,5).map(a =>
          `<div class="text-muted" style="font-size:.85rem">${a.product_name} — ${a.size}/${a.color}: ${a.stock_qty} (حد: ${a.min_stock_qty})</div>`
        ).join("")}
        ${alerts.length > 5 ? `<div class="text-muted" style="font-size:.8rem">... و ${alerts.length - 5} أخرى</div>` : ""}
      `;
    }
  } catch {}
}

function _openModal(product = null) {
  editingId = product?.id || null;
  variantRows = [];

  document.getElementById("product-modal-title").textContent =
    editingId ? "تعديل منتج" : "إضافة منتج جديد";

  const form = document.getElementById("product-form");
  form.reset();

  // إعادة populate القوائم
  const catSelect   = document.getElementById("cat-select");
  const brandSelect = document.getElementById("brand-select");
  catSelect.innerHTML   = '<option value="">— بدون قسم —</option>';
  brandSelect.innerHTML = '<option value="">— بدون ماركة —</option>';
  categories.forEach(c => catSelect.add(new Option(c.name, c.id)));
  brands.forEach(b => brandSelect.add(new Option(b.name, b.id)));

  if (product) {
    form.name.value            = product.name;
    form.base_sell_price.value = (product.base_sell_price / 100).toFixed(2);
    form.base_buy_price.value  = (product.base_buy_price / 100).toFixed(2);
    form.description.value     = product.description || "";
    catSelect.value            = product.category_id || "";
    brandSelect.value          = product.brand_id || "";

    // load variants
    product.variants?.forEach(v => _addVariantRow(v.size, v.color, v));
  }

  document.getElementById("product-modal").style.display = "flex";
}

function _closeModal() {
  document.getElementById("product-modal").style.display = "none";
  variantRows = [];
  editingId = null;
}

function _addVariantRow(size = "", color = "", data = null) {
  const tbody = document.getElementById("variants-tbody");
  const idx = variantRows.length;
  variantRows.push({ size, color });

  const tr = document.createElement("tr");
  tr.dataset.idx = idx;
  tr.innerHTML = `
    <td><input class="form-input" style="width:80px" name="v_size_${idx}" value="${size}" required /></td>
    <td><input class="form-input" style="width:90px" name="v_color_${idx}" value="${color}" /></td>
    <td><input class="form-input" style="width:130px" name="v_barcode_${idx}" value="${data?.barcode || ""}" placeholder="تلقائي" /></td>
    <td><input class="form-input" style="width:90px" name="v_sell_${idx}" type="number" step="0.01" min="0" value="${data ? (data.sell_price/100).toFixed(2) : ""}" placeholder="مثل الموديل" /></td>
    <td><input class="form-input" style="width:90px" name="v_buy_${idx}" type="number" step="0.01" min="0" value="${data ? (data.buy_price/100).toFixed(2) : ""}" placeholder="مثل الموديل" /></td>
    <td><input class="form-input" style="width:70px" name="v_qty_${idx}" type="number" min="0" value="${data?.stock_qty || 0}" /></td>
    <td><input class="form-input" style="width:70px" name="v_min_${idx}" type="number" min="0" value="${data?.min_stock_qty || 0}" /></td>
    <td><button type="button" class="btn btn-sm btn-danger" onclick="this.closest('tr').remove()">✕</button></td>
  `;
  tbody.appendChild(tr);
}

async function _saveProduct(e) {
  e.preventDefault();
  const form = e.target;
  const tbody = document.getElementById("variants-tbody");
  const rows  = tbody.querySelectorAll("tr");

  const productData = {
    name:             form.name.value.trim(),
    category_id:      form.category_id.value ? parseInt(form.category_id.value) : null,
    brand_id:         form.brand_id.value ? parseInt(form.brand_id.value) : null,
    base_sell_price:  Math.round(parseFloat(form.base_sell_price.value || 0) * 100),
    base_buy_price:   Math.round(parseFloat(form.base_buy_price.value || 0) * 100),
    description:      form.description.value || null,
  };

  const variants = [];
  for (const row of rows) {
    const idx = row.dataset.idx;
    if (idx === undefined) continue;
    variants.push({
      size:         form[`v_size_${idx}`]?.value?.trim() || "",
      color:        form[`v_color_${idx}`]?.value?.trim() || "",
      barcode:      form[`v_barcode_${idx}`]?.value?.trim() || null,
      sell_price:   form[`v_sell_${idx}`]?.value ? Math.round(parseFloat(form[`v_sell_${idx}`].value) * 100) : null,
      buy_price:    form[`v_buy_${idx}`]?.value  ? Math.round(parseFloat(form[`v_buy_${idx}`].value)  * 100) : null,
      stock_qty:    parseInt(form[`v_qty_${idx}`]?.value  || 0),
      min_stock_qty:parseInt(form[`v_min_${idx}`]?.value  || 0),
    });
  }

  const btn = document.getElementById("product-submit");
  btn.disabled = true;

  try {
    if (editingId) {
      await api.updateProduct(editingId, productData);
      toast("تم تعديل المنتج بنجاح", "success");
    } else {
      await api.createProduct({ product: productData, variants });
      toast("تم إضافة المنتج بنجاح", "success");
    }
    _closeModal();
    _loadProducts();
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}

async function _editProduct(id) {
  try {
    const p = await api.getProduct(id);
    _openModal(p);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function _printLabels(productId) {
  try {
    const p = await api.getProduct(productId);
    const variantIds = p.variants.filter(v => v.is_active).map(v => v.id);
    const copies = parseInt(prompt("عدد النسخ لكل متغير:", "1") || "1");
    await api.printLabels({ variant_ids: variantIds, copies_per_variant: copies });
    toast(`تم إرسال ${variantIds.length} ملصق للطباعة`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

function _openImport() {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = ".xlsx,.xls";
  input.onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("price_unit", "pound");
    try {
      const result = await api.importExcel(fd);
      toast(result.message, result.errors?.length ? "warning" : "success");
      if (result.errors?.length) {
        console.warn("أخطاء الاستيراد:", result.errors);
      }
      _loadProducts();
    } catch (err) {
      toast(err.message, "error");
    }
  };
  input.click();
}
