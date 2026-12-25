import pytest

from app import registry
from app.registry import (
    CATEGORIES,
    LANGUAGES,
    OPTIONS,
    SelectionError,
    resolve_selection,
)


async def ok():
    return True, None


async def down():
    return False, "no responde"


@pytest.fixture
def all_available(monkeypatch):
    for option in OPTIONS:
        monkeypatch.setattr(option, "check", ok)


# ---------------------------------------------------------------- valores por defecto


@pytest.mark.parametrize("language", [lang.id for lang in LANGUAGES])
@pytest.mark.parametrize("category", CATEGORIES)
def test_exactly_one_default_per_language_and_category(language, category):
    defaults = [o for o in OPTIONS if o.category == category and language in o.default_for]
    assert len(defaults) == 1
    assert language in defaults[0].languages


def test_spanish_is_the_default_language():
    assert [lang.id for lang in LANGUAGES if lang.default] == ["es"]


def test_every_language_has_options_in_every_category():
    for lang in LANGUAGES:
        for cat in CATEGORIES:
            assert any(o.category == cat and lang.id in o.languages for o in OPTIONS)


def test_option_ids_are_unique():
    ids = [(o.category, o.id) for o in OPTIONS]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------- disponibilidad


async def test_ollama_down_marks_llm_unavailable(monkeypatch):
    async def no_ollama(timeout=1.5):
        return None

    monkeypatch.setattr(registry, "ollama_models", no_ollama)
    available, reason = await registry.get_option("llm", "qwen3-1.7b").check()
    assert available is False
    assert "Ollama no responde" in reason


async def test_missing_ollama_model_marks_unavailable(monkeypatch):
    async def only_other(timeout=1.5):
        return ["llama3:8b"]

    monkeypatch.setattr(registry, "ollama_models", only_other)
    available, reason = await registry.get_option("llm", "qwen3-4b").check()
    assert available is False
    assert "ollama pull qwen3:4b-instruct" in reason


async def test_missing_piper_voice_marks_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, "PIPER_DIR", tmp_path)
    available, reason = await registry.piper_check("es_MX-claude-high")()
    assert available is False
    assert "es_MX-claude-high.onnx" in reason


async def test_present_piper_voice_is_available(monkeypatch, tmp_path):
    (tmp_path / "voz.onnx").write_bytes(b"")
    (tmp_path / "voz.onnx.json").write_text("{}")
    monkeypatch.setattr(registry, "PIPER_DIR", tmp_path)
    assert await registry.piper_check("voz")() == (True, None)


# ---------------------------------------------------------------- validación


async def test_defaults_without_selection(all_available):
    selection = await resolve_selection()
    assert selection.language == "es"
    assert selection.ids() == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-es"}


async def test_english_defaults(all_available):
    selection = await resolve_selection(language="en")
    assert selection.ids() == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-en"}


async def test_partial_selection_uses_defaults(all_available):
    selection = await resolve_selection(llm="qwen3-4b")
    assert selection.ids() == {"stt": "whisper-small", "llm": "qwen3-4b", "tts": "piper-es"}


async def test_unknown_id_names_category(all_available):
    with pytest.raises(SelectionError) as err:
        await resolve_selection(stt="no-existe")
    assert err.value.category == "stt"


async def test_unknown_language(all_available):
    with pytest.raises(SelectionError) as err:
        await resolve_selection(language="fr")
    assert err.value.category == "language"


async def test_option_without_language(all_available):
    with pytest.raises(SelectionError) as err:
        await resolve_selection(language="en", tts="piper-es")
    assert err.value.category == "tts"
    assert "'en'" in err.value.message


async def test_unavailable_option_includes_reason(all_available, monkeypatch):
    monkeypatch.setattr(registry.get_option("llm", "qwen3-4b"), "check", down)
    with pytest.raises(SelectionError) as err:
        await resolve_selection(llm="qwen3-4b")
    assert err.value.category == "llm"
    assert "no responde" in err.value.message


# ---------------------------------------------------------------- opciones nuevas


async def test_mlx_option_unavailable_without_apple_silicon(monkeypatch):
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: False)
    available, reason = await registry.get_option("stt", "parakeet-v3").check()
    assert not available and "Apple Silicon" in reason


async def test_mlx_option_unavailable_without_package(monkeypatch):
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: True)
    monkeypatch.setattr(registry.importlib.util, "find_spec", lambda name: None)
    available, reason = await registry.get_option("stt", "qwen3-asr-0.6b").check()
    assert not available and "mlx_qwen3_asr" in reason and "uv sync" in reason


async def test_mlx_option_unavailable_without_weights(monkeypatch):
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: True)
    monkeypatch.setattr(registry, "missing_package", lambda module: None)
    monkeypatch.setattr(registry, "hf_local_path", lambda repo, filename=None: None)
    available, reason = await registry.get_option("stt", "qwen3-asr-1.7b").check()
    assert not available and "download_models" in reason


async def test_local_files_option_unavailable_without_files(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, "missing_package", lambda module: None)
    check = registry.local_files_check("kokoro_onnx", "Kokoro", [tmp_path / "falta.onnx"])
    available, reason = await check()
    assert not available and "Kokoro" in reason and "download_models" in reason
    (tmp_path / "falta.onnx").write_bytes(b"")
    assert await check() == (True, None)


def test_every_option_defines_warm_up():
    assert all(o.warm_up is not None for o in registry.OPTIONS)


def test_complete_weights_detects_partial_download(tmp_path):
    assert not registry.has_complete_weights(tmp_path)
    (tmp_path / "model.safetensors").write_bytes(b"")
    assert registry.has_complete_weights(tmp_path)

    sharded = tmp_path / "sharded"
    sharded.mkdir()
    (sharded / "model.safetensors.index.json").write_text(
        '{"weight_map": {"a": "model-1.safetensors", "b": "model-2.safetensors"}}'
    )
    (sharded / "model-1.safetensors").write_bytes(b"")
    assert not registry.has_complete_weights(sharded)
    (sharded / "model-2.safetensors").write_bytes(b"")
    assert registry.has_complete_weights(sharded)


async def test_ribbon_available_without_apple_silicon(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, "is_apple_silicon", lambda: False)
    for option_id in ("cohere-nano", "orukeet"):
        available, reason = await registry.get_option("stt", option_id).check()
        assert not available and "Apple Silicon" in reason

    ribbon = registry.get_option("stt", "ribbon-1")
    monkeypatch.setattr(registry, "missing_package", lambda module: None)
    monkeypatch.setattr(registry.Path, "exists", lambda self: True)
    assert await ribbon.check() == (True, None)


async def test_ribbon_unavailable_without_files(monkeypatch):
    monkeypatch.setattr(registry, "missing_package", lambda module: None)
    monkeypatch.setattr(registry.Path, "exists", lambda self: False)
    available, reason = await registry.get_option("stt", "ribbon-1").check()
    assert not available and "Ribbon 1" in reason and "download_models" in reason


def test_ribbon_folder_depends_on_pinned_revision():
    assert registry.HF_REVISIONS[registry.RIBBON_REPO].startswith(registry.RIBBON_DIR.name)


def fake_hf_cache(root, repo, revision):
    snapshot = root / f"models--{repo.replace('/', '--')}" / "snapshots" / revision
    snapshot.mkdir(parents=True)
    for name in ("config.json", "model.safetensors"):
        (snapshot / name).write_bytes(b"{}")
    refs = snapshot.parent.parent / "refs"
    refs.mkdir(exist_ok=True)
    (refs / "main").write_text(revision)
    return snapshot


@pytest.mark.parametrize("repo", [registry.COHERE_REPO, registry.ORUKEET_REPO])
@pytest.mark.parametrize("filename", [None, "model.safetensors"])
def test_only_the_pinned_revision_counts(monkeypatch, tmp_path, repo, filename):
    from huggingface_hub import constants

    monkeypatch.setattr(constants, "HF_HUB_CACHE", str(tmp_path))
    fake_hf_cache(tmp_path, repo, "0" * 40)
    assert registry.hf_local_path(repo, filename) is None
    snapshot = fake_hf_cache(tmp_path, repo, registry.HF_REVISIONS[repo])
    assert registry.hf_local_path(repo, filename) == str(
        snapshot / filename if filename else snapshot
    )
