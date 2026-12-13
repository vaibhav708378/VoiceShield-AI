import json
import sys
from pathlib import Path

if __package__:
    from .audio_analysis import MAX_AUDIO_BYTES, analyze_audio_bytes
else:
    from audio_analysis import MAX_AUDIO_BYTES, analyze_audio_bytes


def predict_audio(audio_path: str) -> bool:
    path = Path(audio_path)
    if not path.is_file():
        print(f"ERROR: Audio file not found: {path}", file=sys.stderr)
        return False

    try:
        file_size = path.stat().st_size
    except OSError as exc:
        print(
            f"Unable to inspect audio file ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return False
    if file_size > MAX_AUDIO_BYTES:
        print(
            f"ERROR: Audio files must not exceed "
            f"{MAX_AUDIO_BYTES // (1024 * 1024)} MiB.",
            file=sys.stderr,
        )
        return False

    try:
        audio_data = path.read_bytes()
    except OSError as exc:
        print(
            f"Unable to read audio file ({type(exc).__name__}).",
            file=sys.stderr,
        )
        return False

    try:
        result = analyze_audio_bytes(audio_data)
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
