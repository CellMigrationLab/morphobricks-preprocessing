Deliberately bad modules for `tests/test_code_rules.py`: each one breaks one Ruff rule of
this brick's configuration, to prove the rule fires. Ruff skips this folder (`extend-exclude`),
and the code rules leave it out of the repository check. The shared code rules are tested in
MorphoBricks-Spec.
