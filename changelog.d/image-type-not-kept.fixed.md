- Notebook, Check and save: when the experiment was saved with one image type for every folder, a
  folder changed to another type (for example from colour (RGB) to separate channels) now stops
  the save, with what to do, and the draft is kept. Before, the notebook said "Saved" and dropped
  the change (#825). Python refuses it too (`unit_type_not_kept`).
