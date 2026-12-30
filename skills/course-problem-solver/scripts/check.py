"""Audit the compiled PDF and export visual checks."""
import argparse
import json
from pathlib import Path
import re
import unicodedata
from verify import numbered_title, validated, render, digest, units
from build import heading

from PIL import Image, ImageDraw
import pymupdf as fitz


PDF_CHARACTERS = str.maketrans({"ˆ": "^", "˜": "~", "\u0303": "~"})


def compact(text):
    # Translate before NFKC turns the spacing tilde into a combining mark.
    normalized = unicodedata.normalize("NFKC", text.translate(PDF_CHARACTERS))
    return re.sub(r"\s+", "", normalized).replace("‐", "-").replace("−", "-")


def preview(doc, folder, selected):
    folder.mkdir(exist_ok=True)
    for start in range(0, len(doc), 20):
        count = min(20, len(doc) - start)
        sheet = Image.new("RGB", (1000, 300 * ((count + 4) // 5)), "#eeeeee")
        draw = ImageDraw.Draw(sheet)
        for i in range(count):
            number = start + i + 1
            page = doc[number - 1]
            scale = 190 / page.rect.width
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY)
            x, y = i % 5 * 200 + 5, i // 5 * 300
            sheet.paste(Image.frombytes("L", (pix.width, pix.height), pix.samples), (x, y))
            draw.text((x + 85, y + 272), str(number), fill="black")
            if number in selected:
                page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6)).save(folder / f"page-{number:04}.png")
        sheet.save(folder / f"overview-{start//20+1:03}.png")


def compact_headings(doc, entries, math_indices):
    """Compact pages have no TOC links. Read formula headings at their destinations."""
    labels = [entry[1] for entry in entries]
    for index in math_indices:
        _, title, number, target = entries[index]
        if not 1 <= number <= len(doc) or not target.get("to"):
            labels[index] = ""
            continue
        page = doc[number - 1]
        y = target["to"].y
        # Named destinations can use PDF coordinates with a lower-left origin.
        if target.get("nameddest"):
            y = page.rect.height - y
        blocks = [b for b in page.get_text("blocks") if b[6] == 0 and -3 <= b[1] - y <= 30]
        prefix = compact(re.split(r"[_^\\]", title)[0])
        labels[index] = next((b[4] for b in blocks if compact(b[4]).startswith(prefix)), "")
    return labels


def coverage(qs, bookmarks, texts, labels, problems, rows, mode):
    records = []
    starts = [i for i, b in enumerate(bookmarks) if b[0] == 2]
    expected = [heading(numbered_title(q["title"]), 2)[1] for q in qs]
    if [bookmarks[i][1] for i in starts] != expected:
        problems.append("题号数量、标题或顺序与原清单不符")
    offset = 0
    body = "".join(texts[bookmarks[0][2]-1:]) if bookmarks else ""
    for n, (q, i) in enumerate(zip(qs, starts)):
        label = compact(labels[i])
        pos = body.find(label, offset)
        if not label or pos < 0:
            problems.append("题目定位失败 " + q["id"])
            continue
        offset = pos + len(label)
        end = body.find(compact(labels[starts[n+1]]), offset) if n+1 < len(starts) else len(body)
        segment = body[offset:end]
        cursor = 0
        for u in units(q):
            if u is not q:
                marker = u["label"]
                if mode == "detail":
                    marker = u.get("detail_label", marker).strip() or rows[u["id"]]["anchor"]
                marker = compact(numbered_title(marker))
                found = segment.find(marker, cursor)
                if found < 0 or segment.count(marker) != 1:
                    problems.append("小问缺失、重复或错序 " + u["id"])
                cursor = found + len(marker)
            records.append({"question": q["id"], "unit": u["id"], "source": q["source"],
                            "question_page": bookmarks[i][2]})
    return records


def audit(folder, qs, rows, mode):
    data = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    layout = data["layout"]
    log = (folder / "solutions.log").read_text(encoding="utf8", errors="replace")
    problems = [line for line in log.splitlines() if re.search(
        r"Missing character|Overfull|undefined|^! |Rerun to get|LaTeX Error", line, re.I)]
    warnings = [line for line in log.splitlines() if "Warning:" in line or "Underfull" in line]
    if r"\tableofcontents" in (folder / "solutions.tex").read_text(encoding="utf8"):
        problems.append("题解不应包含目录")
    if data["mode"] != mode:
        problems.append("版本标识错误")
    expected = render(qs, rows, mode)
    for i, body in enumerate(expected, 1):
        if (folder / f"part-{i}.md").read_text(encoding="utf8") != body:
            problems.append(f"第 {i} 组题号、步骤或答案与验算源稿不一致")
    for name, stamp in data["files"].items():
        if digest((folder / name).read_bytes()) != stamp:
            problems.append("编译后文件被修改 " + name)
    if "solutions.pdf" not in data["files"]:
        problems.append("缺少本次 PDF 编译记录")
    headings = []
    math_indices = set()
    for part in data["chapters"]:
        math_indices.update(len(headings) + index for index in part.get("math_headings", []))
        headings.extend(part["headings"])
    captions = [cap for part in data["chapters"] for cap in part["figures"]]
    fonts = {}
    pages = []
    selected = set()
    sized = {16: [], 14: [], 12: [], 10.5: []}
    with fitz.open(folder / "solutions.pdf") as doc:
        entries = doc.get_toc(simple=False)
        bookmarks = [entry[:3] for entry in entries]
        if list(map(compact, headings)) != [compact(b[1]) for b in bookmarks]:
            problems.append("书签与章节顺序不符")
        if layout != "compact" or not bookmarks or bookmarks[0][2] != 1:
            problems.append("正文起始页异常")
        selected.update((1, len(doc)))
        if entries and len(entries) == len(headings) and math_indices:
            labels = compact_headings(
                doc, entries, math_indices)
        else:
            labels = [entry[1] for entry in entries]
        for (_, heading, number), label in zip(bookmarks, labels):
            selected.add(number)
            if (not label or not 1 <= number <= len(doc)
                    or compact(label) not in compact(doc[number - 1].get_text())):
                problems.append(f"书签目标异常 {heading} {number}")
        texts = []
        for n, page in enumerate(doc, 1):
            rect = page.rect
            if abs(rect.width - 595.28) > 1 or abs(rect.height - 841.89) > 1:
                problems.append(f"第 {n} 页非 A4")
            footer = page.get_textbox(fitz.Rect(0, rect.height - 28, rect.width, rect.height)).strip()
            if footer != str(n):
                problems.append(f"第 {n} 页页脚异常 {footer}")
            body = page.get_text(clip=fitz.Rect(0, 0, rect.width, rect.height - 36))
            texts.append(compact(body))
            if "\ufffd" in body:
                problems.append(f"第 {n} 页有替换字符")
            blocks = page.get_text("dict")["blocks"]
            images = [block for block in blocks if block["type"] == 1]
            if not body.strip() and not images:
                problems.append(f"第 {n} 页空白")
            content = [b for b in blocks if b["bbox"][1] < rect.height - 36]
            if n == len(doc) and content and max(b["bbox"][3] for b in content) < rect.height * .3:
                warnings.append(f"第 {n} 页正文不足三成，检查表格尾行或孤行")
            # Inspect actual ink, including rules, not CJK glyph side bearings.
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), colorspace=fitz.csGRAY)
            ink = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            box = ink.crop((0, 0, pix.width, int(2*(rect.height-36)))).point(
                lambda v: 255 if v < 235 else 0).getbbox()
            if box and (box[0] < 2*(49.6-2) or box[2] > 2*(rect.width-46.8+2)
                        or box[1] < 2*(46.8-2) or box[3] > 2*(rect.height-46.8+2)):
                problems.append(f"第 {n} 页内容越过边距")
            if any(b["colorspace"] != 1 for b in images):
                problems.append(f"第 {n} 页存在非灰度图片")
            if images:
                selected.add(n)
            for font in page.get_fonts():
                if font[0] not in fonts:
                    fonts[font[0]] = font[3]
                    if not doc.extract_font(font[0])[3]:
                        problems.append(f"字体未嵌入 {font[3]}")
            for block in blocks:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        size = round(span["size"] * 2) / 2
                        if size in sized:
                            sized[size].append(compact(span["text"]))
                        rgb = span["color"].to_bytes(3, "big")
                        if max(rgb) != min(rgb):
                            problems.append(f"第 {n} 页有彩色文字")
                        if re.search(r"Consolas|Mono|CMMI|CMSY|CMEX|Math", span["font"], re.I):
                            selected.add(n)
            drawings = page.get_drawings()
            if drawings:
                selected.add(n)
            for drawing in drawings:
                for color in (drawing.get("color"), drawing.get("fill")):
                    if color and max(color) - min(color) > .01:
                        problems.append(f"第 {n} 页有彩色线条或底纹")
            pages.append({"page": n, "footer": footer, "images": len(images)})
        runs = {size: "".join(words) for size, words in sized.items()}
        if compact(data["title"]) not in runs[16]:
            problems.append("首页标题未使用三号字")
        for i, (level, title, _) in enumerate(bookmarks):
            # For formula headings check the prose prefix; scripts and radicals vary in size.
            size = 14 if level == 1 else 12
            prefix = re.match(r"^(第\d+[章题]|\d+(?:\.\d+)+) ", title)
            probe = title if i not in math_indices else (prefix[1] if prefix else "")
            if probe and compact(probe) not in runs[size]:
                problems.append(f"标题字号异常 {title} 应为 {size} 磅")
        for part in data["chapters"]:
            for name in part.get("parts", []):
                if "$" not in name and compact(name) not in runs[12]:
                    problems.append(f"小问标题字号异常 {name}")
        if not runs[10.5]:
            warnings.append("未检测到五号正文，请复核字体")
        if compact(data["title"]) not in texts[0]:
            problems.append("首页缺标题")
        if sum(page["images"] for page in pages) != len(captions):
            problems.append("图片数量与清单不符")
        for caption in captions:
            if not any(compact(caption) in t for t in texts):
                problems.append(f"图题缺失或跨页 {caption}")
        full = "".join(texts)
        for part in data["chapters"]:
            for block in part["code"]:
                if compact("".join(block)) not in full:
                    problems.append("代码字符需人工核对 " + block[0][:40])
        records = coverage(qs, bookmarks, texts, labels, problems, rows, mode)
        preview(doc, folder / "preview", selected)
    result = {"layout": layout, "font_sizes_pt": [k for k, v in sized.items() if v], "coverage": records,
              "pages": pages, "bookmarks": bookmarks, "fonts": list(fonts.values()),
              "figures_per_chapter": [len(c["figures"]) for c in data["chapters"]],
              "questions": len(qs), "units": len(records), "pending": full.count("待核对"),
              "warnings": warnings, "problems": list(dict.fromkeys(problems))}
    (folder / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print("Pages:", len(pages), "Images:", len(captions), "Warnings:", len(warnings))
    for message in result["problems"]:
        print(message)
    return bool(problems)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--verified", type=Path, required=True)
    parser.add_argument("--mode", choices=["both", "brief", "detail"], default="both")
    args = parser.parse_args()
    qs, rows = validated(args.index, args.answers, args.verified)
    modes = ("brief", "detail") if args.mode == "both" else (args.mode,)
    failures = [audit(args.folder / mode, qs, rows, mode) for mode in modes]
    raise SystemExit(any(failures))
