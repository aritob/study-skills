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
        title = (q["group"], q["title"])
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
            require(row, "steps", "answer", "why", "review")
            if u.get("multistep"):
                require(row, "expand")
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


def render(qs, rows, mode):
    chapters = []
    last = None
    for q in qs:
        if q["group"] != last:
            last = q["group"]
            chapters.append(["# " + last])
        lines = chapters[-1]
        lines.append("## " + q["title"])
        if q.get("given"):
            lines.append(q["given"])
        if mode == "detail":
            lines.append("**考点出处**　" + q["basis"])
        for u in units(q):
            row = rows[u["id"]]
            if u is not q:
                lines.append("@part " + u["label"])
            if mode == "detail":
                lines.append("**思路**　" + row["why"])
            if mode == "brief" and row.get("join"):
                lines.append(joined(row))
            else:
                lines.append(row["steps"])
            if mode == "detail" and row.get("expand"):
                lines.append(row["expand"])
            if mode != "brief" or not row.get("join"):
                lines.append(row["answer"])
            if row.get("comparison") and (mode == "detail" or row.get("disputed")):
                lines.append("**参考答案核对**　" + row["comparison"])
            if mode == "detail":
                lines.append("**易错与检验**　" + row["review"])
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
