"""Extract selected pages and slides without modifying originals."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import re
from zipfile import ZipFile

from lxml import etree as ET
from PIL import Image, ImageOps, ImageSequence
import pymupdf as fitz

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def xml(archive, name):
    return ET.fromstring(archive.read(name), ET.XMLParser(resolve_entities=False, no_network=True))


def relations(archive, name):
    base, file = posixpath.split(name)
    relfile = posixpath.join(base, "_rels", file + ".rels")
    if relfile not in archive.namelist():
        return {}
    return {el.get("Id"): posixpath.normpath(posixpath.join(base, el.get("Target"))).lstrip("/")
            for el in xml(archive, relfile) if el.get("TargetMode") != "External"}


def math(node):
    tag = ET.QName(node).localname
    if tag == "t":
        return node.text or ""
    if tag.endswith("Pr"):
        return ""
    if tag not in ("f", "sSub", "sSup", "sSubSup", "rad"):
        return "".join(math(c) for c in node)
    children = {ET.QName(c).localname: math(c) for c in node}
    if tag == "f":
        return f"({children.get('num', '')})/({children.get('den', '')})"
    if tag in ("sSub", "sSup", "sSubSup"):
        return (children.get("e", "") + ("_{" + children.get("sub", "") + "}" if "sub" in children else "")
                + ("^{" + children.get("sup", "") + "}" if "sup" in children else ""))
    return "√(" + children.get("e", "") + ")"


def paragraph(node):
    parts = []
    for el in node.xpath(".//a:t | .//a:br | .//m:oMath", namespaces=NS):
        tag = ET.QName(el).localname
        if tag == "oMath":
            parts.append("【公式】" + math(el))
        elif tag == "br":
            parts.append("\n")
        else:
            parts.append(el.text or "")
    return "".join(parts)


def content(node):
    blocks = []
    for el in node.xpath(".//a:p[not(ancestor::a:tbl)] | .//a:tbl", namespaces=NS):
        if ET.QName(el).localname == "p":
            blocks.append(paragraph(el))
        else:
            for row in el.findall("a:tr", NS):
                blocks.append(" | ".join(" / ".join(paragraph(p) for p in cell.findall(".//a:p", NS))
                                         for cell in row.findall("a:tc", NS)))
    return "\n".join(blocks)


def slides(path, output):
    with ZipFile(path) as archive:
        name = "ppt/presentation.xml"
        lookup = relations(archive, name)
        ordered = [lookup[el.get("{" + NS["r"] + "}id")]
                   for el in xml(archive, name).findall("p:sldIdLst/p:sldId", NS)]
        images = output / "images"
        images.mkdir(exist_ok=True)
        pages = []
        for number, name in enumerate(ordered, 1):
            node = xml(archive, name)
            targets = relations(archive, name)
            body = content(node)
            notes = "\n".join(content(xml(archive, n)) for n in targets.values()
                              if n.startswith("ppt/notesSlides/"))
            text = body + "\n\n【备注】\n" + notes
            file = f"page-{number:04}.txt"
            (output / file).write_text(text, encoding="utf-8")
            pics = []
            for el in node.findall(".//a:blip", NS):
                target = targets.get(el.get("{" + NS["r"] + "}embed"))
                if not target:
                    continue
                raw = archive.read(target)
                image = sha256(raw).hexdigest() + Path(target).suffix.lower()
                (images / image).write_bytes(raw)
                pics.append(image)
            flags = []
            if re.search(r"习题|例题|作业|练习|exercise|problem", text, re.I):
                flags.append("习题候选")
            if number > len(ordered) - 3:
                flags.append("末尾页")
            if not body.strip() or node.xpath(
                    ".//p:oleObj | .//p:cxnSp | .//p:grpSp | .//a:custGeom | "
                    ".//p:graphicFrame[not(.//a:tbl)]", namespaces=NS):
                flags.append("检查图形或嵌入对象")
            pages.append({"page": number, "text": file, "flags": flags, "images": pics})
    return {"total": len(ordered), "pages": pages}


def preview(page, path):
    page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), colorspace=fitz.csGRAY).save(path)


def attach_render(info, output, path):
    with fitz.open(path) as doc:
        if len(doc) != info["total"]:
            raise ValueError("渲染 PDF 页数与幻灯片数不符，请逐页导出并检查隐藏页")
        for item in info["pages"]:
            name = f"page-{item['page']:04}.png"
            preview(doc[item["page"] - 1], output / name)
            item["preview"] = name
    info["rendered_pdf"] = str(path.resolve())


def pdf(path, output, interval):
    with fitz.open(path) as doc:
        start, end = interval or (1, len(doc))
        if not 1 <= start <= end <= len(doc):
            raise ValueError(f"{path} 页码范围应在 1 至 {len(doc)} 内")
        pages = []
        for number in range(start, end + 1):
            page = doc[number - 1]
            name = f"page-{number:04}"
            text = page.get_text(sort=True)
            (output / (name + ".txt")).write_text(text, encoding="utf-8")
            preview(page, output / (name + ".png"))
            pages.append({"page": number, "label": page.get_label(), "text": name + ".txt",
                          "preview": name + ".png", "review_scan": len(text.strip()) < 40})
        return {"total": len(doc), "bookmarks": doc.get_toc(), "pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pages", help="PDF first-last, inclusive")
    parser.add_argument("--rendered-pdf", type=Path, help="单份 PPTX 按原顺序逐页导出的 PDF")
    args = parser.parse_args()
    if args.rendered_pdf and (len(args.files) != 1 or args.files[0].suffix.lower() != ".pptx"):
        parser.error("--rendered-pdf 仅用于单份 PPTX")
    if args.pages and not re.fullmatch(r"\d+-\d+", args.pages):
        parser.error("页码格式为首位-末位")
    interval = tuple(map(int, args.pages.split("-"))) if args.pages else None
    args.out.mkdir(parents=True, exist_ok=True)
    index = []
    for i, path in enumerate(args.files, 1):
        folder = args.out / f"source-{i:03}"
        folder.mkdir(exist_ok=True)
        kind = path.suffix.lower()
        if kind == ".pptx":
            info = slides(path, folder)
            if args.rendered_pdf:
                attach_render(info, folder, args.rendered_pdf)
        elif kind == ".pdf":
            info = pdf(path, folder, interval)
        elif kind in (".txt", ".md"):
            text = path.read_text(encoding="utf-8-sig")
            (folder / "page-0001.txt").write_text(text, encoding="utf8")
            info = {"total": 1, "pages": [{"page": 1, "text": "page-0001.txt",
                                           "lines": len(text.splitlines())}]}
        elif kind in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"):
            pages = []
            with Image.open(path) as original:
                for n, frame in enumerate(ImageSequence.Iterator(original), 1):
                    name = f"page-{n:04}.png"
                    im = ImageOps.exif_transpose(frame).convert("RGBA")
                    base = Image.new("RGB", im.size, "white")
                    base.paste(im, mask=im.getchannel("A"))
                    base.save(folder / name)
                    pages.append({"page": n, "preview": name, "review_scan": True})
            info = {"total": len(pages), "pages": pages}
        else:
            raise ValueError(f"{path} 需改用对应格式的读取工具")
        for page in info["pages"]:
            if "text" in page:
                lines = (folder / page["text"]).read_text(encoding="utf8").splitlines()
                page["candidates"] = [[n, line[:100]] for n, line in enumerate(lines, 1)
                                      if re.match(r"^\s*(?:第\s*\d+\s*题|例\s*\d+|\d+(?:[.-]\d+)*[.、．)）\s]|[（(][\da-zA-Z]+[）)])", line)]
        index.append({"source": str(path.resolve()), "directory": folder.name, **info})
        print(folder.name, len(info["pages"]), "/", info["total"])
    (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2),
                                         encoding="utf-8")


if __name__ == "__main__":
    main()
