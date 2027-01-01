/**
 * صفحة التقارير — للمالك فقط
 */
import { api } from "../api.js";
import { toast } from "../ui.js";

export function render() {
  document.getElementById("main-content").innerHTML = `
    <div class="page-header">
      <h2 class="page-title">📊 التقارير</h2>
    </div>

    <div style="display:flex;gap:.5rem;margin-bottom:1rem;flex-wrap:wrap">
      <button class="btn btn-primary  report-tab" data-tab="daily">يومي</button>
      <button class="btn btn-secondary report-tab" data-tab="monthly">شهري</button>
      <button class="btn btn-secondary report-tab" data-tab="top">الأكثر مبيعًا</button>
      <button class="btn btn-secondary report-tab" data-tab="slow">الراكد</button>
      <button class="btn btn-secondary report-tab" data-tab="inventory">قيمة المخزون</button>
      <button class="btn btn-secondary report-tab" data-tab="workers">أداء العمال</button>
    </div>

    <div id="report-content">
      <!-- يُحمَّل عند اختيار التقرير -->
    </div>
  `;

  document.querySelectorAll(".report-tab").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".report-tab").forEach(b => {
        b.className = "btn btn-secondary report-tab";
      });
      btn.className = "btn btn-primary report-tab";
      _loadReport(btn.dataset.tab);
    });
  });

  _loadReport("daily");
}

async function _loadReport(tab) {
  const content = document.getElementById("report-content");
  content.innerHTML = `<div class="spinner" style="margin:3rem auto"></div>`;

  try {
    switch (tab) {
      case "daily":     await _dailyReport(content);     break;
      case "monthly":   await _monthlyReport(content);   break;
      case "top":       await _topReport(content);       break;
      case "slow":      await _slowReport(content);      break;
      case "inventory": await _inventoryReport(content); break;
      case "workers":   await _workersReport(content);   break;
    }
  } catch (err) {
    content.innerHTML = `<div class="text-danger">${err.message}</div>`;
  }
}

async function _dailyReport(content) {
  const today = new Date().toISOString().slice(0, 10);
  content.innerHTML = `
    <div class="d-flex gap-1 mb-2">
      <input id="daily-date" class="form-input" type="date" value="${today}" style="max-width:200px" />
      <button class="btn btn-primary" id="btn-load-daily">عرض</button>
    </div>
    <div id="daily-data"></div>
  `;

  const load = async () => {
    const date = document.getElementById("daily-date").value;
    const data = await api.dailySales(date);
    const dd = document.getElementById("daily-data");

    const s = data.summary;
    dd.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card"><div class="stat-label">عدد الفواتير</div><div class="stat-value">${s.invoice_count}</div></div>
        <div class="stat-card"><div class="stat-label">إجمالي المبيعات</div><div class="stat-value text-success">${(s.total_sales/100).toFixed(2)}</div><div class="stat-sub">جنيه</div></div>
        <div class="stat-card"><div class="stat-label">إجمالي المصروفات</div><div class="stat-value text-danger">${(s.total_expenses/100).toFixed(2)}</div><div class="stat-sub">جنيه</div></div>
        <div class="stat-card"><div class="stat-label">صافي الربح</div><div class="stat-value text-accent">${(s.net_profit/100).toFixed(2)}</div><div class="stat-sub">جنيه</div></div>
      </div>

      <div class="card">
        <div class="table-wrapper">
          <table class="data-table">
            <thead><tr><th>الفاتورة</th><th>المبلغ</th><th>الخصم</th><th>الحالة</th><th>الكاشير</th><th>الوقت</th></tr></thead>
            <tbody>
              ${data.invoices.map(inv => `
                <tr>
                  <td class="font-mono">${inv.invoice_number}</td>
                  <td class="font-mono">${(inv.total_amount/100).toFixed(2)}</td>
                  <td class="font-mono text-warning">${(inv.discount_amount/100).toFixed(2)}</td>
                  <td><span class="badge ${inv.status==='completed'?'badge-success':'badge-warning'}">${inv.status}</span></td>
                  <td>${inv.cashier}</td>
                  <td class="text-muted">${inv.created_at?.slice(11,16)}</td>
                </tr>
              `).join("") || '<tr><td colspan="6" class="text-center text-muted">لا توجد مبيعات</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  };

  document.getElementById("btn-load-daily").addEventListener("click", load);
  await load();
}

async function _monthlyReport(content) {
  const now = new Date();
  content.innerHTML = `
    <div class="d-flex gap-1 mb-2">
      <input id="m-year"  class="form-input" type="number" value="${now.getFullYear()}" style="max-width:100px" />
      <input id="m-month" class="form-input" type="number" min="1" max="12" value="${now.getMonth()+1}" style="max-width:80px" />
      <button class="btn btn-primary" id="btn-load-monthly">عرض</button>
    </div>
    <div id="monthly-data"></div>
  `;

  document.getElementById("btn-load-monthly").addEventListener("click", async () => {
    const y = document.getElementById("m-year").value;
    const m = document.getElementById("m-month").value;
    const data = await api.monthlySales(y, m);
    const dd = document.getElementById("monthly-data");

    const totalSales = data.daily_breakdown.reduce((s, d) => s + (d.total_sales || 0), 0);
    dd.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card"><div class="stat-label">إجمالي الشهر</div><div class="stat-value text-success">${(totalSales/100).toFixed(2)}</div><div class="stat-sub">جنيه</div></div>
        <div class="stat-card"><div class="stat-label">صافي الربح</div><div class="stat-value text-accent">${(data.net_profit/100).toFixed(2)}</div><div class="stat-sub">جنيه</div></div>
      </div>
      <div class="card">
        <div class="table-wrapper">
          <table class="data-table">
            <thead><tr><th>اليوم</th><th>عدد الفواتير</th><th>المبيعات</th><th>الخصومات</th></tr></thead>
            <tbody>
              ${data.daily_breakdown.map(d => `
                <tr>
                  <td>${d.day}</td>
                  <td>${d.invoice_count}</td>
                  <td class="font-mono text-success">${(d.total_sales/100).toFixed(2)}</td>
                  <td class="font-mono text-warning">${(d.total_discounts/100).toFixed(2)}</td>
                </tr>
              `).join("") || '<tr><td colspan="4" class="text-center text-muted">لا بيانات</td></tr>'}
            </tbody>
          </table>
        </div>
      </div>
    `;
  });
}

async function _topReport(content) {
  const data = await api.topSelling({ limit: 30 });
  content.innerHTML = `
    <div class="card">
      <div class="card-header"><span class="card-title">الأكثر مبيعًا</span></div>
      <div class="table-wrapper">
        <table class="data-table">
          <thead><tr><th>#</th><th>المنتج</th><th>مقاس/لون</th><th>الكمية</th><th>الإيرادات</th><th>الربح</th></tr></thead>
          <tbody>
            ${data.map((r, i) => `
              <tr>
                <td>${i+1}</td>
                <td class="font-bold">${r.product_name}</td>
                <td>${r.size} / ${r.color}</td>
                <td>${r.total_qty}</td>
                <td class="font-mono text-success">${(r.total_revenue/100).toFixed(2)}</td>
                <td class="font-mono text-accent">${(r.total_profit/100).toFixed(2)}</td>
              </tr>
            `).join("") || '<tr><td colspan="6" class="text-center text-muted">لا بيانات</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function _slowReport(content) {
  const data = await api.slowMoving(30);
  content.innerHTML = `
    <div class="card">
      <div class="card-header"><span class="card-title">البضاعة الراكدة (لم تُباع خلال 30 يوم)</span></div>
      <div class="table-wrapper">
        <table class="data-table">
          <thead><tr><th>المنتج</th><th>مقاس/لون</th><th>الرصيد</th><th>قيمة المخزون</th><th>آخر بيع</th></tr></thead>
          <tbody>
            ${data.map(r => `
              <tr>
                <td class="font-bold">${r.product_name}</td>
                <td>${r.size} / ${r.color}</td>
                <td class="text-danger">${r.stock_qty}</td>
                <td class="font-mono">${(r.stock_value/100).toFixed(2)}</td>
                <td class="text-muted">${r.last_sale_date?.slice(0,10) || "لم يُباع"}</td>
              </tr>
            `).join("") || '<tr><td colspan="5" class="text-center text-success">لا توجد بضاعة راكدة 🎉</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function _inventoryReport(content) {
  const data = await api.inventoryValue();
  const s = data.summary;
  content.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card"><div class="stat-label">عدد الموديلات</div><div class="stat-value">${s.product_count}</div></div>
      <div class="stat-card"><div class="stat-label">عدد الـ Variants</div><div class="stat-value">${s.variant_count}</div></div>
      <div class="stat-card"><div class="stat-label">إجمالي الوحدات</div><div class="stat-value">${s.total_units}</div></div>
      <div class="stat-card"><div class="stat-label">قيمة التكلفة</div><div class="stat-value">${(s.total_cost_value/100).toFixed(0)}</div><div class="stat-sub">جنيه</div></div>
      <div class="stat-card"><div class="stat-label">قيمة البيع</div><div class="stat-value text-accent">${(s.total_sell_value/100).toFixed(0)}</div><div class="stat-sub">جنيه</div></div>
    </div>

    <div class="card">
      <div class="card-header"><span class="card-title">توزيع حسب القسم</span></div>
      <div class="table-wrapper">
        <table class="data-table">
          <thead><tr><th>القسم</th><th>الوحدات</th><th>القيمة</th></tr></thead>
          <tbody>
            ${data.by_category.map(r => `
              <tr>
                <td>${r.category}</td>
                <td>${r.units}</td>
                <td class="font-mono text-accent">${(r.sell_value/100).toFixed(2)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

async function _workersReport(content) {
  const data = await api.workerPerf();
  content.innerHTML = `
    <div class="card">
      <div class="card-header"><span class="card-title">أداء العمال</span></div>
      <div class="table-wrapper">
        <table class="data-table">
          <thead><tr><th>الاسم</th><th>الدور</th><th>عدد الفواتير</th><th>إجمالي المبيعات</th><th>إجمالي الخصومات</th></tr></thead>
          <tbody>
            ${data.map(r => `
              <tr>
                <td class="font-bold">${r.full_name}</td>
                <td><span class="badge ${r.role==='owner'?'badge-gold':'badge-info'}">${r.role==='owner'?'مالك':'عامل'}</span></td>
                <td>${r.invoice_count}</td>
                <td class="font-mono text-success">${(r.total_sales/100).toFixed(2)}</td>
                <td class="font-mono text-warning">${(r.total_discounts/100).toFixed(2)}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}
