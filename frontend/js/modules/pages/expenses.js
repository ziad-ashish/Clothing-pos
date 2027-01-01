/**
 * صفحة إدارة المصروفات
 */
import { api } from "../api.js";
import { toast, parseMoney } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">💸 المصروفات</h2>
      <button class="btn btn-primary" id="btn-add-expense">➕ إضافة مصروف</button>
    </div>

    <div class="card">
      <div class="table-wrapper">
        <table class="data-table">
          <thead>
            <tr>
              <th>الفئة</th>
              <th>المبلغ</th>
              <th>الملاحظات</th>
              <th>بواسطة</th>
              <th>التاريخ</th>
              <th>إجراءات</th>
            </tr>
          </thead>
          <tbody id="expenses-table-body">
            <tr><td colspan="6" class="text-center"><div class="spinner"></div></td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div id="expense-modal" class="modal-overlay" style="display:none">
      <div class="modal-box">
        <h3>إضافة مصروف جديد</h3>
        <form id="expense-form">
          <div class="form-group">
            <label class="form-label">الفئة *</label>
            <select class="form-input" id="exp-category" required>
              <option value="إيجار">إيجار</option>
              <option value="كهرباء/مياه">كهرباء/مياه</option>
              <option value="عمالة">عمالة</option>
              <option value="أخرى">أخرى</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">المبلغ (جنيه) *</label>
            <input type="number" step="0.01" class="form-input" id="exp-amount" required />
          </div>
          <div class="form-group">
            <label class="form-label">ملاحظات</label>
            <textarea class="form-input" id="exp-notes" rows="3"></textarea>
          </div>
          <div class="modal-actions">
            <button type="submit" class="btn btn-primary">حفظ</button>
            <button type="button" class="btn btn-ghost" id="exp-close">إلغاء</button>
          </div>
        </form>
      </div>
    </div>
  `;

  _loadExpenses();

  document.getElementById("btn-add-expense").onclick = () => {
    document.getElementById("expense-modal").style.display = "flex";
  };
  document.getElementById("exp-close").onclick = () => {
    document.getElementById("expense-modal").style.display = "none";
  };
  document.getElementById("expense-form").onsubmit = _handleSave;
}

async function _loadExpenses() {
  try {
    const expenses = await api.get("/expenses");
    const tbody = document.getElementById("expenses-table-body");
    
    if (expenses.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">لا توجد مصروفات مسجلة</td></tr>';
      return;
    }

    tbody.innerHTML = expenses.map(e => `
      <tr>
        <td><strong>${e.category}</strong></td>
        <td class="font-mono text-danger">${(e.amount/100).toFixed(2)}</td>
        <td>${e.notes || '-'}</td>
        <td>${e.user_name}</td>
        <td class="text-muted">${new Date(e.created_at).toLocaleString('ar-EG')}</td>
        <td>
          <button class="btn btn-sm btn-danger" onclick="window._deleteExpense(${e.id})">حذف</button>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    toast.error("فشل تحميل المصروفات");
  }
}

async function _handleSave(ev) {
  ev.preventDefault();
  const data = {
    category: document.getElementById("exp-category").value,
    amount: parseMoney(document.getElementById("exp-amount").value),
    notes: document.getElementById("exp-notes").value,
  };

  try {
    await api.post("/expenses/", data);
    toast.success("تم تسجيل المصروف");
    document.getElementById("expense-modal").style.display = "none";
    document.getElementById("expense-form").reset();
    _loadExpenses();
  } catch (err) {
    toast.error(err.message || "فشل الحفظ");
  }
}

window._deleteExpense = async (id) => {
  if (!confirm("هل أنت متأكد من حذف هذا المصروف؟")) return;
  try {
    await api.delete(`/expenses/${id}`);
    toast.success("تم حذف المصروف");
    _loadExpenses();
  } catch (err) {
    toast.error(err.message || "فشل الحذف");
  }
};
