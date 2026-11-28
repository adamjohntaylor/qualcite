#!/usr/bin/env python3
"""augment_qdpx.py — augment a REFI-QDA project file additively.
v1.3: tokeniser dispatch (regex|spacy) — passes through to precoder.compute_matches."""
import sys, os, re, uuid, json, zipfile, argparse, tempfile, shutil, atexit
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

NS = "urn:QDA-XML:project:1.0"
ET.register_namespace('', NS)
NSMAP = {'q': NS}

def qname(tag): return f"{{{NS}}}{tag}"
def now_utc(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def new_guid(): return str(uuid.uuid4())

VERSION = "1.3.2"
SCRIPT_MARKER_PREFIX = "__qdpx_v1.3__"

_XML_INVALID_RE = re.compile(
    "[" + "".join(chr(c) for c in range(0x00, 0x20) if c not in (0x09, 0x0a, 0x0d))
    + "\uD800-\uDFFF￾￿]"
)
def sanitise_xml(text): return _XML_INVALID_RE.sub("", text)

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(THIS_DIR)
DEFAULT_XSD = os.path.join(SKILL_DIR, 'assets', 'Project.xsd')

sys.path.insert(0, THIS_DIR)
from precoder import compute_matches, tokens_with_positions  # noqa

def find_code_by_path(codes_root, path):
    node = codes_root
    for name in path:
        children = node.findall('q:Code', NSMAP)
        match = next((c for c in children if c.get('name') == name), None)
        if match is None: return None
        node = match
    return node

def find_code_by_name(codes_root, name):
    for c in codes_root.iter(qname('Code')):
        if c.get('name') == name: return c
    return None

def add_code(parent_el, name, is_codable, children=None):
    code = ET.SubElement(parent_el, qname('Code'))
    code.set('guid', new_guid()); code.set('name', name)
    code.set('isCodable', 'true' if is_codable else 'false')
    for child in (children or []):
        add_code(code, child['name'], bool(child.get('is_codable', True)),
                 child.get('children', []))
    return code

def emit_var_value(parent_el, var_guid, value, vtype):
    if value is None or value == '': return False
    vv = ET.SubElement(parent_el, qname('VariableValue'))
    ref = ET.SubElement(vv, qname('VariableRef')); ref.set('targetGUID', var_guid)
    if vtype == 'Boolean':
        v = ET.SubElement(vv, qname('BooleanValue'))
        v.text = 'true' if bool(value) else 'false'
    elif vtype == 'Integer':
        try: iv = int(value)
        except (ValueError, TypeError): parent_el.remove(vv); return False
        v = ET.SubElement(vv, qname('IntegerValue')); v.text = str(iv)
    elif vtype == 'Float':
        try: fv = float(value)
        except (ValueError, TypeError): parent_el.remove(vv); return False
        v = ET.SubElement(vv, qname('FloatValue')); v.text = repr(fv)
    elif vtype in ('Date', 'DateTime'):
        v = ET.SubElement(vv, qname(f'{vtype}Value')); v.text = str(value)
    else:
        v = ET.SubElement(vv, qname('TextValue')); v.text = str(value)
    return True

def emit_plain_text_selection(rep_el, start, end, code_guid, user_guid,
                              selection_name="", now=None):
    pts = ET.SubElement(rep_el, qname('PlainTextSelection'))
    pts.set('guid', new_guid()); pts.set('name', selection_name)
    pts.set('startPosition', str(int(start))); pts.set('endPosition', str(int(end)))
    pts.set('creatingUser', user_guid)
    pts.set('creationDateTime', now or now_utc())
    pts.set('modifyingUser', user_guid)
    pts.set('modifiedDateTime', now or now_utc())
    ET.SubElement(pts, qname('Description'))
    cod = ET.SubElement(pts, qname('Coding'))
    cod.set('guid', new_guid()); cod.set('creatingUser', user_guid)
    cod.set('creationDateTime', now or now_utc())
    cref = ET.SubElement(cod, qname('CodeRef')); cref.set('targetGUID', code_guid)
    return pts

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

def sanitise_text_payloads(work_dir):
    src_dir = os.path.join(work_dir, 'Sources')
    if not os.path.isdir(src_dir): return 0, 0
    touched = 0; stripped = 0
    for fn in os.listdir(src_dir):
        if not fn.lower().endswith('.txt'): continue
        full = os.path.join(src_dir, fn)
        with open(full, 'rb') as f: raw = f.read()
        try: text = raw.decode('utf-8')
        except UnicodeDecodeError: text = raw.decode('utf-8', errors='replace')
        clean = sanitise_xml(text)
        if clean != text:
            touched += 1
            stripped += len(text) - len(clean)
            with open(full, 'wb') as f: f.write(clean.encode('utf-8'))
    return touched, stripped

def augment(spec_path):
    with open(spec_path, encoding='utf-8-sig') as f: spec = json.load(f)
    in_qdpx = spec['input_qdpx']
    out_qdpx = spec['output_qdpx']
    from output_guard import warn_if_web_served  # THIS_DIR is on sys.path
    warn_if_web_served(out_qdpx)
    user_guid_pref = spec.get('user_guid', 'auto')
    xsd_path = spec.get('xsd_path', DEFAULT_XSD)
    tokeniser = spec.get('tokeniser', 'regex')
    spacy_model = spec.get('spacy_model', 'en_core_web_sm')

    if not os.path.exists(in_qdpx):
        sys.exit(f"ERROR: input qdpx not found: {in_qdpx}")
    if not os.path.exists(xsd_path):
        sys.exit(f"ERROR: XSD schema not found: {xsd_path}")

    work = tempfile.mkdtemp(prefix='qdpx_aug_')
    # The work dir holds a full copy of the corpus: remove it on failure exits too.
    atexit.register(shutil.rmtree, work, ignore_errors=True)
    print(f"Working dir: {work}")
    with zipfile.ZipFile(in_qdpx) as zf: zf.extractall(work)
    touched, stripped = sanitise_text_payloads(work)
    if touched:
        print(f"  Sanitised {touched} .txt payload(s); stripped {stripped} XML-illegal char(s)")

    qde_path = os.path.join(work, 'project.qde')
    tree = ET.parse(qde_path)
    root = tree.getroot()
    variables_el = root.find('q:Variables', NSMAP)
    cases_el     = root.find('q:Cases', NSMAP)
    sources_el   = root.find('q:Sources', NSMAP)
    codebook_el  = root.find('q:CodeBook', NSMAP)
    codes_root   = codebook_el.find('q:Codes', NSMAP) if codebook_el is not None else None
    desc_el      = root.find('q:Description', NSMAP)

    if user_guid_pref == 'auto':
        users = root.find('q:Users', NSMAP)
        modifying = root.get('modifyingUserGUID')
        if modifying: user_guid = modifying
        elif users is not None and len(users): user_guid = users[0].get('guid')
        else: user_guid = new_guid()
    else: user_guid = user_guid_pref
    print(f"Using user_guid={user_guid}")

    NOW = now_utc()
    summary = {
        'variables_added': 0, 'codes_added': 0,
        'cases_with_attributes_added': 0, 'attribute_values_added': 0,
        'precoded_segments_added': 0, 'precoded_segments_by_code': {},
        'sets_added': 0, 'set_member_sources_added': 0,
        'text_payloads_sanitised': touched, 'chars_stripped': stripped,
        'tokeniser': tokeniser,
    }

    if codes_root is not None:
        for grp in spec.get('code_groups_to_add', []):
            existing = {c.get('name') for c in codes_root.findall('q:Code', NSMAP)}
            if grp['name'] in existing:
                print(f"  SKIP code group (already exists): {grp['name']!r}"); continue
            added = add_code(codes_root, grp['name'], bool(grp.get('is_codable', False)),
                             grp.get('children', []))
            count = sum(1 for _ in added.iter(qname('Code')))
            summary['codes_added'] += count
            print(f"  ADDED code group {grp['name']!r} with {count - 1} descendants")

    if codes_root is not None:
        for sub in spec.get('code_subtree_to_add', []):
            parent = find_code_by_path(codes_root, sub['parent_path'])
            if parent is None:
                print(f"  ERROR: parent_path not found: {sub['parent_path']!r}; skipping subtree"); continue
            for child in sub.get('children', []):
                added = add_code(parent, child['name'], bool(child.get('is_codable', True)),
                                 child.get('children', []))
                count = sum(1 for _ in added.iter(qname('Code')))
                summary['codes_added'] += count

    cc = spec.get('case_classification')
    case_var_guids = {}
    if cc and variables_el is not None and cases_el is not None:
        prefix = cc['name_prefix']
        existing_var_names = {v.get('name'): v.get('guid') for v in variables_el}
        for vspec in cc['variables']:
            full_name = f"{prefix}:{vspec['name']}"
            if full_name in existing_var_names:
                case_var_guids[vspec['name']] = existing_var_names[full_name]
            else:
                gid = new_guid()
                ve = ET.SubElement(variables_el, qname('Variable'))
                ve.set('guid', gid); ve.set('name', full_name)
                ve.set('typeOfVariable', vspec['type'])
                case_var_guids[vspec['name']] = gid
                summary['variables_added'] += 1
        try: import openpyxl
        except ImportError:
            sys.exit("ERROR: openpyxl required for case_classification.")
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
        case_pat = re.compile(cc['case_name_pattern'])
        for case_el in cases_el:
            m = case_pat.match(case_el.get('name', ''))
            if not m: continue
            sid = m.group(1)
            row = ss_by_id.get(sid)
            if not row: continue
            existing_targets = {vv.find('q:VariableRef', NSMAP).get('targetGUID')
                                for vv in case_el.findall('q:VariableValue', NSMAP)
                                if vv.find('q:VariableRef', NSMAP) is not None}
            if existing_targets & set(case_var_guids.values()): continue
            n_added_here = 0
            for vspec in cc['variables']:
                src_col = vspec.get('ss_column') or vspec.get('from')
                source_value = row.get(src_col) if src_col else None
                value = compute_derived(vspec, source_value) if vspec.get('derive') else source_value
                if emit_var_value(case_el, case_var_guids[vspec['name']], value, vspec['type']):
                    n_added_here += 1
            if n_added_here:
                summary['cases_with_attributes_added'] += 1
                summary['attribute_values_added'] += n_added_here

    precodings = spec.get('precoding', [])
    if precodings and codes_root is not None and sources_el is not None:
        for pc in precodings:
            if 'code_guid' in pc: pass
            elif 'code_path' in pc:
                code = find_code_by_path(codes_root, pc['code_path'])
                if code is None:
                    print(f"  ERROR: code_path not found: {pc['code_path']!r}; skipping")
                    pc['_skip'] = True
                else: pc['code_guid'] = code.get('guid')
            elif 'code_name' in pc:
                code = find_code_by_name(codes_root, pc['code_name'])
                if code is None:
                    print(f"  ERROR: code_name not found: {pc['code_name']!r}; skipping")
                    pc['_skip'] = True
                else: pc['code_guid'] = code.get('guid')
        active = [pc for pc in precodings if not pc.get('_skip')]
        if active:
            results = compute_matches(in_qdpx, active, tokeniser=tokeniser, spacy_model=spacy_model)
            for spec_idx, pc in enumerate(active):
                cguid = pc['code_guid']
                # Tag with v1.3 marker if user didn't specify a name (so future
                # preserve_user_codings runs can distinguish script-emitted segs).
                user_sname = pc.get('selection_name', '')
                key = ' / '.join(pc.get('code_path', [])) or pc.get('code_name', '?')
                sname = user_sname or (SCRIPT_MARKER_PREFIX + f"augment:{key}"[:120])
                count = 0
                for source_el in sources_el:
                    sguid = source_el.get('guid')
                    spans = results.get(spec_idx, {}).get(sguid, [])
                    if not spans: continue
                    tag = source_el.tag.split('}')[-1]
                    if tag == 'TextSource': attach_to = source_el
                    elif tag == 'PDFSource':
                        attach_to = source_el.find('q:Representation', NSMAP)
                        if attach_to is None: continue
                    else: continue
                    for (a, b) in spans:
                        emit_plain_text_selection(attach_to, a, b, cguid, user_guid,
                                                  selection_name=sname, now=NOW)
                        count += 1
                summary['precoded_segments_added'] += count
                summary['precoded_segments_by_code'][key] = count

    sets_spec = spec.get('sets_to_add', [])
    if sets_spec and sources_el is not None:
        sets_el = root.find('q:Sets', NSMAP)
        if sets_el is None:
            sets_el = ET.SubElement(root, qname('Sets'))
            children = list(root)
            root[:] = []
            inserted = False
            for ch in children:
                if ch is sets_el: continue
                tag = ch.tag.split('}')[-1]
                if tag == 'Description' and not inserted:
                    root.append(sets_el); inserted = True
                root.append(ch)
            if not inserted: root.append(sets_el)
        existing_set_names = {s.get('name') for s in sets_el}
        src_by_name = {s.get('name'): s.get('guid') for s in sources_el}
        for setspec in sets_spec:
            if setspec['name'] in existing_set_names:
                print(f"  SKIP set (already exists): {setspec['name']!r}"); continue
            s = ET.SubElement(sets_el, qname('Set'))
            s.set('guid', new_guid()); s.set('name', setspec['name'])
            ET.SubElement(s, qname('Description'))
            n_members = 0
            for src_name in setspec.get('member_sources', []):
                guid = src_by_name.get(src_name)
                if guid is None: continue
                ms = ET.SubElement(s, qname('MemberSource'))
                ms.set('targetGUID', guid)
                n_members += 1
            summary['sets_added'] += 1
            summary['set_member_sources_added'] += n_members
            print(f"  ADDED set {setspec['name']!r} with {n_members} member source(s)")

    memo_lines = []
    if spec.get('description_append'):
        memo_lines.append(spec['description_append'])
    auto = (
        f"qdpx-augment v{VERSION} augmentation log\n"
        f"  Run at: {NOW}\n"
        f"  Tokeniser: {tokeniser}\n"
        f"  Variables added: {summary['variables_added']}\n"
        f"  Codes added: {summary['codes_added']}\n"
        f"  Cases populated with attribute values: {summary['cases_with_attributes_added']}\n"
        f"  Total attribute values written: {summary['attribute_values_added']}\n"
        f"  Pre-coded segments added: {summary['precoded_segments_added']}\n"
        f"  Sets added: {summary['sets_added']}\n"
        f"  Set member-sources added: {summary['set_member_sources_added']}\n"
        f"  Text payloads sanitised: {summary['text_payloads_sanitised']} "
        f"(stripped {summary['chars_stripped']} XML-illegal char(s))\n"
    )
    if summary['precoded_segments_by_code']:
        auto += "  Pre-coded segments per code:\n"
        for k, v in summary['precoded_segments_by_code'].items():
            auto += f"    - {k}: {v}\n"
    memo_lines.append(auto)
    full_memo = '\n\n'.join(memo_lines)
    if desc_el is None:
        desc_el = ET.SubElement(root, qname('Description'))
    existing_desc = desc_el.text or ''
    desc_el.text = (existing_desc + ('\n\n' if existing_desc else '') + full_memo).strip()

    tree.write(qde_path, encoding='utf-8', xml_declaration=True)
    print(f"\nWrote {qde_path} ({os.path.getsize(qde_path):,} bytes)")
    print("\nValidating against Project.xsd ...")
    try: from lxml import etree as LE
    except ImportError:
        sys.exit("ERROR: lxml required for XSD validation.")
    xsd_doc = LE.parse(xsd_path); xsd = LE.XMLSchema(xsd_doc)
    qde_doc = LE.parse(qde_path)
    if xsd.validate(qde_doc):
        print("  XSD validation: PASSED")
    else:
        print("  XSD validation: FAILED")
        for err in xsd.error_log[:20]:
            print(f"    line {err.line}: {err.message[:200]}")
        sys.exit("Aborting: invalid REFI-QDA output. Input file untouched.")

    print(f"\nWriting output: {out_qdpx}")
    if os.path.exists(out_qdpx):
        try: os.remove(out_qdpx)
        except OSError as e: print(f"  warn: could not remove old output: {e}")
    with zipfile.ZipFile(out_qdpx, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(qde_path, arcname='project.qde')
        for root_dir, dirs, files in os.walk(os.path.join(work, 'Sources')):
            for fn in files:
                full = os.path.join(root_dir, fn)
                rel = os.path.relpath(full, work)
                zf.write(full, arcname=rel)
    print(f"  {os.path.getsize(out_qdpx):,} bytes")
    shutil.rmtree(work, ignore_errors=True)
    print("\n=== Augmentation summary ===")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    return summary

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec', help='Path to augmentation spec JSON')
    args = p.parse_args()
    augment(args.spec)
if __name__ == '__main__':
    main()
