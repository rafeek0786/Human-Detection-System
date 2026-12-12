"""Own the local API+React test server and close only that process afterward."""
from pathlib import Path
import os,socket,subprocess,sys,time,urllib.request

ROOT=Path(__file__).resolve().parents[1]
with socket.socket() as probe:
    try:probe.bind(('127.0.0.1',8604))
    except OSError:raise SystemExit('Port8604 is already in use. Do not start a duplicate server; stop your existing Human Detection System app or choose a separate test time.')
server=subprocess.Popen([sys.executable,str(ROOT/'scripts/start.py'),'--no-browser','--port','8604'],cwd=ROOT)
try:
    deadline=time.monotonic()+45
    while True:
        if server.poll() is not None:raise RuntimeError('Owned premium test server exited before readiness.')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8604/api/health',timeout=1) as result:
                if result.status==200:break
        except OSError:
            if time.monotonic()>deadline:raise RuntimeError('Owned premium server readiness timed out.')
            time.sleep(.25)
    subprocess.run(['node',str(ROOT/'scripts/browser_premium.cjs')],cwd=ROOT,check=True)
finally:
    server.terminate()
    try:server.wait(timeout=10)
    except subprocess.TimeoutExpired:server.kill();server.wait()
