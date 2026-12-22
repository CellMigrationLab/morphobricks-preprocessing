- `check`, `run` and `convert` report a file with a TIFF header but no image in it as a damaged
  image, instead of ending in a Python traceback. A stored mask in that state is refused in words
  too.
- `check` stops, as `run` does, when the images' dimensions are arranged differently (for example
  `TCYX` and `CTYX` in one folder), so that no `--axes` fits them all. It passed before.
- `--exclude` accepts a path that ends in `/`, as a shell completes it: an OME-Zarr image is then
  left out, and a folder gets the advice that single images are expected.
- `describe` says that every image was left out when `--exclude` leaves none, instead of listing
  codes of the description format.
