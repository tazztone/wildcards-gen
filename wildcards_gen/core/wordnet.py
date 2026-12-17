"""
WordNet integration for hierarchy generation and gloss extraction.

Provides functions to:
- Load and query WordNet synsets
- Extract glosses (definitions) as instructions
- Build hierarchies from synsets
"""

import functools
import logging
from typing import Any, Collection, List, Optional, Set

import nltk
from nltk.corpus import wordnet as wn

logger = logging.getLogger(__name__)


_nltk_download_attempted = False


def ensure_nltk_data() -> None:
    """Ensure NLTK WordNet data is available."""
    global _nltk_download_attempted
    try:
        wn.ensure_loaded()
    except LookupError:
        if _nltk_download_attempted:
            return
        _nltk_download_attempted = True
        logger.info("Downloading WordNet data...")
        try:
            ok_wn = nltk.download("wordnet", quiet=True)
            ok_omw = nltk.download("omw-1.4", quiet=True)
            if not (ok_wn and ok_omw):
                logger.warning("WordNet data unavailable; proceeding without synset metadata.")
        except Exception as e:
            logger.error(f"Failed to download WordNet data: {e}")
            raise


@functools.lru_cache(maxsize=10000)
def get_synset_from_wnid(wnid: str) -> Optional[Any]:
    """
    Get a WordNet synset from a WNID (e.g., 'n02084071').

    Args:
        wnid: WordNet ID in format 'n12345678'

    Returns:
        Synset object or None if not found
    """
    try:
        if len(wnid) < 2:
            return None
        pos = wnid[0]
        offset = int(wnid[1:])
        return wn.synset_from_pos_and_offset(pos, offset)
    except Exception:
        return None


@functools.lru_cache(maxsize=10000)
def get_primary_synset(word: str) -> Optional[Any]:
    """
    Get the primary (most common) synset for a word.

    This filters out obscure or secondary meanings and prioritizes
    domain-relevant lexical categories (food, plants, animals, artifacts).
    """
    try:
        synsets = wn.synsets(word.replace(" ", "_"), pos=wn.NOUN)
        if not synsets:
            return None

        # Priority Lexnames (categories from WordNet)
        # We want to avoid noun.person or noun.act if noun.food or noun.animal is available.
        PRIORITY_LEXNAMES = {
            "noun.food",
            "noun.animal",
            "noun.plant",
            "noun.artifact",
            "noun.object",
            "noun.body",
            "noun.substance",
        }

        # Sort by:
        # 1. Is in priority lexnames (True/False -> 0/1)
        # 2. Original WordNet order (frequency)

        def score_synset(s):
            lex = s.lexname()
            # noun.person is often a distractor (e.g. bourbon)
            if lex == "noun.person":
                return 100
            if lex in PRIORITY_LEXNAMES:
                return 0
            return 50  # Middle ground (noun.attribute, noun.group, etc.)

        best_synset = min(synsets, key=score_synset)
        return best_synset
    except Exception:
        pass
    return None


@functools.lru_cache(maxsize=4096)
def get_synset_name(synset: Any) -> str:
    """Get clean name from synset (e.g., 'dog' from 'dog.n.01')."""
    return str(synset.lemmas()[0].name().replace("_", " "))


def get_synset_gloss(synset: Any) -> str:
    """
    Get the gloss (definition) of a synset.

    This is used as the default instruction text.
    Example: "a domesticated carnivorous mammal"
    """
    return str(synset.definition())


@functools.lru_cache(maxsize=4096)
def get_synset_wnid(synset) -> str:
    """Get WNID from synset (e.g., 'n02084071')."""
    return f"{synset.pos()}{synset.offset():08d}"


def is_in_valid_set(synset: Any, valid_wnids: Optional[Collection[str]]) -> bool:
    """Check if synset's WNID is in the valid set."""
    if valid_wnids is None:
        return True
    return get_synset_wnid(synset) in valid_wnids


@functools.lru_cache(maxsize=1024)
def _get_all_descendants_cached(synset, valid_wnids: Optional[frozenset] = None) -> List[str]:
    """Cached implementation of descendant traversal."""
    if valid_wnids is not None and not valid_wnids:
        return []
    descendants = set()
    try:
        # closure() can be slow for high-up nodes like 'entity.n.01'
        if valid_wnids is not None:
            # Pre-parse valid_wnids for faster O(1) tuple lookup
            valid_keys = {(wnid[0], int(wnid[1:])) for wnid in valid_wnids if len(wnid) >= 2}

            for s in synset.closure(lambda s: s.hyponyms()):
                if (s.pos(), s.offset()) in valid_keys:
                    descendants.add(get_synset_name(s))
        else:
            for s in synset.closure(lambda s: s.hyponyms()):
                descendants.add(get_synset_name(s))
    except Exception as e:
        logger.warning(f"Error traversing descendants of {synset}: {e}")

    return sorted(list(descendants))


def get_all_descendants(synset, valid_wnids: Optional[Set[str]] = None) -> List[str]:
    """
    Get all descendant names of a synset.
    Wrapper that handles caching by freezing the validation set.
    """
    frozen_valid = frozenset(valid_wnids) if valid_wnids is not None else None
    return list(_get_all_descendants_cached(synset, frozen_valid))


# Categories to optionally blacklist (too abstract)
ABSTRACT_CATEGORIES = {
    "entity",
    "abstraction",
    "communication",
    "measure",
    "attribute",
    "state",
    "event",
    "act",
    "group",
    "relation",
    "possession",
    "phenomenon",
}


def is_abstract_category(synset) -> bool:
    """Check if synset is an abstract category that should be blacklisted."""
    lemma = synset.name().split(".")[0]
    return lemma in ABSTRACT_CATEGORIES
