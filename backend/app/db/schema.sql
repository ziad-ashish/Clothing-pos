-- ============================================================
-- Smart System — Clothing POS — Database Schema v1.0
-- وحدة العملة: القرش (INTEGER) — 1 جنيه = 100 قرش
-- ============================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ============================================================
-- 1. الفروع
-- ============================================================
CREATE TABLE IF NOT EXISTS branches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    address     TEXT,
    phone       TEXT,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

INSERT OR IGNORE INTO branches (id, name) VALUES (1, 'الفرع الرئيسي');

-- ============================================================
-- 2. المستخدمون
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1 REFERENCES branches(id),
    username        TEXT    NOT NULL UNIQUE,
    full_name       TEXT    NOT NULL,
    role            TEXT    NOT NULL CHECK(role IN ('owner','worker')),
    password_hash   TEXT    NOT NULL,
    pin_hash        TEXT,           -- للموافقة السريعة على الشاشة
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

-- ============================================================
-- 3. الإعدادات (key-value)
-- ============================================================
CREATE TABLE IF NOT EXISTS settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    description TEXT,
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_by  INTEGER REFERENCES users(id)
);

-- القيم الافتراضية
INSERT OR IGNORE INTO settings (key, value, description) VALUES
('worker_max_discount_pct',    '5',      'أقصى نسبة خصم يستطيع العامل منحها بدون PIN'),
('return_days_limit',          '14',     'عدد أيام المرتجع المسموح'),
('exchange_days_limit',        '14',     'عدد أيام الاستبدال المسموح'),
('allow_negative_stock',       '0',      'السماح بالبيع عند نفاد الرصيد (0=لا، 1=نعم)'),
('allow_sell_below_cost',      '0',      'السماح بالبيع تحت سعر الشراء (0=لا، 1=نعم)'),
('receipt_printer_name',       '',       'اسم طابعة الفواتير في Windows'),
('receipt_printer_width_mm',   '80',     'عرض ورق الفاتورة بالملليمتر'),
('receipt_printer_dpi',        '203',    'دقة طابعة الفواتير'),
('label_printer_name',         '',       'اسم طابعة الملصقات في Windows'),
('label_printer_lang',         'TSPL',   'لغة طابعة الملصقات: TSPL أو ZPL'),
('label_printer_dpi',          '203',    'دقة طابعة الملصقات'),
('label_width_mm',             '40',     'عرض الملصق بالملليمتر'),
('label_height_mm',            '25',     'ارتفاع الملصق بالملليمتر'),
('printer_simulator',          '1',      'وضع المحاكاة (1=مفعّل، 0=طابعة حقيقية)'),
('shop_name',                  'Smart System', 'اسم المحل'),
('shop_address',               '',       'عنوان المحل'),
('shop_phone',                 '',       'هاتف المحل'),
('currency_subunit',           '100',    'عدد وحدات العملة الصغيرة في الكبيرة'),
('currency_name',              'جنيه',   'اسم العملة الكبيرة'),
('require_pin_for_discount',   '1',      'هل يحتاج الخصم فوق الحد PIN المالك؟'),
('require_pin_for_return_no_invoice', '1', 'PIN للمرتجع بدون فاتورة'),
('require_pin_for_negative_stock',   '1', 'PIN للبيع عند نفاد الرصيد'),
('require_pin_for_cancel_invoice',   '1', 'PIN لإلغاء فاتورة'),
('backup_path',                '',       'مسار حفظ الـ Backup'),
('backup_keep_days',           '30',     'عدد أيام الاحتفاظ بالـ Backup');

-- ============================================================
-- 4. الأقسام
-- ============================================================
CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id   INTEGER NOT NULL DEFAULT 1 REFERENCES branches(id),
    name        TEXT    NOT NULL,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_categories_branch ON categories(branch_id);

-- ============================================================
-- 5. الماركات
-- ============================================================
CREATE TABLE IF NOT EXISTS brands (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    is_active   INTEGER NOT NULL DEFAULT 1
);

-- ============================================================
-- 6. المنتجات (الموديلات)
-- ============================================================
CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1 REFERENCES branches(id),
    category_id     INTEGER REFERENCES categories(id),
    brand_id        INTEGER REFERENCES brands(id),
    name            TEXT    NOT NULL,
    description     TEXT,
    base_buy_price  INTEGER NOT NULL DEFAULT 0,  -- القرش
    base_sell_price INTEGER NOT NULL DEFAULT 0,  -- القرش
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_by      INTEGER REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_products_branch    ON products(branch_id);
CREATE INDEX IF NOT EXISTS idx_products_category  ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_name      ON products(name);

-- ============================================================
-- 7. المتغيرات (Variants = مقاس + لون)
-- ============================================================
CREATE TABLE IF NOT EXISTS variants (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id      INTEGER NOT NULL REFERENCES products(id),
    size            TEXT    NOT NULL,   -- مقاس: S/M/L/XL/XXL/...
    color           TEXT    NOT NULL,   -- اللون
    barcode         TEXT    NOT NULL UNIQUE,
    buy_price       INTEGER NOT NULL,   -- يرث من الموديل وقابل للتعديل
    sell_price      INTEGER NOT NULL,
    stock_qty       INTEGER NOT NULL DEFAULT 0,
    min_stock_qty   INTEGER NOT NULL DEFAULT 0,  -- حد التنبيه
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_variants_barcode     ON variants(barcode);
CREATE INDEX IF NOT EXISTS idx_variants_product            ON variants(product_id);
CREATE INDEX IF NOT EXISTS idx_variants_size_color         ON variants(product_id, size, color);

-- ============================================================
-- 8. حركات المخزون
-- ============================================================
CREATE TABLE IF NOT EXISTS stock_movements (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1,
    variant_id      INTEGER NOT NULL REFERENCES variants(id),
    movement_type   TEXT    NOT NULL CHECK(movement_type IN (
                        'purchase',     -- استلام بضاعة
                        'opening',      -- جرد افتتاحي
                        'sale',         -- بيع
                        'return_in',    -- مرتجع للمخزون
                        'exchange_out', -- خرج في استبدال
                        'exchange_in',  -- دخل في استبدال
                        'adjustment',   -- تعديل يدوي (يحتاج صلاحية)
                        'void_return'   -- إلغاء مرتجع
                    )),
    qty_change      INTEGER NOT NULL,   -- موجب = دخل، سالب = خرج
    qty_before      INTEGER NOT NULL,
    qty_after       INTEGER NOT NULL,
    cost_per_unit   INTEGER,            -- سعر الشراء وقت الحركة
    reference_id    INTEGER,            -- رقم الفاتورة أو طلب الشراء
    reference_type  TEXT,               -- 'invoice', 'purchase_order', 'manual'
    reason          TEXT,
    user_id         INTEGER NOT NULL REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_stockmov_variant    ON stock_movements(variant_id);
CREATE INDEX IF NOT EXISTS idx_stockmov_created    ON stock_movements(created_at);
CREATE INDEX IF NOT EXISTS idx_stockmov_reference  ON stock_movements(reference_id, reference_type);

-- ============================================================
-- 9. طلبات الشراء (استلام بضاعة جديدة)
-- ============================================================
CREATE TABLE IF NOT EXISTS purchase_orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1,
    supplier_name   TEXT,
    notes           TEXT,
    total_cost      INTEGER NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','received')),
    user_id         INTEGER NOT NULL REFERENCES users(id),
    received_at     TEXT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS purchase_order_items (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_order_id   INTEGER NOT NULL REFERENCES purchase_orders(id),
    variant_id          INTEGER NOT NULL REFERENCES variants(id),
    qty                 INTEGER NOT NULL,
    cost_per_unit       INTEGER NOT NULL
);

-- ============================================================
-- 10. العملاء (مُعدّ للتوسع — نقاط الولاء)
-- ============================================================
CREATE TABLE IF NOT EXISTS customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id   INTEGER NOT NULL DEFAULT 1,
    name        TEXT    NOT NULL,
    phone       TEXT,
    notes       TEXT,
    points      INTEGER NOT NULL DEFAULT 0,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- ============================================================
-- 11. الفواتير
-- ============================================================
CREATE TABLE IF NOT EXISTS invoices (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1,
    invoice_number  TEXT    NOT NULL UNIQUE,  -- INV-YYYYMMDD-NNNN
    customer_id     INTEGER REFERENCES customers(id),
    user_id         INTEGER NOT NULL REFERENCES users(id),
    shift_id        INTEGER REFERENCES shifts(id),
    subtotal        INTEGER NOT NULL DEFAULT 0,  -- قبل الخصم
    discount_amount INTEGER NOT NULL DEFAULT 0,
    total_amount    INTEGER NOT NULL DEFAULT 0,  -- بعد الخصم
    status          TEXT    NOT NULL DEFAULT 'completed'
                    CHECK(status IN ('completed','cancelled','returned','partially_returned')),
    cancel_reason   TEXT,
    cancelled_by    INTEGER REFERENCES users(id),
    cancelled_at    TEXT,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_invoices_number   ON invoices(invoice_number);
CREATE INDEX IF NOT EXISTS idx_invoices_user     ON invoices(user_id);
CREATE INDEX IF NOT EXISTS idx_invoices_created  ON invoices(created_at);
CREATE INDEX IF NOT EXISTS idx_invoices_shift    ON invoices(shift_id);

-- ============================================================
-- 12. بنود الفاتورة
-- ============================================================
CREATE TABLE IF NOT EXISTS invoice_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id      INTEGER NOT NULL REFERENCES invoices(id),
    variant_id      INTEGER NOT NULL REFERENCES variants(id),
    qty             INTEGER NOT NULL,
    unit_price      INTEGER NOT NULL,  -- سعر البيع وقت الفاتورة
    unit_cost       INTEGER NOT NULL,  -- سعر الشراء وقت الفاتورة
    line_discount   INTEGER NOT NULL DEFAULT 0,  -- خصم السطر بالقروش
    line_total      INTEGER NOT NULL,  -- (unit_price - line_discount) * qty
    returned_qty    INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_invitems_invoice  ON invoice_items(invoice_id);
CREATE INDEX IF NOT EXISTS idx_invitems_variant  ON invoice_items(variant_id);

-- ============================================================
-- 13. المدفوعات (Payments)
-- ============================================================
CREATE TABLE IF NOT EXISTS payments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id      INTEGER NOT NULL REFERENCES invoices(id),
    payment_type    TEXT    NOT NULL CHECK(payment_type IN ('cash','card','wallet','credit','deposit')),
    amount          INTEGER NOT NULL,
    reference_no    TEXT,  -- رقم مرجع الفيزا/المحفظة
    created_at      TEXT   NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_payments_invoice  ON payments(invoice_id);

-- ============================================================
-- 14. الفواتير المعلقة (Hold)
-- ============================================================
CREATE TABLE IF NOT EXISTS held_invoices (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1,
    user_id         INTEGER NOT NULL REFERENCES users(id),
    shift_id        INTEGER REFERENCES shifts(id),
    label           TEXT,      -- وصف مختصر اختياري
    snapshot        TEXT    NOT NULL,  -- JSON
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- ============================================================
-- 15. المرتجعات
-- ============================================================
CREATE TABLE IF NOT EXISTS returns (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id       INTEGER NOT NULL DEFAULT 1,
    original_invoice_id INTEGER REFERENCES invoices(id),
    user_id         INTEGER NOT NULL REFERENCES users(id),
    owner_approved  INTEGER NOT NULL DEFAULT 0,
    approved_by     INTEGER REFERENCES users(id),
    return_type     TEXT    NOT NULL DEFAULT 'return'
                    CHECK(return_type IN ('return','exchange')),
    total_refund    INTEGER NOT NULL DEFAULT 0,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- ============================================================
-- 16. المصروفات
-- ============================================================
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id   INTEGER NOT NULL DEFAULT 1,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    category    TEXT    NOT NULL, -- إيجار، كهرباء، عمالة، أخرى
    amount      INTEGER NOT NULL,
    notes       TEXT,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_returns_invoice   ON returns(original_invoice_id);
CREATE INDEX IF NOT EXISTS idx_returns_created   ON returns(created_at);

CREATE TABLE IF NOT EXISTS return_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id       INTEGER NOT NULL REFERENCES returns(id),
    invoice_item_id INTEGER REFERENCES invoice_items(id),
    variant_id      INTEGER NOT NULL REFERENCES variants(id),
    qty             INTEGER NOT NULL,
    unit_price      INTEGER NOT NULL,  -- السعر الأصلي
    refund_amount   INTEGER NOT NULL
);

-- بنود الاستبدال (ما أُعطي بدلاً)
CREATE TABLE IF NOT EXISTS exchange_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    return_id       INTEGER NOT NULL REFERENCES returns(id),
    variant_id      INTEGER NOT NULL REFERENCES variants(id),
    qty             INTEGER NOT NULL,
    unit_price      INTEGER NOT NULL,
    line_total      INTEGER NOT NULL
);

-- ============================================================
-- 16. الورديات والخزنة
-- ============================================================
CREATE TABLE IF NOT EXISTS shifts (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id           INTEGER NOT NULL DEFAULT 1,
    user_id             INTEGER NOT NULL REFERENCES users(id),
    opening_cash        INTEGER NOT NULL DEFAULT 0,
    closing_cash_actual INTEGER,      -- ما عُدَّ فعلًا
    closing_cash_expected INTEGER,    -- ما يُفترض أن يكون
    cash_difference     INTEGER,
    status              TEXT    NOT NULL DEFAULT 'open' CHECK(status IN ('open','closed')),
    opened_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    closed_at           TEXT,
    notes               TEXT
);

CREATE INDEX IF NOT EXISTS idx_shifts_status   ON shifts(status);
CREATE INDEX IF NOT EXISTS idx_shifts_user     ON shifts(user_id);

CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id   INTEGER NOT NULL DEFAULT 1,
    shift_id    INTEGER NOT NULL REFERENCES shifts(id),
    user_id     INTEGER NOT NULL REFERENCES users(id),
    amount      INTEGER NOT NULL,
    description TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_expenses_shift  ON expenses(shift_id);

-- ============================================================
-- 17. سجل النشاط (Activity Log)
-- ============================================================
CREATE TABLE IF NOT EXISTS activity_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    branch_id   INTEGER NOT NULL DEFAULT 1,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    action      TEXT    NOT NULL,  -- 'sale', 'cancel_invoice', 'discount', 'return', 'price_change', ...
    entity_type TEXT,              -- 'invoice', 'product', 'variant', ...
    entity_id   INTEGER,
    details     TEXT,              -- JSON
    ip_address  TEXT,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_actlog_user     ON activity_log(user_id);
CREATE INDEX IF NOT EXISTS idx_actlog_action   ON activity_log(action);
CREATE INDEX IF NOT EXISTS idx_actlog_created  ON activity_log(created_at);

-- ============================================================
-- 18. طلبات Excel Import (مسار الاستيراد)
-- ============================================================
CREATE TABLE IF NOT EXISTS import_jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    filename    TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','processing','done','failed')),
    total_rows  INTEGER DEFAULT 0,
    success_rows INTEGER DEFAULT 0,
    error_rows  INTEGER DEFAULT 0,
    errors_json TEXT,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
