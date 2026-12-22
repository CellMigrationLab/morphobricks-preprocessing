"""Images stored over several TIFF files, as other programs write them."""

import json
import struct
import uuid

import numpy as np
import tifffile

SCHEMA = "http://www.openmicroscopy.org/Schemas/OME/2016-06"


def _uuid(name):
    return f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, name)}"


def position_images(number=1, t=1, z=1, c=1, side=32):
    """Return images whose planes all differ: position p starts at 1000 * (p + 1)."""
    planes = np.arange(t * z * c).reshape(t, z, c, 1, 1) * 10
    noise = np.random.default_rng(0).integers(0, 9, (number, t, z, c, side, side))
    return [(noise[p] + planes + 1000 * (p + 1)).astype(np.uint16) for p in range(number)]


def write_ome(
    folder,
    images,
    name_of,
    *,
    master=False,
    uuids=True,
    renamed=None,
    skip=(),
    written=None,
    **how,
):
    """Write an OME-TIFF set; every file describes all images, with ``master`` the first only.

    ``name_of(position, t, z, c)`` is the file of a plane, ``renamed`` the name on disk of some;
    ``skip`` are files not written, ``written`` how many of a file's planes are;
    ``how`` goes to tifffile (tiles, compression).
    """
    pages, place = {}, {}
    for p, image in enumerate(images):
        for index in np.ndindex(image.shape[:3]):
            stored = pages.setdefault(name_of(p, *index), [])
            place[p, *index] = name_of(p, *index), len(stored)
            stored.append(image[index])
    body = ""
    for p, image in enumerate(images):
        t, z, c, y, x = image.shape
        body += (
            f'<Image ID="Image:{p}"><Pixels ID="Pixels:{p}" DimensionOrder="XYCZT" Type="uint16" '
            f'SizeX="{x}" SizeY="{y}" SizeZ="{z}" SizeC="{c}" SizeT="{t}">'
        )
        for a, b, d in np.ndindex(t, z, c):
            name, ifd = place[p, a, b, d]
            body += (
                f'<TiffData FirstT="{a}" FirstZ="{b}" FirstC="{d}" IFD="{ifd}" PlaneCount="1">'
                f'<UUID FileName="{name}">{_uuid(name)}</UUID></TiffData>'
            )
        body += "</Pixels></Image>"
    first = next(iter(pages))
    for name, stored in pages.items():
        if name in skip:
            continue
        text = body
        if master and name != first:
            text = f'<BinaryOnly MetadataFile="{first}" UUID="{_uuid(first)}"/>'
        own = f' UUID="{_uuid(name)}"' if uuids else ""
        path = folder / (renamed or {}).get(name, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tifffile.TiffWriter(path) as tif:
            for number, page in enumerate(stored[:written]):
                text = f'<?xml version="1.0"?><OME xmlns="{SCHEMA}"{own}>{text}</OME>'
                tif.write(
                    page,
                    description=None if number else text,
                    metadata=None,
                    photometric="minisblack",
                    contiguous=False,
                    **how,
                )


def write_micromanager(folder, images, planes_per_file):
    """Write Micro-Manager image stacks: a file per position, and a new one when it is full."""
    folder.mkdir(parents=True, exist_ok=True)
    t, z, c, y, x = images[0].shape
    summary = {"MicroManagerVersion": "2.0.0", "Prefix": "exp", "Positions": len(images)}
    summary |= {"Frames": t, "Slices": z, "Channels": c, "TimeFirst": False, "SlicesFirst": False}
    summary = json.dumps(summary).encode()
    for p, image in enumerate(images):
        every = list(np.ndindex(t, z, c))
        for part in range(0, len(every), planes_per_file):
            planes = every[part : part + planes_per_file]
            index, size = 40 + len(summary), 162 + 2 * x * y
            start = (index + 8 + 20 * len(planes) + 1) // 2 * 2
            end = start + size * len(planes)
            content = bytearray(end + 24)
            content[:8] = struct.pack("<2sHI", b"II", 42, start)
            content[8:40] = struct.pack("<8I", 54773648, index, 0, 0, 0, 0, 2355492, len(summary))
            content[40:index] = summary
            content[index : index + 8] = struct.pack("<2I", 3453623, len(planes))
            content[end:] = struct.pack("<2I", 72, 1) + b"{}".ljust(16, b"\0")
            for n, (a, b, d) in enumerate(planes):
                at, entry = start + n * size, index + 8 + 20 * n
                content[entry : entry + 20] = struct.pack("<5I", d, b, a, p, at)
                tags = [(256, 4, 1, x), (257, 4, 1, y), (258, 3, 1, 16), (259, 3, 1, 1)]
                tags += [(262, 3, 1, 1), (270, 2, 16, end + 8), (273, 4, 1, at + 162)]
                tags += [(277, 3, 1, 1), (278, 4, 1, y), (279, 4, 1, 2 * x * y)]
                tags += [(282, 5, 1, end), (283, 5, 1, end), (51123, 2, 16, end + 8)]
                header = struct.pack("<H", 13) + b"".join(struct.pack("<2H2I", *g) for g in tags)
                following = 0 if n == len(planes) - 1 else at + size
                pixels = image[a, b, d].tobytes()
                content[at : at + size] = header + struct.pack("<I", following) + pixels
            number = part // planes_per_file
            name = f"exp_MMStack_Pos{p}{f'_{number}' if number else ''}.ome.tif"
            (folder / name).write_bytes(content)
