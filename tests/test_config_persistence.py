import stat

from wildcards_gen.core.config import DEFAULT_MODEL, Config


def test_config_defaults_match_docs():
    cfg = Config(auto_load=False)
    assert cfg.model == DEFAULT_MODEL == "google/gemma-3-27b-it:free"
    assert cfg.get("generation.default_depth") == 10


def test_config_load_precedence_and_env_override(tmp_path, monkeypatch):
    user_cfg = tmp_path / "user.yaml"
    proj_cfg = tmp_path / "project.yaml"
    user_cfg.write_text(
        "api_key: user-key\nhf_token: user-hf\nmodel: user-model\ngeneration:\n  default_depth: 4\n",
        encoding="utf-8",
    )
    proj_cfg.write_text(
        "model: project-model\npaths:\n  output_dir: /tmp/proj_out\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("OPENROUTER_API_KEY", "env-key")
    monkeypatch.delenv("HF_TOKEN", raising=False)

    cfg = Config(auto_load=False)
    cfg.load(paths=[user_cfg, proj_cfg])

    assert cfg.model == "project-model"
    assert cfg.output_dir == "/tmp/proj_out"
    assert cfg.get("generation.default_depth") == 4
    assert cfg.get("hf_token") == "user-hf"
    assert cfg.api_key == "env-key"

    # Saving should not leak the env var over the persisted user-key
    saved = tmp_path / "saved.yaml"
    cfg.save(saved)
    assert stat.S_IMODE(saved.stat().st_mode) == 0o600

    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    reloaded = Config(auto_load=False)
    reloaded.load(paths=[saved])
    assert reloaded.api_key == "user-key"
    assert reloaded.model == "project-model"
    assert reloaded.get("generation.default_depth") == 4


def test_config_save_roundtrip_and_invalid_yaml_ignored(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    bad = tmp_path / "bad.yaml"
    bad.write_text(": [not valid", encoding="utf-8")

    cfg = Config(auto_load=False)
    cfg.load(paths=[bad])
    assert cfg.model == DEFAULT_MODEL

    cfg.set("model", "anthropic/claude-3.5-sonnet")
    cfg.set("gui.share", True)
    target = tmp_path / "nested" / "config.yaml"
    cfg.save(target)

    reloaded = Config(auto_load=False)
    reloaded.load(paths=[target])
    assert reloaded.model == "anthropic/claude-3.5-sonnet"
    assert reloaded.gui_share is True
    assert reloaded.get("gui.share") is True
