import sys
import re
import json
from datetime import datetime, timezone
from curl_cffi import requests

def get_tiktok_info(username_or_url):
    """
    Lấy thông tin profile TikTok không dùng proxy.
    Sử dụng curl_cffi để giả lập trình duyệt (bypass Cloudflare/TLS fingerprint).
    """
    # Xử lý input để lấy username
    username = username_or_url.strip()
    if 'tiktok.com/@' in username:
        username = username.split('tiktok.com/@')[1].split('?')[0].split('/')[0]
    elif username.startswith('@'):
        username = username[1:]
    
    username = username.split('?')[0].strip('/')
    
    url = f"https://www.tiktok.com/@{username}"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Referer": "https://www.google.com/",
    }

    try:
        # Sử dụng impersonate="chrome110" để vượt qua Cloudflare mà không cần proxy
        response = requests.get(url, headers=headers, impersonate="chrome110", timeout=15)
        
        if response.status_code == 404:
            return {"error": "Người dùng không tồn tại (404 Not Found)."}
        if response.status_code != 200:
            return {"error": f"Lỗi truy cập TikTok (Status {response.status_code})."}

        # Trích xuất dữ liệu JSON từ tag script __UNIVERSAL_DATA_FOR_REHYDRATION__
        pattern = r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>'
        match = re.search(pattern, response.text)
        
        if not match:
            return {"error": "Không tìm thấy dữ liệu profile. Có thể cấu trúc trang đã thay đổi."}

        raw_data = json.loads(match.group(1))
        
        # Dữ liệu thường nằm trong __DEFAULT_SCOPE__ -> webapp.user-detail
        default_scope = raw_data.get('__DEFAULT_SCOPE__', {})
        user_detail = default_scope.get('webapp.user-detail', {})
        
        if not user_detail or 'userInfo' not in user_detail:
             # Thử cấu trúc thay thế nếu có
             user_detail = default_scope.get('webapp.user-profile', {})
        
        if not user_detail or 'userInfo' not in user_detail:
            if "Something went wrong" in response.text:
                return {"error": "TikTok đang chặn truy cập hoặc captcha hiện ra."}
            return {"error": "Không tìm thấy thông tin chi tiết. Tài khoản có thể riêng tư hoặc bị hạn chế."}

        info = user_detail.get('userInfo', {})
        user_data = info.get('user', {})
        stats_data = info.get('stats', {})

        # Trích xuất các trường thông tin quan trọng
        uid = user_data.get('id', '0')
        unique_id = user_data.get('uniqueId', username)
        nickname = user_data.get('nickname', '')
        signature = user_data.get('signature', '')
        region = user_data.get('region', 'N/A')
        verified = user_data.get('verified', False)
        private = user_data.get('privateAccount', False)
        
        # Thử lấy createTime trực tiếp từ JSON, nếu không có thì shift UID
        create_time_ts = user_data.get('createTime', 0)
        if not create_time_ts or create_time_ts == 0:
            try:
                ts = int(uid) >> 32
                if 1_000_000_000 < ts < 2_000_000_000:
                    create_time_ts = ts
            except:
                pass
        
        create_time_str = "N/A"
        if create_time_ts > 0:
            create_time_str = datetime.fromtimestamp(create_time_ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            
        return {
            "success": True,
            "id": uid,
            "username": unique_id,
            "nickname": nickname,
            "bio": signature,
            "region": region,
            "verified": verified,
            "private": private,
            "creation_date": create_time_str,
            "followers": stats_data.get('followerCount', 0),
            "following": stats_data.get('followingCount', 0),
            "likes": abs(stats_data.get('heartCount', 0)), # Dùng abs để tránh số âm lạ
            "videos": stats_data.get('videoCount', 0),
            "avatar": user_data.get('avatarLarger', ''),
            "sec_uid": user_data.get('secUid', '')
        }

    except Exception as e:
        return {"error": f"Lỗi hệ thống: {str(e)}"}

def print_pretty(data):
    if "error" in data:
        print(f"\n❌ LỖI: {data['error']}")
        return

    print("\n" + "🚀" + "="*50)
    print(f" 📱 TIKTOK PROFILE: @{data['username']}")
    print("="*52)
    print(f" 🆔 UID         : {data['id']}")
    print(f" 👤 Biệt danh    : {data['nickname']}")
    print(f" 💎 Xác minh    : {'✅ Đã xác minh' if data['verified'] else '❌ Chưa xác minh'}")
    print(f" 🔒 Riêng tư    : {'🔒 Có' if data['private'] else '🔓 Không'}")
    print(f" 🌍 Quốc gia    : {data['region']}")
    print(f" 📅 Ngày tạo    : {data['creation_date']}")
    print(f" 📝 Tiểu sử     : {data['bio']}")
    print("-" * 52)
    print(f" 👥 Follower    : {data['followers']:,}")
    print(f" 📈 Following   : {data['following']:,}")
    print(f" ❤️ Tổng Like   : {data['likes']:,}")
    print(f" 🎬 Số Video    : {data['videos']:,}")
    print("=" * 52 + "\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\nHướng dẫn: ./.venv/bin/python tiktokinfo.py <username_hoặc_url>")
        print("Ví dụ: ./.venv/bin/python tiktokinfo.py khaby.lame\n")
    else:
        target = sys.argv[1]
        print(f"\n🔍 Đang quét dữ liệu TikTok cho: {target}...")
        result = get_tiktok_info(target)
        print_pretty(result)
