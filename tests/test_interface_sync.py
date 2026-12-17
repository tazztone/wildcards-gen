from unittest.mock import MagicMock, patch

import pytest

from wildcards_gen.gui import generate_dataset_handler


@pytest.fixture
def mock_stats():
    return MagicMock()


@pytest.fixture
def base_kwargs():
    """Mock the exhaustive kwargs passed from gui.py"""
    return {
        "dataset_name": "ImageNet",
        "strategy": "Smart",
        "root": "entity.n.01",
        "depth": 4,
        "output_name": "test.yaml",
        "with_glosses": True,
        "filter_set": "none",
        "strict_filter": True,
        "blacklist_abstract": False,
        "min_depth": 4,
        "min_hyponyms": 50,
        "min_leaf": 5,
        "merge_orphans": True,
        "bbox_only": False,
        "semantic_clean": False,
        "semantic_model": "minilm",
        "semantic_threshold": 0.1,
        "semantic_arrange": False,
        "semantic_arrange_threshold": 0.1,
        "semantic_arrange_min_cluster": 5,
        "exclude_subtree": None,
        "exclude_regex": None,
        "semantic_arrange_method": "eom",
        "debug_arrangement": False,
        "umap_neighbors": 15,
        "umap_dist": 0.1,
        "min_samples": 5,
        "orphans_template": "misc",
        "fast_preview": False,
    }


def test_imagenet_signature_sync(base_kwargs):
    from wildcards_gen.core.builder import TaxonomyNode

    tree = TaxonomyNode(name="entity", metadata={"is_root": True}, items=["a"])
    with (
        patch("wildcards_gen.core.datasets.imagenet.generate_imagenet_tree", return_value=tree) as mock_gen,
        patch("wildcards_gen.core.builder.HierarchyBuilder") as mock_builder_cls,
        patch("wildcards_gen.gui.save_and_preview", return_value=("path", "preview")),
    ):
        mock_builder_cls.return_value.build.return_value = {"entity": ["a"]}
        generate_dataset_handler(**base_kwargs)

        assert mock_gen.called
        smart_cfg = mock_builder_cls.call_args.args[0]
        assert smart_cfg.umap_n_neighbors == 15
        assert smart_cfg.umap_min_dist == 0.1
        assert smart_cfg.hdbscan_min_samples == 5


def test_tencent_signature_sync(base_kwargs):
    from wildcards_gen.core.builder import TaxonomyNode

    base_kwargs["dataset_name"] = "Tencent ML-Images"
    tree = TaxonomyNode(name="thing", metadata={"is_root": True}, items=["a"])
    with (
        patch("wildcards_gen.core.datasets.tencent.generate_tencent_hierarchy", return_value=tree) as mock_gen,
        patch("wildcards_gen.core.builder.HierarchyBuilder") as mock_builder_cls,
        patch("wildcards_gen.gui.save_and_preview", return_value=("path", "preview")),
    ):
        mock_builder_cls.return_value.build.return_value = {"thing": ["a"]}
        generate_dataset_handler(**base_kwargs)

        assert mock_gen.called
        smart_cfg = mock_builder_cls.call_args.args[0]
        assert smart_cfg.umap_n_neighbors == 15
        assert smart_cfg.umap_min_dist == 0.1
        assert smart_cfg.hdbscan_min_samples == 5


def test_openimages_signature_sync(base_kwargs):
    from wildcards_gen.core.builder import TaxonomyNode

    base_kwargs["dataset_name"] = "Open Images"
    tree = TaxonomyNode(name="Entity", metadata={"is_root": True}, items=["a"])
    with (
        patch("wildcards_gen.core.datasets.openimages.generate_openimages_hierarchy", return_value=tree) as mock_gen,
        patch("wildcards_gen.core.builder.HierarchyBuilder") as mock_builder_cls,
        patch("wildcards_gen.gui.save_and_preview", return_value=("path", "preview")),
    ):
        mock_builder_cls.return_value.build.return_value = {"Entity": ["a"]}
        generate_dataset_handler(**base_kwargs)

        assert mock_gen.called
        smart_cfg = mock_builder_cls.call_args.args[0]
        assert smart_cfg.umap_n_neighbors == 15
        assert smart_cfg.umap_min_dist == 0.1
        assert smart_cfg.hdbscan_min_samples == 5
