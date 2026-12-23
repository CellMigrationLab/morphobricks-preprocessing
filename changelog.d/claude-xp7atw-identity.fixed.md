- A code identity is no longer verified when the package was replaced while its earlier code is
  still running (`pip install` in an open notebook): its reason says to restart Python, and an H&E
  tissue mask made then is never reused (#539). The warning and the refusal of a brick's output
  then say to restart Python, not to install the brick again.
