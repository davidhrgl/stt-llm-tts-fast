import hashlib
import io
import tarfile

import pytest

from scripts.download_models import extract_verified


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
