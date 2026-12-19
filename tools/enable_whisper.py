"""Download the optional English model before updating the local .env."""

from pathlib import Path
import re
from faster_whisper import WhisperModel

if __name__ == "__main__":
    config = Path(__file__).resolve().parents[1] / ".env"
    existing = config.read_text(encoding="utf-8") if config.exists() else ""
    active = re.compile(r"^\s*WHISPER_MODEL\s*=\s*(.*)$", re.M)
    existing_model = next(
        (
            line.split("=", 1)[1].strip().strip("\"'")
            for line in existing.splitlines()
            if active.match(line)
        ),
        "",
    )
    model = existing_model or "base.en"
    WhisperModel(model, device="cpu", compute_type="int8")
    if not existing_model:
        lines = [line for line in existing.splitlines() if not active.match(line)]
        config.write_text("\n".join([*lines, "WHISPER_MODEL=" + model, ""]), encoding="utf-8")
    print("Ready for local dictation with", model)
