"""
Configuration management.
"""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

from ruamel.yaml import YAML

logger = logging.getLogger(__name__)

# Base Paths
BASE_DIR = Path(__file__).parent.parent.parent
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
CONFIG_DIR = os.path.join(BASE_DIR, "config")
DB_PATH = os.path.join(BASE_DIR, "embeddings.db")

DEFAULT_MODEL = "google/gemma-3-27b-it:free"
DEFAULT_CONFIG_PATHS = (
    Path.home() / ".config" / "wildcards-gen" / "config.yaml",
    Path("wildcards-gen.yaml"),
)

_FIELD_MAP: Dict[str, str] = {
    "api_key": "api_key",
    "model": "model",
    "paths.output_dir": "output_dir",
    "paths.db_path": "db_path",
    "generation.instruction_template": "instruction_template",
    "gui.share": "gui_share",
    "gui.server_port": "gui_port",
}

_DEFAULTS: Dict[str, Any] = {
    "datasets.imagenet.root_synset": "entity.n.01",
    "generation.default_depth": 10,
    "datasets.imagenet.filter": "none",
    "generation.save_stats": True,
}


def _flatten_dict(data: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in data.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten_dict(v, key))
        else:
            out[key] = v
    return out


def _unflatten_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in data.items():
        parts = key.split(".")
        cur = out
        for part in parts[:-1]:
            if part not in cur or not isinstance(cur[part], dict):
                cur[part] = {}
            cur = cur[part]
        cur[parts[-1]] = value
    return out


@dataclass
class Config:
    # API
    api_key: str = field(default_factory=lambda: os.environ.get("OPENROUTER_API_KEY", ""))
    model: str = DEFAULT_MODEL

    # Paths
    output_dir: str = OUTPUT_DIR
    config_dir: str = CONFIG_DIR
    db_path: str = DB_PATH

    # Generation Defaults
    instruction_template: str = "# instruction: {gloss}"

    # GUI Defaults
    gui_share: bool = False
    gui_port: int = 7862
    skip_nodes: set[str] = field(default_factory=set)

    # Persisted key-value overrides loaded from YAML or passed to set()
    _config: Dict[str, Any] = field(default_factory=dict)
    _config_path: Optional[Path] = field(default=None, repr=False)
    auto_load: bool = field(default=True, repr=False)

    def __post_init__(self) -> None:
        if self.auto_load:
            self.load()

    def load(self, paths: Optional[Sequence[Path]] = None) -> None:
        """Load YAML config files in precedence order (later overrides earlier; env vars win)."""
        yaml = YAML(typ="safe")
        for candidate in paths if paths is not None else DEFAULT_CONFIG_PATHS:
            p = Path(candidate)
            if not p.is_file():
                continue
            try:
                with open(p, "r", encoding="utf-8") as f:
                    raw = yaml.load(f)
            except Exception as e:
                logger.warning(f"Failed to load config file {p}: {e}")
                continue
            if not isinstance(raw, dict):
                continue
            self._config_path = p
            for key, value in _flatten_dict(raw).items():
                self.set(key, value)

        # Env vars override file values without entering self._config (so save() won't leak them)
        env_key = os.environ.get("OPENROUTER_API_KEY")
        if env_key:
            self.api_key = env_key

    def get(self, key: str, default: Any = None) -> Any:
        """Look up a config value by field name or dotted key."""
        if key == "hf_token":
            env_hf = os.environ.get("HF_TOKEN")
            if env_hf:
                return env_hf
        if key in _FIELD_MAP:
            return getattr(self, _FIELD_MAP[key])
        if hasattr(self, key):
            return getattr(self, key)
        if key in self._config:
            return self._config[key]
        if key in _DEFAULTS:
            return _DEFAULTS[key]
        return default

    def set(self, key: str, value: Any) -> None:
        """Set a configuration value in memory and mark it for save()."""
        if key in _FIELD_MAP:
            setattr(self, _FIELD_MAP[key], value)
        elif hasattr(self, key):
            setattr(self, key, value)
        self._config[key] = value

    def save(self, path: Optional[Path] = None) -> Path:
        """Persist configuration overrides to YAML (0o600 permissions)."""
        target = Path(path) if path is not None else (self._config_path or DEFAULT_CONFIG_PATHS[0])
        target.parent.mkdir(parents=True, exist_ok=True)
        yaml = YAML(typ="safe")
        yaml.default_flow_style = False
        with open(target, "w", encoding="utf-8") as f:
            yaml.dump(_unflatten_dict(self._config), f)
        os.chmod(target, 0o600)
        self._config_path = target
        return target


# Global instance
config = Config()
