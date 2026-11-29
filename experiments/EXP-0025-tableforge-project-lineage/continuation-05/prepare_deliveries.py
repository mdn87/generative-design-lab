"""Recreate the controlled print deliveries from TableForge's four approved reward PNGs."""
import argparse
import io
import json
from pathlib import Path

from PIL import Image, PngImagePlugin


ITEMS = (
    ("shrine-thumb", "Shrine inventory thumbnail", 32, "shrine-reward-thumb.png"),
    ("shrine-icon", "Shrine reward icon", 96, "shrine-reward.png"),
    ("quarantine-thumb", "Quarantine inventory thumbnail", 32, "quarantine-reward-thumb.png"),
    ("quarantine-icon", "Quarantine reward icon", 96, "quarantine-reward.png"),
)
LABELS = {"clean": "Approved delivery", "incoming": "Incoming delivery", "alternate": "Second delivery"}


def write_once(path, content):
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Different fixture already exists at {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)


def repack(raw):
    with Image.open(io.BytesIO(raw)) as image:
        info = PngImagePlugin.PngInfo()
        info.add_text("Press", "Second encoding of the same plate")
        out = io.BytesIO()
        image.save(out, format="PNG", compress_level=1, pnginfo=info)
    return out.getvalue()


def prepare(source, destination):
    original = [ (source / item[3]).read_bytes() for item in ITEMS ]
    for (_, _, size, _), data in zip(ITEMS, original):
        with Image.open(io.BytesIO(data)) as image:
            if image.size != (size, size):
                raise ValueError("Unexpected source dimensions")
    for name, title in LABELS.items():
        pack = destination / name
        order = (3, 0, 2, 1) if name == "alternate" else range(4)
        rows = []
        for index in order:
            asset, label, size, _ = ITEMS[index]
            key = ("folio-d", "folio-a", "folio-c", "folio-b")[index] if name == "alternate" else asset
            filename = (("p07", "p02", "p11", "p05")[index] if name == "alternate" else asset) + ".png"
            approved = "approved/" + filename
            received = "received/" + filename
            rows.append({"id": key, "label": label, "size": size, "approved": approved, "received": received})
            write_once(pack / approved, original[index])
            data = original[index]
            if name == "incoming":
                if index == 2:
                    continue
                if index == 1:
                    data = original[3]
                if index == 0:
                    data = repack(data)
            elif name == "alternate":
                if index == 3:
                    continue
                if index == 0:
                    data = original[2]
                if index == 2:
                    data = repack(data)
            write_once(pack / received, data)
        catalog = json.dumps({"title": title, "assets": rows}, indent=2, ensure_ascii=False) + "\n"
        write_once(pack / "manifest.json", catalog.encode("utf8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    prepare(arguments.asset_dir, arguments.output)
