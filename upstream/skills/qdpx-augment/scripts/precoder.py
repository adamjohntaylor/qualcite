#!/usr/bin/env python3
"""precoder.py — compute candidate coded segments for a REFI-QDA project.
v1.3: tokeniser dispatch (regex|spacy) for compute_matches.
"""
import sys, os, re, bisect, json, argparse, tempfile, zipfile, shutil, atexit
from xml.etree import ElementTree as ET

NS = {'q': 'urn:QDA-XML:project:1.0'}
TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z'\-]*")

def tokens_with_positions(text):
    return [(m.group().lower(), m.start(), m.end(), i)
            for i, m in enumerate(TOKEN_RE.finditer(text))]

def merge_spans(spans, gap=0):
    if not spans: return []
    spans = sorted(spans)
    out = []
    for lo, hi in spans:
        if out and lo <= out[-1][1] + gap:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out

def _phrase_matches(text, tokens, patterns, case_sensitive, padding):
    spans = []
    flags = 0 if case_sensitive else re.IGNORECASE
    for pat in patterns:
        for m in re.finditer(pat, text, flags):
            cs, ce = m.start(), m.end()
            tok_lo = next((t[3] for t in tokens if t[1] <= cs <= t[2]), None)
            if tok_lo is None: tok_lo = next((t[3] for t in tokens if t[2] >= cs), None)
            tok_hi = next((t[3] for t in reversed(tokens) if t[1] <= ce - 1 <= t[2]), None)
            if tok_hi is None: tok_hi = next((t[3] for t in reversed(tokens) if t[1] <= ce), None)
            if tok_lo is None or tok_hi is None: continue
            tok_lo_pad = max(0, tok_lo - padding)
            tok_hi_pad = min(len(tokens) - 1, tok_hi + padding)
            spans.append((tokens[tok_lo_pad][1], tokens[tok_hi_pad][2]))
    return spans

def _proximity_matches(tokens, left_stems, right_stems, max_distance, padding):
    left_set = {s.lower() for s in left_stems}
    right_set = {s.lower() for s in right_stems}
    left_positions = sorted([t[3] for t in tokens if t[0] in left_set])
    right_positions = sorted([t[3] for t in tokens if t[0] in right_set])
    spans = []
    for li in left_positions:
        lo = bisect.bisect_left(right_positions, li - max_distance)
        hi = bisect.bisect_right(right_positions, li + max_distance)
        for ri in right_positions[lo:hi]:
            if li == ri: continue
            a, b = (li, ri) if li < ri else (ri, li)
            a_pad = max(0, a - padding)
            b_pad = min(len(tokens) - 1, b + padding)
            spans.append((tokens[a_pad][1], tokens[b_pad][2]))
    return spans

def _source_text_path(source_el):
    tag = source_el.tag.split('}')[-1]
    if tag == 'TextSource': return source_el.get('plainTextPath')
    if tag == 'PDFSource':
        rep = source_el.find('q:Representation', NS)
        return rep.get('plainTextPath') if rep is not None else None
    return None

def compute_matches(qdpx_path, precoding_specs, tokeniser="regex", spacy_model="en_core_web_sm"):
    """For each spec, compute candidate selections per source.
    v1.3: tokeniser={"regex"|"spacy"}.
    Returns: dict keyed by spec index → dict keyed by source_guid → list of (start, end).
    """
    nlp = None
    if tokeniser == "spacy":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from lemma_matcher import (load_nlp, proximity_spans_lemma,
                                   phrase_spans_lemma, merge_spans as lm_merge)
        nlp = load_nlp(spacy_model)

    tmp = tempfile.mkdtemp(prefix='precoder_')
    # The temp dir holds a full copy of the corpus text: remove it however we exit.
    atexit.register(shutil.rmtree, tmp, ignore_errors=True)
    with zipfile.ZipFile(qdpx_path) as zf:
        for name in zf.namelist():
            if name.endswith('.txt') and name.startswith('Sources/'):
                zf.extract(name, tmp)
        with zf.open('project.qde') as f: tree = ET.parse(f)
    root = tree.getroot()
    sources = root.find('q:Sources', NS)
    results = {i: {} for i in range(len(precoding_specs))}
    if sources is None: return results

    for s in sources:
        plain_path = _source_text_path(s)
        if not plain_path or not plain_path.startswith('internal://'): continue
        rel = plain_path[len('internal://'):]
        full = os.path.join(tmp, 'Sources', rel)
        if not os.path.exists(full): continue
        with open(full, 'r', encoding='utf-8', errors='replace') as f: text = f.read()
        tokens = tokens_with_positions(text)

        for spec_idx, spec in enumerate(precoding_specs):
            method = spec.get('method')
            padding = int(spec.get('context_padding_tokens', 10))
            merge = bool(spec.get('merge_overlapping', True))

            if tokeniser == "spacy":
                if method == 'proximity':
                    spans = proximity_spans_lemma(
                        text,
                        left_lemmas=spec.get('left_lemmas'),
                        right_lemmas=spec.get('right_lemmas'),
                        max_token_distance=int(spec.get('max_token_distance', 50)),
                        padding_tokens=padding, nlp=nlp,
                        left_stems=spec.get('left_stems'),
                        right_stems=spec.get('right_stems'))
                elif method == 'phrase':
                    spans = []
                    if spec.get('lemma_phrases'):
                        spans.extend(phrase_spans_lemma(
                            text, spec['lemma_phrases'], padding, nlp))
                    if spec.get('patterns'):
                        spans.extend(_phrase_matches(
                            text, tokens, spec['patterns'],
                            bool(spec.get('case_sensitive', False)), padding))
                else:
                    spans = []
                if merge: spans = lm_merge(spans)
            else:
                if method == 'phrase':
                    spans = _phrase_matches(
                        text, tokens, spec.get('patterns', []),
                        bool(spec.get('case_sensitive', False)), padding)
                elif method == 'proximity':
                    spans = _proximity_matches(
                        tokens, spec.get('left_stems', []), spec.get('right_stems', []),
                        int(spec.get('max_token_distance', 50)), padding)
                else:
                    spans = []
                if merge: spans = merge_spans(spans)

            if spans:
                results[spec_idx][s.get('guid')] = spans
    shutil.rmtree(tmp, ignore_errors=True)
    return results

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('qdpx', help='Path to .qdpx file')
    p.add_argument('patterns_json', help='Path to patterns JSON (list of precoding specs)')
    p.add_argument('--counts-only', action='store_true')
    p.add_argument('--tokeniser', default='regex', choices=['regex', 'spacy'])
    p.add_argument('--spacy-model', default='en_core_web_sm')
    args = p.parse_args()
    with open(args.patterns_json, encoding='utf-8-sig') as f: specs = json.load(f)
    if isinstance(specs, dict) and 'precoding' in specs: specs = specs['precoding']
    if not isinstance(specs, list):
        sys.stderr.write("Patterns JSON must be a list of precoding specs.\n"); sys.exit(2)
    with zipfile.ZipFile(args.qdpx) as zf:
        with zf.open('project.qde') as f: tree = ET.parse(f)
    root = tree.getroot()
    sources = root.find('q:Sources', NS)
    src_name = {s.get('guid'): s.get('name') for s in sources} if sources is not None else {}
    results = compute_matches(args.qdpx, specs,
                              tokeniser=args.tokeniser, spacy_model=args.spacy_model)
    for i, spec in enumerate(specs):
        label = spec.get('selection_name') or spec.get('code_name') or '(unnamed)'
        per_source = results.get(i, {})
        n_segs = sum(len(v) for v in per_source.values())
        n_srcs = len(per_source)
        print(f"\n[{i}] {label}  ({spec.get('method')})  [tokeniser={args.tokeniser}]")
        print(f"    {n_segs} segments across {n_srcs} sources")
        if not args.counts_only:
            for sg, spans in sorted(per_source.items(), key=lambda kv: src_name.get(kv[0], '')):
                print(f"      {src_name.get(sg, '?'):35s}  {len(spans)} spans")

if __name__ == '__main__':
    main()
