"""Generate virtual index.md pages listing the Markdown files in each directory."""
from pathlib import Path
import posixpath
import re

import mkdocs_gen_files

ROOT = Path(__file__).resolve().parent / "docs"
SKIP_DIRS = {".git", "site", ".github", "__pycache__"}
INDEX_NAMES = {"index.md", "README.md"}


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def title_of(md: Path) -> str:
    try:
        text = md.read_text(encoding="utf-8")
    except OSError:
        return md.stem
    match = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    return match.group(1).strip() if match else md.stem


def intro_of(directory: Path) -> str:
    for name in ("index.md", "README.md"):
        source = directory / name
        if source.is_file():
            try:
                text = source.read_text(encoding="utf-8")
            except OSError:
                return ""
            text = re.sub(r"^#\s+.*?\n", "", text, count=1, flags=re.MULTILINE)
            return text.strip()
    return ""


def heading_of(directory: Path) -> str:
    for name in ("index.md", "README.md"):
        source = directory / name
        if source.is_file():
            try:
                text = source.read_text(encoding="utf-8")
            except OSError:
                continue
            match = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
            if match:
                return match.group(1).strip()
    return "首页" if directory == ROOT else directory.name


def has_markdown(directory: Path) -> bool:
    return any(
        p.is_file() and p.suffix.lower() == ".md"
        for p in directory.rglob("*")
        if not any(part in SKIP_DIRS for part in p.relative_to(directory).parts)
    )


directories = [ROOT] + [
    p for p in ROOT.rglob("*")
    if p.is_dir() and not any(part in SKIP_DIRS for part in p.relative_to(ROOT).parts)
]

for directory in directories:
    rel_dir = rel(directory) if directory != ROOT else "."
    if rel_dir != "." and not has_markdown(directory):
        continue

    md_files = sorted(
        (
            p for p in directory.iterdir()
            if p.is_file()
            and p.suffix.lower() == ".md"
            and p.name not in INDEX_NAMES
        ),
        key=lambda p: p.name.lower(),
    )
    child_dirs = sorted(
        (
            p for p in directory.iterdir()
            if p.is_dir() and p.name not in SKIP_DIRS and has_markdown(p)
        ),
        key=lambda p: p.name.lower(),
    )

    heading = heading_of(directory)
    lines = [f"# {heading}", ""]
    intro = intro_of(directory)
    lines += ([intro, ""] if intro else ["本目录暂无说明。", ""])

    if md_files:
        lines += ["## 本目录文档", ""]
        for md in md_files:
            target = posixpath.relpath(rel(md), rel_dir)
            lines.append(f"- [{title_of(md)}]({target})")
        lines.append("")

    if child_dirs:
        lines += ["## 子目录", ""]
        for child in child_dirs:
            target = posixpath.relpath(rel(child) + "/index.md", rel_dir)
            lines.append(f"- [{child.name}]({target})")
        lines.append("")

    out_path = (rel_dir + "/index.md").lstrip("./")
    with mkdocs_gen_files.open(out_path, "w") as handle:
        handle.write("\n".join(lines).rstrip() + "\n")
