"""Download a model file at start-up when it is not already in models/.

Used when the .pt files are awkward to upload (for example to a Hugging Face Space). Standard library only.
Set MODEL_A_URL / MODEL_B_URL (and optionally MODEL_A_SHA256 / MODEL_B_SHA256 to verify the download).
"""
import hashlib
import shutil
import urllib.request
from pathlib import Path


def ensure_file(path, url: str = "", sha256: str = "") -> Path:
    path = Path(path)
    if path.exists() and path.stat().st_size > 0:
        return path
    if not url:
        raise FileNotFoundError(
            f"Model file not found: {path}. Put it in backend/models/ or set the download address "
            "(MODEL_A_URL / MODEL_B_URL)."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "drishtiscreen/0.2"})
    with urllib.request.urlopen(request, timeout=120) as response, open(tmp, "wb") as out:
        shutil.copyfileobj(response, out)
    if sha256:
        digest = hashlib.sha256(tmp.read_bytes()).hexdigest()
        if digest.lower() != sha256.strip().lower():
            tmp.unlink()
            raise ValueError(f"Checksum mismatch for {path.name}: the downloaded file is not the expected model.")
    tmp.replace(path)
    return path
