- `image_at_fault(error)` says whether an error raised while reading an image or its masks is the
  image's fault (damaged, incomplete, not readable as stored) or not (too little memory, no
  permission, a missing package, a refusal of the run, a programming error), so that every brick
  records a damaged image as failed and goes on, and stops for anything else (contract §21.1).
- A damaged or incomplete mask is refused with the code `MASK_DAMAGED`; its message is unchanged.
