
import sys
import os
import sqlite3

# Add backend to path
sys.path.insert(0, os.path.join(os.getcwd(), 'backend'))

try:
    from app.core.security import hash_password
    
    db_path = os.path.join('backend', 'data', 'pos.db')
    conn = sqlite3.connect(db_path)
    
    pw_hash = hash_password('admin123')
    pin_hash = hash_password('1234')
    
    conn.execute('UPDATE users SET password_hash = ?, pin_hash = ? WHERE username = ?', (pw_hash, pin_hash, 'admin'))
    conn.commit()
    conn.close()
    
    with open('reset_done.txt', 'w') as f:
        f.write('SUCCESS')
    print('SUCCESS')
except Exception as e:
    with open('reset_done.txt', 'w') as f:
        f.write(f'ERROR: {str(e)}')
    print(f'ERROR: {str(e)}')
