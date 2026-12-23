- A mask read or converted whole is refused over a memory limit you give, before any pixel is
  read, instead of read anyway: `RunInputs.read_mask` and `read_objects` take `memory_limit`;
  `binary_to_instances`, `classes_to_binary` and `convert-mask --memory-limit` count the whole
  conversion; and the notebook's picture of a mask says why it is not shown when the notebook's
  memory limit was changed. Without a limit, masks of any size open as before. Refusing by default
  may come later, when every brick can pass its limit (#359, #671).
- `RunInputs.mask_read_memory` gives what `read_mask` may hold, and `objects_read_plan` has
  `read_bytes` and `peak_bytes`, which count the decoding; `memory_estimate` is unchanged (#359).
