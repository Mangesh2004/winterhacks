"""Build the Lambda code folder (backend/build/lambda) used by the CDK stack.

    python scripts/build_lambda.py          (from backend/, any OS)

Installs Linux x86_64 wheels for Python 3.12 so it works from Windows too,
then copies the notice_map and handlers packages next to them. boto3 comes with
the Lambda runtime and is not bundled.
"""

import shutil
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
OUT = BACKEND / "build" / "lambda"
DEPS = ["pydantic>=2.7", "networkx>=3.3", "rapidfuzz>=3.9", "pymupdf>=1.24"]


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    if shutil.which("uv"):
        cmd = ["uv", "pip", "install", "--quiet", "--target", str(OUT)]
        cmd += ["--python-platform", "x86_64-manylinux2014", "--python-version", "3.12"]
        cmd += ["--only-binary", ":all:"]
    else:
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(OUT)]
        cmd += ["--platform", "manylinux2014_x86_64", "--python-version", "3.12"]
        cmd += ["--implementation", "cp", "--only-binary=:all:"]
    subprocess.run([*cmd, *DEPS], check=True)
    for pkg in ("notice_map", "handlers"):
        shutil.copytree(
            BACKEND / pkg, OUT / pkg, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"Lambda code in {OUT} ({size:.0f} MB unzipped; limit 250 MB)")


if __name__ == "__main__":
    main()
