"""Start one local bot and its web tunnel from a single Windows window."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

from dotenv import load_dotenv

if os.name == "nt":
    import msvcrt
else:
    import fcntl

ROOT = Path(__file__).resolve().parent
METRICS = 20241


def listening(port):
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=.3):
                return True
        except OSError:
            pass
    return False


def tunnel_url(metrics_port=METRICS):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{metrics_port}/ready", timeout=1) as response:
            if response.status != 200:
                return None
        with urllib.request.urlopen(f"http://127.0.0.1:{metrics_port}/metrics", timeout=1) as response:
            metrics = response.read(1_000_000).decode("utf-8", "replace")
        match = re.search(r'userHostname="(https://[a-zA-Z0-9-]+\.trycloudflare\.com)"', metrics)
        return match[1] if match else None
    except OSError:
        return None


def main():
    load_dotenv(ROOT / ".env")
    port = int(os.getenv("DASHBOARD_PORT", "8080"))
    auto_tunnel = os.getenv("DASHBOARD_AUTO_TUNNEL", "1" if os.name == "nt" else "0") == "1"
    with (ROOT / "launcher.lock.log").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("Bộ khởi động đang chạy. Hãy dùng cửa sổ đã mở.")
            return 1
        if listening(port):
            print(f"Cổng {port} đang được sử dụng. Hãy dừng bot cũ rồi bấm đúp lại; không mở thêm bản thứ hai.")
            return 1
        metrics_port = METRICS
        public = tunnel_url(metrics_port) if auto_tunnel else None
        if auto_tunnel and not public and listening(METRICS):
            metrics_port = next((p for p in range(METRICS+1,METRICS+20) if not listening(p)), None)
            if metrics_port is None:
                print("Không còn cổng metrics trống. Bot vẫn chạy nội bộ.")
                auto_tunnel = False
            else:
                print(f"Tunnel cũ chưa sẵn sàng. Dùng cổng metrics {metrics_port} cho tunnel mới.")
        bundled = ROOT / "cloudflared.exe"
        executable = str(bundled) if bundled.is_file() else shutil.which("cloudflared")
        if auto_tunnel and not public and not executable:
            print("Không tìm thấy cloudflared. Bot và web nội bộ vẫn sẽ chạy.")
            auto_tunnel = False
        owned = []
        try:
            env = os.environ.copy()
            if auto_tunnel:
                env["DASHBOARD_TUNNEL_METRICS_PORT"] = str(metrics_port)
            bot = subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(ROOT / "main.py"), "--bot-worker"], cwd=ROOT, env=env)
            owned.append(bot)
            deadline = time.monotonic() + 60
            while not listening(port):
                if bot.poll() is not None or time.monotonic() >= deadline:
                    print(f"Dashboard chưa mở được cổng {port}. Xem log bot phía trên.")
                    return 1
                time.sleep(.4)
            if auto_tunnel and not public:
                tunnel = subprocess.Popen(
                    [
                        executable,
                        "tunnel",
                        "--protocol",
                        "http2",
                        "--edge-ip-version",
                        "4",
                        "--metrics",
                        f"127.0.0.1:{metrics_port}",
                        "--url",
                        f"http://127.0.0.1:{port}",
                    ],
                    cwd=ROOT,
                )
                owned.append(tunnel)
                deadline = time.monotonic() + 60
                while not (public := tunnel_url(metrics_port)):
                    if tunnel.poll() is not None or bot.poll() is not None or time.monotonic() >= deadline:
                        print("Chưa lấy được địa chỉ Cloudflare. Bot và web nội bộ vẫn chạy nếu bot chưa thoát.")
                        if tunnel.poll() is None:
                            tunnel.terminate()
                        break
                    time.sleep(.5)
            if public:
                print(f"Web: {public}\nTrong Discord, bấm Mở web cá nhân.")
            else:
                print(f"Web nội bộ: http://127.0.0.1:{port}")
            while bot.poll() is None:
                time.sleep(1)
            return bot.returncode
        except KeyboardInterrupt:
            return 0
        finally:
            for process in reversed(owned):
                if process.poll() is None:
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
