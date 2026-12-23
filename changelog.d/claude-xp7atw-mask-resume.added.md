- The mask step resumes: after an interruption, or when masks were added or changed, only the
  images concerned are read again for the relationships, and `mask_relationships.json` is the same
  as from a full read. The counts are kept in `.mask_scan` in the output folder, and
  one line says how many images were unchanged and reused (#164).
