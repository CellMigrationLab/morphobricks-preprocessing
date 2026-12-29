# Conformance run records

What the test suite proved, and what was not run. MorphoBricks-Spec's conformance plan
(`docs/conformance-plan.md`, section 5) asks for this record. Every row is a real run, and a skip is
never counted as a pass: "no skips" applies to the Spec modules (`tests/test_spec_*.py`), a skip
elsewhere is listed as **not run** with its reason (owner, 8 November 2026, #235).

This page holds the newest release record, and the table that says which test shows which Spec
scenario. Older records are in Git: `git show v0.12.0:docs/developer/conformance.md`.

## Release record: v0.10.0 (3 December 2026)

A G1-style record of the v0.10.0 release candidate, a minor release with a breaking change of
file format: the histogram table is `plane_histograms.parquet`, schema version 6 (Spec ADR 0008),
with run manifest version 6 (version 5 manifests stay readable, their tables refused until a run
recomputes them); normalization pinned at its v0.10.0 tag (`1bdeb81`, the same tree as the
branch head `de3a2d2` of CellMigrationLab/morphobricks-normalization#125); the wave's entry work
in the release PR #612 (the ADR 0007 entry fixes, the `resolve_settings` fix of one allowed
value among them), on top of what `main` gained since v0.9.1 (CHANGELOG); and #619, the notebook
tests that no longer pip-install into the environment running them. It does not decide a gate;
deciding a gate is the owner's.

| | |
|---|---|
| Release candidate | Measured on the tree of the v0.10.0 preparation commit A without this record: branch `feat/plane-histograms-v6` (release PR #612) at `05abe0d` (#619 merged), then A's changes (normalization re-pinned from the branch commit `62eb84e` to the tag `v0.10.0`, the CHANGELOG, the status, README and release-check texts, the notebooks' and tests' version 0.10.0, this record). The record changes only this file. A keeps the notebooks' `RELEASE_REF` at their v0.9.1 pins; commit B then points the `RELEASE_REF` of all three notebooks at A and records the pair in `RELEASE_CALLS`. |
| Spec pin | `tests/spec_fixtures/PIN.toml`: MorphoBricks-Spec `232fb38880cc487510532d99dc71d46a27005f23` (unchanged since v0.9.0) |
| Environment | Linux, Python 3.12.13, an existing shared conda environment (not a fresh venv; nothing was installed into it, and `pip freeze` was identical before and after every run): this checkout's `src` first on `PYTHONPATH`, over a non-editable preprocessing 0.9.1 installed from another local checkout; normalization 0.10.0 installed non-editable, its module files identical to the `src` of the tag `v0.10.0` (compared file by file); imagecodecs 2026.11.11, numpy 2.5.4, scipy 1.18.1, tifffile 2026.11.26, zarr 3.4.2, pyarrow 26.0.1, ipywidgets 8.1.9, scikit-image 0.26.0, pytest 9.2.0, pytest-xdist 3.8.0, ruff 0.17.2; `PYTEST_ADDOPTS` unset; run as a normal user on a case-sensitive file system |
| Commands | `ruff check .`; `ruff format --check .`; `python tools/check.py --rules`; `python -m pytest -q -n auto -p no:cacheprovider -rfs --ignore=tests/test_notebook_file.py --ignore=tests/test_notebook_preprocessing_cellpose_file.py`; `python -m pytest -q -p no:cacheprovider tests/test_spec_*.py`; `python -m pytest -q -p no:cacheprovider tests/test_notebook_setup.py tests/test_notebook_installed_commit.py tests/test_notebook_file.py tests/test_notebook_preprocessing_cellpose_file.py -k "not kernel and not faked_colab_without_drive and not unexpected_error_in_a_cell and not stop_for_an_interface"` |
| Ruff and code rules | Ruff clean, Ruff format 830 files already formatted, code rules passed (exit status 0) |
| pytest (the whole suite but the two notebook kernel files) | **9245 passed, 21 skipped** (not run, below), **3 failed** (below) |
| Spec modules (`tests/test_spec_*.py`, 30 files) | **2125 passed, 0 skipped, 0 failed** (one process). Run alone under `-n auto` they fail 1 to 3 order-dependent tests (`test_spec_refval_crosscheck.py::test_the_mutations_reach_every_error_code_of_phases_4_and_5`, which needs the file's mutation tests in the same process, and two of `test_spec_lab_links.py`); in the whole-suite run under `-n auto` all passed. Not a change of this release (`src` is unchanged by A) |
| Notebook pin and version tests | `test_notebook_setup.py`, `test_notebook_installed_commit.py` and the tests of `test_notebook_file.py` and `test_notebook_preprocessing_cellpose_file.py` that start no kernel: **76 passed**, 0 skipped (8 kernel tests deselected) |
| ipywidgets 7.7.5 | **Not measured** for this release |

**Failed (3), all of the environment, none in the Spec modules:**
`test_code_identity.py::test_the_installed_preprocessing_is_identified_for_real`,
`test_he_tissue_mask.py::test_a_non_editable_install_is_verified_and_reused_for_real` and
`test_he_tissue_array.py::test_a_non_editable_install_states_verified_identities_for_real`:
"module not from this installation: morphobricks_preprocessing". They check the installed
non-editable distribution against the imported code, and here the code comes from `PYTHONPATH`
while the installed copy is another checkout's (0.9.1). CI's `wheel-identity` job runs them on a
wheel install; their behaviour is **not verified by this run**.

**Not run (21 skips, none in the Spec modules):** 12 parametrisations of
`tests/test_mask_pieces.py` (`:137`, 2, and `:163`, 10) that skip by design (their case is tested
elsewhere); two bind-mount tests that need root, `tests/test_mounts.py:237` (2) and
`tests/test_folder_rules.py:243`; three that need a case-insensitive file system,
`tests/test_cli_log.py:171` and `tests/test_folder_rules.py:199` and `:230`; and the 3
release-only freshness tests (`tests/release_run.py:40`,
`test_release_only_the_preprocessing_pin_is_a_commit_with_this_code` for each pinned notebook),
which run on commit B with `MORPHOBRICKS_RELEASE_RUN=1`. Also not run: the notebook kernel tests
of `tests/test_notebook_file.py` and `tests/test_notebook_preprocessing_cellpose_file.py` (left
out of this shared environment although #619 stops them from installing) and a wheel install. The behaviours of the skipped and
unrun tests are **not verified by this run**.

**Still the owner's:** the full matrix as a release run, the notebook kernel tests in a clean
environment, the Colab and JupyterLab browser check (`docs/developer/colab-release-check.md`) at commit B,
and the Cellpose stepper human test (`docs/developer/testing/cellpose-stepper-human-test.md`), before
tagging.

## Spec scenarios and the tests that show them

Measured on release candidate v0.5.0 (10 November 2026, Gate G1). The tests still run in every suite;
the results below are those of that run.
Eight of the named tests have been removed since, with the route without a description:
`test_p21_the_v0_4_folder_check_with_a_published_description_refuses_too`, the four
`test_p21_p29_*_as_in_v0_4`,
`test_p30_the_derived_file_of_migrated_legacy_answers_differs_only_in_the_earlier_date`,
`test_p30_a_group_with_two_dates_takes_the_latest_and_a_note_lists_both` and
`test_a_confirmed_group_without_any_date_stays_open_and_takes_no_clock_date`.

### Physical scenarios P01-P35 (conformance plan section 3)

"Passed" means every test named passed in this run, on the fixtures the plan names (ADR 0001
GS1: a scenario that names fixtures is shown on those fixtures; further fixtures are listed as
"also"). Where the required outcome is not shown on the named fixture, the row says so.

| # | Result | Tests (module: test functions) |
|---|---|---|
| P01 | Passed | `test_physical_check`: `test_p01_an_image_with_another_channel_order_is_not_homogeneous` (`v01`) |
| P02 | Passed | `test_physical_check`: `test_p02_an_image_with_one_channel_is_not_homogeneous_not_a_count_mismatch` (`v01`) |
| P03 | Passed | `test_physical_check`: `test_p03_no_case_folding_and_no_similarity` (`v11`, 2 cases) |
| P04 | Lifted at Stage 3 (Spec roadmap S3.3; owner decision of 11 November 2026) | `test_spec_run_description`: `test_p04_lifted_at_stage_3_different_channel_lists_are_processed` (`v04`, `v05`, `v06`, `v17`: processed, schema version 5), `test_p04_units_of_different_image_types_are_still_refused_naming_the_units` (`v29`, kept refused); `test_heterogeneous_refusal_first` (10, `v29`); `test_stage3_channels` (the conformance plan §4 "Histogram table v5" row on `v13`, `v04`, `v05`, `v06`, `v17` and an ID with `_`; the `v05` and `v17` channel cases (GS2); the owner's extra-stain case) |
| P05 | Passed | `test_spec_run_description`: `test_p05_binary_mask_with_values_0_to_5_is_refused_by_the_mask_step_not_the_run`, `test_p05_an_instances_mask_holding_only_0_and_1_is_accepted` (`v08`) |
| P06 | Passed | `test_physical_check`: `test_p06_swapped_fluorophores_in_unnamed_units_pass_and_each_unit_needs_its_own_look` (`v12` with a second unnamed unit, DrugA/rep1, of the same shape; DrugA's two planes stored the other way round): no issue, the physical report equals that of the unswapped folder, the two units share one layout group that is **not** batch-confirmable (Q3), and `channel_strip` shows each unit's own planes (labels `C0`, `C1`, no name made up); `test_spec_run_aliases`: `test_p06_two_unnamed_units_with_swapped_fluorophores_run_unrefused_on_the_confirmation`: the run is written with no issue, its `experiment_description` entry equals the unswapped run's, and every image of both units is listed under `images_without_header_channel_names` (`none`, positions 0, 1). Also `test_p26_images_without_header_names_need_no_evidence_v12`, `test_an_image_with_names_when_the_channel_has_none_contradicts` (`v12`) |
| P07 | Passed | `test_spec_reconcile`: `test_p07_a_new_technical_repeat_is_pending_and_reopens_only_its_repeat` (`v13`), `test_p07_after_the_user_assigns_the_unit_and_confirms_the_new_date_is_accepted` (`v06`) |
| P08 | Passed | `test_spec_reconcile`: `test_p08_a_renamed_folder_is_removed_plus_new_and_never_paired`, `test_p08_the_removal_is_one_grouped_question_and_publishes_only_when_answered` (`v03`) |
| P09 | Passed | `test_description_file`: `test_p09_a_symlinked_description_is_refused_by_the_reader`, `test_p09_a_dangling_symlink_is_refused_not_missing`, `test_p09_publication_refuses_a_symlink_and_neither_follows_nor_replaces_it` (`v01`) |
| P10 | Passed | `test_physical_check`: `test_p10_an_undeclared_mask_type_is_refused_and_a_declared_empty_one_is_valid` (`v07`) |
| P11 | Passed | `test_spec_run_description`: `test_p11_masks_for_none_some_then_all_images_are_valid_and_completeness_is_recorded` (`v09`) |
| P12 | Passed | `test_physical_check`: `test_p12_a_declared_unit_with_every_image_excluded_is_not_found` (`v01`) |
| P13 | Passed | `test_physical_check`: `test_p13_rgb_units_declared_rgb_match_the_header_and_are_header_verified` (`v28`), `test_a_format_without_a_colour_interpretation_is_recorded_as_not_header_verified` |
| P14 | Passed | `test_spec_run_inputs_semantic`: `test_p14_a_draft_is_never_read`, `test_p14_a_published_file_with_an_unconfirmed_repeat_is_refused`, `test_p14_a_description_changed_since_the_run_is_refused` (`v01`) |
| P15 | Passed | `test_spec_reconcile`: `test_p15_new_fovs_in_an_existing_unit_keep_the_confirmation_and_its_date` (`v13`), `test_p15_a_changed_channel_list_reopens_with_the_date_kept` (`v01`) |
| P16 | Passed | `test_spec_publication`: `test_p16_a_changed_id_is_refused_and_t02_also_drops_a_used_id`, `test_p16_t01_is_accepted_only_with_a_recorded_reconfirmation`, `test_p16_a_display_name_change_is_accepted_and_invalidates_nothing` (`v01`, `t01`, `t02`, `v16`) |
| P17 | Passed | `test_spec_publication`: `test_p17_a_second_draft_from_the_same_base_is_refused_and_not_merged` (`v01`, `v21`, `v16`; includes re-deriving B from A's file) |
| P18 | Passed | `test_spec_publication`: `test_p18_publishing_over_nothing_with_the_absent_base_is_accepted`, `test_p18_another_file_appears_before_publication`, `test_p18_a_draft_without_a_usable_base_is_refused_and_nothing_is_published` (8 cases) |
| P19 | Passed | `test_spec_publication`: `test_p19_a_retired_id_declared_again_is_refused`, `test_p19_also_when_the_returning_folder_is_the_one_the_retired_id_had` (`v25`, `t03`) |
| P20 | Passed | `test_spec_publication`: `test_p20_a_dropped_used_id_is_refused` (`v25`, `t04`), `test_p20_removing_the_last_member_of_a_condition_needs_the_recorded_confirmation` (on `v01`); `test_spec_records`: `test_p35_v25_is_what_removing_the_last_members_of_drug_a_from_v01_publishes` (the accepted removal publishes `v25` byte for byte, DrugA kept in `used_ids`) |
| P21 | Passed | `test_spec_discovery` on `v01` published with a decomposed folder `CTRL/Cafe\u0301` added: `test_p21_a_run_with_published_v01_refuses_a_decomposed_folder` (`run_experiment` refuses with `R_FOLDER_NOT_NFC` naming `CTRL/Cafe\u0301`, beside `R_UNIT_NOT_DECLARED`; nothing written, nothing renamed, no composed twin), `test_p21_the_mask_step_refuses_a_decomposed_experiment_folder`, `test_p21_the_command_line_check_and_run_refuse_a_decomposed_folder`, `test_p21_the_command_line_describe_refuses_a_decomposed_folder`; `test_notebook_name_refusals`: `test_p21_the_described_folder_check_refuses_a_decomposed_folder`, `test_p21_the_v0_4_folder_check_with_a_published_description_refuses_too`, `test_p21_p29_a_refused_name_blocks_check_and_save`. Without a description: `test_p21_p29_an_undescribed_run_of_the_same_trees_is_as_in_v0_4`, `test_p21_p29_the_mask_step_without_a_description_is_as_in_v0_4`, `test_p21_p29_the_command_line_check_without_a_description_is_as_in_v0_4`, `test_p21_p29_without_a_description_the_folder_check_is_as_in_v0_4`. Also the 4 synthetic-tree `test_p21_*` of `preflight(..., with_description=True)`. Fixed in `0a2e25b` (on `a6a0343` the run gave only `R_UNIT_NOT_DECLARED`): each of these fails on `c675f13` except the four without a description |
| P22 | Passed | `test_spec_publication`: `test_p22_confirmed_on_stays_byte_for_byte_through_an_unrelated_publication`, `test_p22_a_new_date_on_an_unchanged_repeat_is_refused` (`t05`), `test_p22_after_a_reopening_and_a_new_confirmation_the_new_date_is_accepted` (`v01`) |
| P23 | Passed | `test_physical_check`: `test_p23_a_unit_declared_rgb_whose_images_are_two_channel_grayscale` (`v28`), `test_p23_an_rgb_tiff_in_a_unit_that_does_not_declare_it` (`v01`), `test_p23_pixels_that_look_like_rgb_are_never_examined` |
| P24 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is a brick's (provider manifest `rgb_support`). Preprocessing's own parts passed: the `A_RGB_NOT_SUPPORTED` class (`test_a_error_classes`) and the section 2 "RGB" row (below) |
| P25 | Passed | `test_spec_run_inputs_semantic`: `test_p25_each_fov_carries_the_source_label_and_the_added_repeat_group` (`v03`, `v30`), `test_p25_in_v30_grouping_by_the_source_label_would_merge_different_repeats` |
| P26 | Passed | `test_spec_run_aliases` (9 `test_p26_*`), `test_physical_check` (`test_p26_*`, 2 functions), `test_spec_discovery` (`test_p26_the_header_names_are_recorded_as_read_untrimmed`, `test_p26_the_manifest_records_the_header_name_as_read`): 19 cases (`v11`, `v31`, `v12`) |
| P27 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is a brick's (per-request `binary_mask_policy`). Preprocessing's own parts passed: `A_MASK_NOT_INSTANCES` (`test_a_error_classes`) and the section 2 "Mask fields" row (`i111`, `i112`, below) |
| P28 | Passed | `test_spec_run_description`: `test_p28_each_new_batch_is_not_yet_checked_until_the_mask_step_has_read_it` (`v08`, with the 0-5 binary batch); `test_spec_run_inputs_semantic`: `test_p28_a_mask_file_not_yet_checked_is_refused_when_read_until_the_step_checked_it` (`v08`), `test_p28_on_v09_each_batch_of_masks_is_unchecked_until_the_mask_step_reads_it` (`v09`: three batches, each `not yet checked` and `A_MASK_UNCHECKED` until the mask step reads it, earlier batches stay `checked`) |
| P29 | Passed | `test_spec_discovery` on `v07` published with mask folders `NA`, ` cells` and `Cafe\u0301` beside `nuclei` and `cells`: `test_p29_a_run_with_published_v07_refuses_the_mask_type_names` (`run_experiment` refuses with `R_MASK_TYPE_NAME_INVALID` naming ` cells`, `NA` and `R_FOLDER_NOT_NFC` naming `Cafe\u0301`, beside `R_MASK_TYPE_NOT_DECLARED`; nothing renamed), `test_p29_the_mask_step_refuses_the_names_with_a_published_description` (the step is not ready), `test_p29_the_command_line_check_and_masks_refuse_the_mask_type_names` (no `mask_relationships.json`); `test_notebook_name_refusals`: `test_p29_the_described_folder_check_refuses_the_mask_type_names`, `test_p29_pairing_the_masks_again_keeps_the_refusal`, `test_p21_p29_a_refused_name_blocks_check_and_save` (no `morphobricks.toml` is published, so the names never reach `E_ID_TEXT`). Without a description: the four `test_p21_p29_*_as_in_v0_4` above. Also the 5 synthetic-tree `test_p29_*`. Fixed in `0a2e25b` (on `a6a0343` the run gave only `R_MASK_TYPE_NOT_DECLARED`); the new tests fail on `c675f13` except those without a description |
| P30 | Passed | `test_spec_derived_design`: `test_p30_the_derived_file_of_migrated_legacy_answers_differs_only_in_the_earlier_date` (`v13` tree, 2 cases): the `v13` legacy file migrated, answered with the proposed IDs and derived again is the legacy file byte for byte (and the golden); with `rep1` rows dated 2026-10-01 and 2026-10-15, the repeat takes 2026-10-15, the note lists both dates, and the derived file differs from the legacy file in one line only, the CTRL/rep1 date (the one-date groups `rep2`, `rep3` are byte-identical); under a frozen clock no clock is read. Also `test_draft`: `test_p30_a_group_with_two_dates_takes_the_latest_and_a_note_lists_both`, `test_a_confirmed_group_without_any_date_stays_open_and_takes_no_clock_date`. The answers state each unit's image type ("channels"): since audit batch 33 an unanswered image type is an open question (`unit_image_type_unanswered`), so the test answers it, as the merge `0ea3254` records **Amended after this run** (10 November 2026, re-pin to Spec `cc9820f`, ADR 0002 AR10 (9)): the legacy-CSV case was removed from P30; the test is now `test_p30_v13_derived_twice_with_a_clock_moved_by_a_day_equals_the_golden` and the migration tests named here are deleted. This row records the run on `1bed024`. |
| P31 | Deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | The outcome is MorphoCoverage's (prefill, confirmation). Preprocessing's own parts passed: `v27` valid with no warning, and editing `target` or `treatment_key` of `v27` changes no digest and no derived row (section 2 rows below) |
| P32 | Passed | `test_draft`: `test_p32_forbidden_folders_get_no_proposal_and_nothing_is_adopted`, `test_p32_ordinary_folders_are_proposed_as_their_labels`; `test_spec_derived_design`: golden `v33`, `v34` and `test_the_file_names_folders_never_ids` |
| P33 | Passed | `test_spec_reconcile`: `test_p33_a_a_renamed_condition_folder_is_not_attached_to_the_old_id`, `test_p33_b_the_statement_keeps_the_id_moves_the_folder_and_reopens_the_repeats`, `test_p33_c_the_old_folder_removal_needs_its_confirmation_and_the_id_stays_used` (`v33`; (a) asserts that the hand-made attachment is `t12` and gives exactly `R_CONFIRMED_ID_CHANGED`); `t10`, `t11`, `t12` against their predecessors in `test_spec_transitions`; `test_condition_folder_reopens` (2) |
| P34 | Passed | On `v01` (`test_spec_records`): `test_p34_v01_one_changed_count_appends_one_line_and_keeps_every_confirmed_on` (one `image_count_changed` line with the section 4.6 keys, old and new counts and `recorded_on`; the published file differs from `v01` in that one `image_count` line, so no repeat reopens and every `confirmed_on` is byte-identical), `test_p34_v01_a_removal_and_count_changes_write_removed_then_one_line_per_member` (RR3: the `removed` line, then one count line per remaining member, `rep1` keeps its date). Also on `v06`, `v13`: `test_a_changed_image_count_writes_the_old_and_new_counts_with_recorded_on`, `test_several_changed_members_are_written_in_condition_then_repeat_order`, `test_an_image_count_change_needs_a_date_and_writes_nothing_without_one`, `test_a_removal_and_a_count_change_in_one_publication_write_both_in_order` |
| P35 | Passed | On `v25` and `t07` (`test_spec_records`): `test_p35_t07_is_what_a_confirmed_removal_from_v01_publishes` ((a): the confirmed removal of DrugA/rep2 on 2026-11-07 publishes `t07` byte for byte, with the `reconfirmation` lines and one `unit` line), `test_p35_t07_without_the_recorded_removal_is_refused_and_writes_nothing` (`R_CONFIRMED_ID_CHANGED`, nothing written), `test_p35_v25_is_what_removing_the_last_members_of_drug_a_from_v01_publishes` ((b), (c) condition: the `condition` line then each `unit` line, the file is `v25` byte for byte), `test_p35_on_the_v25_base_a_removed_repeat_keeps_every_retired_id` ((c) repeat on the `v25` base: the `repeat` line then its `unit` line; `used_ids` unchanged, DrugA and `rep2` kept), `test_p35_on_the_v25_base_an_unconfirmed_removal_writes_nothing`. (c) technical repeat on `v06` (`v25` has only `single`): `test_a_removed_technical_repeat_names_its_id_and_folder_then_its_unit`. Also `test_a_removed_unit_writes_one_unit_record_naming_all_six_keys`, `test_a_removed_repeat_writes_the_repeat_then_each_of_its_units`, `test_a_removed_condition_writes_the_condition_then_each_of_its_units`, `test_a_dropped_unit_without_a_removal_is_not_published`, `test_nothing_is_written_when_publication_is_refused` |

### Golden CSV comparisons (conformance plan section 2, "Derived CSV")

`tests/test_spec_derived_design.py`, 81 passed (the two P30 cases are in the P30 row):

- `test_the_golden_files_are_the_three_the_catalogue_lists`: `fixtures/expected/` holds exactly
  `v13`, `v33`, `v34`;
- `test_the_derived_file_equals_the_golden_file_byte_for_byte`: `v13`, `v33`, `v34`, byte for byte;
- `test_the_derived_file_equals_the_oracles_on_every_valid_fixture` and
  `test_the_derived_file_is_read_back_by_the_strict_parser`: every valid fixture, against
  `refval.derive_csv` and through `parse_design_bytes`;
- `test_the_file_names_folders_never_ids`: `v33` carries the folder label `control`, never `ctrl`.

Legacy parity with the `v0.4.0` tag (`tests/test_parity_v0_4_0.py`, 24 passed, the tag's `src`
run in a child Python): `plane_histograms.csv` and `experiment_design.csv` byte-identical,
identities and manifest entries equal, a v0.4.0 output folder reused with zero rows recomputed,
and the derived design equal to the bytes v0.4.0 wrote. The goldens for the other valid
fixtures are "to be added" in the Spec (conformance plan section 2); the oracle comparison covers
them meanwhile.

### Section 2 rows (conformance plan section 2)

The `confirmed_on` row, and the rows that ADR 0001 GS1 keeps in G1 on the subjects of the
deferred items, each from this run. The other section 2 rows run in the Spec modules above (all
passed, none skipped); they were not re-audited row by row for this update.

| Row | Result | Tests |
|---|---|---|
| `confirmed_on` | Passed | `i98` is `E_MISSING_FIELD` (`test_spec_reader`); `test_description_write`: `test_a_frozen_clock_moved_by_a_day_writes_identical_bytes_for_an_unchanged_model`: with `date` and `datetime` frozen in the `datetime` module and every package module that imports them (`tests/frozen_clock.py`), on 2026-11-09 and then 2026-11-10, the canonical bytes of every valid fixture are identical, the canonical writer reads the clock 0 times, and republishing `v01` the next day leaves `morphobricks.toml` byte-identical with no record written |
| RGB | Passed | `test_spec_reader`: `v28`, `v29` accepted; `i100`-`i106`, `i119` give exactly their codes, each with a table path and the value; `test_spec_refval_crosscheck` agrees on all of them; `test_description_write`: round trip, idempotence and section 9.1 layout of `v28`, `v29` |
| Mask fields | Passed | `test_spec_reader` and `test_spec_refval_crosscheck`: `i111` (`E_ENUM`), `i112` (`E_FORBIDDEN_FIELD`) |
| Descriptive keys, Section digests | Passed | `v27` accepted with no warning (`test_spec_reader`); `test_description_write`: `test_editing_only_target_or_treatment_key_of_v27_changes_no_digest_and_no_grouping` (new: the edited `v27` is valid, all four digests equal, the derived design rows equal), `test_a_display_name_target_or_treatment_key_changes_no_digest` (`v16`, `v21` against `v01`) |
| Provenance | `i99` passed; lab-tool links deferred to the Stage 2 gate per ADR 0001 GS1 (MorphoBricks-Spec `cdc1841`) | `i99` is `E_FORBIDDEN_FIELD` (`test_spec_reader`, `test_spec_refval_crosscheck`). Preprocessing has no lab-tool input yet |
