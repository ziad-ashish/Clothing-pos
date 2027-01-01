/**
 * صفحة إدارة المستخدمين — للمالك فقط
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">👥 المستخدمون</h2>
      <button class="btn btn-primary" id="btn-add-user">＋ إضافة مستخدم</button>
    </div>
    <div class="card">
      <div class="table-wrapper">
        <table class="data-table">
          <thead><tr><th>#</th><th>الاسم</th><th>اسم المستخدم</th><th>الدور</th><th>الحالة</th><th></th></tr></thead>
          <tbody id="users-tbody"><tr><td colspan="6" class="text-center"><div class="spinner" style="margin:1rem auto;width:24px;height:24px"></div></td></tr></tbody>
        </table>
      </div>
    </div>

    <div id="user-modal" class="modal-overlay" style="display:none">
      <div class="modal-box">
        <h3 id="user-modal-title">إضافة مستخدم</h3>
        <form id="user-form" style="margin-top:1rem">
          <div class="form-group">
            <label class="form-label">الاسم الكامل *</label>
            <input class="form-input" name="full_name" required />
          </div>
          <div class="form-group">
            <label class="form-label">اسم المستخدم *</label>
            <input class="form-input" name="username" id="user-username" required />
          </div>
          <div class="form-group">
            <label class="form-label">الدور</label>
            <select class="form-select" name="role">
              <option value="worker">عامل</option>
              <option value="owner">مالك</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">كلمة المرور</label>
            <input class="form-input" name="password" type="password" id="user-pass" />
          </div>
          <div class="form-group">
            <label class="form-label">PIN (4 أرقام)</label>
            <input class="form-input" name="pin" type="password" maxlength="4" pattern="[0-9]{4}" />
          </div>
          <div class="modal-actions">
            <button type="submit" class="btn btn-primary" id="user-submit">حفظ</button>
            <button type="button" class="btn btn-ghost" id="user-cancel">إلغاء</button>
          </div>
        </form>
      </div>
    </div>
  `;

  _loadUsers();
  document.getElementById("btn-add-user").addEventListener("click", () => _openModal());
  document.getElementById("user-cancel").addEventListener("click", () => {
    document.getElementById("user-modal").style.display = "none";
  });
  document.getElementById("user-form").addEventListener("submit", _saveUser);
}

let editUserId = null;

async function _loadUsers() {
  const tbody = document.getElementById("users-tbody");
  try {
    const users = await api.listUsers();
    tbody.innerHTML = users.map((u, i) => `
      <tr>
        <td>${i+1}</td>
        <td class="font-bold">${u.full_name}</td>
        <td class="font-mono">${u.username}</td>
        <td><span class="badge ${u.role==='owner'?'badge-gold':'badge-info'}">${u.role==='owner'?'مالك':'عامل'}</span></td>
        <td>${u.is_active ? '<span class="badge badge-success">فعّال</span>' : '<span class="badge badge-muted">معطّل</span>'}</td>
        <td><button class="btn btn-sm btn-secondary" onclick="window._editUser(${u.id})">✏️</button></td>
      </tr>
    `).join("");
    window._editUser = _editUser;
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-danger">${err.message}</td></tr>`;
  }
}

function _openModal(user = null) {
  editUserId = user?.id || null;
  const form = document.getElementById("user-form");
  form.reset();
  document.getElementById("user-modal-title").textContent = user ? "تعديل مستخدم" : "إضافة مستخدم";
  document.getElementById("user-username").disabled = !!user;
  document.getElementById("user-pass").required = !user;
  if (user) {
    form.full_name.value = user.full_name;
    form.username.value  = user.username;
    form.role.value      = user.role;
  }
  document.getElementById("user-modal").style.display = "flex";
}

async function _editUser(id) {
  try {
    const users = await api.listUsers();
    const u = users.find(u => u.id === id);
    if (u) _openModal(u);
  } catch (err) { toast(err.message, "error"); }
}

async function _saveUser(e) {
  e.preventDefault();
  const form = e.target;
  const btn  = document.getElementById("user-submit");
  btn.disabled = true;

  try {
    if (editUserId) {
      const data = { full_name: form.full_name.value };
      if (form.password.value) data.password = form.password.value;
      if (form.pin.value) data.pin = form.pin.value;
      await api.updateUser(editUserId, data);
      toast("تم التعديل بنجاح", "success");
    } else {
      await api.createUser({
        full_name: form.full_name.value,
        username:  form.username.value,
        role:      form.role.value,
        password:  form.password.value,
        pin:       form.pin.value || undefined,
      });
      toast("تم إنشاء المستخدم", "success");
    }
    document.getElementById("user-modal").style.display = "none";
    _loadUsers();
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
  }
}
