# Changelog fragments

<!-- TEMPLATE: maintained in MorphoBricks-Spec (tools/brick_templates/changelog.d/README.md); change it there. -->

A pull request never edits `CHANGELOG.md`. It adds its entries here, in one file per kind of
change, named after the pull request's branch (or its number):
`changelog.d/<branch-or-PR>.<kind>.md`, for example `changelog.d/fix-mask-paths.fixed.md`.
The kinds are `added`, `changed`, `fixed` and `removed`, unless this repository's
`pyproject.toml` lists others under `[tool.morphobricks.changelog] kinds`. Each file holds the
Markdown list items (`- ...`) exactly as they should read in the changelog. Concurrent pull
requests then never conflict on `CHANGELOG.md`.

Only the release pull request assembles them:
`python tools/changelog.py assemble VERSION YYYY-MM-DD [--intro "One paragraph."]` writes a
new release section of `CHANGELOG.md` (this repository's heading, the optional paragraph, then
one subsection per kind) and deletes the fragments. `python tools/changelog.py check` lists
them and refuses a misnamed or empty file; the pin test runs the same check.

`tools/changelog.py` is vendored from MorphoBricks-Spec and pinned in `tools/changelog.PIN`:
never edit it here (Spec `docs/vendoring.md`, "The changelog tool").
