- **Less repeated work in five places** (#77, #425, #468, #522, #672). The run computes the content
  digest of its histogram table in parts, so its memory no longer grows with the whole table; the
  mask reads of an opened run no longer compare every unit of the description again; *Confirm these
  axes* looks at each confirmed file once; and the mask step keeps one row of a compressed mask's
  tiles between its bands, so that each tile is decoded once. A lineage file read again after a
  mask was added parses the added line only. The tables, reports and masks are the
  same.
