"""Run an isolated ClamAV protocol check against one harmless local signature."""
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.source_worker import parse, scan


def main():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    settings = SimpleNamespace(app_env="production", clamd_host="127.0.0.1", clamd_port=port)
    marker = b"LoreactHarmlessScannerFixture"
    clean = b"SKU,Name\n0001,Hex bolt\n"
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "fixture.ndb").write_text(f"LoreactFixture:0:*:{marker.hex()}\n")
        conf = root / "clamd.conf"
        conf.write_text(f"Foreground yes\nTCPAddr 127.0.0.1\nTCPSocket {port}\nDatabaseDirectory {root}\n")
        daemon = subprocess.Popen(["/usr/sbin/clamd", "--config-file=" + str(conf)])
        try:
            for _ in range(100):
                if daemon.poll() is not None:
                    raise RuntimeError("ClamAV stopped during startup")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            assert scan(clean, settings)[0]
            assert not scan(clean + b"0002," + marker + b"\n", settings)[0]
            assert parse(clean, "csv", ",", True)["sheets"][0]["rows"][0]["values"][0] == "0001"
            print("PASS ClamAV INSTREAM clean and detection paths with a synthetic signature")
        finally:
            daemon.terminate()
            daemon.wait(timeout=20)


if __name__ == "__main__":
    main()
