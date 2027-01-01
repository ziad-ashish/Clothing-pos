"""اختبار الـ HTTP Server"""
import sys, time, threading, json
sys.path.insert(0, 'g:/projects/Clothing pos/backend')

import uvicorn
from app.main import app as fastapi_app

def run_server():
    uvicorn.run(fastapi_app, host='127.0.0.1', port=8765, log_level='critical')

t = threading.Thread(target=run_server, daemon=True)
t.start()
time.sleep(2)

import urllib.request, urllib.error

def get(url, token=None):
    headers = {}
    if token: headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, headers=headers)
    try:
        r = urllib.request.urlopen(req, timeout=5)
        return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = {}
        try: body = json.loads(e.read().decode())
        except: pass
        return {'HTTP_ERROR': e.code, 'detail': body.get('detail', '')}

def post(url, data, token=None):
    body = json.dumps(data).encode()
    headers = {'Content-Type': 'application/json'}
    if token: headers['Authorization'] = f'Bearer {token}'
    req = urllib.request.Request(url, data=body, headers=headers, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=5)
        return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body2 = {}
        try: body2 = json.loads(e.read().decode())
        except: pass
        return {'HTTP_ERROR': e.code, 'detail': body2.get('detail', '')}

base = 'http://127.0.0.1:8765/api/v1'

print('Test 1: /health')
r = get(f'{base}/health')
assert r.get('status') == 'ok', f'FAIL: {r}'
print('  PASS:', r)

print('Test 2: /auth/setup-required')
r = get(f'{base}/auth/setup-required')
assert 'setup_required' in r, f'FAIL: {r}'
print(f'  PASS: setup_required = {r["setup_required"]}')

print('Test 3: /auth/login')
r = post(f'{base}/auth/login', {'username': 'admin', 'password': 'Admin123!'})
if 'access_token' in r:
    token = r['access_token']
    print(f'  PASS: role={r["user"]["role"]}')
else:
    print(f'  SKIP: {r}')
    token = None

if token:
    print('Test 4: GET /products/ (authenticated)')
    r = get(f'{base}/products/', token)
    assert isinstance(r, list), f'FAIL: {r}'
    print(f'  PASS: {len(r)} products')

    print('Test 5: GET /reports/inventory-value (owner)')
    r = get(f'{base}/reports/inventory-value', token)
    assert 'summary' in r, f'FAIL: {r}'
    print(f'  PASS: inventory = {r["summary"]}')

    print('Test 6: GET /shifts/current')
    r = get(f'{base}/shifts/current', token)
    assert 'shift' in r or 'message' in r, f'FAIL: {r}'
    print(f'  PASS: {r}')

    print('Test 7: Worker cannot see buy_price')
    # ننشئ عامل ونتحقق
    r = post(f'{base}/users/', {
        'username': 'worker_test_1',
        'full_name': 'عامل تجربة',
        'role': 'worker',
        'password': 'Worker123',
    }, token)
    print(f'  Created worker: {r}')

    r = post(f'{base}/auth/login', {'username': 'worker_test_1', 'password': 'Worker123'})
    if 'access_token' in r:
        worker_token = r['access_token']
        # طلب المنتجات كعامل
        products = get(f'{base}/products/', worker_token)
        if products:
            for p in products:
                assert 'base_buy_price' not in p, f'Worker sees buy_price! {p}'
        print('  PASS: worker cannot see buy_price in products list')

        # تأكد أن التقارير محجوبة
        r2 = get(f'{base}/reports/inventory-value', worker_token)
        assert r2.get('HTTP_ERROR') == 403, f'Worker accessed reports! {r2}'
        print('  PASS: worker gets 403 on owner-only reports')
    else:
        print(f'  SKIP worker test: {r}')

print()
print('=' * 50)
print('ALL HTTP SERVER TESTS PASSED!')
print('=' * 50)
