# Public Z-stack test data

Three public datasets test Z-stacks on real files (Z-stack plan step Z7; approved by the owner on
19 December 2026). Nothing of them is in git: local CI keeps small synthetic volumes, and
`tests/test_public_volumes.py` runs only when `MORPHOBRICKS_PUBLIC_VOLUMES` names a cache
folder, into which it fetches them with `tools/public_volumes.py`.

| ID | Dataset | Files (pinned) | Licence | What it tests |
|---|---|---|---|---|
| `idr0062a_6001240` | IDR idr0062A image 6001240, `B1_C1.tif` (NesSys, Blin et al. 2019), from the study's EBI FTP folder | `B1_C1.tif` 70.8 MB, `B1_C1_Manual.tif` 70.4 MB | CC BY 4.0 | a two-channel confocal stack (`ZCYX` 236 x 2 x 275 x 271, uint16), X/Y 0.3604 µm and Z 0.5002 µm in the header; its manual 3-D labels (float32) |
| `bbbc050` | BBBC050, nuclei of mouse embryos (Tokuoka et al. 2020) | `Images.zip` 134.1 MB, `GroundTruth.zip` 2.1 MB | CC BY 3.0 | TIFF stacks whose depth is not named (`QYX`, for example 51 x 114 x 112) and carry no size; 3-D labels of the same shape. The voxel size is on the dataset page only and differs by group (0.8 x 0.8 x 1.75 µm for the `train` folders, 0.8 x 0.8 x 2.0 µm for the `test` folders; `bbbc050_z_um` in `tools/public_volumes.py` maps a file to its group's Z by its folder): an unknown Z step, then `calibration.csv` per group |
| `ome_tubhiswt_4d` | OME sample `tubhiswt-4D` | `tubhiswt-4D.zip` 108.5 MB | CC BY 4.0 | a linked OME-TIFF set (86 files, one per channel and time point, Z 10): the set is one image over several files; a lone file opens as the whole set |

Each file is pinned in `tools/public_volumes.py` by its URL, size and SHA-256 (the IDR files'
SHA-1 also equal the study's `SHASUMS`). A download that differs, or a cached file that no
longer matches, stops the fetch with the URL, what was expected and what came; nothing is kept.
Archives are unpacked afresh on every fetch, from the checked archive, into a folder of their own
(an earlier unpacked folder is replaced, never trusted), refusing any member outside it.

The OME-Zarr copy of idr0062A/6001240 (`https://uk1s3.embassy.ebi.ac.uk/idr/zarr/v0.4/idr0062A/6001240.zarr`)
is not pinned: its host refused connections from the machine the pins were made on. Pin it from a
runtime that reaches it (Colab) before the OME-Zarr volume tests rely on it.

## Run them

On a workstation:

```bash
python tools/public_volumes.py fetch --cache ~/public_volumes      # about 315 MB once
MORPHOBRICKS_PUBLIC_VOLUMES=~/public_volumes python -m pytest tests/test_public_volumes.py
```

In Google Colab (a fresh runtime; the data goes to the runtime's disk, not to Drive):

```python
!git clone https://github.com/CellMigrationLab/morphobricks-preprocessing
%cd morphobricks-preprocessing
!pip install -q -e ".[dev,zarr]"
!MORPHOBRICKS_PUBLIC_VOLUMES=/content/public_volumes python -m pytest -q tests/test_public_volumes.py
```

Today, with the description gate closed, the tests pin what preprocessing reads from each
dataset's headers and that every stack is refused by name (`z_stack_not_supported`). One test is
an expected failure until a lone file of a linked OME-TIFF set is refused for what it is (it
opens as the whole set, missing planes zeroed). When the gate opens, these experiments become
runs of volumes, and the cross-repo real-volume gate starts from them.
