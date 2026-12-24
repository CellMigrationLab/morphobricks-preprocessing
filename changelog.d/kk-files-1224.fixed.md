- An image saved again while the run writes its report is now refused
  (`source_changed_during_run`). Every image's fingerprint is compared once more right before the
  run is published; before, the last comparison came before the report page, which can take minutes.
- `tissue-mask`: two commands or notebooks writing the same mask ID at the same time can no longer
  mix masks of two rules under it, nor lose each other's lines of `mask_lineage.jsonl`.
- `workflow.register_field`: a mask whose name could also belong to another image of the experiment
  is refused (`field_does_not_fit`, issue `ambiguous_mask`), as the run of the whole experiment does.
