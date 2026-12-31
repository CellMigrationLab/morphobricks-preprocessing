"""Measure the mask step's memory on a run of many images (roadmap A3).

Usage::

    python tools/benchmark_histogram_parts.py build FOLDER [--images 600] [--channels 3]
        [--repeats 4] [--wide]
    python tools/benchmark_histogram_parts.py measure OUTPUT

``build`` writes (once) an experiment of ``--images`` ``uint16`` images (random pixels from 0 to
4000, so each channel histogram has 65,536 bins), two conditions of ``--repeats`` biological
repeats, one ``instances`` mask per image, publishes its description and runs preprocessing into
``FOLDER/output`` without the mask step. ``--wide``: 256 x 256 images from 0 to 60,000, about
40,000 occupied bins per channel histogram, as a real 16-bit image's (``tests/many_images_tree``).

``measure`` runs the mask step (``prepare_mask_step`` then ``describe_masks``, which writes
``mask_relationships.json`` and the report page again from the recorded histogram table) on
``OUTPUT`` in this process, and prints, as JSON: the wall time, the peak memory Python and NumPy
allocated (``tracemalloc``), the process's peak resident memory (``VmHWM``: it includes what
``pyarrow`` allocates, which ``tracemalloc`` does not see) and the SHA-256 of every file of the
output folder, with the ISO 8601 times in it masked. Run it in a fresh process on a copy of the
output folder for each version compared: the digests are then comparable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools"), str(ROOT / "tests")]

TIMES = re.compile(
    rb"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}| UTC)?"
)


def digests(output: Path) -> dict[str, str]:
    """Return the SHA-256 of every file under ``output``, its ISO 8601 times masked."""
    found = {}
    for path in sorted(p for p in output.rglob("*") if p.is_file()):
        data = TIMES.sub(b"<time>", path.read_bytes())
        found[path.relative_to(output).as_posix()] = hashlib.sha256(data).hexdigest()
    return found


def measure(output: Path) -> dict:
    """Run the mask step on ``output`` in this process and return its measures."""
    import morphobricks_preprocessing
    from benchmark_memory import peak_rss
    from morphobricks_preprocessing.run.mask_step import describe_masks, prepare_mask_step

    tracemalloc.start()
    start = time.perf_counter()
    step = prepare_mask_step(None, output)
    result = describe_masks(step)
    seconds = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    rss, source = peak_rss()
    return {
        "package": morphobricks_preprocessing.__file__,
        "written": result.path is not None and not result.issues,
        "seconds": round(seconds, 2),
        "tracemalloc_peak_bytes": peak,
        "peak_rss_bytes": rss,
        "peak_rss_source": source,
        "table_bytes": (output / "plane_histograms.parquet").stat().st_size,
        "digests": digests(output),
    }


def main(argv: list[str] | None = None) -> int:
    """Build an experiment or measure the mask step on one (see the module)."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    making = commands.add_parser("build")
    making.add_argument("folder", type=Path)
    making.add_argument("--images", type=int, default=600)
    making.add_argument("--channels", type=int, default=3)
    making.add_argument("--repeats", type=int, default=4)
    making.add_argument("--wide", action="store_true")
    measuring = commands.add_parser("measure")
    measuring.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build":
        from many_images_tree import build

        print(build(args.folder, args.images, args.channels, repeats=args.repeats, wide=args.wide))
    else:
        print(json.dumps(measure(args.output), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
