- A TIFF stack cut short (an interrupted copy, a full disk) is refused as any other image that
  cannot be read: `run` stops with `unreadable_planes`, names the file and the pages missing, says
  to copy it again, and still reads the other images. It ended in an `IndexError` or
  `TiffFileError` of the TIFF library when a page's header was lost. Windows, whole planes and
  planes read in blocks refuse it in the same words (#910).
