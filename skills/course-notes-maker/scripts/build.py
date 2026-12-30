"""Build a print-ready PDF from ordered chapter files."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageOps

TEMPLATE = Path(__file__).resolve().parents[1] / "references" / "print.tex"
FENCE = chr(96) * 3
ESCAPE = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "\\": r"\textbackslash{}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}", "<": r"\textless{}", ">": r"\textgreater{}",
    "|": r"\textbar{}",
}


def plain(text):
    return "".join(ESCAPE.get(char, char) for char in text)


def split_math(text):
    parts = re.split(r"(?<!\\)\$", text)
    if len(parts) % 2 == 0:
        raise ValueError("行内公式的 $ 未配对")
    return parts


def prose(text):
    return text.replace(r"\$", "$").replace(r"\*", "*")


def inline(text):
    return render_inline(split_math(text))


def render_inline(parts, *, math_scale=None):
    # Pair markers only in prose, allowing an entire formula inside a bold span.
    tokens = []
    markers = []
    for i, part in enumerate(parts):
        if i % 2:
            formula = r"\(" + part + r"\)"
            # Use cached body math fonts at the requested heading size.
            if math_scale:
                formula = r"\scalebox{" + math_scale + r"}{\normalsize " + formula + "}"
            tokens.append(formula)
            continue
        for segment in re.split(r"((?<!\\)\*\*)", part):
            if segment == "**":
                markers.append(len(tokens))
            tokens.append(plain(prose(segment)))
    for start, end in zip(markers[::2], markers[1::2]):
        tokens[start], tokens[end] = r"\textbf{", "}"
    return "".join(tokens)


def numbered_heading(text, level, numbers, chapter):
    """Keep explicit course numbers, filling in omitted levels in document order."""
    if level == 1:
        if numbers:
            raise ValueError("每个文件只能有一个章标题")
        match = re.match(r"第\s*(\d+)\s*章|(\d+)(?:[.．]\d+)*(?=\s)", text)
        if not match and re.match(r"第\s*[零〇一二三四五六七八九十百两]+\s*章", text):
            raise ValueError(f"请把章号改为阿拉伯数字：{text}")
        number = int(match[1] or match[2]) if match else chapter
        prefix = f"第{number}章"
    else:
        if len(numbers) < level - 1:
            raise ValueError(f"标题缺少上级：{text}")
        match = re.match(r"\d+(?:[.．]\d+)+(?![\d.．])", text)
        if match:
            parts = [int(n) for n in re.split(r"[.．]", match[0])]
            if parts[:-1] != numbers[:level - 1]:
                raise ValueError(f"编号与标题层级或上级不符：{text}")
            number = parts[-1]
        else:
            number = numbers[level - 1] + 1 if len(numbers) >= level else 1
        if len(numbers) >= level and number <= numbers[level - 1]:
            raise ValueError(f"标题编号重复或倒序：{text}")
        prefix = ".".join(map(str, numbers[:level - 1] + [number]))
    numbers[level - 1:] = [number]
    if match:
        text = text[match.end():].lstrip(" \t　:：、").strip()
    if not text:
        raise ValueError(f"{prefix} 缺少标题名称")
    return prefix, text


def heading(prefix, text):
    parts = split_math(text)
    label = "".join(prose(s) if i % 2 == 0 else
                    re.sub(r"([_^])\{([^{}]+)\}", r"\1\2", s)
                    for i, s in enumerate(parts))
    label = prefix + " " + label
    # XeCJK can discard a literal space between two Chinese characters.
    printed = prefix
    if prefix.startswith("第"):
        printed = r"\mbox{第}\mbox{" + prefix[1:-1] + r"}\mbox{章}"
    scale = "1.333333" if prefix.startswith("第") else "1.142857"
    rendered = printed + r"\ " + render_inline(parts, math_scale=scale)
    return r"\texorpdfstring{" + rendered + "}{" + plain(label) + "}", label, len(parts) > 1


def paragraph(line, compact):
    if compact:
        point = re.fullmatch(r"(\d+\.)\s+(.+)", line)
        subpoint = re.fullmatch(r"（(\d+)）\s*(.+)", line)
        if point or subpoint:
            command = r"\pt" if point else r"\subpt"
            label, body = (point or subpoint).groups()
            return command + "{" + label + "}{" + inline(body) + "}"
    return inline(line) + r"\par"


def table(lines):
    rows = [re.split(r"(?<!\\)\|", line[1:-1]) for line in lines]
    count = len(rows[0])
    if len(rows) < 3 or any(len(row) != count for row in rows):
        raise ValueError("表格缺少正文或列数不一致")
    if not all(re.fullmatch(r"\s*:?-{3,}:?\s*", s) for s in rows[1]):
        raise ValueError("表头后须有分隔行")
    rows.pop(1)
    weights = []
    for column in zip(*rows):
        lengths = [sum(2 if ord(c) > 255 else 1 for c in s.strip()) for s in column]
        weights.append(max(7, min(44, .6 * max(lengths) + .4 * sum(lengths) / len(lengths))))
    available = 17.5 - .28 * count - .05 * (count + 1)
    cols = "|".join(r">{\raggedright\arraybackslash}p{%.3fcm}" %
                    (available * w / sum(weights)) for w in weights)
    body = []
    for index, row in enumerate(rows):
        cells = [inline(s.strip().replace(r"\|", "|")) for s in row]
        if not index:
            cells = [r"\textbf{" + s + "}" for s in cells]
        # Keep the last two data rows together when a table spans pages.
        end = r" \\* \hline" if index > 0 and index == len(rows) - 2 else r" \\ \hline"
        body.append(" & ".join(cells) + end)
    header = r"\hline " + body[0]
    return "\n".join([r"\begingroup\small\setlength{\tabcolsep}{4pt}",
                      r"\begin{longtable}{|" + cols + "|}", header, r"\endfirsthead",
                      header, r"\endhead", *body[1:], r"\end{longtable}", r"\endgroup"])


def code_line(line):
    # Preserve spaces and permit visual breaks even inside a long identifier.
    line = line.expandtabs(4)
    indent = len(line) - len(line.lstrip(" "))
    tokens = []
    for token in re.findall(r" +|[^ ]+", line):
        if token.startswith(" "):
            tokens.append(r"\hspace*{%d\codeunit}\allowbreak{}" % len(token))
        else:
            tokens.append(r"\penalty 300 ".join(plain(c) for c in token))
    return (r"\hangafter=1\hangindent=%d\codeunit\noindent\strut " % min(indent + 2, 24)
            + "".join(tokens) + r"\par")


def figures(lines, folder, output, chapter, data):
    groups = []
    for line in lines:
        directive, path, caption, source = [s.strip() for s in line.split("|", 3)]
        if not all((path, caption, source)):
            raise ValueError("插图须提供文件、图题和来源")
        number = len(data["figures"]) + 1
        name = f"image-{chapter}-{number}.png"
        with Image.open(folder / path) as original:
            im = ImageOps.exif_transpose(original).convert("RGBA")
            base = Image.new("RGB", im.size, "white")
            base.paste(im, mask=im.getchannel("A"))
            base.convert("L").save(output / name)
            wide = im.width / im.height >= 3.15 or directive == "@single"
        label = f"图 {data.get('chapter_number', chapter)}-{number} {caption}"
        data["figures"].append(label)
        data.setdefault("figure_sources", []).append(source)
        if groups and len(groups[-1]) == 1 and not groups[-1][0][2] and not wide:
            groups[-1].append((name, label, wide))
        else:
            groups.append([(name, label, wide)])
    result = []
    for group in groups:
        width, height = ("0.485", "5.5") if len(group) == 2 else ("0.98", "6.5")
        cells = []
        for name, label, _ in group:
            cells.append(r"\begin{minipage}[c]{" + width + r"\linewidth}\centering" +
                         r"\includegraphics[width=\linewidth,height=" + height +
                         r"cm,keepaspectratio]{" + name + "}" +
                         r"\par\vspace{1.5pt}{\small " + plain(label) + r"}\end{minipage}")
        result.append(r"\par\vspace{1pt}\noindent " + "\\hfill\n".join(cells) +
                      r"\par\vspace{1pt}")
    return "\n".join(result)


def chapter_tex(path, output, chapter, data, compact=False):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not next((s for s in lines if s.strip()), "").startswith("# "):
        raise ValueError(f"{path} 须以章标题开头")
    result = []
    numbers = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line:
            continue
        match = re.fullmatch(r"(#{1,3})\s+(.+)", line)
        if match:
            level = len(match[1])
            prefix, name = numbered_heading(match[2], level, numbers, chapter)
            title, label, has_math = heading(prefix, name)
            data["chapter_number"] = numbers[0]
            command = ("section", "subsection", "subsubsection")[level - 1]
            result.append(r"\phantomsection" + "\\" + command + "*{" + title + "}")
            if level < 3:
                if has_math:
                    data.setdefault("math_headings", []).append(len(data["headings"]))
                data["headings"].append(label)
                result.append(r"\addcontentsline{toc}{" + command + "}{" + title + "}")
        elif line.startswith(FENCE) or line == "$$":
            code = line.startswith(FENCE)
            end = FENCE if code else "$$"
            begin = i
            while i < len(lines) and lines[i].strip() != end:
                i += 1
            if i == len(lines) or i == begin:
                raise ValueError(f"{path}:{begin} 空块或缺少结束标记 {end}")
            block = lines[begin:i]
            i += 1
            if code:
                data["code"].append(block)
                result.extend([r"\codebegin", *map(code_line, block), r"\codeend"])
            else:
                result.extend([r"\begin{equation*}\begin{aligned}", *block,
                               r"\end{aligned}\end{equation*}"])
        elif line.startswith(("|", "@fig|", "@single|")):
            is_table = line.startswith("|")
            prefixes = ("|",) if is_table else ("@fig|", "@single|")
            group = [line]
            while i < len(lines) and lines[i].strip().startswith(prefixes):
                group.append(lines[i].strip())
                i += 1
            if is_table:
                if not all(s.endswith("|") for s in group):
                    raise ValueError("表格行须以 | 结束")
                result.append(table(group))
            else:
                result.append(figures(group, path.parent, output, chapter, data))
        else:
            if line.startswith(("#", "@fig", "@single", "$$")):
                raise ValueError(f"{path}:{i} 格式错误")
            result.append(paragraph(line, compact))
    return "\n".join(result)


def compile_pdf(engine, output, offline):
    tectonic = os.environ.get("CODEX_TECTONIC_PATH") or shutil.which("tectonic")
    xelatex = shutil.which("xelatex")
    if engine == "auto":
        engine = "xelatex" if xelatex else "tectonic"
    if engine == "xelatex" and xelatex:
        cmd = [xelatex, "-interaction=nonstopmode", "-no-shell-escape", "-halt-on-error", "notes.tex"]
        def references():
            return [p.read_bytes() if p.exists() else b"" for p in
                    (output / "notes.aux", output / "notes.toc", output / "notes.out")]

        for _ in range(4):
            before = references()
            subprocess.run(cmd, cwd=output, check=True)
            if before == references():
                break
        else:
            raise RuntimeError("目录或引用未收敛")
    elif engine == "tectonic" and tectonic:
        env = os.environ.copy()
        if sys.platform == "win32" and not env.get("FONTCONFIG_FILE"):
            fonts = (Path(env["WINDIR"]) / "Fonts").as_posix()
            config = output / "fonts.conf"
            config.write_text(f'<fontconfig><dir>{fonts}</dir><cachedir prefix="relative">'
                              'font-cache</cachedir></fontconfig>', encoding="utf-8")
            env["FONTCONFIG_FILE"] = str(config)
        cmd = [tectonic, "--keep-logs", "--keep-intermediates", "--outdir", ".", "notes.tex"]
        if offline:
            cmd.insert(1, "-C")
        subprocess.run(cmd, cwd=output, check=True, env=env)
    else:
        raise RuntimeError(f"找不到 {engine}，请检查引擎路径")
    print("Engine:", engine, "PDF:", output / "notes.pdf")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapters", type=Path, nargs="+")
    parser.add_argument("--title", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--layout", choices=["toc", "compact"], default="compact",
                        help="默认 compact 首页正文和两级书签，toc 额外生成纸面目录")
    parser.add_argument("--engine", choices=["auto", "xelatex", "tectonic", "source"], default="auto")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--cjk", default="FandolSong-Regular")
    parser.add_argument("--latin", default="Latin Modern Roman")
    parser.add_argument("--mono", default="Latin Modern Mono")
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = {"title": args.title, "layout": args.layout, "chapters": []}
    inputs = []
    for index, path in enumerate(args.chapters, 1):
        data = {"headings": [], "figures": [], "code": []}
        content = chapter_tex(path, output, index, data, args.layout == "compact")
        name = f"part-{index}.tex"
        (output / name).write_text(content, encoding="utf-8")
        inputs.append(r"\input{" + name + "}")
        manifest["chapters"].append(data)
    captions = [caption.split(" ", 2)[1] for part in manifest["chapters"]
                for caption in part["figures"]]
    if len(set(captions)) != len(captions):
        raise ValueError("图号重复，请检查章标题及分章文件顺序")
    template = TEMPLATE.read_text(encoding="utf-8")
    opening = r"\tableofcontents" + "\n" + r"\clearpage"
    if args.layout == "compact":
        opening = r"\vspace{4pt}"
    for key, value in (("CJK", args.cjk), ("LATIN", args.latin), ("MONO", args.mono),
                       ("OPENING", opening), ("TITLE", plain(args.title)),
                       ("CHAPTERS", "\n".join(inputs))):
        template = template.replace("@@" + key + "@@", value)
    (output / "notes.tex").write_text(template, encoding="utf-8")
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    if args.engine != "source":
        compile_pdf(args.engine, output, args.offline)


if __name__ == "__main__":
    main()
