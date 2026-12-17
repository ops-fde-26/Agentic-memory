"""Check the docs before a push. Run from the repo root: python scripts/check_docs.py

Fails (exit 1) on:
- a relative link or <img> in README.md or docs/*.md that points to a missing file
- a #anchor that matches no heading in the target Markdown file (GitHub slug rules)
- a PNG in images/ that no document references
- leftover render files (images/_*.html) or stray files with '$' in the name
- a staged .env, .venv, __pycache__ or .pyc file
"""

import pathlib
import re
import subprocess
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]


def slug(heading: str) -> str:
    heading = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return heading.replace(" ", "-")


def headings(path: pathlib.Path) -> set[str]:
    return {slug(h) for h in re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)}


def main() -> int:
    problems = []
    used_images = set()

    for doc in DOCS:
        text = doc.read_text(encoding="utf-8")
        refs = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'<img[^>]+src="([^"]+)"', text)
        for ref in refs:
            if ref.startswith(("http://", "https://", "mailto:")):
                continue
            path_part, _, anchor = ref.partition("#")
            target = (doc.parent / urllib.parse.unquote(path_part)).resolve() if path_part else doc.resolve()
            rel = doc.relative_to(ROOT)
            if not target.exists():
                problems.append(f"missing file   {rel} -> {ref}")
                continue
            if target.suffix == ".png":
                used_images.add(target.name)
            if anchor and target.suffix == ".md" and anchor not in headings(target):
                problems.append(f"missing anchor {rel} -> {ref}")

    for png in sorted((ROOT / "images").glob("*.png")):
        if png.name not in used_images:
            problems.append(f"unused image   images/{png.name}")

    for leftover in [*(ROOT / "images").glob("_*.html"), *ROOT.glob("*$*"), *(ROOT / "images").glob("*$*")]:
        problems.append(f"leftover file  {leftover.relative_to(ROOT)}")

    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=ROOT,
                            capture_output=True, text=True).stdout.splitlines()
    for name in staged:
        if re.search(r"(^|/)\.env$|(^|/)\.venv/|__pycache__|\.pyc$", name):
            problems.append(f"secret/cache   staged: {name}")

    for p in problems:
        print(p)
    print(f"{len(DOCS)} documents checked, {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
