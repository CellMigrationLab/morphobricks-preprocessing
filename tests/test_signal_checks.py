"""The checks on the part of an image that holds the signal: known answers."""

import json
from dataclasses import replace

import numpy as np
import pytest
import tifffile
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_normalization.records import PlaneRecord

from described_tree import run_described
from morphobricks_preprocessing.axes import prefill_mapping
from morphobricks_preprocessing.he_tissue_rule import plane_white, rule_record
from morphobricks_preprocessing.he_tissue_share import GLASS_OD, tissue_share
from morphobricks_preprocessing.image_qc import histogram_metrics
from morphobricks_preprocessing.image_qc_table import QcRow
from morphobricks_preprocessing.intensity import (
    CHECK_TITLES,
    IMAGE_CODES,
    INTENSITY_CODES,
    check_intensities,
)
from morphobricks_preprocessing.report_page_repeats import measures_note
from morphobricks_preprocessing.report_page_source import recorded_page_inputs
from morphobricks_preprocessing.signal_checks import (
    LEAST_SIGNAL,
    SIGNAL_CHECKS_VERSION,
    signal_checked,
    signal_data,
    with_signal,
)

SIDE = 100
RGB_IDS = ("R", "G", "B")


def record(path, planes, channels, z=0):
    return PlaneRecord(
        source_relative_path=path,
        condition="A",
        biological_repeat="day1",
        technical_repeat="single",
        histograms=[compute_plane_histogram(p) for p in planes],
        z=z,
        position_id=path.removesuffix(".tif"),
        channels=channels,
    )


class _Qc:
    def __init__(self, share):
        self.foreground_fraction = share


def qc_rows(records):
    return [
        QcRow(
            QcRow.identity_of(r, c),
            False,
            _Qc(histogram_metrics(h)["foreground_fraction"]),
        )
        for r in records
        for c, h in zip(r.channels, r.histograms, strict=True)
    ]


def stain(bright, saturated, background=5):
    """One plane of ``SIDE`` squared: ``bright`` pixels of stain, ``saturated`` of them at 255."""
    plane = np.full(SIDE * SIDE, background, np.uint8)
    plane[:bright] = 200
    plane[:saturated] = 255
    return plane.reshape(SIDE, SIDE)


def checked(planes_by_image, image_type="channels", channels=("SHG",)):
    records = [
        record(path, planes if isinstance(planes, tuple) else (planes,), channels, z)
        for path, stack in planes_by_image.items()
        for z, planes in enumerate(stack)
    ]
    return signal_checked(check_intensities(records), records, qc_rows(records), image_type)


def named(report, code):
    return [path for i in report.warnings if i.code == code for path in i.items]


def test_saturation_is_a_share_of_the_signal_and_not_of_the_background():
    report, data = checked({"a.tif": [stain(300, 60)], "b.tif": [stain(300, 12)]})
    found = {i["image"]: i for i in data["saturation"]["images"]}
    assert found["a.tif"]["saturated_fraction"] == pytest.approx(0.006)
    assert found["a.tif"]["signal_fraction"] == pytest.approx(0.03)
    assert found["a.tif"]["saturated_signal_fraction"] == pytest.approx(0.2)
    assert found["b.tif"]["saturated_signal_fraction"] == pytest.approx(0.04)
    assert named(report, "saturated_signal") == ["a.tif"]
    assert named(report, "saturated_image") == []  # its meaning is unchanged: of all pixels
    message = next(i.message for i in report.warnings if i.code == "saturated_signal")
    assert "20 % of its signal" in message
    assert "of all its pixels, 0.6 %" in message


def test_the_share_of_all_pixels_keeps_its_own_warning():
    report, _ = checked({"a.tif": [stain(5000, 200)]})  # 2 % of the image, 4 % of its signal
    assert named(report, "saturated_image") == ["a.tif"]
    assert named(report, "saturated_signal") == []


def test_a_stack_is_pooled_over_its_planes():
    planes = [stain(300, 60), stain(100, 0), np.full((SIDE, SIDE), 5, np.uint8)]  # one is empty
    _, data = checked({"a.tif": planes})
    found = data["saturation"]["images"][0]
    assert found["signal_fraction"] == pytest.approx(0.04 / 3)
    assert found["saturated_signal_fraction"] == pytest.approx(60 / 400)


def test_a_few_bright_specks_are_not_judged():
    few = int(LEAST_SIGNAL * SIDE * SIDE) - 1
    report, data = checked({"a.tif": [stain(few, few)]})
    assert data["saturation"]["images"][0]["saturated_signal_fraction"] is None
    assert named(report, "saturated_signal") == []


def test_an_image_of_one_value_and_decimal_numbers_are_not_judged():
    full = np.full((SIDE, SIDE), 255, np.uint8)  # all saturated: no threshold, no signal
    report, data = checked({"a.tif": [full]})
    assert data["saturation"]["images"][0]["saturated_signal_fraction"] is None
    assert named(report, "saturated_image") == ["a.tif"]
    decimal = stain(300, 60).astype(np.float32)
    assert checked({"a.tif": [decimal]})[1]["saturation"]["images"] == []


def section(tissue, dark=(110, 90, 120), glass=(125, 133, 142)):
    """An H&E image: a share ``tissue`` of ``dark`` pixels, the rest bare glass."""
    n = round(tissue * SIDE * SIDE)
    planes = []
    for stained, bare in zip(dark, glass, strict=True):
        flat = np.full(SIDE * SIDE, bare, np.uint8)
        flat[:n] = stained
        planes.append(flat.reshape(SIDE, SIDE))
    return tuple(planes)


def test_the_tissue_share_is_the_pixel_test_of_the_tissue_rule():
    rng = np.random.default_rng(1)
    image = np.stack(section(0.6)).astype(int) + rng.integers(-3, 4, (3, SIDE, SIDE))
    image = image.astype(np.uint8)
    counts = {c: np.bincount(p.ravel(), minlength=256) for c, p in zip(RGB_IDS, image, strict=True)}
    found = tissue_share(counts)
    rule = rule_record("he_tissue_v3", hed_source="", hed_sha256="")
    assert tuple(found.glass.values()) == pytest.approx(plane_white(image, rule), abs=1)
    assert found.share == pytest.approx(0.6, abs=0.002)
    assert found.median["G"] == 90
    assert rule["components"][0]["pixel"] == [["max(OD_R,OD_G,OD_B)", "<", GLASS_OD]]


def test_an_image_of_glass_only_has_no_tissue():
    counts = {c: np.bincount(np.full(50, 200), minlength=256) for c in RGB_IDS}
    found = tissue_share(counts)
    assert found.share == 0
    assert found.median == dict.fromkeys(RGB_IDS)
    with pytest.raises(ValueError, match="256 counts"):
        tissue_share({"R": np.zeros(256, int)})


def cores(shares, **changed):
    dark = {i: (110 + i % 3, 90 + i % 3, 120 + i % 3) for i in range(len(shares))}
    return {
        f"core{i}.tif": [section(s, changed.get(f"dark{i}", dark[i]))] for i, s in enumerate(shares)
    }


def test_colour_images_are_compared_on_their_tissue_and_not_on_their_glass():
    # Below half tissue, the median of all pixels is the glass: core 6 differs in cover only.
    images = cores([0.6, 0.62, 0.58, 0.61, 0.59, 0.6, 0.45])
    records = [record(p, planes[0], RGB_IDS) for p, planes in images.items()]
    assert "core6.tif" in named(check_intensities(records), "image_intensity_outlier")
    report, data = checked(images, "rgb", RGB_IDS)
    assert report.tissue
    assert named(report, "image_intensity_outlier") == []
    assert named(report, "tissue_mostly_lost") == []
    assert data["saturation"] is None
    assert "stained pixels" in measures_note(report)


def test_tissue_of_another_darkness_stands_out_and_the_message_says_what_was_measured():
    images = cores([0.6] * 7, dark6=(60, 40, 70))
    report, _ = checked(images, "rgb", RGB_IDS)
    assert set(named(report, "image_intensity_outlier")) == {"core6.tif"}
    message = next(i.message for i in report.warnings)
    assert "Measured on the stained pixels, without the bare glass." in message
    assert "percentile" not in " ".join(i.message for i in report.issues)


@pytest.mark.parametrize(("left", "lost"), [(0.29, True), (0.31, False), (0.0, True)])
def test_an_image_with_less_than_half_the_tissue_of_the_others_is_named(left, lost):
    report, _ = checked(cores([0.6, 0.6, 0.6, 0.6, left]), "rgb", RGB_IDS)
    assert named(report, "tissue_mostly_lost") == (["core4.tif"] if lost else [])


def test_fewer_images_than_the_comparison_needs_name_none():
    report, _ = checked(cores([0.6, 0.6, 0.6, 0.1]), "rgb", RGB_IDS)
    assert named(report, "tissue_mostly_lost") == []


def test_colour_images_of_more_than_8_bits_keep_the_checks_of_all_pixels():
    wide = {p: [tuple(x.astype(np.uint16) * 9 for x in v[0])] for p, v in cores([0.6, 0.1]).items()}
    report, data = checked(wide, "rgb", RGB_IDS)
    assert data["tissue"] is None
    assert not report.tissue


def test_the_recorded_values_give_the_findings_again_and_another_version_none():
    images = cores([0.6, 0.6, 0.6, 0.6, 0.1])
    records = [record(p, planes[0], RGB_IDS) for p, planes in images.items()]
    plain = check_intensities(records)
    data = signal_data(records, plain.summaries, qc_rows(records), colour=True)
    read = json.loads(json.dumps(data))
    assert read["version"] == SIGNAL_CHECKS_VERSION
    assert with_signal(plain, read) == with_signal(plain, data)
    assert with_signal(plain, {**read, "version": "0"}) is plain
    assert with_signal(plain, None) is plain
    assert replace(with_signal(plain, read), tissue=False) != plain


def test_every_code_has_a_title_and_marks_its_image():
    assert set(INTENSITY_CODES) <= set(CHECK_TITLES)
    assert {"saturated_signal", "tissue_mostly_lost"} <= set(IMAGE_CODES)


def test_a_run_records_them_and_a_page_written_later_finds_the_same(tmp_path):
    root = tmp_path / "exp"
    for i, share in enumerate([0.6, 0.6, 0.6, 0.6, 0.1]):
        path = root / "ctrl" / "rep1" / f"core{i}.tif"
        path.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(path, np.stack(section(share), axis=-1), photometric="rgb")
    result = run_described(root, prefill_mapping("YXS"), image_type="rgb")
    assert result.written
    lost = ["ctrl/rep1/core4.tif"]
    assert named(result.intensity, "tissue_mostly_lost") == lost
    recorded = json.loads((result.output_folder / "discovery_report.json").read_text("utf-8"))
    assert recorded["signal_checks"]["version"] == SIGNAL_CHECKS_VERSION
    assert "tissue_mostly_lost" in {i["code"] for i in recorded["issues"]}
    later = recorded_page_inputs(result.output_folder, root, ((), (None, ""))).findings.intensity
    assert later == result.intensity
