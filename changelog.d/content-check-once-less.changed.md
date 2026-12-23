- **A run reads each new image three times instead of four.** With content verification (the
  default), an image is hashed when the run starts and again right before the run publishes, and
  no longer also after its pixels are read. An image that changed during the run is still refused
  before anything is published, but is now found at the end of the run. Its stored rows are
  then removed, so the next run reads it again.
