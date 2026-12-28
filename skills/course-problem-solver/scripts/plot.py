"""Draw grayscale plots from explicit coordinates, interval values or vector endpoints."""
import argparse
from io import BytesIO
import math
from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from PIL import Image
from verify import read


def numbers(seq):
    if not seq or any(type(x) not in (int, float) or not math.isfinite(x) for x in seq):
        raise ValueError("需要非空有限数值数组")
    return seq


def plot(spec, dest):
    kind = spec["kind"]
    series = spec["series"]
    if not series or not all(s["label"].strip() for s in series):
        raise ValueError("每组数据须有标签")
    warnings.filterwarnings("error", message="Glyph .* missing from font")
    if spec.get("font"):
        plt.rcParams["font.family"] = spec["font"]
    plt.rcParams.update({"font.size": 10, "mathtext.fontset": "stix"})
    labels = []
    if kind == "vectors":
        fig, ax = plt.subplots(figsize=(5, 4), layout="constrained")
        ax.set_aspect("equal")
        points = {}
        for item in series:
            x, y = numbers(item["xy"])
            points.setdefault((x, y), []).append(item["label"])
        radius = max(math.hypot(*p) for p in points) or 1
        ax.set(xlim=(-1.35*radius, 1.35*radius), ylim=(-1.35*radius, 1.35*radius))
        ax.axhline(0, lw=.6, color=".6")
        ax.axvline(0, lw=.6, color=".6")
        for (x, y), names in points.items():
            if x or y:
                ax.annotate("", (x, y), (0, 0), arrowprops=dict(arrowstyle="-|>", color="k", lw=1.3))
            else:
                ax.plot(0, 0, "ko", ms=3)
            dx, dy = (0, 10 if y >= 0 else -10) if x or y else (0, -16)
            labels.append(ax.annotate(", ".join(names), (x, y), (dx, dy), textcoords="offset points",
                                      ha="center", va="center", bbox=dict(fc="white", ec="none", pad=.3)))
        ax.set_ylabel(spec["ylabel"])
    elif kind in ("step", "line"):
        x = numbers(spec["x"])
        if len(x) < 2 or any(a >= b for a, b in zip(x, x[1:])):
            raise ValueError("横坐标须严格递增")
        fig, axes = plt.subplots(len(series), 1, sharex=True, squeeze=False,
                                 figsize=(6.6, 1 + 1.05*len(series)), layout="constrained")
        for (ax,), item in zip(axes, series):
            y = numbers(item["y"])
            if len(y) != len(x) - int(kind == "step"):
                raise ValueError("数据长度与点数或区间数不符")
            ax.axhline(0, color=".5", lw=.6)
            if kind == "step":
                ax.stairs(y, x, baseline=None, color="k", lw=1.4)
                ax.set_xticks(x)
                if len(set(y)) <= 5:
                    ax.set_yticks(sorted(set(y)))
            else:
                ax.plot(x, y, color="k", lw=1.4)
            ax.set_xlim(x[0], x[-1])
            ax.grid(axis="x", linestyle="--", color=".7", lw=.6)
            ax.set_ylabel(item["label"])
            ax.margins(y=.16)
            ax.spines[["top", "right"]].set_visible(False)
    else:
        raise ValueError("kind 须为 step、line 或 vectors")
    ax.set_xlabel(spec["xlabel"])
    fig.canvas.draw()
    for group in [labels, ax.get_xticklabels(), *[a.get_yticklabels() for a in fig.axes]]:
        boxes = [label.get_window_extent() for label in group if label.get_visible()]
        if any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[:i]):
            raise ValueError("图中文字重叠，缩短标签或拆图")
    dest.parent.mkdir(exist_ok=True, parents=True)
    buf = BytesIO()
    fig.savefig(buf, dpi=300, format="png", bbox_inches="tight", pad_inches=.06)
    plt.close(fig)
    with Image.open(buf) as im:
        im.convert("L").save(dest, format="PNG")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.suffix.lower() != ".png":
        parser.error("输出须为 PNG")
    plot(read(args.spec), args.out)
