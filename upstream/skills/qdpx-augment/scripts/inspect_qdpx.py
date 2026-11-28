#!/usr/bin/env python3
"""
inspect_qdpx.py — print a structural summary of a REFI-QDA Project file.

Usage:
    python3 inspect_qdpx.py <input.qdpx> [--summary]

Without --summary, prints the full code tree with descendant counts and a per-code
selection count. With --summary, prints only top-level totals.
"""
import sys, zipfile, argparse
from collections import Counter
from xml.etree import ElementTree as ET

NS = {'q': 'urn:QDA-XML:project:1.0'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('qdpx', help='Path to .qdpx file')
    p.add_argument('--summary', action='store_true', help='Suppress per-code details')
    args = p.parse_args()

    with zipfile.ZipFile(args.qdpx) as zf:
        with zf.open('project.qde') as f:
            tree = ET.parse(f)

    root = tree.getroot()
    print(f"=== {args.qdpx} ===")
    print(f"Project name:   {root.get('name')!r}")
    print(f"Origin:         {root.get('origin')!r}")
    print(f"Created:        {root.get('creationDateTime')}")
    print(f"Last modified:  {root.get('modifiedDateTime')}")
    print()

    # Users
    users = root.find('q:Users', NS)
    n_users = 0 if users is None else len(users)
    print(f"--- Users ({n_users}) ---")
    if users is not None:
        for u in users:
            print(f"  {u.get('name')!r}  guid={u.get('guid')}")
    print()

    # Variables (optional)
    variables = root.find('q:Variables', NS)
    n_vars = 0 if variables is None else len(variables)
    print(f"--- Variables ({n_vars}) ---")
    if variables is not None and n_vars > 0:
        by_prefix = Counter()
        by_type = Counter()
        for v in variables:
            nm = v.get('name', '')
            prefix = nm.split(':', 1)[0] if ':' in nm else '<no prefix>'
            by_prefix[prefix] += 1
            by_type[v.get('typeOfVariable', '?')] += 1
        print(f"  By classification namespace: {dict(by_prefix)}")
        print(f"  By type: {dict(by_type)}")
        if not args.summary:
            for v in variables:
                print(f"    {v.get('name')!r:50s} {v.get('typeOfVariable')}")
    print()

    # Cases (optional)
    cases = root.find('q:Cases', NS)
    n_cases = 0 if cases is None else len(cases)
    print(f"--- Cases ({n_cases}) ---")
    if cases is not None and n_cases > 0:
        cases_with_vv = sum(1 for c in cases if c.find('q:VariableValue', NS) is not None)
        print(f"  Cases with at least one VariableValue: {cases_with_vv}")

    # Sources (optional)
    sources = root.find('q:Sources', NS)
    n_sources = 0 if sources is None else len(sources)
    print(f"\n--- Sources ({n_sources}) ---")
    pdf_selections = pt_selections = 0
    case_names = {c.get('name') for c in cases} if cases is not None else set()
    source_names = set()
    if sources is not None:
        src_types = Counter()
        for s in sources:
            tag = s.tag.split('}')[-1]
            src_types[tag] += 1
            source_names.add(s.get('name'))
        print(f"  By type: {dict(src_types)}")

        for s in sources:
            tag = s.tag.split('}')[-1]
            pdf_selections += len(s.findall('q:PDFSelection', NS))
            if tag == 'TextSource':
                pt_selections += len(s.findall('q:PlainTextSelection', NS))
            else:
                rep = s.find('q:Representation', NS)
                if rep is not None:
                    pt_selections += len(rep.findall('q:PlainTextSelection', NS))
        print(f"  Total PDFSelections: {pdf_selections}")
        print(f"  Total PlainTextSelections: {pt_selections}")

    # Case <-> Source name overlap
    if cases is not None and sources is not None and (case_names or source_names):
        both = case_names & source_names
        cases_only = case_names - source_names
        sources_only = source_names - case_names
        print(f"\n  Case names matching a same-named Source: {len(both)}")
        if cases_only:
            print(f"  Cases without a matching Source ({len(cases_only)}): "
                  f"{sorted(cases_only)[:5]}{' ...' if len(cases_only)>5 else ''}")
        if sources_only:
            print(f"  Sources without a matching Case ({len(sources_only)}): "
                  f"{sorted(sources_only)[:5]}{' ...' if len(sources_only)>5 else ''}")

    # CodeBook (optional)
    codebook = root.find('q:CodeBook', NS)
    if codebook is None:
        print(f"\n--- CodeBook (absent) ---")
    else:
        codes_root = codebook.find('q:Codes', NS)
        top_codes = [] if codes_root is None else codes_root.findall('q:Code', NS)
        print(f"\n--- CodeBook ({len(top_codes)} top-level codes) ---")

        def walk_count(c):
            n = 0
            for ch in c.findall('q:Code', NS):
                n += 1 + walk_count(ch)
            return n

        # Count selections per code
        sel_counts = Counter()
        if sources is not None:
            for s in sources:
                tag = s.tag.split('}')[-1]
                sel_iter = s.findall('q:PlainTextSelection', NS) if tag == 'TextSource' else []
                rep = s.find('q:Representation', NS)
                if rep is not None:
                    sel_iter = sel_iter + rep.findall('q:PlainTextSelection', NS)
                for sel in sel_iter:
                    for cod in sel.findall('q:Coding', NS):
                        cref = cod.find('q:CodeRef', NS)
                        if cref is not None:
                            sel_counts[cref.get('targetGUID')] += 1
                for sel in s.findall('q:PDFSelection', NS):
                    for cod in sel.findall('q:Coding', NS):
                        cref = cod.find('q:CodeRef', NS)
                        if cref is not None:
                            sel_counts[cref.get('targetGUID')] += 1

        for tc in top_codes:
            n_desc = walk_count(tc)
            n_sel  = sel_counts.get(tc.get('guid'), 0)
            def sum_desc_sel(c):
                total = sel_counts.get(c.get('guid'), 0)
                for ch in c.findall('q:Code', NS):
                    total += sum_desc_sel(ch)
                return total
            total_sel = sum_desc_sel(tc)
            print(f"  - {tc.get('name')!r:45s} "
                  f"descendants={n_desc:5d}  "
                  f"codable={'Y' if tc.get('isCodable')=='true' else 'N'}  "
                  f"selections(self)={n_sel}  selections(tree)={total_sel}")

    # Sets (optional)
    sets_el = root.find('q:Sets', NS)
    if sets_el is not None and len(sets_el) > 0:
        print(f"\n--- Sets ({len(sets_el)}) ---")
        for s in sets_el:
            n_src = len(s.findall('q:MemberSource', NS))
            n_code = len(s.findall('q:MemberCode', NS))
            print(f"  - {s.get('name')!r:30s}  sources={n_src}  codes={n_code}")

    # Description
    desc = root.find('q:Description', NS)
    desc_len = len(desc.text) if (desc is not None and desc.text) else 0
    print(f"\n--- Description: {desc_len} chars ---")
    if desc_len and not args.summary:
        excerpt = desc.text[:400].replace('\n', ' ')
        print(f"  {excerpt!r}{'...' if desc_len>400 else ''}")

    # ZIP contents summary
    print(f"\n--- ZIP contents ---")
    with zipfile.ZipFile(args.qdpx) as zf:
        names = zf.namelist()
    by_ext = Counter()
    for n in names:
        if '/' in n:
            ext = n.rsplit('.', 1)[-1] if '.' in n else '<noext>'
            by_ext[ext] += 1
    print(f"  Total entries: {len(names)}")
    print(f"  By extension under Sources/: {dict(by_ext)}")


if __name__ == '__main__':
    main()
