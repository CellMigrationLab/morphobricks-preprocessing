- **The report page reads each image once.** The run's page and the mask step's page show the same
  pictures and compared the same masks with the same channels, each time from the images. The first
  page now keeps those numbers in a small hidden file of the output folder, `.report_reads.json`,
  and the next page takes its unchanged pictures from the page it replaces. An image or a mask that
  changed is read again. The pages, the tables and every other file are the same, byte for byte;
  the hidden file is no result and may be deleted at any time.
