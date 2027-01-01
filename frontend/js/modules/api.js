/**
 * API client — كل الطلبات تمر من هنا
 */

const BASE_URL = "/api/v1";

function getToken() {
  return localStorage.getItem("pos_token") || "";
}

/**
 * طلب HTTP عام
 * @param {string} method
 * @param {string} endpoint
 * @param {object|null} body
 * @param {boolean} isFormData
 */
async function request(method, endpoint, body = null, isFormData = false) {
  const token = getToken();
  const headers = {};

  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (!isFormData && body) headers["Content-Type"] = "application/json";

  const options = { method, headers };
  if (body) {
    options.body = isFormData ? body : JSON.stringify(body);
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, options);

  // التعامل مع انتهاء الجلسة أو عدم التصريح
  if (response.status === 401) {
    logger.warn("جلسة غير صالحة، جاري تحويل المستخدم لتسجيل الدخول");
    localStorage.removeItem("pos_token");
    localStorage.removeItem("pos_user");
    // تجنب الـ reload المتكرر إذا كان المستخدم بالفعل في صفحة الدخول
    if (!window.location.hash.includes('login')) {
        window.location.reload();
    }
    throw new Error("انتهت الجلسة — يُرجى تسجيل الدخول مجدداً");
  }

  // تحسين معالجة استجابة الـ JSON
  let data;
  try {
    const contentType = response.headers.get("content-type");
    if (contentType && contentType.includes("application/json")) {
        data = await response.json();
    } else {
        data = {};
    }
  } catch (err) {
    console.error("فشل في تحليل استجابة السيرفر:", err);
    data = { detail: "خطأ في معالجة البيانات من السيرفر" };
  }

  if (!response.ok) {
    const msg = data?.detail || `خطأ ${response.status}`;
    const err = new Error(msg);
    err.requiresPin = response.headers.get("X-Requires-PIN") === "1";
    err.status = response.status;
    throw err;
  }

  return data;
}

export const api = {
  get:    (ep) =>               request("GET",    ep),
  post:   (ep, body) =>         request("POST",   ep, body),
  put:    (ep, body) =>         request("PUT",    ep, body),
  delete: (ep) =>               request("DELETE", ep),
  upload: (ep, formData) =>     request("POST",   ep, formData, true),

  // Auth
  checkSetup:    ()      => api.get("/auth/setup-required"),
  setupOwner:    (data)  => api.post("/auth/setup", data),
  login:         (data)  => api.post("/auth/login", data),
  verifyPin:     (data)  => api.post("/auth/verify-pin", data),
  me:            ()      => api.get("/auth/me"),
  ownerUsername: ()      => api.get("/users/owner-username"),

  // Products
  getProduct:    (id)    => api.get(`/products/${id}`),
  listProducts:  (q)     => api.get(`/products/?${new URLSearchParams(q || {})}`),
  createProduct: (data)  => api.post("/products/", data),
  updateProduct: (id, d) => api.put(`/products/${id}`, d),
  getByBarcode:  (bc)    => api.get(`/products/barcode/${encodeURIComponent(bc)}`),
  listCategories:()      => api.get("/products/categories"),
  createCategory:(data)  => api.post("/products/categories", data),
  listBrands:    ()      => api.get("/products/brands"),
  createBrand:   (data)  => api.post("/products/brands", data),
  lowStockAlerts:()      => api.get("/products/low-stock/alerts"),

  // Stock
  receiveStock:  (data)  => api.post("/stock/purchase-orders", data),
  adjustStock:   (data)  => api.post("/stock/adjust", data),
  stockMovements:(params)=> api.get(`/stock/movements?${new URLSearchParams(params || {})}`),
  importExcel:   (fd)    => api.upload("/stock/import-excel", fd),

  // Sales
  createInvoice: (data)  => api.post("/sales/", data),
  getInvoice:    (id)    => api.get(`/sales/${id}`),
  getByInvNumber:(num)   => api.get(`/sales/by-number/${encodeURIComponent(num)}`),
  cancelInvoice: (id, r) => request("DELETE", `/sales/${id}?reason=${encodeURIComponent(r)}`),
  holdInvoice:   (data)  => api.post("/sales/hold", data),
  listHeld:      ()      => api.get("/sales/hold/list"),
  getHeld:       (id)    => api.get(`/sales/hold/${id}`),
  deleteHeld:    (id)    => api.delete(`/sales/hold/${id}`),

  // Returns
  createReturn:  (data)  => api.post("/returns/", data),
  getReturn:     (id)    => api.get(`/returns/${id}`),

  // Shifts
  openShift:     (data)  => api.post("/shifts/open", data),
  currentShift:  ()      => api.get("/shifts/current"),
  addExpense:    (sid, d)=> api.post(`/shifts/${sid}/expenses`, d),
  listExpenses:  (sid)   => api.get(`/shifts/${sid}/expenses`),
  closeShift:    (sid, d)=> api.post(`/shifts/${sid}/close`, d),
  shiftSummary:  (sid)   => api.get(`/shifts/${sid}/summary`),

  // Reports
  dailySales:    (date)  => api.get(`/reports/sales-daily?date=${date}`),
  monthlySales:  (y, m)  => api.get(`/reports/sales-monthly?year=${y}&month=${m}`),
  topSelling:    (p)     => api.get(`/reports/top-selling?${new URLSearchParams(p || {})}`),
  slowMoving:    (days)  => api.get(`/reports/slow-moving?days=${days || 30}`),
  inventoryValue:()      => api.get("/reports/inventory-value"),
  workerPerf:    (p)     => api.get(`/reports/worker-performance?${new URLSearchParams(p || {})}`),
  activityLog:   (p)     => api.get(`/reports/activity-log?${new URLSearchParams(p || {})}`),

  // Settings
  getSettings:   ()      => api.get("/settings/"),
  publicSettings:()      => api.get("/settings/public"),
  updateSetting: (k, v)  => api.put(`/settings/${k}`, { value: String(v) }),
  bulkSettings:  (data)  => api.put("/settings/", { settings: data }),

  // Printing
  printReceipt:  (id)    => api.post(`/printing/receipt/${id}`),
  printLabels:   (data)  => api.post("/printing/labels", data),
  listPrinters:  ()      => api.get("/printing/printers"),
  testReceipt:   ()      => api.post("/printing/test-receipt"),
  testLabel:     ()      => api.post("/printing/test-label"),

  // Backup
  createBackup:  ()      => api.post("/backup/create"),
  listBackups:   ()      => api.get("/backup/list"),
  restoreBackup: (fn)    => api.post("/backup/restore", { filename: fn, confirm: true }),

  // Users
  listUsers:     ()      => api.get("/users/"),
  createUser:    (data)  => api.post("/users/", data),
  updateUser:    (id, d) => api.put(`/users/${id}`, d),
};
