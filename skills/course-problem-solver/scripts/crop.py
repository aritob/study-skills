"""Render a crop from the original PDF using a preview's pixel coordinates."""
import argparse
import json
from pathlib import Path

from PIL import Image
import pymupdf as fitz


def crop(index, source, page, box, output, gray=False):
    records = json.loads(index.read_text(encoding="utf8"))
    if not 1 <= source <= len(records):
        raise ValueError("资料编号超出索引范围")
    record = records[source - 1]
    item = next((p for p in record["pages"] if p["page"] == page), None)
    if not item or not item.get("preview"):
        raise ValueError("该页没有预览，请先提取对应页或提供逐页渲染的 PDF")
    preview = index.parent / record["directory"] / item["preview"]
    with Image.open(preview) as image:
        width, height = image.size
    left, top, right, bottom = box
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError(f"裁剪框须在 {width} × {height} 预览内，且宽高均为正")
    if output.suffix.lower() != ".png":
        raise ValueError("输出文件须为 PNG")
    path = record.get("rendered_pdf", record["source"])
    if Path(path).suffix.lower() != ".pdf":
        output.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(preview) as im, output.open("xb") as stream:
            im.crop(box).convert("L" if gray else "RGB").save(stream, format="PNG")
        return
    with fitz.open(path) as doc:
        original = doc[page - 1]
        if len(doc) != record["total"]:
            raise ValueError("原文件页数已变，请重新提取预览")
        sx = original.rect.width / width
        sy = original.rect.height / height
        clip = fitz.Rect(left * sx, top * sy, right * sx, bottom * sy)
        pix = original.get_pixmap(clip=clip, colorspace=fitz.csGRAY if gray else fitz.csRGB, matrix=fitz.Matrix(4, 4))
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(pix.tobytes("png"))
    print(f"{record['source']} 第 {page} 页 {box} → {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("--source", type=int, default=1)
    parser.add_argument("--page", type=int, required=True)
    parser.add_argument("--box", type=int, nargs=4, required=True, metavar=("L", "T", "R", "B"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--gray", action="store_true")
    args = parser.parse_args()
    try:
        crop(args.index, args.source, args.page, args.box, args.out, args.gray)
    except (ValueError, OSError) as error:
        parser.error(str(error))
