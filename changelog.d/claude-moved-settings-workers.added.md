- `workers_within_memory(images, bytes_each)`: how many images a program may measure at once. One
  worker per image, at most one per processor, and together at most half of the free memory; a
  sentence says so when memory lowered the number.
- `definition_sha256(content)`: the one hash of a feature's definition, for the programs that record one.
