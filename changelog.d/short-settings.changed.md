- **A settings file may leave out every setting that has a default** (Spec ADR 0007 RE5; owner
  decision of 26 December 2026), in every program that reads its settings with `resolve_settings`.
  The default is used, and the record gives it the source `brick_default`. A setting without a
  default, a `"<CHOOSE: ...>"` left in the file and an unknown name are refused as before. A short
  and a full file with the same values give the same identity, so one reuses the other's output.
  Before, a required setting was refused as missing even when it had a default.
- The notebook card "Run on a validated folder" shows each default beside its setting; a setting
  left empty takes it, and *Check* lists the defaults used.
- `run --settings FILE` prints the settings that were left at their default.
