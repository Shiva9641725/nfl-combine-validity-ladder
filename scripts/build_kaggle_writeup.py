"""Build the paste-ready Kaggle writeup body from reports/kaggle_project_description.md.

Replaces each image marker (and the alt-text comment after it) with a markdown image, and joins
hard-wrapped lines so the page does not depend on how Kaggle treats single line breaks.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reports" / "kaggle_project_description.md"
OUTPUT = ROOT / "reports" / "kaggle_writeup_body.md"

BASE = "https://www.googleapis.com/download/storage/v1/b/kaggle-user-content/o/inbox%2F33947618%2F"
IMAGE_URLS = {
    "fig01_validity_ladder.png": ("8065100faed171b2b908a32e8f65bfbf", "1798663611981929"),
    "fig02_brake_turn_go_anatomy.png": ("141fed8a3b15683828754bc85ee801d6", "1798566860714584"),
    "fig03_full_effort_by_position.png": ("99992c04ea38b32631fedabfcff45ea8", "1798566872232799"),
    "fig04_drill_pace_vs_agility_tests.png": ("a276623918e5d25b662488b1c375e12b", "1798566883009821"),
    "fig05_combine_to_nfl_effects.png": ("79c8b516781b9bfa3b56ac0c84b7df89", "1798566894332263"),
    "fig06_dl_game_burst_and_pressure.png": ("94211883ae34b40f57f9a8ea5816cf21", "1798660006912594"),
    "fig07_dl_speed_curves.png": ("a958a385858baa2466a7d9503a767f83", "1798682425866646"),
}


def image_markdown(match: re.Match) -> str:
    name, alt = match.group(1), " ".join(match.group(2).split())
    alt = alt.replace("[", "(").replace("]", ")")
    folder, generation = IMAGE_URLS[name]
    return f"![{alt}]({BASE}{folder}%2F{name}?generation={generation}&alt=media)"


def unwrap(text: str) -> str:
    """Join hard-wrapped lines; keep blank lines, headings, tables, equations and list items."""
    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        starts_block = re.match(r"(#|\||\$\$|!\[|- |\d+\. )", stripped)
        previous_joinable = out and out[-1] and not re.match(r"(#|\||\$\$|!\[)", out[-1])
        if stripped and previous_joinable and not starts_block:
            out[-1] += " " + stripped
        else:
            out.append(stripped)
    return "\n".join(out) + "\n"


def main() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    text, n_images = re.subn(
        r"\*\*\[INSERT IMAGE HERE: (\S+?)\]\*\*\s*<!-- alt text: (.*?) -->",
        image_markdown, text, flags=re.S,
    )
    assert n_images == len(IMAGE_URLS), n_images
    body = unwrap(text)
    assert "INSERT IMAGE" not in body and "<!--" not in body
    source_words = re.sub(r"\s+", " ", text).strip()
    assert re.sub(r"\s+", " ", body).strip() == source_words, "unwrapping changed the text"
    OUTPUT.write_text(body, encoding="utf-8", newline="\n")
    visible = re.sub(r"!\[.*?\]\(\S+?\)", "", body)
    visible = re.sub(r"\]\(\S+?\)", "]", visible)
    print("images", n_images, "| all visible words incl. captions and table:", len(visible.split()))
    print("incl. alt text:", len(re.sub(r"\]\(\S+?\)", "]", body).split()), "| chars", len(body))


if __name__ == "__main__":
    main()
