- **Old parts of the public interface are gone** (owner decision of 24 December 2026):
  - The notebook pages no shipped notebook shows (`channels_step`, `masks_step`,
    `check_save_step`) and their channel grid with one dropdown per folder and channel. `steps()`
    shows the seven steps as before; `results_step()` still exists and shows nothing (use
    *Compare groups* in the run step). `folder_step`, `axis_step` and `run_step` stay.
  - Reading a run of v0.5.2 to v0.9 (run manifest version 5). It is refused with a message that
    says to run preprocessing again. A new run into such a folder takes no axes, masks or
    exclusions from it. `check`, `run`, `masks`, `declare-masks`, the notebook and the report warn
    about it (`RUN_FOLDER_VERSION`): state them again.
  - The warning that a folder inside the experiment is a mounted disk (`mounted_folder`).
  - The notebook's third report layout: after a check it shows the plain report text, after a run
    the report page.
  - `check_resolver`.
