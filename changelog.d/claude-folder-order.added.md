- Folders can have the biological repeat first: repeat / condition / technical repeat (optional), as
  well as condition / repeat. State it when you describe the experiment: **Order of the folders** in
  the notebook, `describe --folder-order repeat_first`, or `scan_dataset(..., folder_order="repeat_first")`.
  It is kept in `folder_order.toml` in the output folder, and nothing is moved or renamed. When the
  names look like the other order, the check says so and shows both readings
  (`folder_order_unsure`); it never changes the order.
