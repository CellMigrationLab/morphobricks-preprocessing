- The report page starts with **The experiment**: image size in pixels and µm, the channels in the
  order of the file, the highest saturated share, and one row per condition with its biological
  repeats, images, outlines per image (middle, lowest to highest) and flagged images. No number of
  cells is given over conditions that differ, nor for a Z-stack.
- The report page draws each mask on the channel it follows best, chosen from the pixels: nuclei on
  the nuclear stain, whatever its name. The page says which channel and why. Pictures are larger,
  there are up to three images per condition and the one each mask follows least, regions on colour
  images are tinted green instead of blue, pictures have a scale bar when the pixel size is known,
  and one image is shown in every channel.
- Clearer words on the report page: "outlines" for the labels of a mask, "flagged" for "named",
  "middle brightness" and "brightest pixels" for the median and the 99.8th percentile, "Fit not
  checked" for "Format checked", "Not checked" for "Not assessed". Files, tables, warning codes and
  the messages of the checks keep their names.
- The report page asks "are they from separate patients, animals or cultures?" when nobody described
  the biological repeats, instead of counting one, and asks for channel names when the channels are
  only numbered.
- `run` and `masks` print one more line, "Comparing the masks with N images for the report".
- The report page stays within the 5,000,000 bytes the notebook can show: the last pictures planned
  are left out first, and the page says how many.
- The report page no longer says "no saturation": it says that a camera with fewer bits than the files (12-bit, up to 4,095) saturates
  below the highest value a file can hold, which is not seen.
- A mask without any outline in any image has a card on the report page.
