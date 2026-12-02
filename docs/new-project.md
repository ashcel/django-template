# Starting a new project from the template

The template ships a `copier.yml`. Stamp a project with [copier](https://copier.readthedocs.io/) (no install needed):

```bash
uvx copier copy --trust /path/to/django-template ~/code/work/my-project
```

`--trust` is required: after copying, a task (`.copier/stamp.py`) renames `django-template` / `django_template`
to your slug across the tree (settings, systemd units, compose, CI, docs, `uv.lock`) and removes the example `notes`
app unless you answer `keep_notes: true`. The task script deletes itself afterwards.

Questions: `project_name` (human title), `project_slug` (kebab-case; the database default becomes `<slug_with_underscores>_dev`),
`keep_notes`.

Then:

```bash
cd ~/code/work/my-project
git init && git add -A && git commit -m "chore: initial commit from template"
make ci            # install, lint, typecheck, check, schema, coverage gate
```

Pulling template improvements later: `uvx copier update --trust` inside the project (commit your work first).
Copier replays your recorded answers (`.copier-answers.yml`), so the rename happens again on the new version.
Stamp from an absolute path or a git URL, not a relative one, so `update` can find the source.

Files that only matter to the template itself (`copier.yml`, `docs/design/`) are not copied.
