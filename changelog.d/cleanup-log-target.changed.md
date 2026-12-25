- The command line's `--log` file is checked once, before it is opened. It is still refused in the
  experiment and masks folders and as, or inside, a file or folder this brick writes in its output
  folder. An existing file with a second name (a hard link) is no longer refused, and the check is
  no longer repeated after opening. The same holds for `write_target_refusal`: it no longer
  refuses a hard link, unless it is another name of one of the caller's `protected_files`.
