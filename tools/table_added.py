#!/usr/bin/env python3
"""table_added.py - what a change added to the Anonymisation Table, in numbers and yes/no.

    py -3 -B tools\\table_added.py "the project folder"
    py -3 -B tools\\table_added.py "the project folder" --back 2     (the backup before the newest)

Compares the table in the project's locked store with a backup of it (the newest by
default: the table as it was just before the last change) and prints, for each row that
the table has and the backup has not: the number of its sheet (the first tab is 1), the
number of its row, and facts answered yes or no. NO WORDING IS PRINTED: not a term, not a
substitution, not a sheet's name. It is for working out, with a session that must not see
the table, why a build added rows to a table that was complete.

It reads only. Needs openpyxl (as the table does).
"""
import argparse
import os
import sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in (os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "pipeline")):
    if d not in sys.path:
        sys.path.insert(0, d)
import anon_table as at                 # noqa: E402
import model                            # noqa: E402

SOURCES = ("scan", "local model", "researcher")
NAME = ("name in transcripts", "name", "term", "participant code")
SUB = ("substitution", "descriptor", "anonymised code", "pseudonym")


def rows_of(path):
    """[{sheet (number from 1), row, keys (the wordings of the cell, folded), sub, normal, source}]"""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = []
    for n, ws in enumerate(wb.worksheets, 1):
        header_row, header = None, []
        for r, row in enumerate(ws.iter_rows(values_only=True), 1):
            vals = [at._cell(v) for v in row]
            if header_row is None:
                low = [v.lower() for v in vals]
                if r <= 15 and any(v in NAME for v in low):
                    header_row, header = r, low
                continue
            ci, si = at.col_index(header, *NAME), at.col_index(header, *SUB)
            ni, oi = at.col_index(header, "normal form"), at.col_index(header, "source")

            def get(i):
                return vals[i] if i is not None and i < len(vals) else ""
            if not get(ci):
                continue
            out.append({"sheet": n, "row": r, "keys": {at.norm_key(t) for t in at.expand_term(get(ci))},
                        "sub": get(si), "normal": at.norm_key(get(ni)) if get(ni) else "",
                        "source": get(oi).lower()})
    sheets = len(wb.worksheets)
    wb.close()
    return out, sheets


def backups_of(table):
    folder = os.path.join(os.path.dirname(table), "backups")
    stem = os.path.basename(table)[:-5] + "."
    names = [f for f in (os.listdir(folder) if os.path.isdir(folder) else [])
             if f.startswith(stem) and f.endswith(".xlsx") and ".before-undo-" not in f
             and model.BACKUP_NAME.match(f)]
    return [os.path.join(folder, f) for f in sorted(names)]


def compare(table, backup):
    """Counts and, for each added row, numbers and yes/no. Nothing in it is wording."""
    now, sheets_now = rows_of(table)
    was, sheets_was = rows_of(backup)
    was_by_sheet = {}
    for r in was:
        was_by_sheet.setdefault(r["sheet"], set()).update(r["keys"])
    now_by_sheet = {}
    for r in now:
        now_by_sheet.setdefault(r["sheet"], set()).update(r["keys"])
    added = [r for r in now if not (r["keys"] & was_by_sheet.get(r["sheet"], set()))]
    gone = [r for r in was if not (r["keys"] & now_by_sheet.get(r["sheet"], set()))]
    out = []
    for r in added:
        others = [w for w in was if w["sheet"] != r["sheet"] and (w["keys"] & r["keys"])]
        same_sheet_now = [x for x in now if x is not r and x["sheet"] == r["sheet"] and (x["keys"] & r["keys"])]
        named = [w for w in was if w["normal"] and w["normal"] in r["keys"] and not (w["keys"] & r["keys"])]
        out.append({
            "sheet": r["sheet"], "row": r["row"],
            "source": r["source"] if r["source"] in SOURCES else ("none" if not r["source"] else "other"),
            "has a substitution": bool(r["sub"]),
            "has a normal form": bool(r["normal"]),
            "same wording was on another sheet": bool(others),
            "sheets it was on": sorted({w["sheet"] for w in others}),
            "its substitution there is the same": bool(others) and all(w["sub"] == r["sub"] for w in others),
            "twice on its own sheet now": bool(same_sheet_now),
            "is the normal form of another row": bool(named),
            "that row's substitution is the same": bool(named) and all(w["sub"] == r["sub"] for w in named),
        })
    return {"sheets now": sheets_now, "sheets in the backup": sheets_was, "rows now": len(now),
            "rows in the backup": len(was), "rows added": len(added), "rows gone": len(gone), "added": out}


def yn(v):
    return "yes" if v else "no"


def main(argv=None):
    ap = argparse.ArgumentParser(description="What a change added to the table: numbers and yes/no only.")
    ap.add_argument("project")
    ap.add_argument("--back", type=int, default=1, help="1: the newest backup (default); 2: the one before; ...")
    ap.add_argument("--machine", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        project = model.Project(os.path.abspath(a.project.strip().strip('"')))
        prep = model.Prepare(project, model.Machine(a.machine) if a.machine else None)
    except (model.ModelError, OSError, ValueError) as e:
        print("Stopped: %s" % e)
        return 1
    if not os.path.isfile(prep.table):
        print("Stopped: there is no table in the locked store.")
        return 1
    found = backups_of(prep.table)
    print("Backups of the table: %d" % len(found))
    if len(found) < a.back or a.back < 1:
        print("Stopped: there is no such backup.")
        return 1
    backup = found[-a.back]
    stamp = model.BACKUP_NAME.match(os.path.basename(backup))
    print("Compared with the backup of %s at %s" % (stamp.group(2), stamp.group(3)))
    r = compare(prep.table, backup)
    print("Sheets: %d now, %d in the backup" % (r["sheets now"], r["sheets in the backup"]))
    print("Rows: %d now, %d in the backup; added %d; gone %d"
          % (r["rows now"], r["rows in the backup"], r["rows added"], r["rows gone"]))
    for x in r["added"]:
        print("  sheet %d, row %d: source %s; substitution %s; normal form %s; same wording was on another "
              "sheet %s%s; twice on its own sheet now %s; is the normal form of another row %s%s"
              % (x["sheet"], x["row"], x["source"], yn(x["has a substitution"]), yn(x["has a normal form"]),
                 yn(x["same wording was on another sheet"]),
                 (" (sheet %s; same substitution there %s)"
                  % (", ".join(str(s) for s in x["sheets it was on"]), yn(x["its substitution there is the same"])))
                 if x["same wording was on another sheet"] else "",
                 yn(x["twice on its own sheet now"]), yn(x["is the normal form of another row"]),
                 (" (same substitution %s)" % yn(x["that row's substitution is the same"]))
                 if x["is the normal form of another row"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
