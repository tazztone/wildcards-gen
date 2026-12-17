import subprocess
import sys

import pytest


def test_cli_semantic_arrange_args():
    """
    Verify CLI accepts the --semantic-arrange flag and dependencies can be imported.
    Run via subprocess to ensure clean environment (simulating CLI usage).
    """
    # 1. Skip if lint extras (sentence-transformers, hdbscan, etc.) are not installed
    try:
        from wildcards_gen.core import arranger
    except ImportError:
        pytest.skip("lint/arranger extras not installed")

    # 2. Verify CLI accepts the flags (using --help to avoid execution/download)
    # This ensures argparse is configured correctly for --semantic-arrange
    cmd_args = [
        sys.executable,
        "-m",
        "wildcards_gen.cli",
        "dataset",
        "openimages",
        "--smart",
        "--semantic-arrange",
        "--semantic-arrange-threshold",
        "0.5",
        "--help",
    ]
    result = subprocess.run(cmd_args, capture_output=True, text=True)
    assert result.returncode == 0, f"CLI failed to parse args: {result.stderr}"
    assert "--semantic-arrange" in result.stdout

    # 3. Verify Module Imports (catching NameErrors and dependency issues)
    # This mimics what would happen if the code reached the import statements
    # triggered by the flag execution.
    # explicit import of openimages (checks the fixed top-level import)
    # explicit import of arranger (checks sentence_transformers dependency)
    cmd_import = [
        sys.executable,
        "-c",
        "from wildcards_gen.core.datasets import openimages; "
        "from wildcards_gen.core import arranger; "
        "print('Imports Successful')",
    ]
    result_import = subprocess.run(cmd_import, capture_output=True, text=True)
    assert result_import.returncode == 0, f"Import check failed: {result_import.stderr}"


def test_cmd_lint_forwards_zero_threshold_and_output_format():
    from argparse import Namespace
    from unittest.mock import patch

    from wildcards_gen.cli import cmd_lint

    args = Namespace(file="x.yaml", model="minilm", threshold=0.0, clean=False, output="json")
    with (
        patch("wildcards_gen.core.linter.check_dependencies", return_value=True),
        patch("wildcards_gen.core.linter.lint_file", return_value=({"issues": []}, {})) as mock_lint,
        patch("wildcards_gen.core.linter.print_lint_report") as mock_print,
    ):
        cmd_lint(args)

    assert mock_lint.call_args.args[2] == 0.0
    assert mock_print.call_args.kwargs["output_format"] == "json"


def test_cmd_enrich_preserves_input_on_invalid_llm_yaml(tmp_path):
    from argparse import Namespace
    from unittest.mock import patch

    from wildcards_gen.cli import cmd_enrich

    target = tmp_path / "keep.yaml"
    original = "animals:\n  - dog\n"
    target.write_text(original, encoding="utf-8")
    args = Namespace(input=str(target), output=None, topic="animals", api_key="k", model="m")
    with patch("wildcards_gen.core.llm.LLMEngine.enrich_instructions", return_value="not: [valid: yaml"):
        with pytest.raises(SystemExit) as exc:
            cmd_enrich(args)

    assert exc.value.code == 1
    assert target.read_text(encoding="utf-8") == original


def test_save_stats_writes_beside_output_path(tmp_path, monkeypatch):
    from wildcards_gen.cli import _save_stats_for_output
    from wildcards_gen.core.config import config
    from wildcards_gen.core.stats import StatsCollector

    default_dir = tmp_path / "default_out"
    custom_dir = tmp_path / "custom_out"
    monkeypatch.setattr(config, "output_dir", str(default_dir))

    stats = StatsCollector()
    _save_stats_for_output(stats, str(custom_dir / "my_tree.yaml"))

    assert (custom_dir / "my_tree.stats.json").exists()
    assert (custom_dir / "my_tree.log").exists()
    assert not default_dir.exists()
