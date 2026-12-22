- **Experimental:** `workflow.register_field` registers one new image of a described experiment as a
  small run of its own, for analysis while images are still being acquired. It takes over the
  published answers (with the date confirmed), pixel sizes and settings; asks and guesses nothing;
  and refuses, keeping nothing, an image that is still being written, incomplete, excluded, not
  described, or that the run of the whole experiment would refuse.
