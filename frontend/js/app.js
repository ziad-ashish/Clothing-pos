/**
 * نقطة دخول التطبيق
 * يتحقق من الـ setup، تسجيل الدخول، ثم يوجه للصفحات
 */
import { api } from "./modules/api.js";
import { state } from "./modules/state.js";
import { toast } from "./modules/ui.js";

// ─── Lazy-load Pages ──────────────────────────────────────────
const pages = {
  dashboard:() => import("./modules/pages/dashboard.js"),
  pos:      () => import("./modules/pages/pos.js"),
  customers: () => import("./modules/pages/customers.js"),
  products: () => import("./modules/pages/products.js"),
  stock:    () => import("./modules/pages/stock.js"),
  returns:  () => import("./modules/pages/returns.js"),
  shifts:   () => import("./modules/pages/shifts.js"),
  expenses: () => import("./modules/pages/expenses.js"),
  reports:  () => import("./modules/pages/reports.js"),
  devices:  () => import("./modules/pages/devices.js"),
  settings: () => import("./modules/pages/settings.js"),
  users:    () => import("./modules/pages/users.js"),
};

// ─── Startup ──────────────────────────────────────────────────
async function init() {
  try {
    // هل يحتاج إعداد أولي؟
    const setupCheck = await api.checkSetup();
    if (setupCheck.setup_required) {
      showSplash(false);
      renderSetup();
      return;
    }

    // هل المستخدم مسجل دخول؟
    if (state.loadFromStorage()) {
      try {
        // تحقق أن الـ token لا يزال صالحاً
        await api.me();
        showSplash(false);
        await startApp();
        return;
      } catch {
        state.logout();
      }
    }

    showSplash(false);
    renderLogin();
  } catch (err) {
    showSplash(false);
    renderLogin();
  }
}

function showSplash(show) {
  const splash = document.getElementById("splash-screen");
  const app    = document.getElementById("app");
  if (show) {
    splash.style.display = "flex";
    app.style.display    = "none";
  } else {
    splash.style.display = "none";
  }
}

// ─── Setup Screen ─────────────────────────────────────────────
function renderSetup() {
  document.body.innerHTML = `
    <div class="login-screen">
      <div class="login-box">
        <div class="logo">⚡</div>
        <h2>Smart System</h2>
        <p>أهلاً بك! أنت تستخدم النظام لأول مرة.<br/>يرجى إنشاء حساب المالك.</p>

        <form id="setup-form">
          <div class="form-group">
            <label class="form-label">الاسم الكامل *</label>
            <input class="form-input" name="full_name" required placeholder="مثال: أحمد محمد" />
          </div>
          <div class="form-group">
            <label class="form-label">اسم المستخدم *</label>
            <input class="form-input" name="username" required placeholder="مثال: admin" autocomplete="off" />
          </div>
          <div class="form-group">
            <label class="form-label">كلمة المرور * (6 أحرف على الأقل)</label>
            <input class="form-input" name="password" type="password" required minlength="6" autocomplete="new-password" />
          </div>
          <div class="form-group">
            <label class="form-label">PIN (4 أرقام) — للموافقة السريعة</label>
            <input class="form-input" name="pin" type="password" maxlength="4" pattern="[0-9]{4}"
                   placeholder="4 أرقام" autocomplete="new-password" required />
          </div>
          <button class="btn btn-primary btn-block login-btn" type="submit" id="setup-btn">
            إنشاء الحساب والبدء
          </button>
        </form>
      </div>
    </div>
  `;

  document.getElementById("setup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const btn  = document.getElementById("setup-btn");
    btn.disabled = true;
    btn.textContent = "جارٍ الإنشاء...";

    try {
      await api.setupOwner({
        full_name: form.full_name.value.trim(),
        username:  form.username.value.trim(),
        password:  form.password.value,
        pin:       form.pin.value,
      });
      toast("تم إنشاء الحساب بنجاح! جارٍ تسجيل الدخول...", "success");
      renderLogin();
    } catch (err) {
      toast(err.message, "error");
      btn.disabled = false;
      btn.textContent = "إنشاء الحساب والبدء";
    }
  });
}

// ─── Login Screen ─────────────────────────────────────────────
function renderLogin() {
  document.body.innerHTML = `
    <div class="login-screen">
      <div class="login-box">
        <div class="logo">⚡</div>
        <h2>Smart System</h2>
        <p>نظام إدارة محل الملابس</p>

        <form id="login-form">
          <div class="form-group">
            <label class="form-label">اسم المستخدم</label>
            <input class="form-input" name="username" required autocomplete="username" />
          </div>
          <div class="form-group">
            <label class="form-label">كلمة المرور</label>
            <input class="form-input" name="password" type="password" required autocomplete="current-password" />
          </div>
          <button class="btn btn-primary btn-block login-btn" type="submit" id="login-btn">
            🔑 تسجيل الدخول
          </button>
        </form>

        <div id="login-error" style="color:var(--danger);margin-top:.75rem;font-size:.85rem"></div>
      </div>
    </div>
    <div id="toast-container" class="toast-container"></div>
    <div id="pin-dialog" class="modal-overlay" style="display:none">
      <div class="modal-box pin-modal">
        <h3>🔐 موافقة المالك مطلوبة</h3>
        <p id="pin-reason" class="pin-reason"></p>
        <div class="pin-input-group">
          <label>PIN المالك</label>
          <input type="password" id="pin-input" maxlength="4" inputmode="numeric"
                 pattern="[0-9]*" placeholder="••••" autocomplete="off" />
        </div>
        <div class="modal-actions">
          <button id="pin-confirm" class="btn btn-primary">تأكيد</button>
          <button id="pin-cancel" class="btn btn-ghost">إلغاء</button>
        </div>
      </div>
    </div>
    <div id="confirm-dialog" class="modal-overlay" style="display:none">
      <div class="modal-box">
        <h3 id="confirm-title">تأكيد</h3>
        <p id="confirm-message"></p>
        <div class="modal-actions">
          <button id="confirm-ok" class="btn btn-danger">تأكيد</button>
          <button id="confirm-cancel" class="btn btn-ghost">إلغاء</button>
        </div>
      </div>
    </div>
  `;

  // استعادة أحداث الـ PIN و Confirm من ui.js
  const uiScript = document.createElement("script");
  uiScript.type = "module";
  uiScript.textContent = `import "./js/modules/ui.js";`;
  document.body.appendChild(uiScript);

  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const btn  = document.getElementById("login-btn");
    btn.disabled = true;
    btn.textContent = "جارٍ تسجيل الدخول...";

    try {
      const res = await api.login({
        username: form.username.value.trim(),
        password: form.password.value,
      });
      state.setUser(res.user, res.access_token);
      window.location.reload();
    } catch (err) {
      document.getElementById("login-error").textContent = err.message;
      btn.disabled = false;
      btn.textContent = "🔑 تسجيل الدخول";
    }
  });
}

// ─── Main App ─────────────────────────────────────────────────
async function startApp() {
  const user = state.user;

  // تحديث واجهة الـ sidebar
  const sidebarUser = document.getElementById("sidebar-user");
  sidebarUser.innerHTML = `
    <div class="user-name">${user.full_name}</div>
    <div class="user-role">${user.role === "owner" ? "👑 مالك" : "👤 عامل"}</div>
  `;

  // إخفاء عناصر الـ sidebar غير المصرح بها
  document.querySelectorAll(".nav-item[data-role='owner']").forEach(item => {
    if (user.role !== "owner") item.style.display = "none";
  });

  // أحداث الـ sidebar
  document.querySelectorAll(".nav-item").forEach(item => {
    item.addEventListener("click", () => {
      if (item.style.display === "none") return;
      navigateTo(item.dataset.page);
    });
  });

  document.getElementById("btn-logout").addEventListener("click", () => {
    state.logout();
    window.location.reload();
  });

  // Theme toggle — من localStorage
  const theme = localStorage.getItem("pos_theme") || "dark";
  document.body.className = theme + "-theme";

  document.getElementById("app").style.display = "grid";

  // تحميل الإعدادات العامة
  try {
    const settings = await api.publicSettings();
    state.setSettings(settings);
  } catch {}

  // تحميل username المالك مسبقاً
  try {
    const ownerInfo = await api.ownerUsername();
    state.setOwnerUsername(ownerInfo.username);
  } catch {}

  // الصفحة الافتراضية
  navigateTo("dashboard");
}

// ─── Navigation ───────────────────────────────────────────────
let currentPageModule = null;

async function navigateTo(page) {
  if (!pages[page]) return;

  // cleanup الصفحة السابقة
  if (currentPageModule?.cleanup) currentPageModule.cleanup();

  // تحديث الـ active nav item
  document.querySelectorAll(".nav-item").forEach(i => {
    i.classList.toggle("active", i.dataset.page === page);
  });

  state.setPage(page);

  const content = document.getElementById("main-content");
  content.innerHTML = `<div class="spinner" style="margin:3rem auto"></div>`;

  try {
    const mod = await pages[page]();
    currentPageModule = mod;
    mod.render();
  } catch (err) {
    content.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">⚠️</div>
        <p>${err.message}</p>
      </div>
    `;
  }
}

// ─── Start ────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", init);
