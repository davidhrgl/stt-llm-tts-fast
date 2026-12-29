import hashlib
import io
import tarfile

import pytest

from scripts import download_models
from scripts.download_models import MODELS, catalog_entry, extract_verified, parse_choice


@pytest.fixture
def archive(tmp_path):
    path = tmp_path / "modelo.tar.bz2"
    with tarfile.open(path, "w:bz2") as tar:
        for name in ("m/encoder.onnx", "m/tokens.txt", "m/otro.txt"):
            info = tarfile.TarInfo(name)
            info.size = 4
            tar.addfile(info, io.BytesIO(b"dato"))
    return path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_extracts_only_expected_files(archive, tmp_path):
    target = tmp_path / "out" / "rev"
    extract_verified(archive, sha256(archive), ("encoder.onnx", "tokens.txt"), target)
    assert {p.name for p in target.iterdir()} == {"encoder.onnx", "tokens.txt"}
    assert list(target.parent.iterdir()) == [target]


def test_rejects_wrong_sha256_without_extracting(archive, tmp_path):
    target = tmp_path / "out" / "rev"
    with pytest.raises(SystemExit, match="SHA-256"):
        extract_verified(archive, "0" * 64, ("encoder.onnx",), target)
    assert not target.parent.exists()


def test_incomplete_archive_leaves_nothing(archive, tmp_path):
    target = tmp_path / "out" / "rev"
    with pytest.raises(SystemExit, match="joiner.onnx"):
        extract_verified(archive, sha256(archive), ("encoder.onnx", "joiner.onnx"), target)
    assert not target.exists()


def test_every_catalog_model_can_be_downloaded():
    downloadable = {catalog_entry(name).id for name in MODELS}
    catalog = {o.id for o in [*download_models.OPTIONS, *download_models.CLONING_MODELS]}
    assert downloadable == catalog


def test_enter_picks_only_missing_essentials():
    assert parse_choice("", {"piper-es"}) == ["whisper-small", "qwen3-4b", "piper-en"]


def test_choice_accepts_numbers_and_names():
    assert parse_choice("1, kokoro 1", set()) == ["whisper-small", "kokoro"]


def test_choice_skips_installed():
    assert parse_choice("kokoro supertonic", {"kokoro"}) == ["supertonic"]


@pytest.mark.parametrize("text", ["99", "0", "1 nada"])
def test_choice_rejects_unknown(text):
    with pytest.raises(ValueError, match="no está en la lista"):
        parse_choice(text, set())


def test_all_skips_models_this_machine_cannot_run(monkeypatch):
    monkeypatch.setattr(download_models, "is_apple_silicon", lambda: False)
    chosen = parse_choice("todo", set())
    assert "ribbon-1" in chosen
    assert not [n for n in chosen if MODELS[n].apple_silicon]


@pytest.mark.parametrize(("confirm", "expected"), [("s", ["kokoro"]), ("", []), ("n", [])])
def test_nothing_is_downloaded_without_confirmation(monkeypatch, confirm, expected):
    async def nothing():
        return set()

    answers = iter(["kokoro", confirm])
    monkeypatch.setattr(download_models, "installed", nothing)
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert download_models.ask() == expected


def test_a_failed_download_does_not_stop_the_rest(monkeypatch):
    done = []

    def broken():
        raise OSError("sin red")

    def model(run):
        return download_models.Download("", "", 0, run)

    monkeypatch.setattr(
        download_models, "MODELS", {"a": model(broken), "b": model(lambda: done.append("b"))}
    )
    with pytest.raises(SystemExit, match="Faltaron: a"):
        download_models.download(["a", "b"])
    assert done == ["b"]
