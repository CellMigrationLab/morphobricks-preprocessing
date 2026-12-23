- **Experimental:** `workflow.register_field(..., masks=["Cells"])` registers one new image with its
  masks, taken from the masks folder of the experiment's run, copied and validated. An image whose
  mask is missing, unfinished or unusable is refused, never registered without it.
