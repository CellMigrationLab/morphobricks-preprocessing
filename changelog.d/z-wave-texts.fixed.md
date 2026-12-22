- The notebook's time estimate for kept Z-stacks counts what is really read from the disk: with
  content checking, each file is read four times, not once. The texts that said "every plane is
  read once" are corrected, and the help says how often content checking reads a file.
- `A_MASK_UNCHECKED` names the case of a moved masks folder first, because the masks step alone
  fails then. The user guide and the troubleshooting page give the same fix.
- The report page says "made from 11 planes", no longer "made from 11 to 11 planes".
- Documentation: the contract no longer says that a run with Z-stacks is refused by `fovs()`;
  `usage.md` names `declare-masks`; the troubleshooting page says to find out why a file changed
  before a run replaces the record (`RUN_FOLDER_STALE`).
- The texts on what a later run reads name the two exceptions everywhere: after an upgrade every
  image is read again, and kept Z-stacks are read on every run.
