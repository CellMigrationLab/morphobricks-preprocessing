- Report page: for Z-stacks kept in 3-D, a "Please check" card names neighbouring slices with exactly the
  same pixels. Slices of one single value are not counted. Found while every plane is read anyway; a
  staged read check of an older version is made again.
- Report page: for the masks of kept Z-stacks, "Masks" says how many objects the first or the last slice
  cuts. From 10 % of a condition's objects a "Please check" card says so (provisional limit). No table, JSON
  field, warning code or exit code changes; the mask step reads masks again once after the update.
