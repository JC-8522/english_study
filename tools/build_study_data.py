#!/usr/bin/env python3
"""Build app/vocab.json for the 生活词汇本 study app from 分类词库/分册/*.md.

Run from the repo root:  python3 tools/build_study_data.py
Each 分册 becomes a "book"; each numbered entry becomes one word record.
"""
import csv
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_additions import normalize  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "分类词库"
OUT = ROOT / "app" / "vocab.json"

ENTRY = re.compile(r"^\d+\.\s+\*\*(.+?)\*\*，(.*)$")
LABELS = ["读音", "美式易读", "读法理解", "重音", "中文", "口语"]
SENT = re.compile(r"^- \*\*(.+?)\*\* — (.*)$")
EXAMPLE = re.compile(r"[①②③]\s*\[(.+?)\]\((https?://[^)\s]+)\)")


def fields(rest: str) -> dict:
    out = {}
    pos = [(m.start(), m.end(), lab) for lab in LABELS
           for m in [re.search(r"(?:^|[，；])" + lab + "：", rest)] if m]
    pos.sort()
    for i, (s, e, lab) in enumerate(pos):
        end = pos[i + 1][0] if i + 1 < len(pos) else len(rest)
        out[lab] = rest[e:end].strip()
    return out


def book_order():
    readme = (LIB / "README.md").read_text(encoding="utf-8")
    seen, order = set(), []
    for f in re.findall(r"\]\(分册/([^)]+\.md)\)", readme):
        if f not in seen:
            seen.add(f)
            order.append(f)
    for p in sorted((LIB / "分册").glob("*.md")):
        if p.name not in seen:
            order.append(p.name)
    return order


SKIP_SOURCES = {"active words.md", "INDEX.md", "README.md"}


def source_books(words):
    """One extra book per original notes file (e.g. a podcast episode), in the order the words appear there."""
    key_idx = {}
    for i, w in enumerate(words):
        if len(w) < 8:
            key_idx.setdefault(normalize(w[0]), i)
    rows = csv.DictReader((LIB / "资料" / "word-provenance.tsv").open(encoding="utf-8", newline=""), delimiter="\t")
    by_file = {}
    for row in rows:
        if row["source_file"] in SKIP_SOURCES or row["word"] not in key_idx:
            continue
        by_file.setdefault(row["source_file"], []).append((int(row["source_line"]), key_idx[row["word"]]))
    out = []
    for name in sorted(by_file, key=lambda n: (not n[0].isascii(), n)):
        seen, idx = set(), []
        for _, i in sorted(by_file[name]):
            if i not in seen:
                seen.add(i)
                idx.append(i)
        title = re.sub(r"\s*英语$", "", name[:-3]).replace(" _ ", " · ").replace("_", ":")
        out.append({"t": "From my notes / " + title, "f": "__src_" + name, "w": idx, "src": 1})
    return out


NOVEL = re.compile(r"^- \*\*(.+?)\*\* — (.*)$")


def novel_books(words):
    """小说笔记: one book per novel and library top-level category; words repeat entries from the main library."""
    key_idx = {}
    for i, w in enumerate(words):
        if len(w) < 8:
            key_idx.setdefault(normalize(w[0]), i)
    for i, w in enumerate(words):
        key_idx.setdefault(normalize(w[0]), i)
    out = []
    for p in sorted((LIB / "小说笔记").glob("*.md")):
        lines = p.read_text(encoding="utf-8").splitlines()
        title = lines[0].lstrip("# ").strip()
        group = None
        for line in lines[1:]:
            if line.startswith("## "):
                group = {"t": title + " / " + line[3:].strip(), "f": "__nov_" + p.stem + "_" + line[3:].strip(), "w": [], "src": 1, "ctx": {}}
                out.append(group)
                continue
            m = NOVEL.match(line)
            if m and group is not None:
                i = key_idx.get(normalize(m.group(1)))
                if i is None:
                    raise SystemExit(f"小说笔记 word not in library: {m.group(1)}")
                if i not in group["w"]:
                    group["w"].append(i)
                    group["ctx"][str(i)] = m.group(2)
    return [b for b in out if b["w"]]


def expression_books(words):
    """表达: usable expressions, one book per function; each entry is a distinct sentence frame."""
    sys.path.insert(0, str(ROOT / "tools"))
    from expressions import load
    out, by = [], {}
    for it in load():
        b = by.get(it["title"])
        if b is None:
            b = by[it["title"]] = {"t": it["title"] if it["title"].startswith("表达 / ") else "表达 / " + it["title"], "f": "__expr_" + it["title"], "w": [], "src": 1, "expr": 1}
            out.append(b)
        zh = it["zh"] + ("｜可替换：" + it["fill"][4:] if it["fill"].startswith("X = ") else "")
        words.append([it["expr"], "", "", it["note"], "", zh, it["ex"], "s"])
        b["w"].append(len(words) - 1)
    return out


def main():
    books, words = [], []
    for name in book_order():
        p = LIB / "分册" / name
        if not p.exists():
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        title = lines[0].lstrip("# ").strip() if lines else name[:-3]
        idx = []
        for line in lines:
            sm = SENT.match(line)
            if sm:
                rest, alts = sm.group(2), []
                if "；也可以说：" in rest:
                    rest, a = rest.split("；也可以说：", 1)
                    alts = [x.strip() for x in a.split(" / ") if x.strip()]
                notes = ""
                if rest.endswith("）"):
                    depth = 0
                    for k in range(len(rest) - 1, -1, -1):
                        depth += {"）": 1, "（": -1}.get(rest[k], 0)
                        if depth == 0:
                            if k > 0:
                                rest, notes = rest[:k], rest[k + 1:-1]
                            break
                words.append([sm.group(1).strip(), "", "", notes, "", rest.strip(), alts, "s"])
                idx.append(len(words) - 1)
                continue
            m = ENTRY.match(line)
            if not m:
                continue
            f = fields(m.group(2))
            ex = [s for s, _ in EXAMPLE.findall(f.get("口语", ""))][:2]
            if not ex and f.get("口语"):
                ex = [x.strip() for x in re.split(r"[①②③]", f["口语"]) if x.strip()][:2]
                if len(ex) == 2 and ex[0] == ex[1]:
                    ex = ex[:1]
            words.append([m.group(1).strip(), f.get("读音", ""), f.get("美式易读", ""),
                          f.get("读法理解", ""), f.get("重音", ""), f.get("中文", ""), ex])
            idx.append(len(words) - 1)
        if idx:
            books.append({"t": title, "f": name, "w": idx})
    books += source_books(words)
    books += novel_books(words)
    books += expression_books(words)
    OUT.parent.mkdir(exist_ok=True)
    # Some source lines carry HTML entities (e.g. "&lt;美&gt;"); the app shows text, so decode them.
    def plain(v):
        return html.unescape(v) if isinstance(v, str) else [plain(x) for x in v] if isinstance(v, list) else v
    words = [[plain(x) for x in w] for w in words]
    en = {}
    defs_path = LIB / "资料" / "english-definitions.tsv"
    if defs_path.exists():
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from merge_additions import normalize
        defs = dict(l.split("\t", 1) for l in defs_path.read_text(encoding="utf-8").splitlines()[1:] if "\t" in l)
        for w in words:
            if len(w) < 8 and normalize(w[0]) in defs:
                en[w[0].lower().strip()] = defs[normalize(w[0])].strip()
    data = {"fields": ["word", "ipa", "say", "guide", "stress", "zh", "examples"],
            "books": books, "words": words, "en": en}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(words)} words in {len(books)} books -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
