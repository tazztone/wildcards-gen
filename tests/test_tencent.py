import os
from unittest.mock import MagicMock, patch

import pytest
from ruamel.yaml.comments import CommentedMap

from wildcards_gen.core.datasets import tencent

# Sample header + one root + one child
SAMPLE_TENCENT_FILE = """category_index	category_id	index_of_parent_category	category name
0	n00002452	-1	thing
1	n05220461	0	body part
"""


@pytest.fixture
def mock_tencent_file(tmp_path):
    p = tmp_path / "hierarchy.txt"
    p.write_text(SAMPLE_TENCENT_FILE, encoding="utf-8")
    return str(p)


@patch("wildcards_gen.core.datasets.tencent.download_tencent_hierarchy")
@patch("wildcards_gen.core.datasets.tencent.get_synset_from_wnid")
@patch("wildcards_gen.core.datasets.tencent.get_synset_gloss")
@patch("wildcards_gen.core.datasets.tencent.ensure_nltk_data")
def test_generate_tencent_hierarchy(mock_ensure, mock_gloss, mock_get_synset, mock_download, mock_tencent_file):
    # Setup mocks
    mock_download.return_value = mock_tencent_file

    # Mock WordNet calls
    # n00002452 = thing
    # n05220461 = body part

    mock_synset = MagicMock()
    mock_get_synset.return_value = mock_synset
    mock_gloss.return_value = "A definition."

    # Run generation
    hierarchy = tencent.generate_tencent_hierarchy(max_depth=5, with_glosses=True, min_leaf_size=0, merge_orphans=False)

    # Convert to dict for existing assertions
    from wildcards_gen.core.builder import HierarchyBuilder
    from wildcards_gen.core.smart import SmartConfig

    builder = HierarchyBuilder(SmartConfig(enabled=False))
    # Wrap in root name to match old logic expectations
    assert hierarchy is not None
    assert hierarchy.metadata.get("synset") is mock_synset
    assert hierarchy.children[0].metadata.get("synset") is mock_synset
    hierarchy_dict = CommentedMap({hierarchy.name: builder._to_commented_map(hierarchy)})

    # Verify structure
    assert "thing" in hierarchy_dict
    assert "body part" in hierarchy_dict["thing"]

    # Verify instructions were added
    # For 'thing'
    # We can check if yaml usage is correct by dumping it or inspecting CommentedMap
    from ruamel.yaml import YAML

    yaml = YAML()
    import io

    stream = io.StringIO()
    yaml.dump(hierarchy_dict, stream)
    output = stream.getvalue()

    assert "thing:" in output
    assert "# instruction:" in output


def test_no_glosses_omits_fallback_instructions(mock_tencent_file):
    from wildcards_gen.core.datasets import coco, openimages

    with (
        patch("wildcards_gen.core.datasets.tencent.ensure_nltk_data"),
        patch("wildcards_gen.core.datasets.tencent.get_synset_from_wnid", return_value=None),
        patch("wildcards_gen.core.datasets.tencent.download_tencent_hierarchy", return_value=mock_tencent_file),
    ):
        t_tree = tencent.generate_tencent_hierarchy(max_depth=5, with_glosses=False)
    assert t_tree is not None
    assert t_tree.metadata["instruction"] is None
    assert t_tree.children[0].metadata["instruction"] is None

    sample_hierarchy = {"LabelName": "/m/root", "Subcategory": [{"LabelName": "/m/leaf"}]}
    sample_names = {"/m/root": "Root", "/m/leaf": "Leaf"}
    with (
        patch("wildcards_gen.core.datasets.openimages.ensure_nltk_data"),
        patch("wildcards_gen.core.datasets.openimages.get_primary_synset", return_value=None),
        patch(
            "wildcards_gen.core.datasets.openimages.load_openimages_data",
            return_value=(sample_hierarchy, sample_names),
        ),
    ):
        oi_tree = openimages.generate_openimages_hierarchy(max_depth=3, with_glosses=False, bbox_only=True)
    assert oi_tree is not None
    assert oi_tree.metadata["instruction"] is None
    assert oi_tree.children[0].metadata["instruction"] is None

    with (
        patch("wildcards_gen.core.datasets.coco.ensure_nltk_data") as mock_coco_ensure,
        patch(
            "wildcards_gen.core.datasets.coco.load_coco_categories",
            return_value=[{"supercategory": "animal", "name": "dog"}],
        ),
    ):
        coco.generate_coco_hierarchy(with_glosses=False)
    mock_coco_ensure.assert_not_called()


def test_ensure_nltk_data_attempts_download_once_per_process(monkeypatch):
    from wildcards_gen.core import wordnet

    monkeypatch.setattr(wordnet, "_nltk_download_attempted", False)
    fake_wn = MagicMock()
    fake_wn.ensure_loaded.side_effect = LookupError("missing")
    monkeypatch.setattr(wordnet, "wn", fake_wn)
    with patch.object(wordnet.nltk, "download", return_value=False) as mock_dl:
        wordnet.ensure_nltk_data()
        wordnet.ensure_nltk_data()
    # Two corpora attempted once (not four times across two calls)
    assert mock_dl.call_count == 2
