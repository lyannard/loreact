"""Start an isolated native stack, test it through HTTP and tear it down."""

import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from smoke import smoke

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        proc = subprocess.Popen(
            [sys.executable, "scripts/local.py"],
            cwd=ROOT,
            env=dict(os.environ, LOREACT_TEST_STATE=tmp),
        )
        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise SystemExit("Local service startup failed")
                if all((Path(tmp) / role).exists() for role in ("worker", "scheduler")):
                    break
                time.sleep(0.15)
            else:
                raise SystemExit("Background services did not start")
            smoke()
            assert proc.poll() is None
        finally:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(proc.pid), "/T", "/F"], check=False
                )
            else:
                proc.terminate()
            proc.wait(timeout=30)
