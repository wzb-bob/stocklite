"""Extract tunnel URLs from logs and push to GitHub for redirect update."""
import re
import subprocess
import sys
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_all_urls():
    """Extract all tunnel URLs from all tunnel logs."""
    urls = []
    for log_name in ["tunnel.log", "tunnel2.log"]:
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

def main():
    urls = get_all_urls()

    if not urls:
        # Keep existing URL if nothing found
        url_path = os.path.join(BASE_DIR, "tunnel_url.txt")
        try:
            with open(url_path, "r") as f:
                existing = f.read().strip()
            if existing:
                print(f"Using existing URLs:\n{existing}")
                return True
        except FileNotFoundError:
            pass
        print("No URLs found")
        return False

    # Save URLs (one per line)
    url_content = "\n".join(urls)
    url_path = os.path.join(BASE_DIR, "tunnel_url.txt")

    # Check if changed
    try:
        with open(url_path, "r") as f:
            old = f.read().strip()
        if old == url_content:
            print(f"URLs unchanged: {urls[0]}")
            return True
    except FileNotFoundError:
        pass

    with open(url_path, "w") as f:
        f.write(url_content)
    print(f"URLs:\n{url_content}")

    # Commit and push
    subprocess.run(["git", "-C", BASE_DIR, "add", "tunnel_url.txt"], capture_output=True)
    result = subprocess.run(
        ["git", "-C", BASE_DIR, "commit", "-m", f"Update tunnel URLs: {len(urls)} active"],
        capture_output=True
    )
    result = subprocess.run(
        ["git", "-C", BASE_DIR, "push", "origin", "master"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print("Pushed to GitHub")
        return True
    else:
        print(f"Push failed: {result.stderr}")
        return False

if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
