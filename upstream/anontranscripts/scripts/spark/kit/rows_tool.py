#!/usr/bin/env python3
"""rows_tool.py - helpers for the naturalising step (AI side, anonymised text only).
    rows_tool.py json   <work folder>   rows-NN.txt ("cue|content" per line) -> rows-NN.json
    rows_tool.py source <work folder>   rows.final.json + rows-NN.json + cues.json -> source.txt
source.txt is the project's source text: 'hh:mm:ss Speaker: content', one blank line between rows."""
import glob, json, os, sys
def to_json(w):
    for f in sorted(glob.glob(os.path.join(w, "rows-[0-9]*.txt"))):
        rows = []
        for l in open(f, encoding="utf-8"):
            l = l.rstrip("\n")
            if l.strip():
                c, t = l.split("|", 1); rows.append({"cue": int(c), "content": t})
        json.dump(rows, open(f[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(os.path.basename(f), len(rows))
def source(w):
    fin = json.load(open(os.path.join(w, "rows.final.json")))["rows"]
    cues = {c["n"]: c for c in json.load(open(os.path.join(w, "cues.json")))["cues"]}
    content = {}
    for f in sorted(glob.glob(os.path.join(w, "rows-[0-9]*.json"))):
        for r in json.load(open(f, encoding="utf-8")): content[r["cue"]] = r["content"]
    if [r["cue"] for r in fin] != sorted(content): sys.exit("rows.final.json and the row files disagree: build first.")
    out = ["%s %s: %s" % (r["time"][:8], cues[r["cue"]]["speaker"], content[r["cue"]]) for r in fin]
    open(os.path.join(w, "source.txt"), "w", encoding="utf-8", newline="\n").write("\n\n".join(out) + "\n")
    print("source.txt: %d rows, %d words" % (len(out), sum(len(o.split()) for o in out)))
if __name__ == "__main__":
    {"json": to_json, "source": source}[sys.argv[1]](sys.argv[2])
