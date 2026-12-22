- **Opening the run folder of a large experiment is faster.** The check that a manifest holds
  only what a run writes no longer turns each value into text, and looks for a key given twice
  in one pass: `RunInputs.open` takes 6 s instead of 11 s for 10,000 images. The same manifests
  are refused, with the same messages.
