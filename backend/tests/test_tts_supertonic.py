import numpy as np

from app.tts_supertonic import float_to_pcm16


def test_float_to_pcm16_flattens_and_clips():
    pcm = np.frombuffer(float_to_pcm16(np.array([[0.0, 0.5, 2.0, -2.0]])), dtype=np.int16)
    assert pcm.tolist() == [0, 16383, 32767, -32767]
