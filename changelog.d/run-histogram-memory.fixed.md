- **A run needs far less memory for 16-bit images (#77).** The histograms a run holds until it
  publishes are kept as their occupied bins, and those of an earlier run are read back a part at
  a time. 1,000 three-channel 16-bit images: from 6.8 GB to 0.9 GB. A run that resumes a stopped
  one gains as much. Every output is the same. The price is time: a rerun of unchanged images
  takes about 10 % longer, and a first run on images that use every value about 10 to 20 %.
