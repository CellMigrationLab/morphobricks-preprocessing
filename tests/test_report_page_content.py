"""The report page's descriptive content (review of PR #656, section 3).

What these tests hold: "The data" counts calibration only when X and Y are both recorded and
shows the sizes, their sources and the dimensions; "Channel identity" shows each acquisition's
channels; "Biological repeats" shows each repeat's pooled percentiles and curves, from the run's
own functions; "Conditions" shows one point per biological repeat; and the curves stay within
the point budget, shifted repeats first.
"""

from __future__ import annotations

import html
import itertools
import json
import re
import time
from pathlib import Path

import pytest

from morphobricks_preprocessing.discovery_report import REPORT_HTML_FILENAME
from morphobricks_preprocessing.intensity import repeat_distributions
from morphobricks_preprocessing.manifest import read_manifest
from morphobricks_preprocessing.report import group_summaries
from morphobricks_preprocessing.report_page_data import calibrated
from morphobricks_preprocessing.report_page_groups import CURVE_POINTS, repeat_groups
from morphobricks_preprocessing.report_page_plots import CURVE_LEAST, MAX_POINTS, curves_figure
from morphobricks_preprocessing.run_inputs import RunInputs
from morphobricks_preprocessing.testing import make_clean_run


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    return make_clean_run(tmp_path_factory.mktemp("content"), axes="CYX", shape=(2, 32, 32))


def _page(out: Path) -> str:
    return (out / REPORT_HTML_FILENAME).read_text(encoding="utf-8")


def _figures(page: str) -> list[dict]:
    island = page.split('<script type="application/json" id="figure-data">', 1)[1]
    return json.loads(html.unescape(island.split("</script>", 1)[0]))["figures"]


def test_the_data_shows_sizes_sources_dimensions_and_acquisitions(run):
    page = _page(run.output)
    assert "<th>height × width (pixels)</th><th>pixel size X</th>" in page
    for heading in ("How the images are stored", "Channels of the files, in stored order"):
        assert f"<h3>{heading}</h3>" in page
    assert "Pixel size of X and Y recorded" in page


def test_calibration_is_counted_only_when_x_and_y_are_both_recorded(run):
    files = read_manifest(run.output / "run_manifest.json").files
    assert calibrated(files) == len(files)
    entry = files[0]
    only_x = tuple(s for s in entry.pixel_sizes if s.role != "Y")
    assert len(only_x) < len(entry.pixel_sizes)
    half = type(entry)(**{**entry.__dict__, "pixel_sizes": only_x})
    assert calibrated([half, *files[1:]]) == len(files) - 1


def test_the_pooled_values_are_the_runs_own_functions(run):
    records = RunInputs.open(run.output).histograms()
    groups = repeat_groups(records)
    assert groups.note == ""
    assert groups.summaries == tuple(group_summaries(records, "biological_repeat", (1.0, 99.8)))
    for channel, curves in groups.curves.items():
        expected = repeat_distributions(records, channel)
        assert [(c.condition, c.repeat) for c in curves] == [
            (condition, repeat) for condition, found in expected.items() for repeat in found
        ]
        for curve in curves:
            assert 0 < len(curve.x) <= CURVE_POINTS
            assert list(curve.x) == sorted(curve.x)
            assert all(0.0 <= y <= 1.0 for y in curve.y)


def test_the_repeats_and_conditions_have_their_pooled_figures(run):
    page = _page(run.output)
    assert "<h3>All pixels of each repeat together</h3>" in page
    assert "<summary>Brightness of each repeat, by condition</summary>" in page
    figures = {f["id"]: f for f in _figures(page)}
    curves = [f for f in figures.values() if f.get("kind") == "curves"]
    assert curves and all(c["curves"] for c in curves)
    overview = [f for i, f in figures.items() if i.startswith("conditions-")]
    assert overview
    for figure in overview:
        # One point per biological repeat: make_clean_run has one repeat per condition.
        assert len(figure["points"]["x"]) == len(figure["conditions"])


def test_a_channel_in_only_some_planes_of_a_repeat_is_not_pooled(run):
    records = list(RunInputs.open(run.output).histograms())
    first = records[0]
    fields = {**first.__dict__, "channels": first.channels[:1]}
    partial = type(first)(**{**fields, "histograms": first.histograms[:1]})
    groups = repeat_groups([partial, *records[1:]])
    assert groups.summaries == ()
    assert "No pooled values for this repeat" in groups.note


def _curve(i: int, n: int, marked: bool = False):
    x = tuple(float(v) for v in range(n))
    return ("ctrl" if i % 2 else "drug", f"rep{i}", x, tuple(v / n for v in x), marked)


@pytest.mark.parametrize(("count", "cap"), [(3, 4000), (60, 4000), (400, 4000), (10, 50), (5, 0)])
def test_curves_never_draw_more_points_than_their_budget(count, cap):
    curves = [_curve(i, CURVE_POINTS, marked=(i == count - 1)) for i in range(count)]
    spec, points, drawn = curves_figure("c", "intensity", curves, cap)
    assert points <= min(cap, MAX_POINTS)
    assert points == sum(len(c["x"]) for c in spec["curves"])
    assert drawn == len(spec["curves"])
    for curve in spec["curves"]:
        assert len(curve["x"]) >= min(CURVE_LEAST, CURVE_POINTS)
    if drawn:
        assert any(c["dash"] for c in spec["curves"]), "a shifted repeat is kept first"


def test_planes_read_in_blocks_are_drawn_as_squares_and_counted():
    from morphobricks_preprocessing.report_page_measures import _qc_table
    from morphobricks_preprocessing.report_page_plots import Cluster, Point, strip_figure

    points = (Point(1.0, 0), Point(2.0, 1, in_blocks=True))
    clusters = [Cluster("ctrl", "rep1", points)]
    spec, _, _ = strip_figure("q", "metric", clusters, 100)
    assert spec["points"]["block"] == [False, True]
    table = _qc_table(clusters)
    assert "read in blocks" in table
    assert ">1<" in table  # one of the two planes was read in blocks


@pytest.mark.parametrize(
    ("message", "shown"),
    [
        (
            "cannot read /home/Ada Test/my data/img 1.tif: truncated",
            "cannot read <path>: truncated",
        ),
        ("No such file: '/home/Ada Test/a b.tif'", "No such file: '<path>'"),
        ('denied: "/home/O\'Test/my x/a.tif" (13)', 'denied: "<path>" (13)'),
        ("/home/Ada Test cannot be opened. Try again", "<path> cannot be opened. Try again"),
        ("/home/Ada Test/my.folder v2 final, skipped", "<path>, skipped"),
        ("C:\\Users\\Ada Test\\my img.tif is damaged", "<path> is damaged"),
        ("\\\\server\\my share\\Ada Test\\a.tif: damaged", "<path>: damaged"),
        ("file:///home/Ada Test/a.tif is damaged", "<path> is damaged"),
        ("'/a b/c d' and '/e f/g h'", "'<path>' and '<path>'"),
        ("50 / 60 planes, and 3/4", "50 / 60 planes, and 3/4"),
        (
            "The file /data/set.tif is damaged. Images c/r1/a.tif and c/r2/b.tif differ by 12 %",
            "The file <path> is damaged. Images c/r1/a.tif and c/r2/b.tif differ by 12 %",
        ),
        (
            "/mnt/raw/a.tif: mean intensity 12.5 in c/r1/a.tif",
            "<path>: mean intensity 12.5 in c/r1/a.tif",
        ),
        (
            "c/r2 -> /mnt/Ada Test/r2; c/r3 -> /mnt/Ada Test/r3; c/r4 -> /mnt/Ada Test/r4",
            "c/r2 -> <path>; c/r3 -> <path>; c/r4 -> <path>",
        ),
        ("/mnt/my raw/a.tif and c/r1/b.tif differ", "<path> and c/r1/b.tif differ"),
        ("/mnt/my raw has 0.5 um/px in c/r1", "<path> has 0.5 um/px in c/r1"),
        ("C:\\my raw\\a.tif: 0.5 um/px, 1/2 of c/r1", "<path>: 0.5 um/px, 1/2 of c/r1"),
        ("\\\\srv\\my raw\\r1 is linked. See c/r1", "<path> is linked. See c/r1"),
        ("/data/my set.zarr/0/1 is damaged in c/r1", "<path> is damaged in c/r1"),
        ("'/home/Dr. Ada/a.tif' is damaged", "'<path>' is damaged"),
        ("/home/Dr. Ada/a.tif: damaged", "<path>. Ada/a.tif: damaged"),  # the known price
    ],
)
def test_a_path_with_spaces_is_hidden_whole_and_nothing_else(message, shown):
    """The text up to the last slash of the whole message was hidden with the path."""
    from morphobricks_preprocessing.report_page_model import scrub

    assert scrub(message, ("/lab/exp",)) == shown


PATHS = [
    "/lab/exp2",
    "/lab/Ada Test/my data",
    "/lab/my raw/a b.tif",
    "C:\\Users\\Ada Test\\my data",
    "\\\\srv\\my share\\r 1",
]
SENTENCES = [  # the messages of this package that go on after a path
    "1 source image changed or went missing in {} after these named-axis copies were made.",
    "The projected copies in {} were made. Run again",
    "2 images in {} differ from the copies this conversion would write: c/r1/a.tif",
    "{} already holds exactly this description. Nothing was written",
    "{} already exists and is not an empty folder.",
    "{} holds named-axis copies of another experiment (c/r1). Nothing was overwritten.",
    "{} cannot be read ([Errno 13] denied), so c/r1 is not checked",
    "{} could not be copied (disk full). The copies c/r1 were removed",
    "{} (the same file as c/r1/a.tif)",
    "{} can be read within the memory limit of 2 GiB, c/r1",
    "{} changed while it was read; nothing is written.",
    "{} contains no image data. See c/r1",
    "{} does not lie where it was planned",
    "{} has no published experiment description (morphobricks.toml): describe c/r1",
    "{} line 12 is not JSON in c/r1",
    "{} must hold a table at the top level",
    "{} names the files c/r1/a.tif",
    "{} needs about 2 GiB of c/r1",
    "{} reaches the folder c/r1",
    "{} recorded no content hashes (the run had verify_content off)",
    "{} records that very file as one of the new results.",
    "{} remains in place. See c/r1",
    "{} given as masks_root= cannot be listed (denied)",
    "in {} may name the files still in {}). Nothing was moved",
    "names the files in {}, move them into the output folder yourself, else delete {}, and run",
    "then delete the folder {} yourself and run again.",
    "{} while it was opened. Run again once it has finished.",
    "check {} before retrying. See c/r1",
    "The weights file {} could not be copied to {} for loading (OSError: c/r1)",
    "restored from {} to {} after the caller failed (denied); {} holds the new mask",
    "Move {} to {} by hand.",
    "Use {} as the input folder for your next analysis of c/r1.",
    "declare-masks --output {} --masks {} --type c/r1",
    "names a -> {}; b -> {}",
]


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("sentence", SENTENCES)
def test_the_sentence_after_a_path_stays(path, sentence):
    from morphobricks_preprocessing.report_page_model import scrub

    assert scrub(sentence.replace("{}", path), ("/lab/exp",)) == sentence.replace("{}", "<path>")


def test_the_real_message_of_changed_sources_stays():
    from morphobricks_preprocessing.conversion_record import _source_issue
    from morphobricks_preprocessing.report_page_model import scrub

    for root in PATHS:
        (issue,) = _source_issue(["c/r1/a.tif"], root)
        shown = scrub(issue.message, ("/lab/exp",))
        assert shown == issue.message.replace(root, "<path>")


FORMER = re.compile(  # how a path was hidden before names with spaces were
    r"(?<![\w.<>:/\\-])(?:/(?:[^\s/<>\"'`]+/)+[^\s/<>\"'`,;:)]*"
    r"|[A-Za-z]:[\\/](?:[^\s\\/<>\"'`]+[\\/])*[^\s\\/<>\"'`,;:)]*"
    r"|\\\\[^\s\\<>\"'`]+(?:\\[^\s\\<>\"'`,;:)]*)+)"
)


@pytest.mark.parametrize("start", ["/home/", "C:\\Users\\", "D:/", "\\\\srv\\share\\"])
@pytest.mark.parametrize("quote", ["", "'", '"'])
def test_no_part_of_a_path_is_shown_that_was_hidden_before(start, quote):
    from morphobricks_preprocessing.report_page_model import scrub

    names = ["Ada", "Ada Test", "Dr. Ada", "Ada, Test", "Ada is here", "Ada.tif x", "A; B", "A-b.c"]
    slash = "/" if "/" in start else "\\"
    for one, two in itertools.product(names, names):
        for end in ("", ".tif", "/a b.tif", ".zarr/0"):
            for after in ("", ": damaged", " cannot be read", ", c/r1", ". Then c/r1", ") x"):
                path = f"{start}{one}{slash}{two}{end.replace('/', slash)}"
                message = f"in {quote}{path}{quote}{after}"
                now, before = scrub(message, ()), FORMER.sub("<path>", message)
                shown, was = (re.sub(r"<path>|\W", "", text) for text in (now, before))
                assert len(shown) <= len(was), (message, now, before)
                assert now.endswith(after), (message, now)


def test_hiding_paths_takes_no_longer_for_a_long_line():
    from morphobricks_preprocessing.report_page_model import scrub

    lines = [
        "/a b" * 20_000,
        "/a/" + "b " * 40_000,
        "'/a/b " * 10_000,
        "/" * 50_000,
        "a/b " * 20_000,
    ]
    start = time.perf_counter()
    for line in lines:
        scrub(line, ("/lab/exp",))
    assert time.perf_counter() - start < 5


@pytest.mark.parametrize("message", ["cannot read /home/Ada Test/my data/img 1.tif"])
def test_a_path_that_ends_the_message_is_hidden_whole(message):
    from morphobricks_preprocessing.report_page_model import scrub

    assert scrub(message, ()) == "cannot read <path>"


@pytest.mark.parametrize(
    "message",
    [
        "cannot read /home/maya/elsewhere/x.tif: truncated",
        "cannot read C:\\Users\\maya\\elsewhere\\x.tif: truncated",
        "cannot read D:/elsewhere/x.tif: truncated",
        "cannot read \\\\server\\share\\x.tif: truncated",
    ],
)
def test_an_absolute_path_outside_the_known_folders_is_never_shown(message):
    from morphobricks_preprocessing.report_page_model import scrub

    out = scrub(message, ("/lab/exp",))
    assert "maya" not in out and "elsewhere" not in out and "server" not in out
    assert out == "cannot read <path>: truncated"


@pytest.mark.parametrize(
    "text",
    ["ctrl/rep1/a.tif", "1/2 of the planes", "and/or", "µm/px", "see https://example.org/a/b"],
)
def test_relative_paths_ratios_and_links_are_left_alone(text):
    from morphobricks_preprocessing.report_page_model import scrub

    assert scrub(text, ("/lab/exp",)) == text


def test_a_failure_message_naming_another_folder_leaks_no_path(monkeypatch, tmp_path):
    from morphobricks_preprocessing.run import report_step

    def broken(*args, **kwargs):
        raise OSError("cannot open /home/maya/private/other.tif")

    monkeypatch.setattr(report_step, "render_report", broken)
    clean = make_clean_run(tmp_path, axes="CYX", shape=(2, 32, 32))
    page = _page(clean.output)
    assert "could not be built" in page
    assert "/home/maya" not in page and "private" not in page
    assert "&lt;path&gt;" in page
