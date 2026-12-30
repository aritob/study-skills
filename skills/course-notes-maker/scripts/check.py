"""Audit the compiled PDF and export visual checks."""
import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata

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


def printed_headings(doc, bookmarks, math_indices):
    """Read rendered labels from the TOC links, including stacked formula glyphs."""
    labels = [entry[1] for entry in bookmarks]
    def target(link):
        return link.get("page"), link.get("nameddest") or link.get("to")

    links = {}
    for page in doc.pages(0, bookmarks[0][2] - 1):
        for link in page.get_links():
            links.setdefault(target(link), []).append(page.get_textbox(link["from"]))
    for index in math_indices:
        destination = bookmarks[index][3]
        # A wrapped heading may have multiple link rectangles for one destination.
        labels[index] = "".join(links.get(target(destination), []))
    return labels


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


def section_pages(doc, bookmarks, labels):
    """Split at printed headings, including multiple sections on the same page."""
    sections = {}
    current = None
    starts = {}
    for index, (level, title, number) in enumerate(bookmarks):
        if level == 2 or index + 1 == len(bookmarks) or bookmarks[index + 1][0] == 1:
            if title in sections:
                raise ValueError(f"核对表需要唯一的节标题 {title}")
            sections[title] = {}
        starts.setdefault(number, []).append((index, title))
    for number, page in enumerate(doc, 1):
        pending = iter(starts.get(number, []))
        start = next(pending, None)
        for block in page.get_text("blocks"):
            if block[6] != 0 or block[1] >= page.rect.height - 36:
                continue
            text = compact(block[4])
            if start:
                index, title = start
                label = compact(labels[index])
                if label and text == label:
                    current = sections.get(title)
                    start = next(pending, None)
                    continue
            if current is not None:
                current[number] = current.get(number, "") + text
        if start:
            raise ValueError(f"无法定位正文标题 {start[1]} 第 {number} 页")
    return sections


def check_sources(path, rows, problems):
    """Compare the pre-writing inventory with the decisions in the final draft."""
    review = json.loads(path.read_text(encoding="utf-8-sig"))
    if (not isinstance(review, dict) or not isinstance(review.get("scope"), str)
            or not review["scope"].strip() or not isinstance(review.get("items"), list)):
        raise ValueError("原件清单须包含复核范围 scope 和条目数组 items")
    decisions = {}
    for row in rows:
        if "id" not in row:
            continue
        key = row["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", key) or key in decisions:
            raise ValueError(f"核对表编号无效或重复 {key}")
        decisions[key] = row
    seen = set()
    for item in review["items"]:
        if not isinstance(item, dict) or any(
                not isinstance(item.get(k), str) or not item[k].strip()
                for k in ("id", "kind", "source", "item", "section")):
            raise ValueError("原件清单条目须有 id、kind、source、item、section")
        key = item["id"]
        kind = item["kind"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or key in seen or kind not in ("example", "conflict"):
            raise ValueError(f"原件清单编号重复或类别无效 {key}")
        seen.add(key)
        row = decisions.pop(key, None)
        label = f"{key} {item['source']} {item['item']}"
        if row is None:
            problems.append(f"漏报{'例题' if kind == 'example' else '冲突'} {label}")
            continue
        if any(row[k] != item[k] for k in ("section", "source", "item")):
            problems.append(f"原件清单与核对表不一致 {label}")
        status = row["status"]
        if kind == "conflict" and status not in ("corrected", "pending"):
            problems.append(f"冲突须注明订正依据或待核对 {label}")
        if kind == "example" and status == "corrected":
            problems.append(f"例题订正须单列冲突记录 {label}")
        item.update(status=status, note=row.get("note", ""), pages=row["pages"])
    for key in decisions:
        problems.append(f"核对表编号未在原件清单登记 {key}")
    return review


def check_coverage(path, sections, problems):
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(rows, list) or not rows:
        raise ValueError("核对表须为非空 JSON 数组")
    found = set()
    for index, row in enumerate(rows, 1):
        fields = ("section", "source", "item", "status")
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str)
                                             or not row[k].strip() for k in fields):
            raise ValueError(f"核对表第 {index} 项缺少节标题、来源、考点或状态")
        section = row["section"]
        status = row["status"]
        if status not in ("verified", "pending", "excluded", "corrected", "skipped"):
            raise ValueError(f"核对表第 {index} 项状态无效")
        if status in ("corrected", "skipped") and "id" not in row:
            raise ValueError(f"核对表第 {index} 项缺少原件编号")
        if status != "verified" and (not isinstance(row.get("note"), str) or not row["note"].strip()):
            raise ValueError(f"核对表第 {index} 项缺少处理依据")
        row["pages"] = []
        if section not in sections:
            problems.append(f"核对表第 {index} 项找不到节标题 {section}")
            continue
        if status in ("excluded", "skipped"):
            continue
        found.add(section)
        if not isinstance(row.get("anchor"), str) or not compact(row["anchor"]):
            raise ValueError(f"核对表第 {index} 项缺少正文定位短语")
        anchor = compact(row["anchor"])
        pages = sections[section]
        text = "".join(pages.values())
        pos = text.find(anchor)
        if pos < 0 or text.find(anchor, pos + 1) >= 0:
            reason = "缺失" if pos < 0 else "重复"
            problems.append(f"核对表第 {index} 项定位{reason} {section} {row['item']} {row['anchor']}")
            continue
        if status == "pending" and "id" not in row and "待核对" not in text:
            problems.append(f"核对表第 {index} 项缺少待核对标记 {section} {row['item']}")
        marker = {"corrected": "订正", "pending": "待核对"}.get(status)
        if marker and "id" in row and compact(f"[{marker} {row['id']}]") not in anchor:
            problems.append(f"核对表第 {index} 项定位短语须包含 [{marker} {row['id']}]")
        offset = 0
        for number, part in pages.items():
            if offset < pos + len(anchor) and offset + len(part) > pos:
                row["pages"].append(number)
            offset += len(part)
    markers = set()
    for section, pages in sections.items():
        if section not in found:
            problems.append(f"缺少核对记录 {section}")
        body = "".join(pages.values())
        for marker, key in re.findall(r"\[(订正|待核对)([A-Za-z0-9_-]+)\]", body):
            marker_key = (section, marker, key)
            if marker_key in markers:
                problems.append(f"正文标记重复 {section} {marker} {key}")
            markers.add(marker_key)
        if "本节小结核对要点" not in body:
            problems.append(f"缺少节末小结 {section}")
    for row in rows:
        if "id" in row and row["status"] in ("corrected", "pending"):
            marker = "订正" if row["status"] == "corrected" else "待核对"
            markers.discard((row["section"], marker, compact(str(row["id"]))))
    for section, marker, key in sorted(markers):
        problems.append(f"正文标记未登记 {section} {marker} {key}")
    return rows


def audit(folder, coverage=None, sources=None):
    data = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    layout = data.get("layout", "toc")
    log = (folder / "notes.log").read_text(encoding="utf8", errors="replace")
    problems = [line for line in log.splitlines() if re.search(
        r"Missing character|Overfull|undefined|^! |Rerun to get|LaTeX Error", line, re.I)]
    warnings = [line for line in log.splitlines() if "Warning:" in line or "Underfull" in line]
    headings = []
    math_indices = set()
    for part in data["chapters"]:
        math_indices.update(len(headings) + index for index in part.get("math_headings", []))
        headings.extend(part["headings"])
    captions = [cap for part in data["chapters"] for cap in part["figures"]]
    fonts = {}
    pages = []
    selected = set()
    with fitz.open(folder / "notes.pdf") as doc:
        entries = doc.get_toc(simple=False)
        bookmarks = [entry[:3] for entry in entries]
        if list(map(compact, headings)) != [compact(b[1]) for b in bookmarks]:
            problems.append("书签与章节顺序不符")
        if not bookmarks or (layout == "compact" and bookmarks[0][2] != 1) or (
                layout == "toc" and bookmarks[0][2] < 2):
            problems.append("正文起始页异常")
        selected.update((1, len(doc)))
        if entries and len(entries) == len(headings) and math_indices:
            labels = (printed_headings if layout == "toc" else compact_headings)(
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
            citation = re.search(
                r"(?:出自|摘自|引自|对应|来源[:：])(?:教材|课件|讲义|PPT)|"
                r"(?:教材|课件|讲义|PPT)第?\d+(?:[-–—、,]\d+)*页|[（(]来源[:：]",
                texts[-1], re.I)
            if citation:
                problems.append(f"第 {n} 页疑似保留出处，请核对并改写：{citation[0]}")
            if "\ufffd" in body:
                problems.append(f"第 {n} 页有替换字符")
            blocks = page.get_text("dict")["blocks"]
            images = [block for block in blocks if block["type"] == 1]
            if not body.strip() and not images:
                problems.append(f"第 {n} 页空白")
            content = [b for b in blocks if b["bbox"][1] < rect.height - 36]
            if n == len(doc) and content and max(b["bbox"][3] for b in content) < rect.height * .3:
                warnings.append(f"第 {n} 页正文不足三成，检查表格尾行或孤行")
            if any(b["bbox"][0] < 41 or b["bbox"][2] > rect.width - 39 for b in blocks):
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
        if compact(data["title"]) not in texts[0]:
            problems.append("首页缺标题")
        if layout == "toc":
            toc = "".join(texts[:bookmarks[0][2]-1]) if bookmarks else texts[0]
            if "目录" not in texts[0]:
                problems.append("首页缺目录")
            for (_, title, number), label in zip(bookmarks, labels):
                match = re.search(re.escape(compact(label)) + r"\.*" + str(number), toc)
                if match:
                    toc = toc[match.end():]
                else:
                    problems.append(f"目录页码需复查 {title} {number}")
            if toc:
                problems.append("目录有多余条目或页码异常")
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
        records = []
        review = None
        if coverage:
            try:
                sections = section_pages(doc, bookmarks, labels)
                records = check_coverage(coverage, sections, problems)
                if sources:
                    review = check_sources(sources, records, problems)
                elif any("id" in row for row in records):
                    problems.append("带编号的核对记录需要原件清单")
                else:
                    warnings.append("未提供原件清单，未检查课件冲突与例题漏项")
            except (ValueError, OSError) as error:
                problems.append(f"核对表异常 {error}")
        preview(doc, folder / "preview", selected)
    result = {"layout": layout, "coverage": records, "source_review": review,
              "pages": pages, "bookmarks": bookmarks, "fonts": list(fonts.values()),
              "figures_per_chapter": [len(c["figures"]) for c in data["chapters"]],
              "summary_count": full.count("本节小结核对要点"), "pending": full.count("待核对"),
              "warnings": warnings, "problems": list(dict.fromkeys(problems))}
    (folder / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print("Pages:", len(pages), "Images:", len(captions), "Warnings:", len(warnings))
    if review:
        print("原件复核范围", review["scope"])
        for item in review["items"]:
            if item.get("status") and item["status"] != "verified":
                print(item["status"], item["id"], item["source"], item["item"], item["note"])
    elif coverage:
        print("未完成原件清单比对")
    for message in result["problems"]:
        print(message)
    return bool(problems)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--coverage", type=Path, help="逐条核对表 JSON")
    parser.add_argument("--sources", type=Path, help="写作前独立登记的例题与冲突清单")
    parser.add_argument("--publish", type=Path, help="自检通过后仅复制 PDF 到指定交付路径")
    args = parser.parse_args()
    if args.coverage and not args.sources:
        sibling = args.coverage.with_name("review.json")
        if sibling.is_file():
            args.sources = sibling
    if args.sources and not args.coverage:
        parser.error("--sources 需要同时指定 --coverage")
    if args.publish and not args.sources:
        parser.error("发布前请提供 --coverage 和原件清单 --sources，旧稿可先单独自检")
    if audit(args.folder, args.coverage, args.sources):
        raise SystemExit(1)
    if args.publish:
        target = args.publish
        if target.suffix.lower() != ".pdf" or target.is_symlink():
            parser.error("交付路径须为普通 PDF 文件")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as staging:
            copy = Path(staging) / "notes.pdf"
            shutil.copyfile(args.folder / "notes.pdf", copy)
            copy.replace(target)
        print("PDF:", target)
