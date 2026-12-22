- **A run needs far less memory for 16-bit images (#77).** The histograms a run holds until it
  publishes are kept as their occupied bins, and those of an earlier run are read back a part at
  a time. 1,000 three-channel 16-bit images: from 6.8 GB to 0.9 GB. Every output is the same.
