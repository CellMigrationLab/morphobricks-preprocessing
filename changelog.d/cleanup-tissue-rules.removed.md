- **The H&E tissue mask rules `he_tissue_v1` and `he_tissue_v2` are gone** (owner decision of
  24 December 2026). `he_tissue_v3` is the only rule; its masks and its record are unchanged.
  - `he_tissue_v2` left out the nuclei and red blood cells, for fibre measurements between the
    nuclei. No rule does that any more: supply your own region mask for such a measurement.
  - Masks already made with the earlier rules are still read, but the rule can no longer add masks
    to them: use a new mask ID.
  - The notebook's **Advanced** section no longer has a **Rule** choice, and the pictures no longer
    mark limits for nuclei and red blood cells.
