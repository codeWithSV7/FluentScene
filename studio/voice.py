"""Optional local dictation. Decode at most 90 seconds. No recording is saved."""

import io
from threading import Lock
from django.conf import settings

_lock = Lock()
_model = None


def recognize(upload):
    global _model
    import av
    import numpy as np
    from faster_whisper import WhisperModel

    samples = []
    count = 0
    with av.open(
        io.BytesIO(upload.read()), format="webm", options={"protocol_whitelist": "pipe"}
    ) as source:
        if not source.streams.audio:
            raise ValueError("Missing audio")
        convert = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in source.decode(audio=0):
            for converted in convert.resample(frame):
                count += converted.samples
                if count > 16000 * 90:
                    raise ValueError("Recording too long")
                samples.append(converted.to_ndarray().reshape(-1))
    if not samples:
        return ""
    signal = np.concatenate(samples).astype("float32") / 32768.0
    with _lock:
        if _model is None:
            _model = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")
        segments, _ = _model.transcribe(signal, language="en", beam_size=3, vad_filter=True)
        return " ".join(s.text.strip() for s in segments).strip()
