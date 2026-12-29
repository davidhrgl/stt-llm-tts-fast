import pytest

from app import voices


@pytest.fixture(autouse=True)
def voices_dir(monkeypatch, tmp_path):
    """Ninguna prueba ve ni toca las voces reales del usuario."""
    folder = tmp_path / "voices"
    monkeypatch.setattr(voices, "VOICES_DIR", folder)
    return folder
