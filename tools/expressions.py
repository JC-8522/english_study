#!/usr/bin/env python3
"""Usable expressions (表达): add new ones and check that no two share the same sentence frame.

Each entry is one reusable pattern. Variants that only swap a content word
("I like playing basketball" / "I like playing football") are the same frame
and belong in one entry's 可替换 list, never in a second entry.

  python3 tools/expressions.py add FILE   # FILE: lines "大类 / 功能|expression|frame|fillers|中文|说明|例句1|例句2"
  python3 tools/expressions.py check      # fails on duplicate or near-duplicate frames
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "分类词库" / "表达"
ENTRY = re.compile(r"^(\d+)\. \*\*(.+?)\*\* — (.*?)；说明：(.*?)；骨架：(.*?)；可替换：(.*?)；例句：① (.*) ② (.*)$")
CONTRACTIONS = [(r"n't\b", " not"), (r"'m\b", " am"), (r"'re\b", " are"), (r"'ve\b", " have"), (r"'ll\b", " will"),
                (r"'d\b", " would"), (r"\blet's\b", "let us"), (r"\bcan't\b", "cannot"), (r"\bwon't\b", "will not"),
                (r"'s\b", " is")]
SLOTS = {"x", "y", "z", "someone", "something", "sb", "sth", "somewhere"}
# Words that do not make a frame different on their own ("I really like X" = "I like X").
FILLER = {"really", "just", "so", "very", "totally", "actually", "honestly", "kind", "of", "sort", "a", "an", "the",
          "um", "pretty", "quite"}
# Words treated as the same slot meaning: swapping one for another is still the same frame.
SYNONYMS = [{"like", "love", "enjoy", "adore"}, {"hate", "dislike", "detest"}, {"want", "would like", "wanna"},
            {"great", "good", "nice", "amazing", "awesome", "fantastic", "wonderful"},
            {"sorry", "apologize"}, {"can", "could", "may"}, {"we", "i"}, {"think", "believe", "guess", "reckon"}]


def frame_key(frame):
    f = frame.lower().replace("’", "'")
    if f.startswith("let's"):
        f = "let us" + f[5:]
    for a, b in CONTRACTIONS:
        f = re.sub(a, b, f)
    toks = [t for t in re.findall(r"[a-z]+", f) if t not in FILLER]
    out = []
    for t in toks:
        if t in SLOTS:
            t = "_"
        for group in SYNONYMS:
            if t in group:
                t = sorted(group)[0]
        out.append(t)
    return tuple(out)


def near(a, b):
    """Same frame except for one token, and long enough that the rest is a real pattern."""
    if len(a) != len(b) or len(a) < 4:
        return False
    return sum(x != y for x, y in zip(a, b)) == 1


def load():
    items = []
    for p in sorted(DIR.glob("*.md")):
        lines = p.read_text(encoding="utf-8").splitlines()
        title = lines[0].lstrip("# ").strip()
        for n, line in enumerate(lines, 1):
            m = ENTRY.match(line)
            if m:
                items.append({"file": p.name, "line": n, "title": title, "expr": m.group(2), "zh": m.group(3),
                              "note": m.group(4), "frame": m.group(5), "fill": m.group(6), "ex": [m.group(7), m.group(8)]})
            elif re.match(r"^\d+\. ", line):
                raise SystemExit(f"Malformed expression line {p.name}:{n}: {line[:80]}")
    return items


ALLOW = DIR / "allow-near.txt"  # frames confirmed to be different patterns despite one-word difference


def problems(items):
    allow = set()
    if ALLOW.exists():
        allow = {tuple(sorted(l.split(" <> "))) for l in ALLOW.read_text(encoding="utf-8").splitlines() if " <> " in l}
    out, seen = [], {}
    for it in items:
        k = frame_key(it["frame"])
        if not k:
            out.append(f"Empty frame: {it['expr']}")
            continue
        if k in seen:
            out.append(f"Same frame: “{it['expr']}” = “{seen[k]['expr']}”")
        seen.setdefault(k, it)
        if it["ex"][0] == it["ex"][1]:
            out.append(f"Repeated example: {it['expr']}")
    keys = list(seen.items())
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            if near(a[0], b[0]) and tuple(sorted([a[1]["frame"], b[1]["frame"]])) not in allow:
                pair = " <> ".join(sorted([a[1]["frame"], b[1]["frame"]]))
                out.append(f"Near-same frame: “{a[1]['expr']}” ~ “{b[1]['expr']}” [{pair}]")
            for x, y in ((a, b), (b, a)):
                if 2 <= len(x[0]) < len(y[0]) <= len(x[0]) + 3 and f" {' '.join(x[0])} " in f" {' '.join(y[0])} ":
                    pair = " <> ".join(sorted([x[1]["frame"], y[1]["frame"]]))
                    if tuple(sorted([x[1]["frame"], y[1]["frame"]])) not in allow:
                        out.append(f"Contained frame: “{x[1]['expr']}” in “{y[1]['expr']}” [{pair}]")
    return out


def add(path):
    rows = [l.rstrip("\n").split("|") for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    items = load()
    by_title = {}
    for r in rows:
        if len(r) != 8:
            raise SystemExit("Bad row: " + "|".join(r)[:100])
        by_title.setdefault(r[0].strip(), []).append(r)
    DIR.mkdir(parents=True, exist_ok=True)
    trial = list(items)
    for title, rs in by_title.items():
        for r in rs:
            trial.append({"expr": r[1], "frame": r[2] or r[1], "ex": [r[6], r[7]], "title": title})
    bad = problems(trial)
    if bad:
        raise SystemExit("Not added:\n" + "\n".join(bad))
    for title, rs in by_title.items():
        p = DIR / (title.replace(" / ", "-") + ".md")
        lines = p.read_text(encoding="utf-8").rstrip("\n").splitlines() if p.exists() else [f"# 表达 / {title}", ""]
        n = sum(1 for l in lines if ENTRY.match(l))
        for r in rs:
            n += 1
            fill = ("X = " + r[3]) if r[3] else "—"
            lines.append(f"{n}. **{r[1]}** — {r[4]}；说明：{r[5]}；骨架：{r[2] or r[1]}；可替换：{fill}；例句：① {r[6]} ② {r[7]}")
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"added {len(rows)} expressions in {len(by_title)} files")


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "add":
        add(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == "check":
        items = load()
        bad = problems(items)
        if bad:
            print("\n".join(bad))
            raise SystemExit(1)
        print(f'{{"passed": true, "expressions": {len(items)}, "frames": {len({frame_key(i["frame"]) for i in items})}}}')
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
