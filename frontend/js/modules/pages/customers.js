/**
 * صفحة إدارة العملاء
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">👥 إدارة العملاء</h2>
      <button class="btn btn-primary" id="btn-add-customer">➕ عميل جديد</button>
    </div>

    <div class="card">
      <div class="table-wrapper">
        <table class="data-table">
          <thead>
            <tr>
              <th>الاسم</th>
              <th>رقم الهاتف</th>
              <th>النقاط</th>
              <th>تاريخ الإضافة</th>
              <th>إجراءات</th>
            </tr>
          </thead>
          <tbody id="customers-table-body">
            <tr><td colspan="5" class="text-center"><div class="spinner"></div></td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- مودال إضافة/تعديل عميل -->
    <div id="customer-modal" class="modal-overlay" style="display:none">
      <div class="modal-box">
        <h3 id="modal-title">إضافة عميل جديد</h3>
        <form id="customer-form">
          <input type="hidden" id="customer-id" />
          <div class="form-group">
            <label class="form-label">الاسم *</label>
            <input type="text" class="form-input" id="cust-name" required />
          </div>
          <div class="form-group">
            <label class="form-label">رقم الهاتف</label>
            <input type="text" class="form-input" id="cust-phone" />
          </div>
          <div class="form-group">
            <label class="form-label">ملاحظات</label>
            <textarea class="form-input" id="cust-notes" rows="3"></textarea>
          </div>
          <div class="modal-actions">
            <button type="submit" class="btn btn-primary">حفظ</button>
            <button type="button" class="btn btn-ghost" id="btn-close-modal">إلغاء</button>
          </div>
        </form>
      </div>
    </div>
  `;

  _loadCustomers();

  document.getElementById("btn-add-customer").onclick = () => _openModal();
  document.getElementById("btn-close-modal").onclick = () => _closeModal();
  document.getElementById("customer-form").onsubmit = _handleSave;
}

async function _loadCustomers() {
  try {
    const customers = await api.get("/customers");
    const tbody = document.getElementById("customers-table-body");
    
    if (customers.length === 0) {
      tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">لا يوجد عملاء حالياً</td></tr>';
      return;
    }

    tbody.innerHTML = customers.map(c => `
      <tr>
        <td><strong>${c.name}</strong></td>
        <td>${c.phone || '-'}</td>
        <td><span class="badge badge-accent">${c.points}</span></td>
        <td class="text-muted">${new Date(c.created_at).toLocaleDateString('ar-EG')}</td>
        <td>
          <button class="btn btn-sm btn-secondary" onclick="window._editCustomer(${c.id})">تعديل</button>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    toast.error("فشل تحميل العملاء");
  }
}

function _openModal(customer = null) {
  const modal = document.getElementById("customer-modal");
  const title = document.getElementById("modal-title");
  const form = document.getElementById("customer-form");
  
  if (customer) {
    title.innerText = "تعديل بيانات العميل";
    document.getElementById("customer-id").value = customer.id;
    document.getElementById("cust-name").value = customer.name;
    document.getElementById("cust-phone").value = customer.phone || "";
    document.getElementById("cust-notes").value = customer.notes || "";
  } else {
    title.innerText = "إضافة عميل جديد";
    form.reset();
    document.getElementById("customer-id").value = "";
  }
  
  modal.style.display = "flex";
}

function _closeModal() {
  document.getElementById("customer-modal").style.display = "none";
}

async function _handleSave(e) {
  e.preventDefault();
  const id = document.getElementById("customer-id").value;
  const data = {
    name: document.getElementById("cust-name").value,
    phone: document.getElementById("cust-phone").value,
    notes: document.getElementById("cust-notes").value,
  };

  try {
    if (id) {
      await api.put(`/customers/${id}`, data);
      toast.success("تم تحديث بيانات العميل");
    } else {
      await api.post("/customers/", data);
      toast.success("تم إضافة العميل بنجاح");
    }
    _closeModal();
    _loadCustomers();
  } catch (err) {
    toast.error(err.message || "فشل الحفظ");
  }
}

window._editCustomer = async (id) => {
  try {
    const customer = await api.get(`/customers/${id}`);
    _openModal(customer);
  } catch (err) {
    toast.error("فشل جلب بيانات العميل");
  }
};
