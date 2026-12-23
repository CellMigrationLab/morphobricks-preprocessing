- **Notebook: an edit no longer redoes unchanged work** (#102, #429). The pictures of the masks and
  channels are compressed once, and the plan parses the earlier run's manifest once until a run
  replaces it. A file changed since the folder check is still refused.
