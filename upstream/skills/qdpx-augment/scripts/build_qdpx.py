#!/usr/bin/env python3
"""build_qdpx.py — see SKILL.md changelog for v1.3.0 changes (preserve_user_codings, spaCy lemma matcher)."""
import os, re, sys, uuid, json, bisect, zipfile, argparse, tempfile, shutil
from datetime import datetime, timezone
from lxml import etree

NS = "urn:QDA-XML:project:1.0"
NSMAP_NVIVO = {'xsd': 'http://www.w3.org/2001/XMLSchema',
               'xsi': 'http://www.w3.org/2001/XMLSchema-instance',
               None: NS}
def Q(tag): return f"{{{NS}}}{tag}"
def now_utc(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def new_guid(): return str(uuid.uuid4())

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(THIS_DIR)
DEFAULT_XSD = os.path.join(SKILL_DIR, 'assets', 'Project.xsd')

VERSION = "1.3.2"
SCRIPT_MARKER_PREFIX = "__qdpx_v1.3__"

_XML_INVALID_RE = re.compile(
    "[" + "".join(chr(c) for c in range(0x00, 0x20) if c not in (0x09, 0x0a, 0x0d))
    + "\uD800-\uDFFF￾￿]"
)
def sanitise_xml(text): return _XML_INVALID_RE.sub("", text)
TOKEN_REGEX = re.compile(r"[A-Za-z][A-Za-z'\-]*")

# --- regex matchers (v1.2 baseline) ---
def _tokenise(text):
    return [(m.group().lower(), m.start(), m.end()) for m in TOKEN_REGEX.finditer(text)]
def _phrase_spans(text, patterns, padding):
    if not text: return []
    tokens = _tokenise(text)
    if not tokens: return []
    spans = []
    for pat in patterns:
        for m in re.finditer(pat, text, re.IGNORECASE):
            ms, me = m.span()
            first_tok = next((i for i,(_,a,b) in enumerate(tokens) if b > ms), None)
            last_tok = None
            for i,(_,a,b) in enumerate(tokens):
                if a < me: last_tok = i
            if first_tok is None or last_tok is None: continue
            i0 = max(0, first_tok - padding)
            i1 = min(len(tokens)-1, last_tok + padding)
            spans.append((tokens[i0][1], tokens[i1][2]))
    return spans
def _proximity_spans(text, left_stems, right_stems, max_distance, padding):
    if not text: return []
    tokens = _tokenise(text)
    if not tokens: return []
    left_set = {s.lower() for s in left_stems}
    right_set = {s.lower() for s in right_stems}
    left_idxs = [i for i,(t,_,_) in enumerate(tokens) if t in left_set]
    right_idxs = sorted([i for i,(t,_,_) in enumerate(tokens) if t in right_set])
    spans = []
    for li in left_idxs:
        lo = bisect.bisect_left(right_idxs, li - max_distance)
        hi = bisect.bisect_right(right_idxs, li + max_distance)
        for ri in right_idxs[lo:hi]:
            if li == ri: continue
            a, b = (li, ri) if li < ri else (ri, li)
            i0 = max(0, a - padding)
            i1 = min(len(tokens)-1, b + padding)
            spans.append((tokens[i0][1], tokens[i1][2]))
    return spans
def _merge(spans):
    if not spans: return []
    spans = sorted(spans)
    out = [spans[0]]
    for a,b in spans[1:]:
        pa,pb = out[-1]
        if a <= pb: out[-1] = (pa, max(pb, b))
        else: out.append((a, b))
    return out

# --- v1.3 tokeniser dispatch ---
def compute_spans(text, code_spec, tokeniser="regex", nlp=None):
    method = code_spec.get('method')
    if method is None and code_spec.get('patterns'): method = 'phrase'
    pad = int(code_spec.get('context_padding_tokens', 10))
    if tokeniser == "spacy":
        from lemma_matcher import (proximity_spans_lemma, phrase_spans_lemma,
                                   merge_spans as lemma_merge)
        if method == 'proximity':
            spans = proximity_spans_lemma(
                text,
                left_lemmas=code_spec.get('left_lemmas'),
                right_lemmas=code_spec.get('right_lemmas'),
                max_token_distance=int(code_spec.get('max_token_distance', 50)),
                padding_tokens=pad, nlp=nlp,
                left_stems=code_spec.get('left_stems'),
                right_stems=code_spec.get('right_stems'))
            return lemma_merge(spans)
        if method == 'phrase':
            spans = []
            if code_spec.get('lemma_phrases'):
                spans.extend(phrase_spans_lemma(text, code_spec['lemma_phrases'], pad, nlp))
            if code_spec.get('patterns'):
                spans.extend(_phrase_spans(text, code_spec['patterns'], pad))
            return lemma_merge(spans)
        return []
    if method == 'phrase':
        return _merge(_phrase_spans(text, code_spec.get('patterns', []), pad))
    if method == 'proximity':
        return _merge(_proximity_spans(text, code_spec.get('left_stems', []),
                                       code_spec.get('right_stems', []),
                                       int(code_spec.get('max_token_distance', 50)), pad))
    return []

def make_root(spec, user_guid):
    NOW = now_utc()
    root = etree.Element(Q("Project"), nsmap=NSMAP_NVIVO)
    root.set("name", spec.get("project_name", "REFI-QDA build"))
    root.set("origin", f"qdpx-augment build_qdpx.py v{VERSION}")
    root.set("creatingUserGUID", user_guid); root.set("creationDateTime", NOW)
    root.set("modifyingUserGUID", user_guid); root.set("modifiedDateTime", NOW)
    root.set("basePath", "")
    return root
def add_users(root, user_name, user_guid):
    users = etree.SubElement(root, Q("Users"))
    u = etree.SubElement(users, Q("User"))
    u.set("guid", user_guid); u.set("name", user_name)

def add_codebook(root, code_specs):
    cb = etree.SubElement(root, Q("CodeBook"))
    codes = etree.SubElement(cb, Q("Codes"))
    leaves = []; name_to_guid = {}; path_to_guid = {}
    def emit(parent_el, spec, parent_path):
        c = etree.SubElement(parent_el, Q("Code"))
        c.set("guid", new_guid()); c.set("name", spec["name"])
        c.set("isCodable", "true" if spec.get("is_codable", True) else "false")
        full_path = parent_path + (spec["name"],)
        name_to_guid[spec["name"]] = c.get("guid")
        path_to_guid[full_path] = c.get("guid")
        if "children" in spec:
            for ch in spec["children"]:
                emit(c, ch, full_path)
        if spec.get("is_codable", True) and (spec.get("method") or spec.get("patterns")
                                              or spec.get("lemma_phrases")):
            leaves.append((spec["name"], c.get("guid"), spec))
    for s in code_specs or []:
        emit(codes, s, ())
    return leaves, name_to_guid, path_to_guid, codes

def _read_sources_from_folder(spec, work_dir, NOW, user_guid):
    records = []; bundle = []
    src_by_cat = {c: [] for c in spec["categories"]}
    fname_re = re.compile(spec["filename_filter"]) if spec.get("filename_filter") else None
    total_chars = total_stripped = 0
    for category in spec["categories"]:
        sub = spec["category_subpath"].format(cat=category)
        cat_dir = os.path.join(spec["source_root"], sub)
        if not os.path.isdir(cat_dir):
            print(f"  WARN: missing category dir: {cat_dir}"); continue
        for fname in sorted(os.listdir(cat_dir)):
            if not fname.lower().endswith('.txt'): continue
            if fname_re and not fname_re.match(fname): continue
            host_path = os.path.join(cat_dir, fname)
            with open(host_path, 'rb') as f: raw = f.read()
            try: text = raw.decode('utf-8')
            except UnicodeDecodeError: text = raw.decode('utf-8', errors='replace')
            clean = sanitise_xml(text)
            stripped = len(text) - len(clean)
            total_chars += len(clean); total_stripped += stripped
            case_name = fname[:-4]; sguid = new_guid()
            records.append((case_name, sguid, category, clean))
            src_by_cat[category].append(sguid)
            os.makedirs(os.path.join(work_dir, "Sources"), exist_ok=True)
            out_txt = os.path.join(work_dir, "Sources", f"{sguid}.txt")
            with open(out_txt, 'wb') as f: f.write(clean.encode('utf-8'))
            bundle.append((f"Sources/{sguid}.txt", out_txt))
    return records, bundle, src_by_cat, total_chars, total_stripped

def _read_sources_from_qdpx(spec, work_dir, NOW, user_guid):
    in_path = spec["input_qdpx"]
    preserve_guids = bool(spec.get("preserve_source_guids", True))
    pres_codings = bool(spec.get("preserve_user_codings", False))
    records = []; bundle = []; src_by_cat = {}
    total_chars = total_stripped = 0
    user_codings = []; old_code_name_by_guid = {}
    with zipfile.ZipFile(in_path) as zf:
        with zf.open('project.qde') as f: tree = etree.parse(f)
        root = tree.getroot()
        cat_by_sguid = {}
        sets_el = root.find(f"{{{NS}}}Sets")
        if sets_el is not None:
            for s in sets_el:
                cname = s.get('name'); src_by_cat[cname] = []
                for ms in s.findall(f"{{{NS}}}MemberSource"):
                    cat_by_sguid[ms.get('targetGUID')] = cname
        if pres_codings:
            cb = root.find(f"{{{NS}}}CodeBook")
            if cb is not None:
                cr = cb.find(f"{{{NS}}}Codes")
                if cr is not None:
                    def walk(el, path):
                        for c in el.findall(f"{{{NS}}}Code"):
                            full = path + (c.get('name'),)
                            old_code_name_by_guid[c.get('guid')] = (c.get('name'), full)
                            walk(c, full)
                    walk(cr, ())
        for ts in root.findall(f"{{{NS}}}Sources/{{{NS}}}TextSource"):
            old_sguid = ts.get('guid'); name = ts.get('name')
            ptp = ts.get('plainTextPath', '').replace('internal://', 'Sources/')
            try: raw = zf.read(ptp)
            except KeyError:
                print(f"  WARN: bundled .txt missing for {name}: {ptp}"); continue
            text = raw.decode('utf-8', errors='replace')
            clean = sanitise_xml(text)
            stripped = len(text) - len(clean)
            total_chars += len(clean); total_stripped += stripped
            new_sguid = old_sguid if preserve_guids else new_guid()
            category = cat_by_sguid.get(old_sguid)
            records.append((name, new_sguid, category, clean))
            if category: src_by_cat.setdefault(category, []).append(new_sguid)
            os.makedirs(os.path.join(work_dir, "Sources"), exist_ok=True)
            out_txt = os.path.join(work_dir, "Sources", f"{new_sguid}.txt")
            with open(out_txt, 'wb') as f: f.write(clean.encode('utf-8'))
            bundle.append((f"Sources/{new_sguid}.txt", out_txt))
            if pres_codings:
                for pts in ts.findall(f"{{{NS}}}PlainTextSelection"):
                    sel_name = pts.get('name', '') or ''
                    if sel_name.startswith(SCRIPT_MARKER_PREFIX): continue
                    a = int(pts.get('startPosition', 0))
                    b = int(pts.get('endPosition', 0))
                    for cod in pts.findall(f"{{{NS}}}Coding"):
                        cref = cod.find(f"{{{NS}}}CodeRef")
                        if cref is None: continue
                        old_cguid = cref.get('targetGUID')
                        cnp = old_code_name_by_guid.get(old_cguid)
                        if cnp is None:
                            user_codings.append({
                                'sguid_new': new_sguid, 'start': a, 'end': b,
                                'name': sel_name,
                                'old_code_name': f"<orphan-guid:{old_cguid[:8]}>",
                                'old_code_path': (f"<orphan-guid:{old_cguid[:8]}>",)})
                        else:
                            on, op = cnp
                            user_codings.append({
                                'sguid_new': new_sguid, 'start': a, 'end': b,
                                'name': sel_name, 'old_code_name': on, 'old_code_path': op})
    if pres_codings:
        print(f"  Surfaced {len(user_codings)} user coding(s) from input .qdpx for carry-forward")
    return records, bundle, src_by_cat, total_chars, total_stripped, user_codings

def _key_for_code_marker(code_spec):
    return f"{code_spec.get('method', 'phrase')}:{code_spec.get('name', 'unknown')}"[:120]

def emit_sources(root, records, leaves, NOW, user_guid, tokeniser="regex", nlp=None):
    sources = etree.SubElement(root, Q("Sources"))
    code_totals = {name: 0 for name, _, _ in leaves}
    code_doc_ranges = {name: set() for name, _, _ in leaves}
    sguid_to_textsource = {}
    for case_name, sguid, _category, text in records:
        ts = etree.SubElement(sources, Q("TextSource"))
        ts.set("guid", sguid); ts.set("name", case_name)
        ts.set("plainTextPath", f"internal://{sguid}.txt")
        ts.set("creatingUser", user_guid); ts.set("creationDateTime", NOW)
        ts.set("modifyingUser", user_guid); ts.set("modifiedDateTime", NOW)
        etree.SubElement(ts, Q("Description"))
        sguid_to_textsource[sguid] = ts
        for code_name, cguid, code_spec in leaves:
            spans = compute_spans(text, code_spec, tokeniser=tokeniser, nlp=nlp)
            if not spans: continue
            code_totals[code_name] += len(spans)
            code_doc_ranges[code_name].add(case_name)
            marker = SCRIPT_MARKER_PREFIX + _key_for_code_marker(code_spec)
            for (a, b) in spans:
                pts = etree.SubElement(ts, Q("PlainTextSelection"))
                pts.set("guid", new_guid()); pts.set("name", marker)
                pts.set("startPosition", str(a)); pts.set("endPosition", str(b))
                pts.set("creatingUser", user_guid); pts.set("creationDateTime", NOW)
                pts.set("modifyingUser", user_guid); pts.set("modifiedDateTime", NOW)
                etree.SubElement(pts, Q("Description"))
                cod = etree.SubElement(pts, Q("Coding"))
                cod.set("guid", new_guid()); cod.set("creatingUser", user_guid)
                cod.set("creationDateTime", NOW)
                cref = etree.SubElement(cod, Q("CodeRef")); cref.set("targetGUID", cguid)
    return code_totals, code_doc_ranges, sguid_to_textsource

def add_sets(root, src_by_cat):
    sets_el = etree.SubElement(root, Q("Sets"))
    for category, guids in src_by_cat.items():
        if not guids: continue
        s = etree.SubElement(sets_el, Q("Set"))
        s.set("guid", new_guid()); s.set("name", category)
        etree.SubElement(s, Q("Description"))
        for g in guids:
            ms = etree.SubElement(s, Q("MemberSource")); ms.set("targetGUID", g)

def carry_forward_user_codings(codes_root_el, sguid_to_ts, name_to_guid, path_to_guid,
                               user_codings, strategy, NOW, user_guid):
    summary = {'preserved_total': 0, 'mapped_by_name': 0, 'mapped_by_path': 0,
               'orphaned': 0, 'dropped_no_source': 0, 'per_code': {}}
    if not user_codings: return summary
    orphan_root_el = None
    orphan_child_guid_by_name = {}
    def ensure_orphan_root():
        nonlocal orphan_root_el
        if orphan_root_el is None:
            c = etree.SubElement(codes_root_el, Q("Code"))
            c.set("guid", new_guid()); c.set("name", "Carried-forward (orphaned)")
            c.set("isCodable", "false"); orphan_root_el = c
        return orphan_root_el
    def ensure_orphan_child(name):
        if name in orphan_child_guid_by_name: return orphan_child_guid_by_name[name]
        root_el = ensure_orphan_root()
        ch = etree.SubElement(root_el, Q("Code"))
        gid = new_guid()
        ch.set("guid", gid); ch.set("name", name); ch.set("isCodable", "true")
        orphan_child_guid_by_name[name] = gid
        return gid
    def resolve(uc):
        if strategy == "merge_by_code_path":
            tg = path_to_guid.get(uc['old_code_path'])
            if tg: return tg, 'path'
            return ensure_orphan_child(uc['old_code_name']), 'orphan'
        if strategy == "copy_all_to_orphan_node":
            return ensure_orphan_child(uc['old_code_name']), 'orphan'
        if uc['old_code_name'] in name_to_guid:
            return name_to_guid[uc['old_code_name']], 'name'
        if uc['old_code_path'] in path_to_guid:
            return path_to_guid[uc['old_code_path']], 'path'
        return ensure_orphan_child(uc['old_code_name']), 'orphan'
    for uc in user_codings:
        ts = sguid_to_ts.get(uc['sguid_new'])
        if ts is None: summary['dropped_no_source'] += 1; continue
        target_guid, how = resolve(uc)
        if target_guid is None: summary['orphaned'] += 1; continue
        pts = etree.SubElement(ts, Q("PlainTextSelection"))
        pts.set("guid", new_guid()); pts.set("name", uc.get('name') or "")
        pts.set("startPosition", str(int(uc['start']))); pts.set("endPosition", str(int(uc['end'])))
        pts.set("creatingUser", user_guid); pts.set("creationDateTime", NOW)
        pts.set("modifyingUser", user_guid); pts.set("modifiedDateTime", NOW)
        etree.SubElement(pts, Q("Description"))
        cod = etree.SubElement(pts, Q("Coding"))
        cod.set("guid", new_guid()); cod.set("creatingUser", user_guid)
        cod.set("creationDateTime", NOW)
        cref = etree.SubElement(cod, Q("CodeRef")); cref.set("targetGUID", target_guid)
        summary['preserved_total'] += 1
        if how == 'name':   summary['mapped_by_name'] += 1
        elif how == 'path': summary['mapped_by_path'] += 1
        elif how == 'orphan': summary['orphaned'] += 1
        summary['per_code'][uc['old_code_name']] = summary['per_code'].get(uc['old_code_name'], 0) + 1
    return summary

# --- case classification (folder mode only) ---
def compute_derived(spec, source_value):
    derive = spec.get('derive')
    if derive is None: return source_value
    if derive == 'replace_map':
        m = spec.get('map', {})
        if source_value is None: return None
        s = str(source_value).strip()
        return m.get(s, s)
    if derive == 'primary_category':
        if source_value is None: return spec.get('fallback_none')
        s = str(source_value)
        matches = [v for v in spec.get('values', [])
                   if re.search(rf'\b{re.escape(v)}\b', s, re.I)]
        if len(matches) == 1: return spec.get('fallback_single') or matches[0]
        if len(matches) > 1:  return spec.get('fallback_multi')
        return spec.get('fallback_none')
    if derive == 'has_token':
        if source_value is None: return False
        return bool(re.search(rf'\b{re.escape(spec["token"])}\b', str(source_value), re.I))
    raise ValueError(f"Unknown derive method: {derive}")
def emit_var_value(parent_el, var_guid, value, vtype):
    if value is None or value == '': return False
    vv = etree.SubElement(parent_el, Q('VariableValue'))
    ref = etree.SubElement(vv, Q('VariableRef')); ref.set('targetGUID', var_guid)
    if vtype == 'Boolean':
        v = etree.SubElement(vv, Q('BooleanValue')); v.text = 'true' if bool(value) else 'false'
    elif vtype == 'Integer':
        try: iv = int(value)
        except (ValueError, TypeError): parent_el.remove(vv); return False
        v = etree.SubElement(vv, Q('IntegerValue')); v.text = str(iv)
    elif vtype == 'Float':
        try: fv = float(value)
        except (ValueError, TypeError): parent_el.remove(vv); return False
        v = etree.SubElement(vv, Q('FloatValue')); v.text = repr(fv)
    elif vtype in ('Date', 'DateTime'):
        v = etree.SubElement(vv, Q(f'{vtype}Value')); v.text = str(value)
    else:
        v = etree.SubElement(vv, Q('TextValue')); v.text = str(value)
    return True
def add_case_classification(root, spec, records):
    cc = spec.get("case_classification")
    if not cc: return 0, 0, 0
    try: import openpyxl
    except ImportError: sys.exit("ERROR: openpyxl required for case_classification.")
    variables_el = etree.SubElement(root, Q('Variables'))
    var_guids = {}
    for vspec in cc['variables']:
        name = f"{cc['name_prefix']}:{vspec['name']}"
        gid = new_guid()
        ve = etree.SubElement(variables_el, Q('Variable'))
        ve.set('guid', gid); ve.set('name', name); ve.set('typeOfVariable', vspec['type'])
        var_guids[vspec['name']] = gid
    wb = openpyxl.load_workbook(cc['spreadsheet'], data_only=True)
    ws = wb[cc['sheet']]
    hdr = {}
    for c in range(1, ws.max_column + 1):
        v = ws.cell(row=1, column=c).value
        if isinstance(v, str): hdr[v] = c
    id_col = cc['case_id_column']; id_fmt = cc.get('case_id_format')
    ss_by_id = {}
    for r in range(2, ws.max_row + 1):
        raw = ws.cell(row=r, column=hdr[id_col]).value
        if raw is None or str(raw).strip() == '': continue
        if id_fmt:
            try: sid = format(int(str(raw).strip()), id_fmt)
            except ValueError: sid = str(raw).strip()
        else: sid = str(raw).strip()
        ss_by_id[sid] = {h: ws.cell(row=r, column=c).value for h, c in hdr.items()}
    cases_el = etree.SubElement(root, Q('Cases'))
    case_pat = re.compile(cc['case_name_pattern'])
    cases_added = vv_added = 0
    for case_name, sguid, _category, _text in records:
        m = case_pat.match(case_name)
        if not m: continue
        sid = m.group(1); row = ss_by_id.get(sid)
        c = etree.SubElement(cases_el, Q('Case'))
        c.set('guid', new_guid()); c.set('name', case_name)
        etree.SubElement(c, Q('Description'))
        n = 0
        if row is not None:
            for vspec in cc['variables']:
                src_col = vspec.get('ss_column') or vspec.get('from')
                source_value = row.get(src_col) if src_col else None
                value = compute_derived(vspec, source_value) if vspec.get('derive') else source_value
                if emit_var_value(c, var_guids[vspec['name']], value, vspec['type']):
                    n += 1
        sref = etree.SubElement(c, Q('SourceRef')); sref.set('targetGUID', sguid)
        cases_added += 1; vv_added += n
    return len(cc['variables']), cases_added, vv_added

def add_description(root, summary):
    d = etree.SubElement(root, Q("Description")); d.text = summary
def serialise(root):
    body = etree.tostring(root, pretty_print=True, encoding='utf-8', xml_declaration=False)
    return b'<?xml version="1.0" encoding="utf-8"?>\n' + body

def build(spec_path):
    with open(spec_path, encoding='utf-8-sig') as f: spec = json.load(f)
    user_guid = spec.get("user_guid", "auto")
    if user_guid == "auto": user_guid = new_guid()
    user_name = spec.get("user_name", "user")
    out_qdpx  = spec["output_qdpx"]
    sys.path.insert(0, THIS_DIR)
    from output_guard import warn_if_web_served
    warn_if_web_served(out_qdpx)
    xsd_path  = spec.get("xsd_path", DEFAULT_XSD)
    NOW = now_utc()
    tokeniser = spec.get("tokeniser", "regex")
    nlp = None; spacy_info = None
    if tokeniser == "spacy":
        sys.path.insert(0, THIS_DIR)
        from lemma_matcher import load_nlp, spacy_version_info
        model = spec.get("spacy_model", "en_core_web_sm")
        print(f"Loading spaCy model: {model} ...")
        nlp = load_nlp(model)
        spacy_info = spacy_version_info(nlp)
        print(f"  {spacy_info}")
    work = tempfile.mkdtemp(prefix='qdpx_build_')
    try:
        root = make_root(spec, user_guid)
        add_users(root, user_name, user_guid)
        leaves, name_to_guid, path_to_guid, codes_root_el = add_codebook(root, spec.get("codes", []))
        user_codings = []
        if spec.get("input_qdpx"):
            print(f"Reading sources from existing .qdpx: {spec['input_qdpx']}")
            records, bundle, src_by_cat, total_chars, total_stripped, user_codings = \
                _read_sources_from_qdpx(spec, work, NOW, user_guid)
        else:
            print(f"Reading sources from folder: {spec.get('source_root')}")
            records, bundle, src_by_cat, total_chars, total_stripped = \
                _read_sources_from_folder(spec, work, NOW, user_guid)
        code_totals, code_doc_ranges, sguid_to_ts = \
            emit_sources(root, records, leaves, NOW, user_guid, tokeniser=tokeniser, nlp=nlp)
        carry_summary = {}
        if spec.get("preserve_user_codings"):
            strategy = spec.get("user_coding_strategy", "merge_by_code_name")
            print(f"Carrying forward user codings with strategy: {strategy}")
            carry_summary = carry_forward_user_codings(
                codes_root_el, sguid_to_ts, name_to_guid, path_to_guid,
                user_codings, strategy, NOW, user_guid)
            print(f"  preserved={carry_summary['preserved_total']}  by_name={carry_summary['mapped_by_name']}  "
                  f"by_path={carry_summary['mapped_by_path']}  orphaned={carry_summary['orphaned']}  "
                  f"dropped_no_source={carry_summary['dropped_no_source']}")
        if spec.get("use_sets", True): add_sets(root, src_by_cat)
        n_vars, n_cases, n_vv = add_case_classification(root, spec, records)
        memo = (spec.get("description") or f"Built by qdpx-augment build_qdpx.py v{VERSION}") + "\n\n"
        if spacy_info: memo += f"Tokeniser: spaCy ({spacy_info})\n"
        memo += f"Sources: {len(records)} TextSource(s)\n"
        for cat, guids in src_by_cat.items():
            memo += f"  {cat}: {len(guids)}\n"
        memo += f"Total text chars: {total_chars:,}  (stripped {total_stripped} XML-illegal char(s))\n"
        if code_totals:
            memo += "Pre-coding totals:\n"
            for k, v in sorted(code_totals.items(), key=lambda x: -x[1]):
                memo += f"  {v:>6} segs in {len(code_doc_ranges[k]):>2} sources × {k}\n"
        if carry_summary.get('preserved_total'):
            memo += (f"Carried-forward user codings: {carry_summary['preserved_total']} total "
                     f"(by_name={carry_summary['mapped_by_name']}, by_path={carry_summary['mapped_by_path']}, "
                     f"orphaned={carry_summary['orphaned']})\n")
            for cn, n in sorted(carry_summary['per_code'].items(), key=lambda x: -x[1])[:30]:
                memo += f"  {n:>5} carried × {cn}\n"
        if n_vars or n_cases:
            memo += f"Case classification: {n_vars} vars, {n_cases} cases, {n_vv} attribute values\n"
        add_description(root, memo)
        # --- canonical top-level ordering fix (ProjectType sequence) ---
        _ORDER = ['Users','CodeBook','Variables','Cases','Sources','Notes','Links','Sets','Graphs','Description','NoteRef']
        def _rank(el):
            tag = etree.QName(el).localname
            return _ORDER.index(tag) if tag in _ORDER else len(_ORDER)
        children = sorted(list(root), key=_rank)  # stable sort preserves relative order
        for ch in children: root.remove(ch)
        for ch in children: root.append(ch)
        # ---------------------------------------------------------------
        qde_bytes = serialise(root)
        qde_path = os.path.join(work, 'project.qde')
        with open(qde_path, 'wb') as f: f.write(qde_bytes)
        print(f"\nproject.qde size: {len(qde_bytes):,} bytes")
        print(f"Sources: {sum(len(v) for v in src_by_cat.values())} categorised, {len(records)} total")
        if code_totals:
            print("Top 20 codes by selection count:")
            for k, v in sorted(code_totals.items(), key=lambda x: -x[1])[:20]:
                print(f"  {v:>5} segs / {len(code_doc_ranges[k]):>2} src  ×  {k}")
        print("\nValidating against canonical Project.xsd ...")
        xsd = etree.XMLSchema(etree.parse(xsd_path))
        if not xsd.validate(etree.fromstring(qde_bytes)):
            print("  XSD validation: FAIL")
            for e in xsd.error_log[:10]:
                print(f"    line {e.line}: {e.message[:200]}")
            sys.exit(1)
        print("  XSD validation: PASS")
        if os.path.exists(out_qdpx):
            try: os.remove(out_qdpx)
            except OSError as e: print(f"  warn: could not remove old output: {e}")
        with zipfile.ZipFile(out_qdpx, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(qde_path, arcname='project.qde')
            for arc, host in bundle:
                zf.write(host, arcname=arc)
        print(f"\nOutput: {out_qdpx}  ({os.path.getsize(out_qdpx):,} bytes)")
        bad = 0
        with zipfile.ZipFile(out_qdpx) as zf:
            for name in zf.namelist():
                if name.startswith('Sources/'):
                    d = zf.read(name)
                    bad += sum(1 for b in d if b<0x20 and b not in (0x09,0x0a,0x0d))
        print(f"Bundled .txt control-char count: {bad} (must be 0)")
    finally:
        shutil.rmtree(work, ignore_errors=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec', help='Path to build spec JSON')
    args = p.parse_args()
    build(args.spec)
if __name__ == '__main__':
    main()
