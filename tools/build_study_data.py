#!/usr/bin/env python3
"""Build app/vocab.json for the 生活词汇本 study app from 分类词库/分册/*.md.

Run from the repo root:  python3 tools/build_study_data.py
Each 分册 becomes a "book"; each numbered entry becomes one word record.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "分类词库"
OUT = ROOT / "app" / "vocab.json"

ENTRY = re.compile(r"^\d+\.\s+\*\*(.+?)\*\*，(.*)$")
LABELS = ["读音", "美式易读", "读法理解", "重音", "中文", "口语"]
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
            m = ENTRY.match(line)
            if not m:
                continue
            f = fields(m.group(2))
            ex = [s for s, _ in EXAMPLE.findall(f.get("口语", ""))][:2]
            words.append([m.group(1).strip(), f.get("读音", ""), f.get("美式易读", ""),
                          f.get("读法理解", ""), f.get("重音", ""), f.get("中文", ""), ex])
            idx.append(len(words) - 1)
        if idx:
            books.append({"t": title, "f": name, "w": idx})
    OUT.parent.mkdir(exist_ok=True)
    data = {"fields": ["word", "ipa", "say", "guide", "stress", "zh", "examples"],
            "books": books, "words": words}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(words)} words in {len(books)} books -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
