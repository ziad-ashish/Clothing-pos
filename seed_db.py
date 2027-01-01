import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent / "backend" / "data" / "pos.db"

def seed_data():
    if not DB_PATH.exists():
        print("قاعدة البيانات غير موجودة. يرجى تشغيل التطبيق مرة واحدة أولاً.")
        return

    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    try:
        print("جاري إضافة البيانات التجريبية...")

        # 1. إضافة أقسام
        categories = [('قميص رجالي',), ('بنطلون جينز',), ('تيشيرت صيفي',), ('جاكيت كاجوال',)]
        cursor.executemany("INSERT OR IGNORE INTO categories (name) VALUES (?)", categories)
        
        # 2. إضافة ماركات
        brands = [('Zara',), ('H&M',), ('Adidas',), ('Nike',)]
        cursor.executemany("INSERT OR IGNORE INTO brands (name) VALUES (?)", brands)

        # استرجاع الـ IDs
        cursor.execute("SELECT id, name FROM categories")
        cat_map = {name: id for id, name in cursor.fetchall()}
        
        cursor.execute("SELECT id, name FROM brands")
        brand_map = {name: id for id, name in cursor.fetchall()}

        # 3. إضافة منتجات
        products = [
            (cat_map['قميص رجالي'], brand_map['Zara'], 'قميص قطن أبيض', 'قميص قطن ممتاز 100% مناسب للعمل', 45000, 65000),
            (cat_map['بنطلون جينز'], brand_map['H&M'], 'بنطلون جينز أزرق غامق', 'بنطلون سليم فيت مريح جداً', 55000, 85000),
            (cat_map['تيشيرت صيفي'], brand_map['Adidas'], 'تيشيرت رياضي أسود', 'تيشيرت بوليستر ممتص للعرق', 25000, 45000),
            (cat_map['جاكيت كاجوال'], brand_map['Zara'], 'جاكيت جلد بني', 'جاكيت جلد صناعي عالي الجودة', 120000, 185000)
        ]
        
        for p in products:
            cursor.execute("""
                INSERT INTO products (category_id, brand_id, name, description, base_buy_price, base_sell_price)
                VALUES (?, ?, ?, ?, ?, ?)
            """, p)
            product_id = cursor.lastrowid

            # إضافة متغيرات (Variants) لكل منتج
            variants = [
                (product_id, 'L', 'أبيض', 'BAR-WHITE-L', p[4], p[5], 20, 5),
                (product_id, 'XL', 'أبيض', 'BAR-WHITE-XL', p[4], p[5], 15, 3),
                (product_id, 'M', 'أبيض', 'BAR-WHITE-M', p[4], p[5], 10, 2)
            ]
            
            # تخصيص باركود وألوان مختلفة للمنتجات الأخرى
            if p[2] == 'بنطلون جينز أزرق غامق':
                variants = [
                    (product_id, '32', 'أزرق', 'BC-JEAN-32', p[4], p[5], 12, 2),
                    (product_id, '34', 'أزرق', 'BC-JEAN-34', p[4], p[5], 10, 2),
                    (product_id, '36', 'أزرق', 'BC-JEAN-36', p[4], p[5], 8, 2)
                ]
            elif p[2] == 'تيشيرت رياضي أسود':
                variants = [
                    (product_id, 'L', 'أسود', 'BC-TRE-L', p[4], p[5], 30, 5),
                    (product_id, 'M', 'أسود', 'BC-TRE-M', p[4], p[5], 25, 5)
                ]

            cursor.executemany("""
                INSERT OR IGNORE INTO variants (product_id, size, color, barcode, buy_price, sell_price, stock_qty, min_stock_qty)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, variants)

        conn.commit()
        print("تمت إضافة المنتجات بنجاح!")

    except Exception as e:
        print(f"حدث خطأ: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    seed_data()
