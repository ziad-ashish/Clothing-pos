/**
 * صفحة لوحة التحكم (الرئيسية)
 */
import { api } from "../api.js";
import { formatMoney } from "../ui.js";

export async function render() {
  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <h2 class="page-title">🏠 الرئيسية</h2>
    </div>

    <div id="dashboard-data">
       <div class="spinner" style="margin:3rem auto"></div>
    </div>
  `;

  try {
    const stats = await api.get("/dashboard/stats");
    _renderStats(stats);
  } catch (err) {
    document.getElementById("dashboard-data").innerHTML = `
      <div class="text-danger">فشل تحميل البيانات: ${err.message}</div>
    `;
  }
}

function _renderStats(s) {
  const container = document.getElementById("dashboard-data");
  
  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">مبيعات اليوم</div>
        <div class="stat-value text-success">${(s.today_sales/100).toFixed(2)}</div>
        <div class="stat-sub">جنيه مصري</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">فواتير اليوم</div>
        <div class="stat-value">${s.today_invoices}</div>
        <div class="stat-sub">فاتورة مكتملة</div>
      </div>
    </div>

    <div style="display:grid;grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));gap:1rem;margin-top:1.5rem">
      
      <!-- المنتجات الأكثر مبيعاً -->
      <div class="card">
        <h3 style="margin-bottom:1rem">🔥 الأكثر مبيعاً (30 يوم)</h3>
        <ul class="list-group">
          ${s.top_products.map(p => `
            <li class="list-item d-flex justify-between">
              <span>${p.name}</span>
              <span class="badge badge-accent">${p.total_qty} قطعة</span>
            </li>
          `).join("") || '<li class="list-item text-muted">لا توجد بيانات</li>'}
        </ul>
      </div>

      <!-- مخزون منخفض -->
      <div class="card">
        <h3 style="margin-bottom:1rem">📉 نواقص المخزون</h3>
        <ul class="list-group">
          ${s.low_stock.map(p => `
            <li class="list-item d-flex justify-between">
              <span>${p.name} (${p.size}/${p.color})</span>
              <span class="badge badge-danger">${p.stock_qty} قطعة</span>
            </li>
          `).join("") || '<li class="list-item text-muted">المخزون مكتمل</li>'}
        </ul>
      </div>

    </div>

    <div style="margin-top:1.5rem;text-align:center">
       <button class="btn btn-primary btn-lg" onclick="window.navigateTo('pos')" style="padding:1rem 2rem">
          🛒 الانتقال لنقطة البيع
       </button>
    </div>
  `;
}
