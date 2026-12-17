"""
GUI Handlers Unit Tests.

Tests the logic inside gui.py handlers without launching Gradio.
"""

import unittest
from unittest.mock import MagicMock, patch

from wildcards_gen import gui


class TestGUIHandlers(unittest.TestCase):
    @patch("wildcards_gen.gui.save_and_preview")
    @patch("wildcards_gen.gui.imagenet.generate_imagenet_tree")
    def test_generate_dataset_delegation(self, mock_gen, mock_save):
        """Test dataset handler calls correct generator logic."""
        mock_save.return_value = ("path", "content")

        # Test ImageNet delegation
        gui.generate_dataset_handler(
            "ImageNet",
            "Standard",
            "root.n.01",
            3,
            "out.yaml",
            False,
            "none",
            True,
            False,
            4,
            50,
            5,
            False,  # valid ints + bool
            False,
            False,
            "minilm",
            0.1,
            False,
            0.1,
            5,  # semantic args
            None,
            None,
        )
        mock_gen.assert_called_once()

    def test_lint_handler_logic(self):
        """Test linter handler logic flow for both file objects and Gradio 6 str paths."""
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            sample_path = os.path.join(tmpdir, "test.yaml")
            mock_file = MagicMock()
            mock_file.name = sample_path

            with (
                patch("wildcards_gen.core.linter.lint_file") as mock_lint,
                patch("wildcards_gen.core.linter.clean_structure") as mock_clean,
            ):
                mock_clean.return_value = {"cleaned": True}

                # Case 1: No outliers (file object)
                mock_lint.return_value = ({"issues": []}, MagicMock())
                res, update, path = gui.lint_handler(mock_file, "qwen3", 0.1)
                self.assertIn("No outliers", res)

                # Case 2: Outliers found (Gradio 6 str filepath)
                mock_lint.return_value = (
                    {"issues": [{"path": "root", "outliers": [{"term": "bad", "score": 0.9}]}]},
                    MagicMock(),
                )
                res, update, path = gui.lint_handler(sample_path, "qwen3", 0.1)
                self.assertIn("Found 1 Potential Outliers", res)
                self.assertIn("| **0.90** | `bad` |", res)
                self.assertTrue(path.startswith(tmpdir))

    @patch("wildcards_gen.core.analyze.compute_dataset_stats")
    @patch("wildcards_gen.core.analyze.suggest_thresholds")
    @patch("wildcards_gen.core.datasets.imagenet.generate_imagenet_tree")
    def test_analyze_handler(self, mock_gen, mock_suggest, mock_stats):
        """Test analyze handler return structure."""

        mock_stats_obj = MagicMock()
        mock_stats_obj.max_depth = 5
        mock_stats_obj.total_nodes = 100
        mock_stats_obj.total_leaves = 50
        mock_stats_obj.to_dict.return_value = {
            "avg_branching": 2.0,
            "avg_leaf_size": 5.0,
        }

        mock_stats.return_value = mock_stats_obj
        mock_suggest.return_value = {
            "min_depth": 4,
            "min_hyponyms": 50,
            "min_leaf_size": 5,
        }

        # Call handler
        report, d, h, l, hist, stale = gui.analyze_handler("ImageNet", "root.n.01", 10, "none", True, False, False, [])

        self.assertIn("Analysis Report", report)
        self.assertEqual(d, 4)
        self.assertEqual(h, 50)
        self.assertEqual(l, 5)

    def test_save_and_preview_blocks_path_traversal(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir, patch.object(gui.config, "output_dir", tmpdir):
            out_path, _ = gui.save_and_preview({"a": ["b"]}, "../../evil.yaml")
            self.assertEqual(os.path.dirname(out_path), tmpdir)
            self.assertEqual(os.path.basename(out_path), "evil.yaml")

            out_path2, _ = gui.save_and_preview({"a": ["b"]}, "/etc/passwd")
            self.assertEqual(os.path.dirname(out_path2), tmpdir)

    def test_generate_dataset_empty_root_returns_three_tuple(self):
        res = gui.generate_dataset_handler(
            "ImageNet",
            "Standard",
            "",
            3,
            "out.yaml",
            False,
            "none",
            True,
            False,
            4,
            50,
            5,
            False,
            False,
            False,
            "minilm",
            0.1,
            False,
            0.1,
            5,
        )
        self.assertEqual(len(res), 3)
        self.assertEqual(res[2], [])

    def test_generate_dataset_splits_exclude_strings_and_save_stats_false(self):
        with (
            patch("wildcards_gen.gui.save_and_preview", return_value=("/tmp/out.yaml", "a: [1]")),
            patch("wildcards_gen.gui.imagenet.generate_imagenet_tree", return_value={"a": ["1"]}) as mock_gen,
            patch.object(
                gui.config,
                "get",
                side_effect=lambda k, d=None: False if k == "generation.save_stats" else d,
            ),
        ):
            preview, summary, files = gui.generate_dataset_handler(
                "ImageNet",
                "Standard",
                "dog.n.01",
                3,
                "out.yaml",
                False,
                "none",
                True,
                False,
                4,
                50,
                5,
                False,
                False,
                False,
                "minilm",
                0.1,
                False,
                0.1,
                5,
                exclude_subtree="n02084071, n02121808",
                exclude_regex=".*foo.*\n.*bar.*",
                fast_preview=True,
            )
            self.assertEqual(files, ["/tmp/out.yaml"])
            kw = mock_gen.call_args.kwargs
            self.assertEqual(kw["exclude_subtree"], ["n02084071", "n02121808"])
            self.assertEqual(kw["exclude_regex"], [".*foo.*", ".*bar.*"])

    def test_update_ds_ui_coco_resets_strategy(self):
        updates = gui.update_ds_ui("COCO", "Smart")
        self.assertEqual(updates[1]["value"], "Standard")
        self.assertFalse(updates[1]["interactive"])


if __name__ == "__main__":
    unittest.main()
