- Mask step: when `mask_relationships.json` cannot be written (a full disk, a permission error),
  `mask_representation.json` is put back as it was (or removed, when there was none), so the
  statuses and the relationships report are never left from two generations (#426).
