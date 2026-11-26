"""Recompute the two archived rotation certificates with stock Python."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


STUDIES = Path(__file__).resolve().parent


def verify_bfv():
    source = STUDIES / "bfv-stencil"
    expected = json.loads((source / "certificate.json").read_text())
    # The release script writes its certificate alongside the script.
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory)
        script = scratch / "verify.py"
        shutil.copyfile(source / "verify.py", script)
        subprocess.run([sys.executable, "-I", str(script)], check=True)
        actual = json.loads((scratch / "certificate.json").read_text())
    if actual != expected:
        raise ValueError("BFV replay differs from the published certificate")


def verify_resnet():
    source = STUDIES / "resnet20-stage"
    expected = json.loads((source / "certificates.json").read_text())
    process = subprocess.run(
        [sys.executable, "-I", str(source / "check.py")],
        check=True, capture_output=True, text=True,
    )
    if json.loads(process.stdout) != expected:
        raise ValueError("ResNet20 replay differs from the published certificates")
    subprocess.run([sys.executable, "-I", str(source / "cuts.py")], check=True)


if __name__ == "__main__":
    verify_bfv()
    verify_resnet()
    print("Both studies reproduced their published certificates.")
