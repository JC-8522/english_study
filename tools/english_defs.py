#!/usr/bin/env python3
"""Simple-English definitions for library words, and fixes to rare Chinese meanings.

Definitions live in 分类词库/资料/english-definitions.tsv (word key, definition).
The study app shows them under the Chinese meaning.

Usage (from the repo root):
    python3 tools/english_defs.py todo [N]       print the next N words without a definition
                                                (word, Chinese, examples), chapter by chapter
    python3 tools/english_defs.py apply FILE     apply a batch file
    python3 tools/english_defs.py stats

Batch file: one word per line, fields separated by " | ":
    word | English definition
    word | English definition | new Chinese meaning | new example 1 || new example 2
Several meanings go in one definition as "① ... ② ...", at most three, in the
same order as the Chinese. The last two fields are only for words whose library
Chinese meaning is a rare sense: they replace it with the common meaning(s) and
give two examples that fit. A change report is appended to
分类词库/资料/meaning-fixes.tsv.
"""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_additions import BOOKS, DATA, normalize, clean  # noqa: E402

DEFS = DATA / "english-definitions.tsv"
FIXES = DATA / "meaning-fixes.tsv"
LINE = re.compile(r"^(\d+\. \*\*(.+?)\*\*，.*，中文：)(.+?)(；口语：)① (.+) ② (.+)$")


def load_defs():
    d = {}
    if DEFS.exists():
        with DEFS.open(encoding="utf-8", newline="") as s:
            for r in csv.reader(s, delimiter="\t"):
                if len(r) >= 2 and r[0] != "word":
                    d[r[0]] = r[1]
    return d


def save_defs(d):
    with DEFS.open("w", encoding="utf-8", newline="") as s:
        w = csv.writer(s, delimiter="\t", lineterminator="\n")
        w.writerow(["word", "definition"])
        for k in sorted(d):
            w.writerow([k, d[k]])


def entries():
    order = sorted(BOOKS.glob("*.md"))
    for f in order:
        for line in f.read_text(encoding="utf-8").split("\n"):
            m = LINE.match(line)
            if m:
                yield f, m


def tidy(s):
    return re.sub(r"[*\[\]`\\|\t]", "", clean(s)).strip()


def todo(n):
    d = load_defs()
    k, last = 0, None
    for f, m in entries():
        key = normalize(m.group(2))
        if key in d:
            continue
        if f.stem != last:
            print(f"## {f.stem}")
            last = f.stem
        print(f"{m.group(2)} | {m.group(3)}")
        k += 1
        if k >= n:
            break


def apply(path):
    d = load_defs()
    rows = {}
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        parts = [p.strip() for p in raw.split(" | ")]
        if len(parts) not in (2, 4) or not parts[1]:
            raise SystemExit("Bad line: " + raw[:120])
        rows[normalize(parts[0])] = parts
    fixes, found = [], set()
    for f in sorted(BOOKS.glob("*.md")):
        lines = f.read_text(encoding="utf-8").split("\n")
        changed = False
        for n, line in enumerate(lines):
            m = LINE.match(line)
            if not m:
                continue
            key = normalize(m.group(2))
            if key not in rows or key in found:
                continue
            found.add(key)
            p = rows[key]
            d[key] = tidy(p[1])
            if len(p) == 4:
                zh = tidy(p[2])
                ex = [tidy(x) for x in p[3].split("||")]
                if not zh or len(ex) != 2 or not all(ex) or ex[0] == ex[1]:
                    raise SystemExit("Bad fix: " + " | ".join(p)[:120])
                lines[n] = f"{m.group(1)}{zh}{m.group(4)}① {ex[0]} ② {ex[1]}"
                fixes.append((key, m.group(3), zh, ex, f.name))
                changed = True
        if changed:
            f.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    missing = sorted(set(rows) - found)
    if fixes:
        tsv = DATA / "example-attribution.tsv"
        with tsv.open(encoding="utf-8", newline="") as s:
            att = list(csv.reader(s, delimiter="\t"))
        keys = {x[0] for x in fixes}
        out = [att[0]] + [r for r in att[1:] if r[0] not in keys]
        for key, _, _, ex, _ in fixes:
            out += [[key, "1", ex[0], "authored", "-", "-", "-", "-"], [key, "2", ex[1], "authored", "-", "-", "-", "-"]]
        with tsv.open("w", encoding="utf-8", newline="") as s:
            csv.writer(s, delimiter="\t", lineterminator="\n").writerows(out)
        new = not FIXES.exists()
        with FIXES.open("a", encoding="utf-8", newline="") as s:
            w = csv.writer(s, delimiter="\t", lineterminator="\n")
            if new:
                w.writerow(["word", "old_chinese", "new_chinese", "chapter"])
            for key, old, zh, _, fn in fixes:
                w.writerow([key, old, zh, fn])
    save_defs(d)
    print(f"definitions: {len(found)} (total {len(d)}), meaning fixes: {len(fixes)}, not found: {missing[:20]}")


def stats():
    d = load_defs()
    total = sum(1 for _ in entries())
    print(f"{len(d)} of {total} words have an English definition")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["todo"]:
        todo(int(a[1]) if len(a) > 1 else 200)
    elif a[:1] == ["apply"] and len(a) == 2:
        apply(a[1])
    elif a[:1] == ["stats"]:
        stats()
    else:
        raise SystemExit(__doc__)
