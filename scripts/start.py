"""Serve the verified React build and existing ML adapter on loopback only."""
from pathlib import Path
import argparse,importlib.util,sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
parser=argparse.ArgumentParser(description='Start Human Detection System locally; no LAN listener or background service.')
parser.add_argument('--port',type=int,default=8604)
args=parser.parse_args()
if not 1024<=args.port<=65535:parser.error('Choose a port from1024–65535.')
if not (ROOT/'frontend/dist/index.html').is_file():raise SystemExit('React build missing. Run scripts/install.py --dev, or npm ci && npm run build inside frontend.')
if importlib.util.find_spec('fastapi') is None or importlib.util.find_spec('uvicorn') is None:raise SystemExit('API dependencies missing. Run scripts/install.py --dev in the supported isolated environment.')
import uvicorn
uvicorn.run('detection.api:app',host='127.0.0.1',port=args.port,proxy_headers=False,log_level='warning',access_log=False)
