import json
import sys
from pathlib import Path

if __package__:
    from .audio_analysis import analyze_audio_bytes
else:
    from audio_analysis import analyze_audio_bytes


def predict_audio(audio_path: str) -> bool:
    path = Path(audio_path)
    if not path.is_file():
        print(f"ERROR: Audio file not found: {path}", file=sys.stderr)
        return False

    try:
        result = analyze_audio_bytes(path.read_bytes())
    except Exception as exc:
        print(
            f"Model loading or inference failed: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return False

    print(json.dumps(result, indent=2))
    return True


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print('Usage: python predict.py "D:\\path\\to\\audio.wav"', file=sys.stderr)
        raise SystemExit(1)

    if not predict_audio(sys.argv[1]):
        raise SystemExit(1)
