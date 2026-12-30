"""Publish audited editions and a portable source archive from a dedicated work directory."""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from check import audit
from verify import digest, read, validated


def local(root, name):
    path = (root / name).resolve(strict=True)
    if Path(name).is_absolute() or ".." in Path(name).parts or not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"仅允许工作目录内的相对文件路径 {name}")
    return path


def figure_path(name):
    path = Path(name)
    return path if path.parts[0] == "figures" else Path("figures") / path


def markdown(body, captions):
    result = []
    code = math = False
    for line in body.splitlines():
        if line.startswith(chr(96) * 3):
            code = not code
        elif not code:
            if line == "$$":
                line = "\\end{aligned}\n$$" if math else "$$\n\\begin{aligned}"
                math = not math
            elif line.startswith("@part "):
                line = "### " + line[6:]
            elif line.startswith(("@fig|", "@single|")):
                _, path, caption, source = (v.strip() for v in line.split("|", 3))
                line = f"![{caption}](<{figure_path(path).as_posix()}>)\n\n{next(captions)}\n"
        result.append(line)
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=["both", "brief", "detail"], default="both")
    parser.add_argument("--include", action="append", default=[], help="额外绘图数据或脚本，相对工作目录")
    args = parser.parse_args()
    root = args.work.resolve()
    files = {name: local(root, name) for name in ("index.json", "answers.json", "verified.json")}
    qs, rows = validated(*files.values())
    report = read(files["verified.json"])
    if report["tests"]:
        files["tests.py"] = local(root, "tests.py")
        if digest(files["tests.py"].read_bytes()) != report["script"]:
            raise ValueError("验算程序已改动")
    for item in args.include:
        files[Path(item).as_posix()] = local(root, item)
    modes = ("brief", "detail") if args.mode == "both" else (args.mode,)
    options = None
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        for mode in modes:
            folder = root / "out" / mode
            if audit(folder, qs, rows, mode):
                raise ValueError("请先修复自检问题")
            manifest = read(folder / "manifest.json")
            if options is not None and manifest["options"] != options:
                raise ValueError("双版构建参数不一致")
            options = manifest["options"]
            title = manifest["title"]
            if re.search(r'[\\/:*?"<>|\x00-\x1f]', title):
                raise ValueError("标题中含文件名不支持的字符")
            body = []
            for i, chapter in enumerate(manifest["chapters"], 1):
                body.append((folder / f"part-{i}.md").read_text(encoding="utf8"))
                for name, stamp in chapter["assets"].items():
                    source = local(root, name)
                    if digest(source.read_bytes()) != stamp:
                        raise ValueError(f"图片已改动 {name}")
                    key = Path(name).as_posix()
                    files[key] = source
                    target = stage / figure_path(key)
                    if target.exists() and digest(target.read_bytes()) != stamp:
                        raise ValueError(f"配图重名 {name}")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())
            captions = (cap for part in manifest["chapters"] for cap in part["figures"])
            (stage / (title + ".md")).write_text(markdown("\n".join(body), captions), encoding="utf8")
            (stage / (title + ".pdf")).write_bytes((folder / "solutions.pdf").read_bytes())
            for name in manifest["files"]:
                if Path(name).suffix in (".tex", ".png", ".md"):
                    files[f"out/{mode}/{name}"] = local(root, f"out/{mode}/{name}")
        skill = Path(__file__).resolve().parents[1]
        for name in ("SKILL.md", "references/print.tex", "references/format.md",
                     "scripts/verify.py", "scripts/build.py", "scripts/check.py",
                     "scripts/plot.py", "scripts/package.py"):
            files["skill/" + name] = skill / name
        with ZipFile(stage / "题解源稿.zip", "x", compression=ZIP_DEFLATED) as archive:
            for name, path in files.items():
                archive.write(path, name)
            archive.writestr("options.json", json.dumps(dict(options, mode=args.mode), ensure_ascii=False, indent=2))
        deliver = [(p, args.out / p.relative_to(stage)) for p in stage.rglob("*") if p.is_file()]
        for _, dest in deliver:
            if dest.exists() or not dest.resolve().is_relative_to(args.out.resolve()):
                raise ValueError(f"请换用新的交付位置 {dest}")
        for src, dest in deliver:
            dest.parent.mkdir(exist_ok=True, parents=True)
            with dest.open("xb") as stream:
                stream.write(src.read_bytes())
        print("Published", args.out)


if __name__ == "__main__":
    main()
