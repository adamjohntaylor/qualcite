#!/usr/bin/env python3
"""qdpx_validate.py - check a REFI-QDA project description against the schema.

    qdpx_validate.py <file.qdpx>

Validates project.qde against schema/Project.xsd (QDA-XML 1.0, 18 March 2019,
MIT licence; the copy from the qdpx-augment skill). app/qdpx.py calls check()
on every file Qualcite writes.

Needs the package lxml (tools\\Install-pipeline-requirements.cmd). This is the
only file in Qualcite that uses it. Without it nothing fails: check() answers
'not validated' and says why.

What is printed and returned names elements and attributes of the file's
structure, never a source's text. Began as validate_qdpx.py of the
qdpx-augment skill (scripts 1.3.2).
"""
import os
import sys
import zipfile

sys.dont_write_bytecode = True

XSD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema", "Project.xsd")
NO_PACKAGE = ("The Python package lxml is not installed, so the file was not checked against the REFI-QDA "
              "schema. Double-click Install-pipeline-requirements.cmd in the tools folder to install it.")
_SCHEMA = []


def available():
    try:
        import lxml.etree          # noqa: F401
        return True
    except Exception:
        return False


def check(qde):
    """{state, problems} for the bytes of a project.qde. state is 'valid', 'invalid'
    or 'not validated'."""
    if not available():
        return {"state": "not validated", "problems": [NO_PACKAGE]}
    from lxml import etree
    if not _SCHEMA:
        _SCHEMA.append(etree.XMLSchema(etree.parse(XSD)))
    schema = _SCHEMA[0]
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    try:
        doc = etree.fromstring(qde, parser)
    except etree.XMLSyntaxError as err:
        return {"state": "invalid", "problems": ["Not well-formed XML at line %d." % (err.lineno or 0)]}
    if schema.validate(doc):
        return {"state": "valid", "problems": []}
    problems = []
    for e in list(schema.error_log)[:20]:
        # the schema's own wording names the element and what was expected; any quoted value is cut short
        problems.append("line %d: %s" % (e.line, e.message[:160]))
    return {"state": "invalid", "problems": problems}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.split("\n\n")[1])
        return 2
    with zipfile.ZipFile(argv[0]) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".qde")]
        if len(names) != 1:
            print("Not a .qdpx file: no project description in it.")
            return 1
        result = check(z.read(names[0]))
    print("Schema check: %s" % result["state"])
    for p in result["problems"]:
        print("  " + p)
    return 0 if result["state"] == "valid" else 1


if __name__ == "__main__":
    sys.exit(main())
