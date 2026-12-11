"""Own a loopback-only test server; always stop only the process we started."""
from pathlib import Path
import os, subprocess, sys, time, urllib.request

root=Path(__file__).resolve().parents[1]
server=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.address','127.0.0.1','--server.port','8504','--server.headless','true'],cwd=root)
try:
    deadline=time.monotonic()+45
    while True:
        if server.poll() is not None:raise RuntimeError('Owned test server exited before readiness.')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8504/_stcore/health',timeout=1) as response:
                if response.status==200:break
        except OSError:
            if time.monotonic()>deadline:raise RuntimeError('Owned test server never became ready.')
            time.sleep(.25)
    subprocess.run(['node',str(root/'scripts/browser_check.cjs')],cwd=root,check=True)
finally:
    server.terminate()
    try:server.wait(timeout=10)
    except subprocess.TimeoutExpired:server.kill();server.wait()
