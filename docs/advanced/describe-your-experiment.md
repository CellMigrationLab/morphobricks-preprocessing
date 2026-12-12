# Describe your experiment

Before MorphoBricks compares conditions, it needs to know what your folders mean: which
condition, biological repeat and technical repeat each image belongs to, which preparations were
matched, whether each repeat was prepared and imaged comparably, and what every channel shows.
These scientific declarations are stored in the experiment description (`morphobricks.toml` in
the output folder). [Register your dataset](../usage.md#your-first-analysis) states them in
*fast mode*: one channel list for every image, with the proposed IDs accepted. Use this page when
your experiment does not fit fast mode. You decide every answer here; nothing is filled in for
you.

## When you need this

| Your situation | What to state | Routes |
|---|---|---|
| A folder name is not a valid ID, or you want another ID | Explicit identities | Python, command line, notebook |
| Two differently named folders come from one preparation | Explicit pairing | Python, notebook |
| Comparability differs between biological repeats | Per-repeat confirmation | Python, notebook |
| Acquisitions store different channels or orders | Strict (per-acquisition) answers | Python, notebook |
| The description is already published and the folders changed | [Changing a published description](python.md#changing-a-published-description) | Python, notebook |

The command line publishes fast mode only. The notebook covers every case in its steps 3, 5
and 6 ([user guide](user_guide.md#8-step-5-design)).

## What you need

- An organised experiment folder ([Organise your data](../organise-your-data.md)).
- The scan of it, `scan = mp.scan_dataset("my_experiment")`: `scan.draft` holds the proposed
  IDs, `scan.draft.unit_rows()` the acquisitions (condition, biological repeat, technical
  repeat) and `scan.open_questions` what you must answer.
- For strict answers and pairing, the axis roles you confirm (`mp.AxisMapping`), because each
  acquisition's channel count is read through them.

## What changes

Fast mode states everything at once with `FastStatements`. The cases below state more with
`workflow.DraftAnswers`, the same answers the notebook saves: one answer per condition,
biological repeat, technical repeat, acquisition ("unit") and channel. Discovering, describing,
publishing, validating and preprocessing are unchanged: `describe_dataset` previews the answers
and `register_dataset` publishes them through the same single writer, only when nothing is
missing.

Nothing is filled in for you: an answer you leave out is reported as a blocker, never assumed.

## Explicit identities

The folder name is proposed as each ID. Accept the proposals (`accept_ids=True`, `--accept-ids`)
only after reviewing `scan.draft`. Give your own ID for a folder whose name cannot serve as one
(`control` and `files` are reserved words) or that you want to call otherwise:
`ids={"control": "ctrl"}`, `--id control=ctrl`. A name used at two folder levels takes
`condition:`, `repeat:` or `technical:` (`--id repeat:day_1=rep1`). An ID never changes once
published; folders are never renamed.

## Explicit pairing

Folders with the same biological-repeat name under different conditions are one repeat group.
When one preparation was filed under different names (the treated sample imaged a day later,
say), pair the folders explicitly instead of renaming them: `pairing` maps
`(condition folder, repeat folder)` to the repeat the folder belongs to. The repeat answers are
then keyed by the paired labels. A group holds at most one folder per condition
(`repeat_group_conflict`). Pair folders only when they truly come from one matched preparation.

## Comparability

Pairing and comparability are separate statements. Pairing says which folders come from one
biological preparation. Comparability says that sample preparation and imaging are sufficiently
comparable for the intended quantitative analysis, accounting for the experimental intervention.
Consider staining, microscope and acquisition settings, and whether uncontrolled differences
would compromise the comparison. Paired samples are not automatically comparable, and unpaired
samples can be.

`comparable=True` (`--comparable`) states that, in every biological repeat, the samples of the
different conditions were prepared and imaged comparably, and records the day you said so
(`confirmed_on`). With `DraftAnswers`, each `RepeatAnswer(id, confirmed_on)` states it for one
repeat; a repeat without a date is not confirmed and blocks publication
(`repeat_not_confirmed`). Do not confirm a repeat to get past the question: an unconfirmed
design is a design to review.

## Different channel layouts (strict answers)

When acquisitions differ (another order, an extra channel), answer each acquisition with a
`UnitAnswer` listing its channel IDs by C position, and give each channel ID a `ChannelAnswer`
with the header names you confirm for it. A missing channel stays missing: a later tool asking
for it is refused for the acquisitions that lack it, never given zeros. In fast mode, an image
whose header contradicts the shared list stops publication and lists every such image
(`R_FAST_LAYOUT_CONTRADICTION`).

## Expected output

`morphobricks.toml` and the `experiment_design.csv` derived from it, in the output folder: one
row per biological-repeat folder of each condition, with its `repeat_group` (the pairing), its
control and its confirmation date. `describe_dataset(...).ready` is True and
`register_dataset(...).published` is True.

## Quality checks and limitations

- Read `experiment_design.csv` after publishing: every `repeat_group` must be a real matched
  preparation.
- A published description is never overwritten by fast-mode statements; change it as in
  [changing a published description](python.md#changing-a-published-description).
- A folder holding the notebook's saved answers (`morphobricks.draft.json`) is refused
  (`workflow.DraftExists`): finish them in the notebook, or remove that file deliberately.
- Every refusal code is in the [user guide, Reference G](user_guide.md#reference-g-every-message-code).

## Complete examples

### Explicit identities in fast mode

The experiment of the first analysis, with the control folder named `control` (a reserved word):

```text
ids_experiment/
    control/
        repeat_01/
            field_01.tif
            field_02.tif
    treated/
        repeat_01/
            field_01.tif
            field_02.tif
```

<details>
<summary><strong>Python — Give explicit identities</strong></summary>

<!-- example: explicit-ids -->
```python
import morphobricks_preprocessing as mp

scan = mp.scan_dataset("ids_experiment")
print(scan.draft.conditions)  # control has no valid proposed ID
statements = mp.FastStatements(
    channels=["DNA", "ACTIN"],
    image_type="channels",
    ids={"control": "ctrl"},  # your ID for the folder "control"
    accept_ids=True,  # the other proposals, after reviewing them
    comparable=True,  # only if each biological repeat was prepared and imaged comparably
    confirmed_on="2026-12-04",
)
registered = mp.register_dataset(scan, statements)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
print(list(mp.scan_dataset("ids_experiment").description.conditions))  # ['ctrl', 'treated']
```

</details>

<details>
<summary><strong>CLI — Give explicit identities</strong></summary>

<!-- example: explicit-ids-cli -->
```bash
morphobricks-preprocessing describe ids_experiment
morphobricks-preprocessing describe ids_experiment --channels DNA,ACTIN --image-type channels --id control=ctrl --accept-ids --comparable --confirmed-on 2026-12-04 --publish
```

</details>

### Explicit pairing

The treated sample of the first preparation was imaged a day later and filed as `day_2`:

```text
paired_later/
    ctrl/
        day_1/
            field_01.tif
        day_3/
            field_01.tif
    treated/
        day_2/
            field_01.tif
        day_3/
            field_01.tif
```

There is no command-line route for pairing; use Python or the notebook (step 5, **Edit names
or pairing**).

<details>
<summary><strong>Python — Pair differently named repeats</strong></summary>

<!-- example: explicit-pairing -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

scan = mp.scan_dataset("paired_later")
answers = wf.DraftAnswers(
    "absent",  # no published description yet
    wf.SPEC_COMMIT,
    conditions={  # treated is compared against ctrl; ctrl against nothing ("")
        "ctrl": wf.ConditionAnswer("ctrl", reference=""),
        "treated": wf.ConditionAnswer("treated", reference="ctrl"),
    },
    technical_repeats={k: s.proposed for k, s in scan.draft.technical_repeats.items()},
    pairing={("treated", "day_2"): "day_1"},  # treated/day_2 is the treated half of day_1
    repeats={  # keyed by the paired labels; the date is your comparability statement
        "day_1": wf.RepeatAnswer("day_1", "2026-12-04"),
        "day_3": wf.RepeatAnswer("day_3", "2026-12-04"),
    },
    channel_layout=wf.LayoutAnswer(("DNA", "ACTIN"), "channels", "2026-12-04"),
    channels={
        "DNA": wf.ChannelAnswer(header_names=("DAPI",)),
        "ACTIN": wf.ChannelAnswer(header_names=("Actin",)),
    },
)
axes = mp.AxisMapping("CYX", ("C", "Y", "X"))  # your confirmation of the roles
preview = mp.describe_dataset(scan, answers, axes=axes)
if not preview.ready:
    raise SystemExit(f"Not ready: {preview.blockers} {preview.issues}")
registered = mp.register_dataset(scan, answers, axes=axes)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
print((registered.path.parent / "experiment_design.csv").read_text())  # day_2 in group day_1
```

</details>

### Different channel layouts

Control images store DAPI then actin; treated images store actin, DAPI and fibronectin:

```text
layouts/
    ctrl/                       C0 = DAPI, C1 = Actin
        repeat_01/
            field_01.tif
            field_02.tif
    treated/                    C0 = Actin, C1 = DAPI, C2 = FN
        repeat_01/
            field_01.tif
            field_02.tif
```

There is no command-line route for strict answers; use Python or the notebook (step 3).

<details>
<summary><strong>Python — Describe different channel layouts</strong></summary>

<!-- example: strict-layouts -->
```python
import morphobricks_preprocessing as mp
from morphobricks_preprocessing import workflow as wf

scan = mp.scan_dataset("layouts")
per_condition = {"ctrl": ("DNA", "ACTIN"), "treated": ("ACTIN", "DNA", "FN")}
answers = wf.DraftAnswers(
    "absent",  # no published description yet
    wf.SPEC_COMMIT,
    conditions={  # treated is compared against ctrl; ctrl against nothing ("")
        "ctrl": wf.ConditionAnswer("ctrl", reference=""),
        "treated": wf.ConditionAnswer("treated", reference="ctrl"),
    },
    technical_repeats={k: s.proposed for k, s in scan.draft.technical_repeats.items()},
    repeats={
        k: wf.RepeatAnswer(r.id.proposed, "2026-12-04") for k, r in scan.draft.repeats.items()
    },
    units={
        (row.condition, row.biological_repeat, row.technical_repeat): wf.UnitAnswer(
            per_condition[row.condition], "channels"
        )
        for row in scan.draft.unit_rows()
    },
    channels={
        "DNA": wf.ChannelAnswer(header_names=("DAPI",)),
        "ACTIN": wf.ChannelAnswer(header_names=("Actin",)),
        "FN": wf.ChannelAnswer(header_names=("FN",)),
    },
)
axes = mp.AxisMapping("CYX", ("C", "Y", "X"))  # your confirmation of the roles
preview = mp.describe_dataset(scan, answers, axes=axes)
print(preview.ready, preview.blockers, [i.code for i in preview.issues])
if not preview.ready:
    raise SystemExit(f"Not ready: {preview.blockers} {preview.issues}")
registered = mp.register_dataset(scan, answers, axes=axes)
if not registered.published:
    raise SystemExit(f"Not published: {registered.blockers} {registered.issues}")
plan = mp.plan_preprocessing("layouts", axes=axes)
if not plan.ready:
    raise SystemExit("; ".join(plan.problems))
result = mp.preprocess_dataset(plan)
if not result.written:
    raise SystemExit(f"Not written: {[issue.code for issue in result.issues]}")
```

</details>

A later tool asking for `FN` is refused for `ctrl`, and one asking for `DNA` reads C0 in `ctrl`
and C1 in `treated`. Without `axes`, `preview.suggested_axes` shows the roles the headers
suggest, for you to review.
