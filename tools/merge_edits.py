#!/usr/bin/env python3
"""Merge example rewrites made in the study app into 分类词库.

Usage (from the repo root):
    python3 tools/merge_edits.py edits.json

edits.json is a JSON list of records from the app's "edits" collection:
{id, word, examples: [ex1, ex2], at}. When a word was edited more than once,
the latest record wins. The two 口语 examples of the matching 分册 entry are
replaced, and example-attribution.tsv is updated to mark them as authored.
Prints a JSON report: merged ids (every record of a merged word) and skipped.
"""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_additions import BOOKS, DATA, normalize, clean  # noqa: E402

LINE = re.compile(r"^(\d+\. \*\*(.+?)\*\*，.*；口语：)① (.+) ② (.+)$")


def tidy(s):
    s = clean(s).replace("①", "").replace("②", "").replace("③", "")
    return re.sub(r"[*\[\]`\\|]", "", s).strip()


def main(path):
    recs = json.loads(Path(path).read_text(encoding="utf-8"))
    latest, ids = {}, {}
    for r in sorted(recs, key=lambda r: r.get("at") or 0):
        key = normalize(clean(r.get("word")))
        ex = [tidy(x) for x in r.get("examples") or [] if tidy(x)]
        ids.setdefault(key, []).append(r.get("id"))
        if key and len(ex) == 2 and ex[0] != ex[1]:
            latest[key] = ex
    found, merged, skipped = {}, [], []
    for f in sorted(BOOKS.glob("*.md")):
        lines = f.read_text(encoding="utf-8").split("\n")
        changed = False
        for n, line in enumerate(lines):
            m = LINE.match(line)
            if not m:
                continue
            key = normalize(m.group(2))
            if key in latest and key not in found:
                a, b = latest[key]
                lines[n] = f"{m.group(1)}① {a} ② {b}"
                found[key] = (a, b)
                changed = True
        if changed:
            f.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    if found:
        tsv = DATA / "example-attribution.tsv"
        with tsv.open(encoding="utf-8", newline="") as s:
            rows = list(csv.reader(s, delimiter="\t"))
        out = [rows[0]] + [r for r in rows[1:] if r[0] not in found]
        for key, (a, b) in found.items():
            out += [[key, "1", a, "authored", "-", "-", "-", "-"], [key, "2", b, "authored", "-", "-", "-", "-"]]
        with tsv.open("w", encoding="utf-8", newline="") as s:
            csv.writer(s, delimiter="\t", lineterminator="\n").writerows(out)
    for key, rid in ids.items():
        if key in found:
            merged += rid
        else:
            skipped.append({"word": key, "ids": rid, "why": "no 分册 entry" if key in latest else "bad examples"})
    print(json.dumps({"merged": merged, "words": len(found), "skipped": skipped}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
