"""Tunnel watchdog: dual-tunnel health check + auto-restart + redirect update."""
import subprocess
import time
import sys
import os
import re
import urllib.request
import urllib.error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILES = ["tunnel.log", "tunnel2.log"]
SSH_PATH = r"C:\Windows\System32\OpenSSH\ssh.exe"

def get_all_urls():
    """Get all active tunnel URLs from logs."""
    urls = []
    for log_name in LOG_FILES:
        log_path = os.path.join(BASE_DIR, log_name)
        try:
            with open(log_path, "r") as f:
                log = f.read()
            m = re.search(r'https://[a-z0-9]+\.lhr\.life', log)
            if m:
                urls.append(m.group(0))
        except FileNotFoundError:
            pass
    return urls


def check_url(url, timeout=8):
    """Check if a URL is responsive."""
    try:
        req = urllib.request.Request(url + "/_stcore/health")
        urllib.request.urlopen(req, timeout=timeout)
        return True
    except Exception:
        return False


def count_alive_tunnels():
    """Count how many tunnel URLs are alive."""
    urls = get_all_urls()
    alive = 0
    for url in urls:
        if check_url(url):
            alive += 1
    return alive


def start_tunnel(log_name):
    """Start a single SSH tunnel."""
    log_path = os.path.join(BASE_DIR, log_name)
    try:
        subprocess.Popen(
            [SSH_PATH, "-o", "StrictHostKeyChecking=no",
             "-o", "ServerAliveInterval=5",
             "-o", "ServerAliveCountMax=3",
             "-o", "TCPKeepAlive=yes",
             "-o", "ExitOnForwardFailure=yes",
             "-R", "80:localhost:8501", "nokey@localhost.run"],
            stdout=open(log_path, "w"), stderr=subprocess.STDOUT
        )
        return True
    except Exception:
        return False


def restart_all_tunnels():
    """Kill all SSH and restart both tunnels."""
    subprocess.run(["taskkill", "/F", "/IM", "ssh.exe"],
                   capture_output=True, shell=True)
    time.sleep(2)

    start_tunnel("tunnel.log")
    time.sleep(2)
    start_tunnel("tunnel2.log")
    time.sleep(6)

    urls = get_all_urls()
    print(f"Tunnels restarted: {len(urls)} URLs")
    for u in urls:
        print(f"  {u}")
    return urls


def update_redirect():
    """Push current URLs to GitHub."""
    subprocess.run([sys.executable,
                    os.path.join(BASE_DIR, "update_redirect.py")],
                   capture_output=True, timeout=30)


def main():
    print("StockLite dual-tunnel watchdog started")
    fail_streak = 0

    while True:
        time.sleep(30)  # Check every 30 seconds

        # Check streamlit
        try:
            req = urllib.request.Request("http://localhost:8501/_stcore/health")
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            print("[WARN] Streamlit down, restarting...")
            subprocess.Popen(
                [r"C:\Users\wangzibo\AppData\Local\Programs\Python\Python312\Scripts\streamlit.exe",
                 "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"],
                cwd=BASE_DIR
            )
            time.sleep(10)
            continue

        # Check tunnels
        alive = count_alive_tunnels()
        total_urls = len(get_all_urls())

        if alive == 0:
            fail_streak += 1
            print(f"[WARN] All tunnels down (streak: {fail_streak})")
            if fail_streak >= 2:  # Restart after 2 consecutive failures
                print("[ACTION] Restarting all tunnels...")
                restart_all_tunnels()
                update_redirect()
                fail_streak = 0
        elif alive < 2 and total_urls >= 2:
            fail_streak += 1
            print(f"[WARN] Only {alive}/2 tunnels alive (streak: {fail_streak})")
            if fail_streak >= 3:
                restart_all_tunnels()
                update_redirect()
                fail_streak = 0
        else:
            if fail_streak > 0:
                print(f"[OK] Tunnels healthy ({alive}/2)")
            fail_streak = 0


if __name__ == "__main__":
    main()
