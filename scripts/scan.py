"""Check tracked release inputs only. This is an additional guard, not a secret vault."""

import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
paths = (
    subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\x00")
)
invalid = []
for name in filter(None, paths):
    path = root / name
    if (
        set(path.relative_to(root).parts)
        & {".local", ".venv", ".vercel", "node_modules", "__pycache__"}
        or path.is_symlink()
        or path.suffix in {".db", ".sqlite", ".key", ".pem"}
        or path.name.startswith(".env")
        and path.name != ".env.example"
    ):
        invalid.append(name)
    elif re.search(
        rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|sb_secret_[a-zA-Z0-9_-]{16,}|sk-proj-[a-zA-Z0-9_-]{30,}",
        path.read_bytes(),
    ):
        invalid.append(name)
if invalid:
    raise SystemExit("Inspect restricted files: " + ", ".join(invalid))
print("Release input scan passed")
