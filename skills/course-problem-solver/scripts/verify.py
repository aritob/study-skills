"""Validate the independent question list and run explicitly selected Python checks."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    def unique(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError(f"重复键 {key}")
            obj[key] = value
        return obj
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def require(obj, *keys):
    for key in keys:
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError(f"{obj.get('id', '')} 缺少 {key}")


def units(q):
    return q.get("parts", [q])


def load(index, answers):
    qs, rows = read(index), read(answers)
    ids, tasks, checks = set(), [], []
    if not isinstance(qs, list) or not qs or not isinstance(rows, dict):
        raise ValueError("清单须为非空数组，答案须为对象")
    titles = set()
    for q in qs:
        require(q, "id", "group", "title", "source", "basis")
        title = (chapter_title(q["group"]), numbered_title(q["title"]))
        if title in titles:
            raise ValueError("组内题目标题重复 " + q["title"])
        titles.add(title)
        if q["id"] in ids or not isinstance(units(q), list) or not units(q):
            raise ValueError("题号重复或小问列表无效 " + q["id"])
        ids.add(q["id"])
        labels = set()
        for u in units(q):
            require(u, "id")
            if u is not q:
                require(u, "label")
                if u["label"] in labels or u["id"] in ids:
                    raise ValueError("小问重复 " + u["id"])
                ids.add(u["id"])
                labels.add(u["label"])
            key = u["id"]
            tasks.append(key)
            if key not in rows:
                raise ValueError("漏题或漏小问 " + key)
            row = rows[key]
            require(row, "steps", "answer")
            if "narrative" in row:
                require(row, "narrative")
                detail_text(row)
            else:
                require(row, "why", "review")
            if u is not q and "detail_label" in u:
                if not isinstance(u["detail_label"], str):
                    raise ValueError(key + " 的 detail_label 须为字符串")
                if not u["detail_label"].strip():
                    require(row, "anchor")
                    if row["anchor"] not in detail_text(row):
                        raise ValueError(key + " 缺少详细版定位短语")
            if u.get("multistep") and ("narrative" not in row or "[[expand]]" in row["narrative"]):
                require(row, "expand")
            if u.get("multistep") and row.get("narrative", "").strip() in ("[[answer]]", "[[display]]"):
                raise ValueError(key + " 多步题缺少推导")
            if row.get("join") and any("\n" in row[k] or row[k].startswith(("|", "@", chr(96)*3, "$$"))
                                       for k in ("steps", "answer")):
                raise ValueError(key + " 仅行内步骤和结果可合并")
            if type(u.get("check")) is not bool:
                raise ValueError(key + " 缺少布尔字段 check")
            if u["check"]:
                checks.append(key)
            if u.get("official"):
                require(row, "comparison")
    if set(rows) != set(tasks):
        raise ValueError(f"清单外答案 {set(rows)-set(tasks)}")
    return qs, rows, checks


def snapshot(index, answers):
    return [digest(p.read_bytes()) for p in (index, answers)]


def validated(index, answers, report):
    qs, rows, checks = load(index, answers)
    data = read(report)
    if data["inputs"] != snapshot(index, answers) or set(data["tests"]) != set(checks):
        raise ValueError("清单或答案变更，须重新验算")
    for key in checks:
        test = data["tests"][key]
        if test.get("ok") is not True or test["answer"] != rows[key]["answer"]:
            raise ValueError("验算记录不匹配 " + key)
    return qs, rows


def joined(row):
    steps, answer = row["steps"], row["answer"]
    # Merge only identical left sides in simple equalities, preserving units and qualifiers.
    first, last = [re.fullmatch(r"\$([^=$]+)=([^$]+)\$[。.]?", s) for s in (steps, answer)]
    if first and last and first[1] == last[1]:
        return f"${first[1]}={first[2]}={last[2]}$。"
    return steps + " " + answer


def detail_text(row):
    """Keep the verified answer immutable while letting the author compose around it."""
    if "narrative" not in row:
        return "\n\n".join(row[k] for k in ("why", "steps", "expand", "answer", "review")
                           if row.get(k))
    body = row["narrative"]
    if body.count("[[answer]]") + body.count("[[display]]") != 1:
        raise ValueError("详细版每个作答单元必须引用一次 [[answer]] 或 [[display]]")
    # Preserve shared illustrations, code and uncertainty notes.
    if "[[steps]]" not in body and any(marker in row["steps"] for marker in
                                       ("@fig|", "@single|", chr(96)*3, "[待核对", "[补充")):
        raise ValueError("含题图、代码、疑点或补充的步骤须引用 [[steps]]")
    def substitute(match):
        name = match[1]
        if name == "display":
            formula = re.fullmatch(r"\$([^$\n]+)\$[。.]?", row["answer"])
            if not formula or match[0] not in body.splitlines():
                raise ValueError("[[display]] 须独占一行，答案须为单个行内公式")
            return "$$\n" + formula[1] + "\n$$"
        if name not in ("steps", "expand", "answer") or not row.get(name):
            raise ValueError("无效或缺失的详细版字段 " + name)
        return row[name]
    return re.sub(r"\[\[(\w+)\]\]", substitute, body)


def chapter_title(text):
    """Normalize explicit chapter numbers only. A paper or topic can be unnumbered."""
    m = re.fullmatch(r"第\s*(\d+|[零〇一二三四五六七八九十百两]+)\s*章[\s:：、]*(.*)", text.strip())
    if not m:
        return text.strip()
    digits = "零一二三四五六七八九"
    raw = m[1].replace("〇", "零").replace("两", "二")
    if raw.isdecimal():
        number = int(raw)
    elif "百" not in raw and "十" not in raw:
        number = int("".join(str(digits.index(c)) for c in raw))
    else:
        number = current = 0
        for c in raw:
            if c in digits:
                current = digits.index(c)
            else:
                number += (current or 1) * (100 if c == "百" else 10)
                current = 0
        number += current
    return f"第{number}章 {m[2]}".rstrip()


def numbered_title(text):
    """Retain original question and part IDs, including leading zeros."""
    text = text.strip()
    m = re.fullmatch(r"(第\s*\d+\s*题|[（(]\d+[）)]|\d+(?:[.．]\d+)+)\s*(.*)", text)
    if not m:
        return text
    prefix = re.sub(r"\s+", "", m[1]).replace("．", ".")
    return (prefix + " " + m[2]).rstrip()


def detail_solution(q, rows):
    lines = ["**解**"]
    comparisons = []
    for u in units(q):
        row = rows[u["id"]]
        if u is not q:
            label = u.get("detail_label", u["label"]).strip()
            if label:
                lines.append("@part " + numbered_title(label))
        lines.append(detail_text(row))
        if row.get("comparison"):
            comparisons.append((u["label"] + "　" if u is not q else "") + row["comparison"])
    if comparisons:
        lines.append("参考答案核对　" + "\n".join(comparisons))
    if q.get("show_basis", True):
        lines.append("参考　" + q["basis"])
    return lines


def render(qs, rows, mode):
    chapters = []
    last = None
    for q in qs:
        group = chapter_title(q["group"])
        if group != last:
            last = group
            chapters.append(["# " + last])
        lines = chapters[-1]
        lines.append("## " + numbered_title(q["title"]))
        if q.get("given"):
            lines.append(q["given"])
        if mode == "detail":
            lines.extend(detail_solution(q, rows))
            continue
        for u in units(q):
            row = rows[u["id"]]
            if u is not q:
                lines.append("@part " + numbered_title(u["label"]))
            if row.get("join"):
                lines.append(joined(row))
            else:
                lines.extend([row["steps"], row["answer"]])
            if row.get("comparison") and row.get("disputed"):
                lines.append("**参考答案核对**　" + row["comparison"])
    return ["\n\n".join(lines) + "\n" for lines in chapters]


def artifacts(folder, count, engine):
    for i in range(1, count + 1):
        for ext in ("md", "tex"):
            yield folder / f"part-{i}.{ext}"
    yield folder / "solutions.tex"
    if engine != "source":
        yield folder / "solutions.pdf"
        yield folder / "solutions.log"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--test", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    inputs = snapshot(args.index, args.answers)
    qs, rows, checks = load(args.index, args.answers)
    report = {"inputs": inputs, "tests": {}}
    if checks:
        if not args.test:
            parser.error("需要独立 Python 验算程序")
        report["script"] = digest(args.test.read_bytes())
        proc = subprocess.run([sys.executable, "-I", "-X", "utf8", str(args.test.resolve()),
                               str(args.answers.resolve())], capture_output=True, timeout=120)
        if proc.returncode:
            raise ValueError(proc.stderr.decode("utf8", "replace"))
        results = json.loads(proc.stdout)
        if set(results) != set(checks):
            raise ValueError(f"验算项不匹配 {set(results)^set(checks)}")
        for key in checks:
            item = results[key]
            require(item, "evidence", "answer")
            if item.get("ok") is not True or item["answer"] != rows[key]["answer"]:
                raise ValueError(f"验算失败 {key} {item}")
        report["tests"] = results
    if inputs != snapshot(args.index, args.answers):
        raise ValueError("验算过程中输入已变更")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(len(qs), "questions,", len(rows), "units,", len(checks), "Python checks passed")


if __name__ == "__main__":
    main()
