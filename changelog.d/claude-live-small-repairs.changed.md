- `workflow.register_field` (experimental) no longer makes the report page and its pictures for each
  registered image. What the page asks to solve first is still written (`report_findings.json`), and
  the run of the whole experiment makes the page as before. An image of a run that keeps its
  Z-stacks still gets its page.
- The installed packages are searched for consumer manifests once per process, and again when a
  package was installed, removed or changed. Registering many images one after another is faster.
