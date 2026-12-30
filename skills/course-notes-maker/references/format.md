# 输入格式与调用

从课程目录运行。SKILL 替换为技能的绝对路径，示例中的文件名和目录均可替换。Windows PowerShell 可先设置 $skill = "$HOME/.agents/skills/course-notes-maker"，再用 python "$skill/scripts/脚本名.py"。使用能导入所需库的 Python 3.10 及以上解释器。资料提取需要 lxml 和 PyMuPDF，排版需要 Pillow，自检需要 PyMuPDF 和 Pillow。先检查本机依赖和字体，使用现有可用环境。

## 盘点与分批读取

~~~text
python SKILL/scripts/inventory.py --out _work/course-notes/sources slides.pptx book.pdf
python SKILL/scripts/inventory.py --out _work/course-notes/selection --pages 10-15 book.pdf
~~~

传入明确的文件列表，允许完整路径和同名文件。输出目录按文件顺序编号，索引记录原路径、页数、提取状态。PPTX 按演示顺序保存单页文字、表格、备注、公式线性文本和原图，标出小结候选及末尾页，人工检查续页。阅览原页确认公式、图层、不可读对象以及图像筛选结果。PDF 默认取书签与前 12 页，--pages 以文件页码选取闭区间。每页有原文和灰度预览，扫描页需另行 OCR。其他格式用可用的只读工具分段提取，保留定位信息。

## 整页预览与原图裁剪

PDF 直接用盘点结果。PPTX 中由线条、标签、图形或多张图片组成的图，用 PowerPoint 或 LibreOffice 按原顺序导出一页一张的 PDF。检查隐藏页、动画和分页，逐页比对标题。脚本检查页数，顺序由人工确认。

~~~text
python SKILL/scripts/inventory.py --out _work/course-notes/slides --rendered-pdf slides.pdf slides.pptx
python SKILL/scripts/crop.py _work/course-notes/slides/index.json --source 1 --page 12 --box 80 140 850 530 --out _work/course-notes/chapters/figures/curve.png
~~~

在索引对应的预览 PNG 上按原尺寸读取左、上、右、下四个像素坐标，原点在左上角。资料编号从 1 起，页码用文件页码。脚本从原 PDF 按裁剪框高分辨率渲染，输出新 PNG。原件及页码只填在插图指令的来源字段。检查裁剪前后坐标轴、单位、图例、标注和箭头，留出边缘。灰度后若曲线难以区分，优先单图排版并在正文注明曲线对应关系。

## 逐条核对表

### 写作前独立登记原件

在工作目录新建 review.json。scope 写明实际查看的文件和页段，items 按原件顺序登记。逐页核实 inventory.py 的“例题候选”，补查未命中关键词的题图、扫描页、备注及答案续页。题目与答案合记一项，独立小问可分项。每个冲突另记一项，即使原题跳过也保留冲突。编号用稳定的英文字母、数字和连字符。后续增补沿用已有编号，禁止根据成稿反向生成清单。确实没有例题和冲突时，写明复核范围并用空数组。

~~~json
{
  "scope":"第4章课件第24、28–29页及对应解答",
  "items":[
    {"id":"E24","kind":"example","section":"4.1 差模与共模增益","source":"课件第24页","item":"共模上升后的工作区"},
    {"id":"C24","kind":"conflict","section":"4.1 差模与共模增益","source":"课件第24页","item":"1.73 加 0.2 原写 1.98"},
    {"id":"E28","kind":"example","section":"4.3 共模输入范围","source":"课件第28–29页","item":"考虑体效应求下限"},
    {"id":"C29","kind":"conflict","section":"4.3 共模输入范围","source":"课件第28–29页","item":"题给尺寸与答案不符"}
  ]
}
~~~

### 写作后记录处理结果

在 coverage.json 中为每个编号保留一行，沿用 id、section、source、item，添加以下字段。普通知识点沿用下方无编号格式。

|项目|status|正文和依据|
|---|---|---|
|例题已写入|verified|anchor 指向本题的解题步骤|
|跳过或换题|skipped|note 写具体原因、影响和替代题位置，若无替代题注明未覆盖的内容|
|用户明确排除的题|excluded|note 记录范围依据|
|已订正的冲突|corrected|note 记录原值、订正值和复算依据。正文就近说明差异和计算依据，anchor 包含唯一标记，如 [订正 C24]|
|未决冲突或例题|pending|note 写疑点与缺失条件。正文保留可确认部分，anchor 包含唯一标记，如 [待核对 C29]|

例如 E28 可记为 skipped，note 说明改用教材例题及其未涉及的体效应。C29 仍须独立处理。正文可写“[待核对 C29] 题给尺寸与解答采用的过驱动电压不符，需确认器件参数”。两类标记作为普通文字输入，定位短语可直接用方括号及其中的完整内容。跳过和排除项不计入正文覆盖。

### 普通知识点

在工作目录用 UTF-8 JSON 数组保存。先按原资料逐项列出来源、考点及所属节，再对照正文补定位短语和状态。每条小结中的独立判断、公式条件、关键例题、图表和代码分支各列一项。每节至少一条正文记录。节标题用唯一的二级标题全文，无分节时用章标题。含公式的标题用清单里的纯文本写法。

~~~json
[
  {"section":"2.1 样本均值","source":"课件第8页","item":"样本量限制","anchor":"样本量非零","status":"verified"},
  {"section":"2.1 样本均值","source":"课件第9页","item":"单位","anchor":"单位待核对","status":"pending","note":"表头单位模糊"},
  {"section":"2.1 样本均值","source":"课件第10页","item":"软件操作","status":"excluded","note":"用户确认只复习手算"}
]
~~~

逐条与原件核实后标为 `verified`。疑点用 `pending` 并写明原因，在正文对应位置保留待核对标记。范围外条目用 `excluded` 并写明依据。前两种状态都要从正文、图题或代码中选取本节唯一的连续短语，避开公式、标题和重复的小结措辞。定位时忽略空白并统一全半角。对公式或代码选相邻的说明，另行核对符号和缩进。

自检按节查找短语，记录 PDF 页码，报告缺失、重复和缺少节末小结的情况。定位成功只说明短语出现过。提交前按来源逐项复查条件、推导和结论，检查核对表本身是否遗漏了原资料中的条目。

## 章节稿格式

每个 UTF-8 文件对应一章，按命令行顺序合并。首页大标题三号，章标题四号，节及主题标题小四，正文五号。# 和 ## 生成两级书签，### 为主题或小结。标题按下例写，编号与名称间只用一个 ASCII 空格（U+0020）。旧稿缺号时按文件或同级标题顺序补号，节和主题随上级重置。节选要显式填写原章号和节号。两份核对表的 section 同步采用规范化后的标题。标题、正文、图题及小结均省略出处。三级标题及正文均支持行内数学 $...$。例如 ## 2.1 $V_{TH}$ 计算，正文标题和可选目录排版为带下标的公式，书签及 manifest.json 的 headings 使用纯文本 2.1 V_TH 计算。math_headings 记录本章含公式的目录条目下标，从 0 起。

每行一个段落。正文及表格单元格用 **加粗** 标记重点，可包含完整行内公式，如 **条件 $n>0$**。字面美元符号写 \$，字面星号写 \*。纯文本自动转义，公式内部按 LaTeX 处理。独立公式用各占一行的 $$ 包围，内为 aligned 数学内容，长式按 & 和 \\ 分行。只传入核实过的数学表达式，不直接编译提取出的原始文本。表格以竖线分栏，单元格中的竖线写 \|。代码用三反引号围起，保留空格，制表符按四列展开。通常先把制表宽度核对为源语言要求。只支持下列简单语法，避免依赖完整 Markdown 的扩展。

### 脱敏局部示范

~~~~text
# 第1章 数据整理
## 1.1 样本均值 $\bar{x}$
### 1.1.1 计算与辨析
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
### 1.1.2 本节小结核对要点
1. 先检查样本量。2. 区分总和与均值，核对单位。
~~~~

插图另起一行，写 @fig|相对章节文件的图片路径|简短图题|来源文件与页码。最后一栏只存入内部 manifest.json 的 figure_sources，成品图题只显示图号和简短图题。相邻指令自动配对，@single 强制独占一行。优先采用原图或清晰裁剪的 PNG，透明背景按白色合成。图号优先取章标题开头的「第3章」或「3.2」中的章号，其余按文件顺序编号。核对图题、原始编号和灰度可读性。

## 编译和自检

~~~text
python SKILL/scripts/build.py --title "课程复习笔记" --out _work/course-notes/print _work/course-notes/chapters/chapter-a.md _work/course-notes/chapters/chapter-b.md
python SKILL/scripts/check.py _work/course-notes/print --coverage _work/course-notes/coverage.json --sources _work/course-notes/review.json
~~~

自检默认查找核对表同目录下的 review.json。旧稿可单做版式检查。用 --publish 发布需两表齐全，漏项、错号、冲突误标为 verified 或缺少对应正文标记会阻止发布。检查 audit.json 的 source_review，逐项复查处理依据及页码。程序无法判断原件清单本身是否完整，也不会自动判定公式、数值的正误。

默认采用紧凑版 --layout compact，标题下直接排正文，按两级书签导航。仅在用户明确要求纸面目录时加 --layout toc。紧凑版中以 `1. ` 或 `（1）` 起头的段落自动悬挂缩进，编号手写。旧稿自检可省略 `--coverage`。

每次使用专门的编译目录，输出 notes.tex、分章 TeX、灰度图片、清单、日志与 notes.pdf。默认优先 XeLaTeX，缺失时用 Tectonic。--engine tectonic --offline 只用现有缓存。--engine source 仅生成源文件。可用 --cjk、--latin、--mono 指定首选字体缺失时的本地替代字体名称。没有对应引擎时按用户偏好选择可用方案，先验证样页。

自检输出 audit.json 和 preview/，异常时返回非零。检查报告、全页缩略图及代表性高清图。末页内容不足三成时查看警告，检查是否有表格尾行或孤行。完成目检后，在同一条自检命令末尾加 --publish "课程复习笔记.pdf"。检查通过后将 PDF 复制至指定路径，已有同名文件会被替换。工作目录内保留可编辑源稿和预览。
