- Objects of a mask with depth slices are counted once per plane and summed. The `masks` command, the
  notebook and the report page now say so beside every such number. The counting is unchanged.
- The report page gives no ratio when both values are below 10 grey levels (3 against 0.5 is not
  "6x"), says that the brightness of a whole image also depends on how much of it cells cover, and
  shows the number of outlines beside a flagged image.
- The report page no longer says that the image border cuts 0 % of the objects when no outline
  touches it: cells at the border may have been removed before. "Z projection: none recorded" now
  says that a projection made before the run is not known. The card "The data: something to check",
  which only repeated the other cards, is gone.
- The printed channel check leaves out its limits when no channel could be compared.
