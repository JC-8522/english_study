#!/usr/bin/env python3
"""Move existing entries to another 分册, keeping the library audit happy.

Usage (from the repo root):
    python3 tools/move_entries.py "饮食 / 食材 / 水果" banana cherry plum

Each word's line is cut from its current chapter (which is renumbered) and
appended to the target chapter. Category counts in 分类词库/README.md and
manifest.json, and the category column of word-provenance.tsv, follow along.
Optional --zh word=新释义 replaces the Chinese meaning of a moved word.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_additions import BOOKS, DATA, LIB, normalize, topic_files  # noqa: E402

ENTRY = re.compile(r"^(\d+)\. \*\*(.+?)\*\*(，.*)$")


def renumber(lines):
    n, out = 0, []
    for line in lines:
        m = ENTRY.match(line)
        if m:
            n += 1
            line = f"{n}. **{m.group(2)}**{m.group(3)}"
        out.append(line)
    return out, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("words", nargs="+")
    ap.add_argument("--zh", action="append", default=[], help="word=新的中文释义")
    args = ap.parse_args()
    new_zh = dict(x.split("=", 1) for x in args.zh)
    files = topic_files()
    target = files[args.target]
    want = {normalize(w): w for w in args.words}
    moved, delta = [], {}
    for cat, path in files.items():
        if path == target:
            continue
        lines = path.read_text(encoding="utf-8").split("\n")
        keep = []
        for line in lines:
            m = ENTRY.match(line)
            if m and normalize(m.group(2)) in want:
                rest = m.group(3)
                if m.group(2) in new_zh:
                    rest = re.sub(r"，中文：.+?；口语：", "，中文：" + new_zh[m.group(2)] + "；口语：", rest)
                moved.append((normalize(m.group(2)), f"0. **{m.group(2)}**{rest}"))
                delta[cat] = delta.get(cat, 0) - 1
                continue
            keep.append(line)
        if cat in delta:
            keep, _ = renumber(keep)
            text = "\n".join(keep)
            text = re.sub(r"\n{3,}", "\n\n", text)
            path.write_text(text, encoding="utf-8", newline="\n")
    missing = set(want) - {k for k, _ in moved}
    if missing:
        sys.exit("not found: " + ", ".join(sorted(missing)))
    text = target.read_text(encoding="utf-8").rstrip("\n")
    head, sep, tail = text.partition("\n## 生活句子")
    for _, line in moved:
        head = head.rstrip("\n") + "\n\n" + line
    lines, _ = renumber(head.split("\n"))
    target.write_text("\n".join(lines) + (sep + tail if sep else "") + "\n", encoding="utf-8", newline="\n")
    delta[args.target] = delta.get(args.target, 0) + len(moved)

    readme = LIB / "README.md"
    t = readme.read_text(encoding="utf-8")
    man_path = DATA / "manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    for cat, k in delta.items():
        link = "(分册/" + files[cat].name + ")"
        t = re.sub(r"(\[[^\]]*（)(\d+)(）\]" + re.escape(link) + ")",
                   lambda m: m.group(1) + str(int(m.group(2)) + k) + m.group(3), t, count=1)
        man["category_counts"][cat] += k
    readme.write_text(t, encoding="utf-8", newline="\n")
    man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    prov = DATA / "word-provenance.tsv"
    with prov.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        fields, rows = reader.fieldnames, list(reader)
    keys = {k for k, _ in moved}
    for row in rows:
        if row["word"] in keys:
            row["category"] = args.target
    with prov.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"moved": [k for k, _ in moved], "counts": delta}, ensure_ascii=False))


if __name__ == "__main__":
    main()
