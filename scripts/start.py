"""Start the existing application on loopback and open the Windows default browser."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from local_launcher import main

if __name__ == "__main__":
    raise SystemExit(main(ROOT, "detection.api:app", 8604))
