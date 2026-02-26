import os
import datetime
import hashlib

def get_passcode():
    secret = os.environ.get("ADMIN_SECRET")
    if not secret:
        print("錯誤: 找不到 ADMIN_SECRET 環境變數，請先設定。")
        print("例如: export ADMIN_SECRET='your_secret' (Linux/Mac)")
        print("或者: $env:ADMIN_SECRET='your_secret' (Windows PowerShell)")
        return

    today = datetime.datetime.now()
    date_str = today.strftime("%Y-%m-%d")
    raw = f"{secret}_{date_str}"
    
    h = hashlib.sha256(raw.encode()).hexdigest()
    num = int(h, 16)
    code = f"{num % 100000000:08d}"
    
    print("-" * 30)
    print(f"📅 日期: {date_str}")
    print(f"🔐 密碼: {code}")
    print("-" * 30)

if __name__ == "__main__":
    get_passcode()
