"""One-time zero-cost downloader for local Apache-2.0 Kokoro-82M ONNX voiceover files.
Saves kokoro-v1.0.onnx and voices-v1.0.bin into ./models/ (safe for commercial YouTube monetization).
"""
from pathlib import Path
import sys
import requests

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 1_000_000:
        print(f"[SKIP] {dest.name} already exists ({dest.stat().st_size // 1_000_000} MB).")
        return
    print(f"[DOWNLOADING] {dest.name} ...")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with dest.open("wb") as fh:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    fh.write(chunk)
    print(f"[OK] Saved {dest.name} ({dest.stat().st_size // 1_000_000} MB).")


def main() -> None:
    try:
        for name, url in FILES.items():
            download(url, MODELS_DIR / name)
        print("\nKokoro-82M Apache-2.0 models ready in ./models/")
        print("Next step: python scripts/run_cycle.py")
    except Exception as exc:
        print(f"ERROR downloading Kokoro models: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
