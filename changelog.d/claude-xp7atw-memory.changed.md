- **Four reads hold or decode less** (#383, #385, #432, #358). `RunInputs.read_image` takes the
  image's size and type from its header and reads no pixel; `classes_to_binary` holds one output
  mask at a time instead of one per class; the notebook's colour crop counts the channels it
  already holds towards the memory limit; and a label image inside an OME-Zarr is read with
  threads that end with the read, as every other OME-Zarr read. No value changes.
- **The H&E tissue mask chooses its route on what the read needs too** (#679). On a very small
  plane with a very small memory limit, `auto` chose the whole plane and its read was then
  refused. The mask does not change.
