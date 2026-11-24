"""Export each paint layer of a Krita .kra as a full-canvas transparent PNG.

Workaround: the Krita MCP `krita_export_layers` hung Krita (300 s timeout) in
this trial. Decodes Krita's VERSION 2 tile format (64x64 LZF tiles, planar
premultiplied B,G,R,A). Usage: kra_layers_to_png.py file.kra outdir
"""
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image


def lzf_decompress(data: bytes, out_len: int) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        ctrl = data[i]
        i += 1
        if ctrl < 32:
            out += data[i : i + ctrl + 1]
            i += ctrl + 1
        else:
            length = ctrl >> 5
            if length == 7:
                length += data[i]
                i += 1
            ref = len(out) - ((ctrl & 0x1F) << 8) - data[i] - 1
            i += 1
            for k in range(length + 2):
                out.append(out[ref + k])
    assert len(out) == out_len, (len(out), out_len)
    return bytes(out)


def decode_layer(raw: bytes, w: int, h: int) -> Image.Image:
    head, _, rest = raw.partition(b"DATA ")
    count_line, _, body = rest.partition(b"\n")
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pos = 0
    for _ in range(int(count_line)):
        nl = body.index(b"\n", pos)
        x, y, comp, size = body[pos:nl].decode().split(",")
        pos = nl + 1
        payload = body[pos : pos + int(size)]
        pos += int(size)
        buf = lzf_decompress(payload[1:], 64 * 64 * 4) if payload[0] == 1 else payload[1:]
        b, g, r, a = (buf[k * 4096 : (k + 1) * 4096] for k in range(4))
        px = bytearray(4096 * 4)
        for k in range(4096):
            al = a[k]
            if al:
                px[k * 4 : k * 4 + 4] = bytes(
                    min(255, v * 255 // al) for v in (r[k], g[k], b[k])
                ) + bytes([al])
        tile = Image.frombytes("RGBA", (64, 64), bytes(px))
        img.paste(tile, (int(x), int(y)))
    return img


def main(kra: str, outdir: str) -> None:
    z = zipfile.ZipFile(kra)
    root = ET.fromstring(z.read("maindoc.xml"))
    image = next(e for e in root.iter() if e.tag.endswith("IMAGE"))
    w, h = int(image.get("width")), int(image.get("height"))
    name = image.get("name")
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for n, layer in enumerate(e for e in image.iter() if e.tag.endswith("layer")):
        lname = re.sub(r"\W+", "_", layer.get("name"))
        raw = z.read(f"{name}/layers/{layer.get('filename')}")
        decode_layer(raw, w, h).save(out / f"{n:02d}_{lname}.png")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
