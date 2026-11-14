import subprocess, time, urllib.request, sys
proc = subprocess.Popen([".\\.venv\\Scripts\\uvicorn.exe", "main:app", "--port", "8000"], cwd="D:\\jude\\codex\\nseapp")
time.sleep(3)
try:
    r = urllib.request.urlopen("http://127.0.0.1:8000/")
    print(f"Status: {r.status}")
    print(r.read().decode()[:100])
except Exception as e:
    print(f"Error: {e}")
    proc.terminate()