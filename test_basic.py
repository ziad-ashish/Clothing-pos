"""اختبار أساسي للنظام"""
import sys
sys.path.insert(0, "g:/projects/Clothing pos/backend")

print("1. اختبار استيراد الوحدات...")
from app.db.database import init_db, get_connection, DB
from app.services.settings_service import get_setting, set_setting
from app.core.security import hash_password, verify_password, create_access_token, decode_token
from app.printing.label import build_tspl_label, build_zpl_label
print("   ✓ كل الوحدات تستورد بنجاح")

print("2. اختبار قاعدة البيانات...")
init_db()
conn = get_connection()
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
table_names = [t[0] for t in tables]
print(f"   ✓ الجداول: {table_names}")

required_tables = ["users", "products", "variants", "invoices", "invoice_items",
                   "payments", "stock_movements", "shifts", "returns", "settings"]
for t in required_tables:
    assert t in table_names, f"جدول مفقود: {t}"
print("   ✓ كل الجداول المطلوبة موجودة")

print("3. اختبار الإعدادات...")
val = get_setting("worker_max_discount_pct")
assert val == "5", f"القيمة الافتراضية خاطئة: {val}"
print(f"   ✓ أقصى خصم: {val}%")

print("4. اختبار التشفير...")
hashed = hash_password("TestPassword123")
assert verify_password("TestPassword123", hashed)
assert not verify_password("WrongPassword", hashed)
print("   ✓ bcrypt يعمل بشكل صحيح")

print("5. اختبار JWT...")
token = create_access_token(user_id=1, role="owner", username="admin")
payload = decode_token(token)
assert payload["sub"] == "1"
assert payload["role"] == "owner"
print(f"   ✓ JWT token صالح")

print("6. اختبار شرط عدم وجود مالك (أول تشغيل)...")
owner = conn.execute("SELECT id FROM users WHERE role='owner' LIMIT 1").fetchone()
assert owner is None, "يوجد مالك مسبقاً!"
print("   ✓ لا يوجد مالك — الـ setup مطلوب")

print("7. اختبار إنشاء مالك...")
with DB() as c:
    c.execute("""
        INSERT INTO users (username, full_name, role, password_hash, pin_hash)
        VALUES ('admin', 'أحمد المالك', 'owner', ?, ?)
    """, (hash_password("Admin123!"), hash_password("1234")))

owner = conn.execute("SELECT * FROM users WHERE role='owner'").fetchone()
assert owner is not None
assert owner["username"] == "admin"
print(f"   ✓ تم إنشاء المالك: {owner['full_name']}")

print("8. اختبار إنشاء منتج...")
with DB() as c:
    cur = c.execute("""
        INSERT INTO products (name, base_sell_price, base_buy_price)
        VALUES ('بنطلون جينز', 25000, 15000)
    """)
    product_id = cur.lastrowid
    c.execute("""
        INSERT INTO variants (product_id, size, color, barcode, buy_price, sell_price, stock_qty)
        VALUES (?, 'L', 'أزرق', 'TEST-001', 15000, 25000, 10)
    """, (product_id,))
    var = c.execute("SELECT * FROM variants WHERE barcode = 'TEST-001'").fetchone()
    assert var["stock_qty"] == 10

print(f"   ✓ منتج بـ barcode TEST-001 — مخزون: 10")

print("9. اختبار حركة مخزون...")
with DB() as c:
    c.execute("""
        INSERT INTO stock_movements
        (variant_id, movement_type, qty_change, qty_before, qty_after, user_id)
        VALUES (?, 'opening', 10, 0, 10, 1)
    """, (var["id"],))

mov_count = conn.execute("SELECT COUNT(*) FROM stock_movements").fetchone()[0]
assert mov_count >= 1
print(f"   ✓ حركات المخزون: {mov_count}")

print("10. اختبار TSPL label generator...")
tspl = build_tspl_label(
    product_name="بنطلون جينز",
    size="L", color="أزرق",
    price=25000, barcode="TEST-001",
    label_width_mm=40, label_height_mm=25, dpi=203,
)
assert "BARCODE" in tspl
assert "TEST-001" in tspl
assert "SIZE 40 mm, 25 mm" in tspl
print("   ✓ TSPL label يحتوي الأوامر الصحيحة")

print("11. اختبار ZPL label generator...")
zpl = build_zpl_label(
    product_name="بنطلون جينز",
    size="L", color="أزرق",
    price=25000, barcode="TEST-001",
)
assert "^XA" in zpl and "^XZ" in zpl
assert "^BC" in zpl
assert "TEST-001" in zpl
print("   ✓ ZPL label يحتوي الأوامر الصحيحة")

print("12. اختبار حماية الصلاحيات (sعر الشراء)...")
# تأكد أن buy_price يُخفَى عن العامل في منطق الـ products route
from app.api.routes.products import _strip_cost_if_worker
p_owner  = _strip_cost_if_worker({"buy_price": 100, "sell_price": 200, "name": "test"}, "owner")
p_worker = _strip_cost_if_worker({"buy_price": 100, "sell_price": 200, "name": "test"}, "worker")
assert "buy_price" in p_owner
assert "buy_price" not in p_worker
print("   ✓ سعر الشراء يظهر للمالك فقط")

print()
print("=" * 50)
print("✅ كل الاختبارات نجحت!")
print("=" * 50)
