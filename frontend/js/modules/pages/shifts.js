/**
 * صفحة الخزنة والورديات
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">💰 الخزنة والورديات</h2>
    </div>

    <div id="shift-main" style="max-width:700px">
      <div class="spinner" style="margin:3rem auto"></div>
    </div>
  `;
  _loadCurrentShift();
}

async function _loadCurrentShift() {
  const main = document.getElementById("shift-main");
  try {
    const res = await api.currentShift();
    if (res.shift) {
      _renderOpenShift(res.shift);
    } else {
      _renderNoShift();
    }
  } catch (err) {
    main.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

function _renderNoShift() {
  document.getElementById("shift-main").innerHTML = `
    <div class="card text-center" style="padding:2rem">
      <div style="font-size:3rem;margin-bottom:1rem">💼</div>
      <h3 style="margin-bottom:1rem">لا توجد وردية مفتوحة</h3>
      <div class="form-group" style="max-width:250px;margin:0 auto 1rem">
        <label class="form-label">رصيد افتتاحي (جنيه)</label>
        <input id="opening-cash" class="form-input" type="number" step="0.01" min="0" value="0" />
      </div>
      <button class="btn btn-primary btn-lg" id="btn-open-shift">فتح وردية جديدة</button>
    </div>
  `;
  document.getElementById("btn-open-shift").addEventListener("click", async () => {
    const cash = Math.round(parseFloat(document.getElementById("opening-cash").value || 0) * 100);
    try {
      await api.openShift({ opening_cash: cash });
      toast("تم فتح الوردية", "success");
      _loadCurrentShift();
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

function _renderOpenShift(shift) {
  document.getElementById("shift-main").innerHTML = `
    <div class="card" style="margin-bottom:1rem">
      <div class="card-header">
        <span>الوردية الحالية <span class="badge badge-success">مفتوحة</span></span>
        <span class="text-muted">${shift.opened_at?.slice(0,16)}</span>
      </div>
      <div class="grid-2 mt-1">
        <div><span class="text-muted">فُتحت بواسطة:</span> ${shift.user_name}</div>
        <div><span class="text-muted">الرصيد الافتتاحي:</span> <span class="font-mono">${(shift.opening_cash/100).toFixed(2)} ج</span></div>
      </div>
    </div>

    <!-- المصروفات -->
    <div class="card" style="margin-bottom:1rem">
      <div class="card-header">
        <span class="card-title">المصروفات</span>
        <button class="btn btn-sm btn-primary" id="btn-add-expense">＋ إضافة</button>
      </div>
      <div id="expenses-list">
        <div class="spinner" style="margin:1rem auto;width:24px;height:24px"></div>
      </div>
    </div>

    <!-- تقفيل الوردية (للمالك) -->
    <div class="card" id="close-shift-card" style="display:none">
      <div class="card-header">
        <span class="card-title">تقفيل الوردية</span>
      </div>
      <div class="form-group">
        <label class="form-label">النقدية الفعلية (جنيه)</label>
        <input id="closing-cash" class="form-input" type="number" step="0.01" min="0" value="0" style="max-width:200px" />
      </div>
      <div class="form-group">
        <label class="form-label">ملاحظات</label>
        <input id="closing-notes" class="form-input" />
      </div>
      <button class="btn btn-danger btn-lg" id="btn-close-shift">🔒 تقفيل الوردية</button>
    </div>

    <div id="shift-summary" style="margin-top:1rem"></div>
  `;

  _loadExpenses(shift.id);
  _checkOwnerButtons(shift);

  document.getElementById("btn-add-expense").addEventListener("click", () => _addExpense(shift.id));
}

async function _checkOwnerButtons(shift) {
  try {
    const me = await api.me();
    if (me.role === "owner") {
      document.getElementById("close-shift-card").style.display = "block";
      document.getElementById("btn-close-shift").addEventListener("click", () => _closeShift(shift.id));
    }
  } catch {}
}

async function _loadExpenses(shiftId) {
  const list = document.getElementById("expenses-list");
  try {
    const expenses = await api.listExpenses(shiftId);
    if (!expenses.length) {
      list.innerHTML = `<div class="empty-state"><p>لا توجد مصروفات</p></div>`;
      return;
    }
    let total = 0;
    list.innerHTML = `
      <table class="data-table">
        <thead><tr><th>الوصف</th><th>المبلغ</th><th>بواسطة</th><th>الوقت</th></tr></thead>
        <tbody>
          ${expenses.map(e => {
            total += e.amount;
            return `<tr>
              <td>${e.description}</td>
              <td class="font-mono">${(e.amount/100).toFixed(2)} ج</td>
              <td>${e.user_name}</td>
              <td class="text-muted">${e.created_at?.slice(0,16)}</td>
            </tr>`;
          }).join("")}
        </tbody>
        <tfoot>
          <tr><td colspan="1" class="font-bold">الإجمالي</td><td class="font-mono font-bold">${(total/100).toFixed(2)} ج</td><td colspan="2"></td></tr>
        </tfoot>
      </table>
    `;
  } catch (err) {
    list.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

async function _addExpense(shiftId) {
  const desc   = prompt("وصف المصروف:");
  if (!desc) return;
  const amount = prompt("المبلغ (جنيه):");
  if (!amount) return;

  try {
    await api.addExpense(shiftId, {
      amount: Math.round(parseFloat(amount) * 100),
      description: desc,
    });
    toast("تم تسجيل المصروف", "success");
    _loadExpenses(shiftId);
  } catch (err) {
    toast(err.message, "error");
  }
}

async function _closeShift(shiftId) {
  const cash  = Math.round(parseFloat(document.getElementById("closing-cash").value || 0) * 100);
  const notes = document.getElementById("closing-notes").value;

  try {
    const result = await api.closeShift(shiftId, {
      closing_cash_actual: cash,
      notes,
    });

    document.getElementById("shift-summary").innerHTML = `
      <div class="card">
        <div class="card-header"><span class="card-title">ملخص الوردية</span></div>
        <div class="grid-2 mt-1">
          <div class="total-row"><span>إجمالي المبيعات</span><span class="font-mono text-success">${(result.total_sales/100).toFixed(2)} ج</span></div>
          <div class="total-row"><span>المصروفات</span><span class="font-mono text-warning">${(result.total_expenses/100).toFixed(2)} ج</span></div>
          <div class="total-row"><span>المرتجعات</span><span class="font-mono text-danger">${(result.total_returns/100).toFixed(2)} ج</span></div>
          <div class="total-row"><span>النقدية المتوقعة</span><span class="font-mono">${(result.expected_cash/100).toFixed(2)} ج</span></div>
          <div class="total-row"><span>النقدية الفعلية</span><span class="font-mono">${(result.actual_cash/100).toFixed(2)} ج</span></div>
          <div class="total-row ${result.difference === 0 ? 'text-success' : result.difference > 0 ? 'text-info' : 'text-danger'}">
            <span>الفرق</span>
            <span class="font-mono font-bold">${(result.difference/100).toFixed(2)} ج</span>
          </div>
          <div class="total-row text-accent font-bold">
            <span>صافي الربح</span>
            <span class="font-mono">${(result.net_profit/100).toFixed(2)} ج</span>
          </div>
        </div>
      </div>
    `;

    toast("✅ تم تقفيل الوردية بنجاح", "success");
    document.getElementById("close-shift-card").style.display = "none";
  } catch (err) {
    toast(err.message, "error");
  }
}
