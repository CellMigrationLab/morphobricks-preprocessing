- **Files of older releases are no longer read** (owner decision of 24 December 2026). Make the run
  again; the description (`morphobricks.toml`) is kept.
  - Runs with run manifest version 6 or 7. They are refused with a message that says to run
    preprocessing again. A new run into such a folder reads every image again and takes no axes,
    masks, exclusions or settings from it: state them again.
  - Segmentation records of version 1 (without `purpose`), light checks of version 1, and
    channel-identity limits without `pair_tolerance`.
  - The special messages for mask checks recorded by v0.5.6 and v0.11.0. Such a mask is still "not
    yet checked", with the ordinary message: run the masks step again.
  - A work folder `.morphobricks-conversion.partial` left by a conversion of an old release is no
    longer removed for you.
  - `RunManifest.intensity_defaulted`, `mask_rules.stale_check_message`,
    `mask_representation.predates_value_rule` and `written_by_older_version`.
