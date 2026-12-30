"""Exercise the real Streamlit startup and local Metal inference path."""

from io import BytesIO
from unittest.mock import patch

import numpy as np
from mlx_audio.tts import utils
import soundfile as sf
from streamlit.testing.v1 import AppTest


def check_page(page):
    assert not page.exception, [item.message for item in page.exception]
    assert not page.error, [item.value for item in page.error]


if __name__ == "__main__":
    with patch.object(utils, "load_model", wraps=utils.load_model) as load:
        page = AppTest.from_file("app.py", default_timeout=180).run()
        check_page(page)
        assert load.call_count == 1
        next(b for b in page.button if b.label == "试听本句").click().run()
        check_page(page)
        assert load.call_count == 1
        (voice, text, speed), wav = page.session_state["preview"]
        assert voice == "Ming 3.0 · B 号"
        samples, rate = sf.read(BytesIO(wav))
        assert rate == 24000
        assert np.isfinite(samples).all() and np.max(np.abs(samples)) > 0.001
        print(f"{text} {len(samples) / rate:.2f}s at {rate} Hz")
