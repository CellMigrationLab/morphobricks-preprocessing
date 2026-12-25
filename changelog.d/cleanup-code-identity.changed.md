- The code identity in a tissue mask's lineage and in an entry record no longer hashes every
  installed file again. It is still not verified for an editable install, one without `RECORD`, a
  source tree imported instead, or a package replaced while Python runs. A file edited by hand
  inside an installed package is no longer noticed.
