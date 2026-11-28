#!/usr/bin/env python3
"""
validate_qdpx.py — validate a REFI-QDA project file against the bundled Project.xsd.

Usage:
    python3 validate_qdpx.py <input.qdpx> [--xsd <path>]

Exits 0 on validation success, 1 on failure (with errors printed to stderr).
"""
import sys, os, zipfile, argparse, tempfile

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(THIS_DIR)
DEFAULT_XSD = os.path.join(SKILL_DIR, 'assets', 'Project.xsd')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('qdpx', help='Path to .qdpx file to validate')
    p.add_argument('--xsd', default=DEFAULT_XSD,
                   help=f'Path to Project.xsd (default: {DEFAULT_XSD})')
    args = p.parse_args()

    try:
        from lxml import etree as LE
    except ImportError:
        sys.exit("ERROR: lxml required. Run: pip install lxml --break-system-packages")

    if not os.path.exists(args.qdpx):
        sys.exit(f"ERROR: file not found: {args.qdpx}")
    if not os.path.exists(args.xsd):
        sys.exit(f"ERROR: XSD not found: {args.xsd}")

    # Extract project.qde
    tmp = tempfile.mkdtemp(prefix='qdpx_val_')
    qde_path = os.path.join(tmp, 'project.qde')
    with zipfile.ZipFile(args.qdpx) as zf:
        with zf.open('project.qde') as src:
            with open(qde_path, 'wb') as dst:
                dst.write(src.read())
    print(f"Extracted project.qde: {os.path.getsize(qde_path):,} bytes")

    # Load schema and validate
    xsd_doc = LE.parse(args.xsd)
    xsd = LE.XMLSchema(xsd_doc)
    qde_doc = LE.parse(qde_path)
    ok = xsd.validate(qde_doc)
    if ok:
        print(f"VALIDATION PASSED ({args.qdpx})")
        sys.exit(0)
    else:
        print(f"VALIDATION FAILED ({args.qdpx})", file=sys.stderr)
        for err in xsd.error_log[:30]:
            print(f"  line {err.line}, col {err.column}: {err.message[:300]}",
                  file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
