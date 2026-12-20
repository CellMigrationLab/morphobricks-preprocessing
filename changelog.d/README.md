# Changelog fragments

A pull request adds one file per kind of change here and never edits `CHANGELOG.md`:
`changelog.d/<branch-or-PR>.<added|changed|fixed|removed>.md`, for example
`changelog.d/pp-0112-hardening.fixed.md`. Each holds the Markdown list items (`- ...`) as they
should read in the changelog.

At a release, `python tools/changelog.py assemble VERSION YYYY-MM-DD` writes them into a new
`## vVERSION (date)` section of `CHANGELOG.md` (Added, Changed, Fixed, Removed) and deletes them.
`python tools/changelog.py check` lists them and refuses a misnamed file.
