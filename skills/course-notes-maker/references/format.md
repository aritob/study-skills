# 输入格式与调用

从课程目录运行。SKILL 替换为技能的绝对路径，示例中的文件名和目录均可替换。Windows PowerShell 可先设置 $skill = "$HOME/.agents/skills/course-notes-maker"，再用 python "$skill/scripts/脚本名.py"。使用能导入所需库的 Python 3.10 及以上解释器。资料提取需要 lxml 和 PyMuPDF，排版需要 Pillow，自检需要 PyMuPDF 和 Pillow。先检查本机依赖和字体，使用现有可用环境。

## 盘点与分批读取

~~~text
python SKILL/scripts/inventory.py --out work/sources slides.pptx book.pdf
python SKILL/scripts/inventory.py --out work/selection --pages 10-15 book.pdf
~~~

传入明确的文件列表，允许完整路径和同名文件。输出目录按文件顺序编号，索引记录原路径、页数、提取状态。PPTX 按演示顺序保存单页文字、表格、备注、公式线性文本和原图，标出小结候选及末尾页，人工检查续页。阅览原页确认公式、图层、不可读对象以及图像筛选结果。PDF 默认取书签与前 12 页，--pages 以文件页码选取闭区间。每页有原文和灰度预览，扫描页需另行 OCR。其他格式用可用的只读工具分段提取，保留定位信息。

## 章节稿格式

每个 UTF-8 文件对应一章，按命令行顺序合并。标题内手写编号，# 和 ## 入目录，### 为主题或小结。三级标题及正文均支持行内数学 $...$。例如 ## 2.1 $V_{TH}$ 计算，正文标题和目录排版为带下标的公式，书签及 manifest.json 的 headings 使用纯文本 2.1 V_TH 计算。math_headings 记录本章含公式的目录条目下标，从 0 起。

每行一个段落。正文及表格单元格用 **加粗** 标记重点，可包含完整行内公式，如 **条件 $n>0$**。字面美元符号写 \$，字面星号写 \*。纯文本自动转义，公式内部按 LaTeX 处理。独立公式用各占一行的 $$ 包围，内为 aligned 数学内容，长式按 & 和 \\ 分行。只传入核实过的数学表达式，不直接编译提取出的原始文本。表格以竖线分栏，单元格中的竖线写 \|。代码用三反引号围起，保留空格，制表符按四列展开。通常先把制表宽度核对为源语言要求。只支持下列简单语法，避免依赖完整 Markdown 的扩展。

### 脱敏局部示范

~~~~text
# 第 1 章 数据整理
## 1.1 样本均值 $\bar{x}$
### 计算与辨析
样本均值是各观测值之和除以样本量。设 **$n>0$**，$x_i$ 为第 $i$ 个观测值，结果与观测值同单位。
$$
\bar{x} &= \frac{1}{n}\sum_{i=1}^{n}x_i
$$
|项目|计算条件|
|---|---|
|总和|累加全部观测值|
|均值|样本量非零|
```python
def mean(values):
    if not values:
        raise ValueError("empty")
    return sum(values) / len(values)
```
### 本节小结核对要点
1. 先检查样本量。2. 区分总和与均值，核对单位。
~~~~

插图另起一行，写 @fig|相对章节文件的图片路径|简短图题|来源文件与页码。相邻指令自动配对，@single 强制独占一行。优先采用原图或清晰裁剪的 PNG，透明背景按白色合成。核对图题、原始编号和灰度可读性。

## 编译和自检

~~~text
python SKILL/scripts/build.py --title "课程复习笔记" --out work/print chapter-a.md chapter-b.md
python SKILL/scripts/check.py work/print
~~~

每次使用专门的编译目录，输出 notes.tex、分章 TeX、灰度图片、清单、日志与 notes.pdf。默认优先 XeLaTeX，缺失时用 Tectonic。--engine tectonic --offline 只用现有缓存。--engine source 仅生成源文件。可用 --cjk、--latin、--mono 指定首选字体缺失时的本地替代字体名称。没有对应引擎时按用户偏好选择可用方案，先验证样页。

自检输出 audit.json 和 preview/，异常时返回非零。检查报告、全页缩略图及代表性高清图。自动核验不能代替资料逐条比对、复杂数学与缩进的人工复核。确认后将 PDF 复制至指定交付名，保留可编辑源稿。
