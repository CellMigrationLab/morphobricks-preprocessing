# Installation in detail

[Register your dataset](../usage.md#installation) shows the plain tagged install. This page adds the
optional extras, the development install and how the notebooks set themselves up. Cellpose and
PyTorch are not dependencies of the package: the Cellpose notebooks install them when you ask
([user guide, Reference B](user_guide.md#reference-b-cellpose-in-detail)).

You need Python 3.11 or newer, Git and an internet connection. We recommend installing into a
new Python virtual environment. JupyterLab is not required for command-line use.

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

v0.10.1 is the current release.

For OME-Zarr images or the H&E tissue mask, install the extras too:

```bash
python -m pip install "morphobricks-preprocessing[zarr,he-mask] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"
```

For development, from a clone:

```bash
pip install -e ".[dev]"
```

The optional `notebook` extra installs the widget dependencies for the notebook
(`python -m pip install "morphobricks-preprocessing[notebook] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.10.1"`).
The notebook's first code cell (**1. Install**) can set this up automatically: it uses a nearby
checkout or an installed package only when it is the pinned `RELEASE_REF` commit (never by version alone),
and installs missing requirements into the active kernel. A standalone
download installs from GitHub if needed (internet access and Git required).

The optional `he-mask` extra installs scikit-image (through `morphobricks-normalization[histology]`)
for the opt-in H&E tissue mask (`tissue-mask`, `RunInputs.he_tissue_mask`; rule `he_tissue_v2`
by default, provisional); without it, nothing of that helper is imported. `he_tissue_mask_array(rgb)` computes
the same mask on a `uint8` `(Y, X, 3)` array with no run and writes nothing (no lineage; for runs,
use `tissue-mask`); see the [user guide](user_guide.md#an-he-tissue-mask-optional) and
[contract §15.4](contract.md#154-the-he-tissue-mask-of-an-array-with-no-run-roadmap-k3).

### Notebook: Google Colab and JupyterLab

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

[`notebooks/MorphoBricks_Preprocessing.ipynb`](../../notebooks/MorphoBricks_Preprocessing.ipynb)
is one portable widget app for Google Colab, JupyterLab and LabConstrictor. It follows
LabConstrictor's
[notebook portability guide](https://github.com/CellMigrationLab/LabConstrictor/blob/main/.tools/docs/notebook_portability.md):

1. The notebook is intentionally small: a short Markdown introduction and three `# @title …`
   code cells, each under a heading that explains it, as in the lab's ZeroCostDL4Mic and
   NucleiSky notebooks: **1. Install MorphoBricks preprocessing** (prepares the environment and
   reports versions), **2. Mount Google Drive** (Colab only; elsewhere a one-line note) and
   **3. Run preprocessing** (explicitly displays the complete preprocessing UI). Cell 3 run
   before cell 1 says in one line to run cell 1 and never runs it for the user; a cell that
   cannot go on stops with one line, without a traceback. Users never edit code: each code
   cell is a Colab form with its code hidden, and LabConstrictor may hide it.
2. Colab-only setup stays inside `if "google.colab" in sys.modules:` and mounts Google Drive.
   The UI uses only core ipywidgets supported by both ipywidgets 7.7 and 8; it does not force an
   ipywidgets upgrade/restart or enable Colab's custom-widget manager. Locally the same notebook
   uses the Jupyter kernel and normal local paths. No shell or line magics are used.
3. A downloaded/Colab notebook installs one immutable preprocessing commit, recorded as
   `RELEASE_REF`, rather than moving `main`. A nearby source checkout is preferred for local
   development, but only when it is exactly the `RELEASE_REF` commit with a clean tree; the setup
   shows its commit and tree state, and `DEVELOPMENT_OVERRIDE = True` is the explicit, printed
   way to use another commit or local edits. A pre-existing remote installation is reused only when its package version
   matches the notebook.
4. `current_version` and `notebook_name` are the variables LabConstrictor reads;
   [`notebooks/notebook_latest_versions.yaml`](../../notebooks/notebook_latest_versions.yaml) tracks
   the published notebook version. The setup output also reports preprocessing, normalisation
   and ipywidgets versions and the selected source.
5. On Colab the setup installs the `notebook` and `zarr` extras; locally it installs the
   `notebook` extra when needed. The scientific processing remains in the package:
   the widget app ultimately calls the same `run_experiment()` pipeline as the CLI.
6. Notebook/bootstrap changes must be smoke-tested in both a fresh Google Colab runtime and
   JupyterLab/LabConstrictor before their release candidate is tagged; see
   [docs/developer/colab-release-check.md](../developer/colab-release-check.md).

From a terminal, follow the CLI example in [Register your dataset](../usage.md#your-first-analysis); every command and option is in the [command-line reference](user_guide.md#reference-e-the-command-line-in-detail).

## Upgrading

**Upgrading:** there is no backward compatibility before the first pipeline release (Spec
ADR 0002 AR10). Every run needs a published experiment description, and a run written before
v0.5.1 is refused until it is run again; since v0.5.2 so is a run of v0.5.1 (run manifest
version 4, before the histogram table's schema version 5), and a folder of copies made by
v0.5.1 (conversion record version 3): convert the originals again into a new folder. Nothing is
converted. Since v0.6.0 (Spec ADR 0005) a mask declared `binary` must hold, in each file, only
0 and one other value, as integers or booleans: a file that passed before with two positive
values, or as floats, is refused at the mask step; redeclare the mask `instances` or
`parent_labels`, or fix the file, and run the mask step again. The other tools read resolver
contract version 3 and an objects use with `RunInputs.read_objects`. See the
[CHANGELOG](../../CHANGELOG.md).
