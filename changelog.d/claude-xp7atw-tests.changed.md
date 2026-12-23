- Tests: the `--log` matrix (every documented name and place, for `run`, `masks` and `convert`) is
  rebuilt from the documentation (`tests/test_cli_log_matrix.py`, #152), and
  `tests/test_notebook_setup_restart.py` no longer leaves a stand-in for the package in
  `sys.modules`, which made three later notebook tests fail in a serial run (#802).
