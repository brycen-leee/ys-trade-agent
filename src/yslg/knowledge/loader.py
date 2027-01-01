# -*- coding: utf-8 -*-
"""knowledge asset loading with cache."""

from yslg.config import _CACHE, kb_dir
from yslg.domain.schedule import normalize_sequences
from yslg.store.jsonl import _load_jsonl
from yslg.util import _read_json_file


def _load_json(name):
    key = ("json", str(kb_dir()), name)
    if key not in _CACHE:
        _CACHE[key] = _read_json_file(kb_dir() / name)
    return _CACHE[key]


def load_index():
    key = ("idx", str(kb_dir()))
    if key not in _CACHE:
        _CACHE[key] = _load_jsonl(kb_dir() / "acquisition_index.jsonl")
    return _CACHE[key]


def load_tax():
    return _load_json("market_taxonomy.json")


def load_catalog():
    return _load_json("component_catalog.json")


def load_sequences():
    """Follow-up sequence config from knowledge/sequences.json; defaults when absent/corrupt."""
    key = ("seq", str(kb_dir()))
    if key not in _CACHE:
        raw = None
        p = kb_dir() / "sequences.json"
        if p.is_file():
            try:
                raw = _read_json_file(p)
            except Exception:
                raw = None
        _CACHE[key] = normalize_sequences(raw)
    return _CACHE[key]
