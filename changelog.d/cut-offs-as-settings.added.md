- The cut-offs of the report page are now settings, with the same values as before: from which
  size an image stands out (`image_fold_limit`, 2-fold), and 14 others for the background,
  outlines, saturation, tissue, films, Z-stacks and image size. Give them in a settings file, on
  the command line (`--image-fold-limit 3`), in Python (`report_limits.ReportLimits`) or in the
  notebook (**Check settings**, folded under **Advanced**). The page states the value used. They
  are recorded in `run_execution.json`: no image is read again and no measured value changes. The
  list of what to solve first (`report_findings.json`) can change: programs that already measured
  keep their older list until they measure into a new output folder.
