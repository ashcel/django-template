"""Post-copy task run by copier inside the new project. Renames the template and drops the example app.

Usage: stamp.py <project_name> <project_slug> <keep_notes: true|false>
"""

import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "__pycache__", ".copier"}
TEXT_SUFFIXES = {
    ".py", ".md", ".toml", ".yml", ".yaml", ".sh", ".service", ".timer", ".cfg", ".txt", ".lock",
    ".example", ".json", ".conf", "",
}  # fmt: skip


def project_files(root: Path):
    for path in root.rglob("*"):
        if path.is_file() and not SKIP_DIRS & set(path.relative_to(root).parts) and path.suffix in TEXT_SUFFIXES:
            yield path


def rewrite(path: Path, transform) -> None:
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        return
    new = transform(text)
    if new != text:
        path.write_text(new)


def strip_notes_from_readme(text: str) -> str:
    text = re.sub(r"- \*\*Example resource\*\*.*?\n(?=- )", "", text, flags=re.S)
    text = re.sub(r"[^\n]*# example resource \(selectors[^\n]*\n", "", text)
    return text.replace("[`docs/example-notes.md`](docs/example-notes.md),\n  ", "")


def drop_notes(root: Path) -> None:
    import shutil

    shutil.rmtree(root / "apps" / "notes", ignore_errors=True)
    rewrite(root / "config/settings/base.py", lambda t: re.sub(r'    "apps\.notes",[^\n]*\n', "", t))
    rewrite(
        root / "apps/api/v1/urls.py",
        lambda t: re.sub(r"from apps\.notes\.views import NoteAPI\n", "", t).replace(
            'router.register("notes", NoteAPI, basename="note")  # example resource\n', ""
        ),
    )
    (root / "docs" / "example-notes.md").unlink(missing_ok=True)
    rewrite(root / "README.md", strip_notes_from_readme)


def main() -> None:
    name, slug, keep_notes = sys.argv[1:4]
    snake = slug.replace("-", "_")
    root = Path.cwd()
    if keep_notes != "true":
        drop_notes(root)

    def rename(text: str) -> str:
        return (
            text.replace("django-template", slug)
            .replace("django_template", snake)
            .replace("# Django Project Template", f"# {name}")
        )

    for path in project_files(root):
        rewrite(path, rename)


if __name__ == "__main__":
    main()
