"""Generates short audio previews for all 4 built-in Kokoro-82M Hindi voices
so you can pick the most engaging narrator (₹0, Apache 2.0, local CPU).
"""
from pathlib import Path
import sys
import soundfile as sf
from kokoro_onnx import Kokoro

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
OUT = ROOT / "output"
OUT.mkdir(parents=True, exist_ok=True)

SAMPLE_TEXT = "आपकी आवाज़ के सिर्फ 3 सेकंड के क्लिप से नकली इमरजेंसी कॉल बनाई जा सकती है! तुरंत कॉल काटें और नंबर खुद मिलाएं।"
VOICES = ["hf_alpha", "hf_beta", "hm_omega", "hm_psi"]


def main() -> None:
    model_path = MODELS / "kokoro-v1.0.onnx"
    voices_path = MODELS / "voices-v1.0.bin"
    if not (model_path.exists() and voices_path.exists()):
        print("Missing Kokoro models in ./models/. Run scripts/setup_kokoro.py first.")
        sys.exit(1)

    kokoro = Kokoro(str(model_path), str(voices_path))
    for v in VOICES:
        samples, sr = kokoro.create(SAMPLE_TEXT, voice=v, speed=1.12, lang="hi")
        dest = OUT / f"voice_preview_{v}.wav"
        sf.write(str(dest), samples, sr)
        print(f"[SAVED] {dest}")


if __name__ == "__main__":
    main()
