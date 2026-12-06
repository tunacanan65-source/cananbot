"""Lossless IPTC/XMP 'trainedAlgorithmicMedia' metadata injector for Meta AI transparency."""

import os
import shutil
import struct
from PIL import Image

AI_DIGITAL_SOURCE_TYPE = "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"
XMP_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"


def build_ai_xmp_bytes() -> bytes:
    """Return UTF-8 encoded XMP packet declaring IPTC trainedAlgorithmicMedia."""
    xml = (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" '
        'xmlns:iptcExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/">'
        f'<iptcExt:DigitalSourceType>{AI_DIGITAL_SOURCE_TYPE}</iptcExt:DigitalSourceType>'
        '</rdf:Description>'
        '</rdf:RDF>'
        '</x:xmpmeta>'
        '<?xpacket end="w"?>'
    )
    return xml.encode("utf-8")


def _inject_into_jpeg_bytes(raw: bytes) -> bytes:
    """Losslessly insert or replace APP1 XMP segment in JPEG bytes without touching pixels."""
    if not raw.startswith(b"\xff\xd8"):
        raise ValueError("Not a valid JPEG stream")

    xmp_payload = XMP_HEADER + build_ai_xmp_bytes()
    app1_seg = b"\xff\xe1" + struct.pack(">H", len(xmp_payload) + 2) + xmp_payload

    out = bytearray()
    out.extend(raw[:2])  # SOI (FF D8)
    out.extend(app1_seg)

    pos = 2
    n = len(raw)
    while pos < n:
        if raw[pos] != 0xFF:
            out.extend(raw[pos:])
            break
        marker_pos = pos
        while pos < n and raw[pos] == 0xFF:
            pos += 1
        if pos >= n:
            out.extend(raw[marker_pos:])
            break
        marker = raw[pos]
        pos += 1

        # SOS (FF DA) or EOI (FF D9) -> copy rest untouched
        if marker in (0xDA, 0xD9):
            out.extend(raw[marker_pos:])
            break

        # Standalone markers (RST0-RST7, TEM)
        if marker == 0x00 or (0xD0 <= marker <= 0xD7):
            out.extend(raw[marker_pos:pos])
            continue

        if pos + 2 > n:
            out.extend(raw[marker_pos:])
            break

        seg_len = struct.unpack(">H", raw[pos:pos + 2])[0]
        seg_end = pos + seg_len
        seg_data = raw[pos + 2:seg_end]

        # Skip any previous Adobe XMP APP1 packet so we never duplicate XMP blocks
        if marker == 0xE1 and seg_data.startswith(XMP_HEADER):
            pos = seg_end
            continue

        out.extend(raw[marker_pos:seg_end])
        pos = seg_end

    return bytes(out)


def inject_ai_xmp_jpeg(src_path: str, dst_path: str) -> str:
    """Write a copy of src_path at dst_path with IPTC trainedAlgorithmicMedia XMP embedded."""
    os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
    with open(src_path, "rb") as f:
        raw = f.read()

    if raw.startswith(b"\xff\xd8"):
        tagged = _inject_into_jpeg_bytes(raw)
        with open(dst_path, "wb") as f:
            f.write(tagged)
        return dst_path

    # Fallback for non-JPEG images (e.g. PNG): convert cleanly to high-quality JPEG then inject XMP
    tmp_jpg = dst_path + ".tmp.jpg"
    with Image.open(src_path) as im:
        im.convert("RGB").save(tmp_jpg, format="JPEG", quality=96, subsampling=0)
    with open(tmp_jpg, "rb") as f:
        tagged = _inject_into_jpeg_bytes(f.read())
    with open(dst_path, "wb") as f:
        f.write(tagged)
    try:
        os.remove(tmp_jpg)
    except Exception:
        pass
    return dst_path


def prepare_ai_tagged_copy(image_path: str, output_dir: str) -> str:
    """Create a temporary AI-XMP-tagged copy inside output_dir without altering assets/images."""
    if not image_path or not os.path.exists(image_path):
        return image_path
    os.makedirs(output_dir, exist_ok=True)
    base_name = os.path.basename(image_path)
    stem, _ = os.path.splitext(base_name)
    dst_path = os.path.join(output_dir, f"ai_{stem}.jpg")
    try:
        return inject_ai_xmp_jpeg(image_path, dst_path)
    except Exception:
        try:
            shutil.copy2(image_path, dst_path)
            return dst_path
        except Exception:
            return image_path
