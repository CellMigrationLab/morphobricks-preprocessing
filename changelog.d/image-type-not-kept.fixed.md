- Notebook, Check and save: a folder whose image type differs from the experiment's channel list
  (for example changed from colour (RGB) to separate channels after saving) now stops the save,
  with what to do, and the draft is kept. Before, the notebook said "Saved" and dropped the
  change (#825). Python refuses it too (`unit_type_not_kept`).
