from flask import Flask, request, Response, jsonify
from curl_cffi import requests as cffi_requests
import json
import os
import time
import urllib.parse

app = Flask(__name__)
TARGET = 'https://api.kukufm.com'
SKIP = {'host', 'content-length', 'transfer-encoding', 'connection', 'accept-encoding'}
ADMIN_FILE = '/www/wwwroot/kuku.elitemods.in/admin_data.json'

# 🔑 Browser se access karne ke liye Secret Key
ADMIN_SECRET = "legend_admin_9988"

ADMIN_ACCESS = ''
ADMIN_REFRESH = ''
ADMIN_UUID = ''
ADMIN_USER = {}
ADMIN_PHONE = ''
ADMIN_CAPTURED_AT = 0

# 🛡️ SECRET USER-AGENT
SECRET_UA = "kukufm-android-ree" 

# 🎬 STEALTH MODE: Sirf Video Play hone pe hi Admin token jaayega
INJECT_PATHS = [
    'api/v2.3/channels/',                 # Episode list (Taaki lock hat jaye aur click kar sako)
    'api/v1.2/shows/next-episode-autoplay', # Video URL milne ke liye
    'generate-drm-token',                 # DRM license ke liye
    'utility/refresh-cloudfront-cookie'   # Video stream cookies ke liye
]

def load_state():
    global ADMIN_ACCESS, ADMIN_REFRESH, ADMIN_UUID, ADMIN_USER, ADMIN_PHONE, ADMIN_CAPTURED_AT
    try:
        if os.path.exists(ADMIN_FILE):
            with open(ADMIN_FILE, 'r') as f:
                s = json.load(f)
                ADMIN_ACCESS = s.get('access_token', '')
                ADMIN_REFRESH = s.get('refresh_token', '')
                ADMIN_UUID = s.get('uuid_token', '')
                ADMIN_USER = s.get('user', {})
                ADMIN_PHONE = s.get('phone', '')
                ADMIN_CAPTURED_AT = s.get('captured_at', 0)
                print(f'[LOAD] Admin Phone: {ADMIN_PHONE}, Token: {bool(ADMIN_ACCESS)}')
    except: pass

def save_state():
    try:
        with open(ADMIN_FILE, 'w') as f:
            json.dump({
                'access_token': ADMIN_ACCESS, 'refresh_token': ADMIN_REFRESH,
                'uuid_token': ADMIN_UUID, 'user': ADMIN_USER, 'phone': ADMIN_PHONE,
                'captured_at': ADMIN_CAPTURED_AT
            }, f, indent=2)
    except: pass

def patch_config(data):
    if not isinstance(data, dict): return data
    if 'config_data' in data and isinstance(data['config_data'], dict):
        cd = data['config_data']
        cd['show_language_change_icon'] = True
        if 'kukufm' in cd and isinstance(cd['kukufm'], dict):
            cd['kukufm']['is_international'] = False
    
    if 'free_trial_data' in data and isinstance(data['free_trial_data'], dict):
        ft = data['free_trial_data']
        ft['ft_enable'] = False
        ft['ft_enable_home'] = False
        ft['ft_enable_player_avenue'] = False
        ft['ft_enable_guilt_popup'] = False
        ft['ft_enable_show_page'] = False
    if 'gilt_data' in data: data['gilt_data'] = {}
    data['show_restore'] = False
    data['show_upgrade'] = False
    data['show_subscription'] = False
    return data

def build_headers():
    h = {}
    for key, value in request.headers:
        if key.lower() not in SKIP: h[key] = value
    h['Accept-Encoding'] = 'identity'
    if 'Host' not in h: h['Host'] = 'kukufm.com'
    return h

def forward(url, body=None, headers=None):
    return cffi_requests.request(request.method, url, headers=headers or build_headers(), data=body, timeout=20, impersonate="chrome120")

def raw_response(r):
    resp = Response(r.content, status=r.status_code)
    for key, value in r.headers.multi_items():
        if key.lower() in SKIP: continue
        resp.headers.add(key, value)
    return resp

# 🔄 ON-DEMAND SMART REFRESH LOGIC
def refresh_admin_token_if_needed():
    global ADMIN_ACCESS, ADMIN_REFRESH, ADMIN_CAPTURED_AT
    if not ADMIN_ACCESS or not ADMIN_REFRESH:
        return
        
    if time.time() - ADMIN_CAPTURED_AT > 3000:
        print("[REFRESH] Admin token is older than 50 mins. Refreshing silently...")
        try:
            body = urllib.parse.urlencode({
                'app_name': 'com.vlv.aravali.reels',
                'os_type': 'android',
                'app_build_number': '5080600',
                'installed_version': '5.8.6',
                'access_token': '',
                'refresh_token': ADMIN_REFRESH
            })
            
            r = cffi_requests.post(
                f'{TARGET}/api/v1.1/users/get-session-token/',
                headers={
                    'Host': 'kukufm.com',
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'User-Agent': SECRET_UA,
                    'client-country': 'IN',
                    'app-version': '5080600',
                    'package-name': 'com.vlv.aravali.reels',
                    'build-number': '5080600',
                    'install-source': 'google_play'
                },
                data=body,
                impersonate="chrome120",
                timeout=15
            )
            if r.status_code == 200:
                data = r.json()
                if data.get('access_token'):
                    ADMIN_ACCESS = data['access_token']
                    if data.get('refresh_token'):
                        ADMIN_REFRESH = data['refresh_token']
                    ADMIN_CAPTURED_AT = time.time()
                    save_state()
                    print("[REFRESH] Admin token refreshed successfully via get-session-token!")
                else:
                    print(f"[REFRESH] Failed! 200 OK but no access_token. Response: {r.text}")
            else:
                print(f"[REFRESH] Failed! Status: {r.status_code}, Response: {r.text}")
        except Exception as e:
            print(f"[REFRESH] Exception occurred: {e}")

@app.after_request
def cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, PATCH, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = '*'
    return response

@app.route('/admin/status')
def admin_status():
    return jsonify({'status': 'online', 'has_token': bool(ADMIN_ACCESS), 'admin_phone': ADMIN_PHONE})

@app.route('/admin/set-phone', methods=['GET', 'POST'])
def admin_set_phone():
    global ADMIN_PHONE, ADMIN_ACCESS, ADMIN_REFRESH, ADMIN_UUID, ADMIN_USER, ADMIN_CAPTURED_AT
    
    # Browser se aayega toh GET, API se aayega toh POST
    secret = request.args.get('secret') or (request.get_json(silent=True) or {}).get('secret')
    phone = request.args.get('phone') or (request.get_json(silent=True) or {}).get('phone')
    
    if secret != ADMIN_SECRET:
        return jsonify({'error': 'Unauthorized: Wrong Secret'}), 403
    if not phone:
        return jsonify({'error': 'Phone parameter is required'}), 400
        
    ADMIN_PHONE = str(phone).replace("+", "").replace(" ", "")
    
    # Naya number set karte hi purana token clear karo
    ADMIN_ACCESS = ADMIN_REFRESH = ADMIN_UUID = ''
    ADMIN_USER = {}
    ADMIN_CAPTURED_AT = 0
    save_state()
    print(f'[SET] Admin Phone Set to: {ADMIN_PHONE}. Old tokens cleared.')
    return jsonify({'success': True, 'message': f'Admin phone set to {ADMIN_PHONE}. Now login from APK to capture token.'})

@app.route('/admin/clear', methods=['GET', 'POST'])
def admin_clear():
    global ADMIN_ACCESS, ADMIN_REFRESH, ADMIN_UUID, ADMIN_USER, ADMIN_PHONE, ADMIN_CAPTURED_AT
    
    secret = request.args.get('secret') or (request.get_json(silent=True) or {}).get('secret')
    if secret != ADMIN_SECRET:
        return jsonify({'error': 'Unauthorized: Wrong Secret'}), 403
        
    ADMIN_ACCESS = ADMIN_REFRESH = ADMIN_UUID = ADMIN_PHONE = ''
    ADMIN_USER = {}
    ADMIN_CAPTURED_AT = 0
    if os.path.exists(ADMIN_FILE): os.remove(ADMIN_FILE)
    print('[CLEAR] Admin Data Fully Cleared.')
    return jsonify({'success': True, 'message': 'Admin data cleared successfully.'})

@app.route('/api/v1.1/users/get-session-token/', methods=['POST', 'OPTIONS'])
def get_session_token():
    global ADMIN_ACCESS, ADMIN_REFRESH, ADMIN_UUID, ADMIN_USER, ADMIN_PHONE, ADMIN_CAPTURED_AT
    if request.method == 'OPTIONS': return jsonify({})
    
    r = forward(f'{TARGET}/api/v1.1/users/get-session-token/', body=request.get_data())
    if r.status_code == 200:
        try:
            data = r.json()
            user_phone = data.get('user', {}).get('phone', '')
            
            if user_phone and ADMIN_PHONE:
                admin_digits = ''.join(filter(str.isdigit, ADMIN_PHONE))[-10:]
                user_digits = ''.join(filter(str.isdigit, user_phone))[-10:]
                
                if admin_digits == user_digits:
                    ADMIN_ACCESS = data.get('access_token', '')
                    ADMIN_REFRESH = data.get('refresh_token', '')
                    ADMIN_UUID = data.get('uuid_token', '')
                    ADMIN_USER = data.get('user', {})
                    ADMIN_CAPTURED_AT = time.time()
                    save_state()
                    print(f'[CAPTURE] Admin Token Saved! Phone: {user_phone}')
                else:
                    print(f'[SESSION] User logged in: {user_phone} (Not Admin)')
        except: pass
    return raw_response(r)

@app.route('/', defaults={'path': ''}, methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
@app.route('/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
def proxy(path):
    if request.method == 'OPTIONS': return Response('{}', content_type='application/json')
    
    # 🛡️ 1. USER-AGENT SIGNATURE CHECK
    req_ua = request.headers.get('User-Agent', '')
    if SECRET_UA not in req_ua:
        return jsonify({'success': False, 'error': 'Signature Error', 'message': 'Unauthorized Client'}), 403

    # 2. Instantly satisfy analytics & 404 events
    if path.startswith('events') or any(x in path for x in ['record-episode-events', 'record-page-events', 'analytics/events', 'users/me/history', 'register-fcm', 'firebase', 'fcm']):
        if request.method == 'POST': return jsonify({'success': True})
        return jsonify({'success': True, 'data': {'items': [], 'total_count': 0, 'page': 1}})

    url = f'{TARGET}/{path}'
    if request.query_string: url += f'?{request.query_string.decode()}'
    body = request.get_data() if request.method != 'GET' else None
    
    # 3. Block Payments
    if any(x in path for x in ['payments/', 'subscription/']):
        return jsonify({'success': False, 'error': 'Already premium'}), 403
    if 'payment-metadata' in path:
        return jsonify({'success': True, 'data': {'is_premium': True, 'subscription_status': 'active', 'expiry': '2099-12-31T23:59:59Z', 'plan_name': 'Lifetime'}})

    # 4. Config Patching
    if 'config' in path:
        try:
            r = forward(url, body=body)
            if r.status_code == 200 and 'json' in r.headers.get('Content-Type', ''):
                try: return jsonify(patch_config(r.json()))
                except: pass
            return raw_response(r)
        except: return jsonify({'error': 'Proxy Error'}), 502

    # 👤 5. PROFILE & LIBRARY PASS-THROUGH (NO INJECTION)
    if any(x in path for x in ['users/me', 'library/items', 'recent-listens', 'listening-history']):
        try:
            r = forward(url, body=body, headers=build_headers())
            return raw_response(r)
        except: return jsonify({'error': 'Proxy Error'}), 502

    # 🥷 6. Inject Admin Token ONLY for Episode Playback APIs (Stealth Mode)
    headers = build_headers()
    if ADMIN_ACCESS and any(p in path for p in INJECT_PATHS):
        refresh_admin_token_if_needed()
        
        headers['Authorization'] = f'jwt {ADMIN_ACCESS}'
        if 'X-Session' in headers or 'x-session' in headers:
            headers['X-Session'] = f'Bearer {ADMIN_ACCESS}'
        print(f"🥷 [ADMIN INJECTED] /{path}")

    # 7. Forward to KukuFM
    try:
        r = forward(url, body=body, headers=headers)
        return raw_response(r)
    except:
        return jsonify({'error': 'Proxy Error'}), 502

if __name__ == '__main__':
    load_state()
    app.run(host='127.0.0.1', port=3020)
