import subprocess
import re
import sys
import os

def update_env(public_url: str):
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if not os.path.exists(env_path):
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(f"DASHBOARD_PUBLIC_URL={public_url}\n")
        return

    with open(env_path, "r", encoding="utf-8") as f:
        content = f.read()

    if re.search(r"^DASHBOARD_PUBLIC_URL=.*$", content, flags=re.MULTILINE):
        new_content = re.sub(
            r"^DASHBOARD_PUBLIC_URL=.*$",
            f"DASHBOARD_PUBLIC_URL={public_url}",
            content,
            flags=re.MULTILINE,
        )
    else:
        new_content = content.rstrip() + f"\nDASHBOARD_PUBLIC_URL={public_url}\n"

    with open(env_path, "w", encoding="utf-8") as f:
        f.write(new_content)

def main():
    exe = os.path.join(os.path.dirname(__file__), "cloudflared.exe")
    if not os.path.exists(exe):
        exe = "cloudflared"

    cmd = [exe, "tunnel", "--protocol", "http2", "--edge-ip-version", "4", "--metrics", "127.0.0.1:20241", "--url", "http://127.0.0.1:8080"]
    print("=" * 65)
    print("  Đang khởi tạo Cloudflare Tunnel cho Web Dashboard (Port 8080)...")
    print("=" * 65)

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    url_found = False
    url = None
    try:
        for line in iter(proc.stdout.readline, ""):
            match = re.search(r"https://[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)+\.trycloudflare\.com", line)
            if match:
                url = match.group(0)
            if url and not url_found and "Registered tunnel connection" in line:
                url_found = True
                update_env(url)
                print("\n" + "=" * 65)
                print(f"🎉 TUNNEL ĐÃ SẴN SÀNG!")
                print(f"🔗 Public URL: {url}")
                print(f"✅ Đã tự động cập nhật DASHBOARD_PUBLIC_URL vào file .env!")
                print("💡 Bạn và bạn bè của bạn giờ đây có thể bấm /db trên Discord để vào Web!")
                print("=" * 65 + "\n")
                print("Cửa sổ này cần được duy trì khi bạn muốn bạn bè truy cập vào Web.")
                print("Nhấn Ctrl + C để dừng tunnel.\n")
            if not url_found:
                print(line.strip())
        if not url_found:
            raise SystemExit("Cloudflare chưa kết nối được. Kiểm tra log phía trên.")
    except KeyboardInterrupt:
        print("\nĐang đóng tunnel...")
    finally:
        proc.terminate()

if __name__ == "__main__":
    main()
