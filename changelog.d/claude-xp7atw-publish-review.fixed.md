- `publish_draft` refuses a draft with a folder that *Tag channels* refused and nobody confirmed
  (`unit_review_unconfirmed`), as the notebook's save button already did (#531). The message says
  to confirm the folder on the *Channels* step. `publish_answers` (Python) does not make this
  check, and its documentation now says so.
