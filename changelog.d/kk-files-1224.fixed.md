- An image saved again while the run writes its report is now refused
  (`source_changed_during_run`). Every image's fingerprint is compared once more right before the
  run is published; before, the last comparison came before the report page, which can take minutes.
- `tissue-mask`: a mask is refused when another command or notebook wrote masks of another rule
  under the same mask ID while it was computed, and the lines the other wrote to
  `mask_lineage.jsonl` meanwhile are kept. Only two masks saved in the same instant can still lose a
  line, which the check after the last image reports, or mix two rules.
- `workflow.register_field`: a mask whose name could also belong to another image of the experiment
  is refused (`field_does_not_fit`, issue `ambiguous_mask`), as the run of the whole experiment does.
