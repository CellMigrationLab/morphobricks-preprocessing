# Installation in detail

[Register your dataset](../usage.md#installation) shows the plain tagged install. This page adds the
optional extras, the development install and how the notebooks set themselves up. Cellpose and
PyTorch are not dependencies of the package: the Cellpose notebooks install them when you ask
([Masks: Cellpose](masks.md#cellpose)).

You need Python 3.11 or newer, Git and an internet connection. We recommend installing into a
new Python virtual environment. JupyterLab is not required for command-line use.

```bash
python -m pip install "morphobricks-preprocessing @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.11.3"
```


For OME-Zarr images or the H&E tissue mask, install the extras too:

```bash
python -m pip install "morphobricks-preprocessing[zarr,he-mask] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.11.3"
```

For development, from a clone:

```bash
pip install -e ".[dev]"
```

The optional `notebook` extra installs the widget dependencies for the notebook
(`python -m pip install "morphobricks-preprocessing[notebook] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.11.3"`).
The notebook's first code cell (**1. Install**) can set this up automatically: it uses a nearby
checkout or an installed package only when it is the pinned `RELEASE_REF` commit (never by version alone),
and installs missing requirements into the active kernel. A standalone
download installs from GitHub if needed (internet access and Git required).

The optional `he-mask` extra installs scikit-image (through `morphobricks-normalization[histology]`)
for the opt-in H&E tissue mask (`tissue-mask`, `RunInputs.he_tissue_mask`; rule `he_tissue_v3`
by default, provisional); without it, nothing of that helper is imported. `he_tissue_mask_array(rgb)` computes
the same mask on a `uint8` `(Y, X, 3)` array with no run and writes nothing (no lineage; for runs,
use `tissue-mask`); see [Masks: H&E tissue masks](masks.md#he-tissue-masks) and
[contract §15.4](contract.md#154-the-he-tissue-mask-of-an-array-with-no-run).

From a terminal, follow the CLI example in [Register your dataset](../usage.md#your-first-analysis); every command and option is in the [command-line reference](cli.md).

## The notebook

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/CellMigrationLab/morphobricks-preprocessing/blob/main/notebooks/MorphoBricks_Preprocessing.ipynb)

Download [`notebooks/MorphoBricks_Preprocessing.ipynb`](../../notebooks/MorphoBricks_Preprocessing.ipynb)
(or the combined notebook with Cellpose), open it in JupyterLab or Google Colab and run its three
code cells in order: **1. Install**, **2. Mount Google Drive** and **3. Run preprocessing**. The
[notebook guide](user_guide.md#3-notebook-cells-1-to-3-install-drive-open-the-app) explains each
cell and what to do when one stops.

### Where cell 1 installs from

Cell 1 chooses one source:

1. **Nearby checkout:** when the kernel is running in this repository or one of its subfolders,
   use that checkout's source code. The checkout must be the commit the notebook pins
   (`RELEASE_REF`) with no uncommitted changes, and setup prints its commit and tree state. Any
   other commit or edited tree is refused; developers set `DEVELOPMENT_OVERRIDE = True` at the
   top of cell 1 to use it, and the printed header then says so. An editable install
   (`pip install -e`) of a checkout elsewhere follows the same rule: used when it is the clean
   `RELEASE_REF` commit, otherwise refused (never replaced, since a developer set it up).
   `DEVELOPMENT_OVERRIDE` covers local checkouts only: an installed package of another commit
   is still replaced.
2. **Matching installed package:** otherwise, reuse an installed preprocessing package only
   when pip recorded (its `direct_url.json`, PEP 610) that it installed `RELEASE_REF` from the
   notebook's GitHub repository. The version number alone is never enough: the same version
   built from another commit, another repository or no record is replaced by `RELEASE_REF`
   (#371). pip would keep such a package (same version), so cell 1 reinstalls the package
   alone at `RELEASE_REF` (`--force-reinstall --no-deps`) before installing what is missing.
3. **Pinned GitHub source:** otherwise install the notebook's immutable `RELEASE_REF`, never
   moving `main`.

Missing notebook dependencies are installed into the same Python environment as the kernel.
A local checkout is installed in editable mode when it needs dependencies. Setup prints the
preprocessing version and commit, the normalization and ipywidgets versions, the notebook
version and the selected source; after an installation it reads the commit again and stops if
pip did not install `RELEASE_REF`, naming the `pip install --force-reinstall --no-deps` command
that replaces it (a restart would not help there). Installation needs internet access, and the GitHub option needs Git. If another copy
of the package is already loaded, restart the kernel before switching source checkouts. When
pip replaces a preprocessing the kernel had already imported, cell 1 stops and asks for a
restart (the loaded module stays the old copy until then); run it again after the restart: it
installs nothing more. The Cellpose notebook's cell 1 does the same. Both also stop when the
package the kernel imports is not the copy pip installed (for example when the working folder
is a checkout's `src` folder): pip's record would then name a commit that is not the code
running.

To install everything manually instead, run these commands in the environment used by
your notebook kernel:

```bash
python -m pip install "morphobricks-preprocessing[notebook] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.11.3"
python -m pip install jupyterlab
```

To read OME-Zarr images, install the `zarr` extra too:
`python -m pip install "morphobricks-preprocessing[notebook,zarr] @ git+https://github.com/CellMigrationLab/morphobricks-preprocessing.git@v0.11.3"`.

Start JupyterLab with `jupyter lab` and open the notebook. **Browse…** opens your computer's
folder dialog; where no dialog can open (Google Colab, a remote server), it says so and you
paste the path instead.

## Google Colab

Open the notebook in Google Colab (**File › Open notebook › GitHub**, or upload the file) and
run the notebook's three code cells in order (the combined notebook's cells 1 to 3 are the same). On Colab:

- cell 1 installs the notebook's pinned preprocessing revision, with its notebook
  dependencies and the `zarr` extra when needed;
- cell 2 connects your Google Drive: allow access in the window that opens. Your Drive is then
  the folder `/content/drive/MyDrive`. Without it cell 3 still opens the app, after one line
  saying that only the files of the Colab runtime are visible and that they are deleted when the
  runtime stops: keep the data and the output on Drive;
- uses Colab's native core ipywidgets support. The notebook accepts ipywidgets 7.7 or 8 and
  does not force a widget upgrade, runtime restart or custom-widget manager.

**Where to keep the data.** A Colab runtime is a temporary computer: everything on it except
Google Drive is wiped when it disconnects (after some idle time, or after several hours).

- Put the experiment folder on Google Drive and paste its path in step 1, for example
  `/content/drive/MyDrive/experiment_2026_10`. **Browse…** cannot open a dialog on Colab: open
  the **Files** panel in the left bar, right-click the folder, choose **Copy path** and paste.
- Keep the output folder on Google Drive too, outside the experiment folder. The default,
  next to the experiment folder, is right when the experiment is on Drive.
- Keep both there for every session. The output records where the images were read (their
  full path) and each image's size and modification time; a later run reuses the rows only
  when the images are read from the same place, and not after an upgrade. Do not copy the experiment to the runtime's
  own disk to read it faster: the copy is lost when the runtime disconnects, and reading it
  from another place recomputes every row.

**Limits of Google Drive** (the run behaves the same; these are things to know):

- **One session per output folder.** On Google Drive the lock cannot guard an output folder
  across machines or sessions. It only stops a second run in the same Colab runtime. Google
  Drive copies files between computers with a delay, so a run started at the same time from
  another Colab session, or from a computer that syncs the same Drive folder, is not
  stopped. Use one session at a time per output folder on Drive.
- **A lock left by a disconnected runtime.** If the runtime disconnects during a check or a
  run, its lock stays in the output folder and the next check shows **The output folder is
  locked**, naming the run that holds it (computer, process ID, start time). When you are
  sure no other session uses the folder, press **Remove the lock of a stopped run**, then
  check the folder again. The button never removes the lock of a process still running on
  the same computer; outside the notebook, `morphobricks_preprocessing.run.lock.remove_stale_lock(output_folder)` or
  `--remove-stale-lock` do the same.

- **Unchanged images read again.** An image counts as unchanged when its size and
  modification time are the same as at the last run. If Google Drive reports a file's
  time differently later (for example after the file was synced again from another
  computer), the image is read again. That costs time but never reuses wrong rows. The
  other way round is not seen: a file rewritten with the same size and its modification
  time set back (by a tool that restores times) counts as unchanged, and its earlier rows
  are kept. Every run therefore compares each image's SHA-256 too (**Verify each image's
  content**, ticked by default; CLI `--verify-content`). This reads each file whole: twice
  for every image, besides reading the pixels of one the run computes. Untick it (CLI `--no-verify-content`) to compare size and time only; the manifest then
  records `verify_content: false`. An output folder keeps the choice of its earlier run.

## For notebook maintainers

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
   way to use another commit or local edits. An installed package is reused only when pip recorded
   that it is the `RELEASE_REF` commit ([above](#where-cell-1-installs-from)).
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

## Upgrading

**Upgrading:** there is no backward compatibility before the first pipeline release (Spec
ADR 0002 AR10). Every run needs a published experiment description, and a run written before
v0.5.1 is refused until it is run again; since v0.5.2 so is a run of v0.5.1 (run manifest
version 4, before the histogram table's schema version 5), since v0.12 a run of v0.5.2 to v0.9
(run manifest version 5), and a folder of copies made by
v0.5.1 (conversion record version 3): convert the originals again into a new folder. Nothing is
converted. Since v0.6.0 (Spec ADR 0005) a mask declared `binary` must hold, in each file, only
0 and one other value, as integers or booleans: a file that passed before with two positive
values, or as floats, is refused at the mask step; redeclare the mask `instances` or
`parent_labels`, or fix the file, and run the mask step again. The other tools read resolver
contract version 3 (version 5 after v0.10) and an objects use with `RunInputs.read_objects`. See the
[CHANGELOG](../../CHANGELOG.md).
