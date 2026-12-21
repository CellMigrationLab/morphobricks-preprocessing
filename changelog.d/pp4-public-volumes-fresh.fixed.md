- `tools/public_volumes.py` unpacks a checked archive afresh on every fetch instead of reusing an
  earlier unpacked folder whose marker matched: a member edited, added or removed after the first
  fetch no longer survives into the public Z-stack tests (ChatGPT jj-B3).
