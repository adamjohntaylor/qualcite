#!/usr/bin/env python3
"""
lemma_matcher.py — optional spaCy-backed lemma tokeniser and proximity matcher
for qdpx-augment v1.3.

This module is imported lazily — only when a spec requests `tokeniser: "spacy"`.
The regex-only paths in build_qdpx.py / augment_qdpx.py / precoder.py never trigger
this import, so spaCy is *not* a hard dependency of the skill.

Public API:
    load_nlp(model_name="en_core_web_sm")        → spaCy Language object
    tokenise_with_lemmas(text, nlp)              → list[(surface_lower, lemma_lower,
                                                        char_start, char_end, token_idx)]
    proximity_spans_lemma(text, left_lemmas, right_lemmas,
                          max_token_distance, padding_tokens, nlp,
                          left_stems=None, right_stems=None)
                                                  → list[(char_start, char_end)]
    phrase_spans_lemma(text, lemma_phrases, padding_tokens, nlp)
                                                  → list[(char_start, char_end)]
    spacy_version_info(nlp)                      → str (for memo)

Behaviour notes:
  • Token boundaries are computed by spaCy. Only alphabetic tokens are considered
    for matching; punctuation and whitespace are skipped (consistent with the
    regex matcher's [A-Za-z][A-Za-z'-]* tokeniser).
  • Lemma comparison is case-insensitive and string-equality only (no fuzzy
    matching, no POS filtering). The caller is responsible for choosing
    well-disambiguated lemma headwords (e.g., "lead" vs "leader" — different
    POS-paths in spaCy yield different lemma strings).
  • A leaf code spec may mix lemmas and stems: e.g., left matched by lemma,
    right matched by surface form. Both lists may be supplied; if both are
    present for the same side, the union is used.
  • Padding semantics match the regex matcher: ±N tokens around the matched
    span, clamped to the text bounds.

Methodological caveat (carried into the v1.3 manuscript notes):
  The corpus-linguistic pipeline (LancsBox X 5.5.1) uses spaCy lemmatisation
  with custom POS-aware collation rules. This matcher uses spaCy's vanilla
  token.lemma_ output, which is *close to but not identical to* LancsBox's. The
  v1.3 spaCy mode reduces but does not eliminate the calibration gap; for
  measurement-grade frequency comparisons across corpora, the LancsBox pipeline
  remains authoritative.
"""
from __future__ import annotations

import bisect
from typing import List, Optional, Tuple


_NLP_CACHE = {}


def load_nlp(model_name: str = "en_core_web_sm"):
    """Load (and cache) a spaCy model. Disables components we don't need so the
    pipeline runs faster on large documents."""
    if model_name in _NLP_CACHE:
        return _NLP_CACHE[model_name]
    try:
        import spacy
    except ImportError as e:
        raise ImportError(
            "spaCy is not installed. To use tokeniser='spacy', run:\n"
            "  pip install spacy --break-system-packages\n"
            "  python -m spacy download en_core_web_sm"
        ) from e
    try:
        # Disable parser/NER/textcat — we only need tokeniser + tagger + lemmatiser.
        nlp = spacy.load(model_name, disable=["parser", "ner", "textcat"])
    except OSError as e:
        raise OSError(
            f"spaCy model '{model_name}' is not installed. Run:\n"
            f"  python -m spacy download {model_name}"
        ) from e
    # Long documents — bump max_length so we don't need to chunk the corpus.
    nlp.max_length = 5_000_000
    _NLP_CACHE[model_name] = nlp
    return nlp


def spacy_version_info(nlp) -> str:
    """Return a one-line string suitable for embedding in a project memo."""
    try:
        import spacy
        meta = nlp.meta
        return (f"spaCy {spacy.__version__}; "
                f"model {meta.get('name','?')} v{meta.get('version','?')}")
    except Exception:
        return "spaCy (version unknown)"


def tokenise_with_lemmas(text: str, nlp) -> List[Tuple[str, str, int, int, int]]:
    """Tokenise `text` and return alphabetic tokens with their lemmas and
    character positions. Returns: list of (surface_lower, lemma_lower,
    char_start, char_end, token_index).

    `token_index` is contiguous across alphabetic tokens (skipped non-alphabetic
    tokens do not consume an index), so proximity windows count alphabetic
    tokens only — consistent with the regex matcher's behaviour.
    """
    if not text:
        return []
    doc = nlp(text)
    out = []
    idx = 0
    for tok in doc:
        if not tok.is_alpha:
            continue
        surface = tok.text.lower()
        lemma = (tok.lemma_ or tok.text).lower()
        out.append((surface, lemma, tok.idx, tok.idx + len(tok.text), idx))
        idx += 1
    return out


def _build_match_indexes(tokens, lemmas: Optional[List[str]],
                         stems: Optional[List[str]]) -> List[int]:
    """Return sorted list of token-indexes whose lemma is in `lemmas` OR whose
    surface form is in `stems`. Both inputs are lowercased."""
    lemma_set = {l.lower() for l in (lemmas or [])}
    stem_set = {s.lower() for s in (stems or [])}
    if not lemma_set and not stem_set:
        return []
    hits = []
    for surface, lemma, _cs, _ce, ti in tokens:
        if (lemma_set and lemma in lemma_set) or (stem_set and surface in stem_set):
            hits.append(ti)
    return sorted(hits)


def proximity_spans_lemma(text: str,
                          left_lemmas: Optional[List[str]],
                          right_lemmas: Optional[List[str]],
                          max_token_distance: int,
                          padding_tokens: int,
                          nlp,
                          left_stems: Optional[List[str]] = None,
                          right_stems: Optional[List[str]] = None
                          ) -> List[Tuple[int, int]]:
    """Find every pair (li, ri) of alphabetic-token indexes such that
       |li - ri| <= max_token_distance, where li is in the union of `left_lemmas`
       and `left_stems`, and ri is in the union of `right_lemmas` and
       `right_stems`. Emit a span covering both tokens (in document order),
       padded by `padding_tokens` on each side. Returns character offsets.
    """
    if not text:
        return []
    tokens = tokenise_with_lemmas(text, nlp)
    if not tokens:
        return []
    left_idxs = _build_match_indexes(tokens, left_lemmas, left_stems)
    right_idxs = _build_match_indexes(tokens, right_lemmas, right_stems)
    if not left_idxs or not right_idxs:
        return []
    spans = []
    for li in left_idxs:
        lo = bisect.bisect_left(right_idxs, li - max_token_distance)
        hi = bisect.bisect_right(right_idxs, li + max_token_distance)
        for ri in right_idxs[lo:hi]:
            if li == ri:
                continue
            a, b = (li, ri) if li < ri else (ri, li)
            i0 = max(0, a - padding_tokens)
            i1 = min(len(tokens) - 1, b + padding_tokens)
            spans.append((tokens[i0][2], tokens[i1][3]))
    return spans


def phrase_spans_lemma(text: str,
                       lemma_phrases: List[str],
                       padding_tokens: int,
                       nlp) -> List[Tuple[int, int]]:
    """Match multi-token *lemma sequences* against the text. Each phrase is a
    whitespace-separated list of lemma headwords; e.g. 'serve leadership'
    matches both 'serves leadership' and 'serving leadership' (because
    serves|serving lemmatise to 'serve').

    Returns character spans padded by `padding_tokens` either side.
    """
    if not text or not lemma_phrases:
        return []
    tokens = tokenise_with_lemmas(text, nlp)
    if not tokens:
        return []
    lemma_seq = [t[1] for t in tokens]
    spans = []
    for phrase in lemma_phrases:
        phrase_lemmas = [w.lower() for w in phrase.split() if w]
        if not phrase_lemmas:
            continue
        n = len(phrase_lemmas)
        for i in range(0, len(lemma_seq) - n + 1):
            if lemma_seq[i:i + n] == phrase_lemmas:
                i0 = max(0, i - padding_tokens)
                i1 = min(len(tokens) - 1, i + n - 1 + padding_tokens)
                spans.append((tokens[i0][2], tokens[i1][3]))
    return spans


def merge_spans(spans, gap: int = 0):
    """Merge overlapping/adjacent character spans (gap=0 → only true overlaps)."""
    if not spans:
        return []
    spans = sorted(spans)
    out = [spans[0]]
    for a, b in spans[1:]:
        pa, pb = out[-1]
        if a <= pb + gap:
            out[-1] = (pa, max(pb, b))
        else:
            out.append((a, b))
    return out
