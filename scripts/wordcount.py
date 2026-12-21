"""Word, figure and table count for the competition writeup.

Usage: python scripts/wordcount.py reports/final_writeup.md

Counted: body prose and table cell text. Excluded: fenced code blocks, HTML comments, image alt text
and paths, URLs, and everything from a heading containing "Appendix" onward. Figures = markdown
images; tables = markdown tables (a header row followed by a |---| separator).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

LIMIT_WORDS, LIMIT_VISUALS = 2000, 9


def count(text: str) -> dict:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    m = re.search(r"^#+ .*appendix.*$", text, flags=re.I | re.M)
    if m:
        text = text[: m.start()]
    lines = text.splitlines()
    tables = sum(1 for i in range(1, len(lines)) if re.match(r"^\s*\|?\s*:?-{3,}", lines[i]) and "|" in lines[i - 1])
    img = r"!\[.*?\]\([^)\s]+\.(?:png|svg|jpg|jpeg|gif)\)"   # alt text may contain brackets
    figures = len(re.findall(img, text))
    body = re.sub(img, " ", text)
    body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", body)
    body = re.sub(r"https?://\S+", " ", body)
    body = "\n".join(l for l in body.splitlines() if not re.match(r"^\s*\|?\s*:?-{3,}", l))
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.\-–/%×≥≤±]*", body)
    return {"words": len(words), "figures": figures, "tables": tables, "visuals": figures + tables}


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "reports/final_writeup.md")
    c = count(path.read_text(encoding="utf-8"))
    ok_w, ok_v = c["words"] <= LIMIT_WORDS, c["visuals"] <= LIMIT_VISUALS
    print(f"{path}: {c['words']} words (limit {LIMIT_WORDS}) {'OK' if ok_w else 'OVER'} | "
          f"{c['figures']} figures + {c['tables']} tables = {c['visuals']} (limit {LIMIT_VISUALS}) {'OK' if ok_v else 'OVER'}")
    sys.exit(0 if ok_w and ok_v else 1)
