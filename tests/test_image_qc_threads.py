"""The histogram metrics do not depend on the number of BLAS threads (contract §19).

OpenBLAS shares a dot product of more than 10,000 numbers between its threads, so the last
digits of ``otsu_separation`` followed the computer's processor count (#596, QC sums). The
thread count is read once, when NumPy loads: each count needs its own process.
"""

import os
import subprocess
import sys

import numpy as np
import pytest

from morphobricks_preprocessing.image_qc_sums import DOT_LENGTH, bin_dot

MEASURE = """
import numpy as np
from morphobricks_normalization.histogram import compute_plane_histogram
from morphobricks_preprocessing.image_qc import histogram_metrics

for seed in range(6):
    rng = np.random.default_rng(seed)
    dark, bright = rng.normal(9000, 2500, 180_000), rng.normal(40000, 7000, 180_000)
    pixels = np.concatenate([dark, bright]).clip(0, 65535).astype(np.uint16).reshape(600, 600)
    assert len(np.unique(pixels)) > 10_000  # enough bins for OpenBLAS to share the work
    print({k: None if v is None else float(v).hex() for k, v in
           histogram_metrics(compute_plane_histogram(pixels)).items()})
"""


def _measured(threads: int) -> str:
    env = {**os.environ, "OPENBLAS_NUM_THREADS": str(threads), "OMP_NUM_THREADS": str(threads)}
    done = subprocess.run(
        [sys.executable, "-c", MEASURE], env=env, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.skipif((os.cpu_count() or 1) < 2, reason="one processor: BLAS never shares the work")
def test_the_histogram_metrics_are_the_same_for_any_number_of_blas_threads():
    one = _measured(1)
    assert one.count("otsu_separation") == 6
    assert _measured(2) == one
    assert _measured(4) == one


@pytest.mark.parametrize("size", [1, 256, DOT_LENGTH])
def test_a_histogram_of_few_bins_keeps_the_digits_it_had(size):
    rng = np.random.default_rng(size)
    counts = rng.integers(1, 5000, size).astype(np.float64)
    values = rng.normal(0, 300, size)
    assert bin_dot(counts, values) == float(np.dot(counts, values))


@pytest.mark.parametrize("size", [DOT_LENGTH + 1, 3 * DOT_LENGTH + 17])
def test_every_bin_is_summed_once(size):
    counts, values = np.arange(size, dtype=np.float64), np.ones(size)
    assert bin_dot(counts, values) == size * (size - 1) / 2
