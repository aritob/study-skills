# 输入、双版示范及命令

## 环境与路径

在题集目录下创建 _work/，切换到其中运行。将下列 SKILL 替换为本技能目录，路径有空格时用双引号包住脚本路径。
用本机 Python 3.10+ 的实际命令替换 python。脚本使用 pathlib、UTF-8 和相对模板路径。
验算只需标准库，提取需 lxml、PyMuPDF 和 Pillow，构建需 Pillow，PDF 检查需 PyMuPDF 和 Pillow。
建议 PyMuPDF 1.24.3 以上。先选现有环境，确需安装时在项目虚拟环境中执行以下命令。

~~~text
python -m pip install "PyMuPDF>=1.24.3" Pillow lxml
~~~

PDF 需 XeLaTeX 或 Tectonic 和 ctex、fontspec、amsmath、amssymb、graphicx、array、longtable、hyperref。
Tectonic 首次使用通常需要可用的资源包。缓存完整时加 --offline。可用 CODEX_TECTONIC_PATH 指定引擎。
首选 SimSun、Cambria、Consolas。缺失时依次使用对应的 FandolSong-Regular、Latin Modern Roman、
Latin Modern Mono。用 --cjk、--latin、--mono 指定本机实际可用的替代字体。复查 audit.json 字体名。

## 盘点和题图

~~~text
python SKILL/scripts/inventory.py --out raw exercises.pdf questions.txt photo.png
python SKILL/scripts/inventory.py --out slides --rendered-pdf slides.pdf slides.pptx
python SKILL/scripts/inventory.py --out book --pages 21-35 book.pdf
python SKILL/scripts/crop.py raw/index.json --source 1 --page 2 --box 40 100 800 530 --out figures/q1.png --gray
~~~

每次用不同输出目录。raw/index.json 为机器提取索引，区别于工作目录中经原题核对的 index.json。
PDF 默认全部页，--pages 按文件页选闭区间。PPTX 按演示顺序提取正文、公式、备注、表格和嵌入图片，
组合图配合一页一张的同序 PDF，--rendered-pdf 仅用于单份 PPTX。图片输入支持 PNG、JPEG、WebP、
BMP、TIFF。TXT、MD 用 UTF-8。对话原题可原样保存为 TXT 并记录行号。
candidates 为行号和候选文本，只辅助检索。扫描、截图、列式或编号不规则的题须逐页看图，脚本不做 OCR。
裁图按索引中预览原尺寸读取左、上、右、下像素，左上为原点。source 和 page 从 1 起。
PDF 从原页高分辨率渲染，图片从已纠正方向的预览裁剪。默认保留原色，--gray 转灰度，输出新 PNG。
核对裁图边缘和原色图例，灰度失去信息时加文字、线型或标注。

## 清单和双版源稿

以下为可运行的虚构示例。工作目录内用 UTF-8 保存三个文件。所有题号和来源均换成原题实际值。
index.json 是按原题顺序排列的数组，以下演示一道带两个小问的题。

~~~json
[
  {
    "id": "q1",
    "group": "第一组",
    "title": "第 1 题　求 $v_{x}$",
    "source": "练习第 1 页",
    "basis": "讲义第 2 页，沿水平向右为正",
    "given": "向右位移 $1.2\\,\\mathrm{m}$，用时 $250\\,\\mathrm{ms}$。",
    "parts": [
      {"id": "q1a", "label": "（1）换算时间", "check": true},
      {"id": "q1b", "label": "（2）求速度", "check": true, "official": "答案页第 1 行，4.8 m/s"}
    ]
  }
]
~~~

- group 连续相同的题合并为一章。title 必须含原题号，作为二级标题及书签，公式用单个美元符包围。
- id 全卷唯一且稳定。无小问时删去 parts，把 check、official 放在题对象上，直接用题 ID 写答案。
- 有小问时只为各小问写答案。label 用纯文字编号和短语，保持题内唯一，避免正文再次逐字引用该标签。
- source 和 basis 必填。按需加 statement、figures、conventions、issues、status 或小问来源，供人工跟踪。
  这些附注不会自动印出。须印出的共用条件、待核对项和题图放在 given 或 steps。小问专属出处写入 narrative。
- check 是 JSON 布尔值。计算、换算、方程和代码一律 true。概念辨析等无需程序验证的单元用 false。
  缺条件时先保留疑点，能做符号或条件性核验就记录范围。无法核验则留作未完成项，不虚报通过。
- 有参考答案则填写 official，必须提供 comparison。差异未决或影响作答时设 disputed 为 true。

answers.json 用题或小问 ID 为键，公共步骤与结论只写一次。
- 多步题在 index.json 的作答单元中设置 "multistep": true，在 narrative 中写实际代入、中间值及舍入说明。
  例如级数近似列出前几项、部分和、截断依据及舍入后结果。脚本只检查字段，人工核实推导。
- 在答案中设置 "join": true，精简版合并两个行内片段。例如 steps 是 $s=2+3$，answer 是 $s=5$，
  得到 $s=2+3=5$。仅对严格等式合并重复左式。近似用 \approx，保留单位。长式、代码和表格不启用。
  join 只影响精简版，详细版的衔接由 narrative 控制。

~~~json
{
  "q1a": {
    "steps": "$1\\,\\mathrm{ms}=10^{-3}\\,\\mathrm{s}$。",
    "answer": "答：$0.25\\,\\mathrm{s}$。",
    "narrative": "为使速度的单位为米每秒，先把时间换算成秒。由 $1\\,\\mathrm{ms}=10^{-3}\\,\\mathrm{s}$ 可得 $250\\times10^{-3}=0.25$。[[answer]]"
  },
  "q1b": {
    "steps": "$v_x=\\Delta x/\\Delta t=1.2/0.25$。",
    "answer": "答：$4.8\\,\\mathrm{m/s}$，向右。",
    "narrative": "位移沿规定的正方向。用它除以上一步求得的时间，即得 [[steps]] [[answer]] 将速度与时间相乘，恰好还原原位移。",
    "comparison": "与书后答案一致。"
  }
}
~~~

精简版依次显示题号、共同条件、小问、steps、answer。示例第（2）问呈现为

> （2）求速度  
> $v_x=\Delta x/\Delta t=1.2/0.25$。  
> 答：$4.8\,\mathrm{m/s}$，向右。

## 详细版叙述

示例的两个原小问仍按原题编号展示，整题只出现一次“解”。第（2）问的正文为

> （2）求速度
>
> 位移沿规定的正方向。用它除以上一步求得的时间，即得 $v_x=\Delta x/\Delta t=1.2/0.25$。答：$4.8\,\mathrm{m/s}$，向右。将速度与时间相乘，恰好还原原位移。

在 answers.json 中为每个作答单元写 narrative。按整题组织段落，连续阅读时自然承接前面的量。
同一份 steps、answer 保留精简版内容。禁止把最终数值另外抄入叙述。字段引用只在 narrative 内生效。

- 每个单元恰好用一次 [[answer]] 插入完整答案，或单独一行用 [[display]] 居中显示答案中的单个行内公式。
  使用后者时 answer 须为一对美元符包围的单个公式，可带末尾句号。含方向、说明或多式的答案用 [[answer]]。
- 可用 [[steps]]、[[expand]] 插入公共步骤或展开推导。步骤含图、代码、待核对或补充标记时必须引用 [[steps]]。
  表格、图、代码与公式块的引用要独占一行，前后用 \n 换行。不要在同一段重复代入和最终式。
- 原题有小问时保留清单中的 label。对于人为拆开的计算项，在 index.json 的首个相关小问设 detail_label
  为阶段标题，后续同组小问设为空字符串并在各自答案中写 anchor，选用叙述里题内唯一的纯文字短语。
  例如首项用 "detail_label":"（1）求长度和面积"，下一项用 "detail_label":""，
  其答案写 "narrative":"将刚求出的边长平方，得[[answer]]" 和 "anchor":"将刚求出的边长平方"。
  精简版继续显示原 label。自检在详细版按阶段标题和短语顺序逐项定位，保留每个小问的验算记录。
- 旧稿没有 narrative 时，依次排入 why、steps、可选 expand、answer、review，取消固定讲解栏目。
  仅重新排版无法保证旧文连贯，重写详细版时逐项补 narrative。保留有用的条件、检验和误差分析。
- 参考答案比对在题末集中显示，basis 作为整题最后一段。文字稿同样采用这一风格。
  局部口头追问直接解释相关步骤，涉及计算仍须用 Python。

## 标题与版式

- 首页、章、题目和小问、正文分别用 16、14、12、10.5 磅。标题行内公式按所在层级缩放。
  标题与正文无纸面目录分隔，首页接正文。两级书签保留实际题号。
- 标题前缀与名称之间只用一个 ASCII 空格。示例：第3章 练习、3.12 求解、（1） 已知条件。
  旧稿中的「第五章　练习」会排成「第5章 练习」。纯试卷名或专题名保持原样。
  阿拉伯数字题号中的全角句点转成半角。保留前导零、原题顺序、跨章题号和小问的原有括号形式。
- 图题在 PDF 和交付 Markdown 中只显示图号和说明。图片指令最后一栏仍须填写出处，
  保留在原始数据与 manifest.json 的 figure_sources 中。图号优先使用明确的章号，其余按分组顺序。
- 详细版保留题末参考。若要求与无出处的笔记一致，在题对象设置 "show_basis": false，
  并在撰写时将外部资料名、页码和来源提示留在 source、basis 等内部字段。不要删掉原题引用或条件。
  此选项仅控制题末参考，不自动修改题干、公式和已写正文。

## 阅卷式排版语法

字符串中的换行在 JSON 用 \n，反斜线写成 \\。建议用 json.dumps 写出。下例为解码后的实际段落。
每行普通文字为一段，**成对星号**加粗，美元字符用 \$。不要在内容字段内另写章标题或小问指令。
多行公式独占块，脚本自动包裹 aligned。自行按运算符分行，不把超长公式整体缩小。

~~~text
$$
v_x &= \frac{\Delta x}{\Delta t}\\
    &= \frac{1.2}{0.25}\,\mathrm{m/s}
$$
~~~

表格首尾用竖线，分隔行每列至少三个短横，文字竖线转义为 \|。表格和插图块前后另起行。

~~~text
| 条件 | 结论 |
|---|---|
| $x>0$ | 正 |
| $x=0$ | 零 |

@single|figures/q1.png|题图及参考方向|练习第 1 页
~~~

@fig 可将相邻窄图并排，@single 强制独行。图片路径相对 answers.json。单图上限为行宽 0.98、高 6.5 cm，
双图各 0.485、高 5.5 cm。图号按章生成，构建时复制灰度 PNG 到各版目录。分发 Markdown 时附原图目录并说明路径基准。
代码块首行三个反引号加可选语言名，末行单独三个反引号。代码作为最终答案时将整块放入 answer。
视觉折行不改源文，制表符显示为四列制表位。必要时按逻辑拆块。

~~~text
```python
def select(values, threshold):
    return [value for value in values if value > threshold]
```
~~~

## 数据作图

需要时安装 matplotlib>=3.6。保存下例为 plot.json，运行 python SKILL/scripts/plot.py plot.json --out figures/q1.png。
用 @single 插入，打包加 --include plot.json。

~~~json
{"kind":"step","x":[0,1,2,3],"xlabel":"$t$ (s)",
 "series":[{"label":"$y_1$","y":[0,1,0]},{"label":"$y_2$","y":[-1,0,1]}]}
~~~

- step 的 x 是递增区间边界，y 比 x 少一项。不自动添加首尾跳变。line 按点连线，x 与 y 等长。
  多组数据共享横轴分行显示。标签注明单位。
- 矢量图用 {"kind":"vectors","xlabel":"$x$","ylabel":"$y$","series":[{"label":"$v_1$","xy":[1,0]}]}。
  指定终点坐标，统一原点、等比例坐标轴，同一端点合并标签。复杂区域及角度标注另行绘制。
- 使用 MathText 数学标签如 "$I_{\\mathrm{d}}$"。中文设置 font 为本机可用中文字体族名，避免固定字体路径。
  默认灰度 300 dpi。检查有限数、长度和部分标签碰撞。人工核对文字与线条交叉、刻度、每个区间和方向。
  图密时分组或用 --figure-height 9 增高单图，不省略必要刻度。

## 独立验算

为本批编写并审阅 tests.py。verify.py 用当前解释器的隔离模式调用指定脚本，传入答案绝对路径，
超时 120 秒。隔离模式不提供安全沙箱。仅运行可信脚本，勿对题干或答案使用 eval 或 exec。
标准输出只写一个 JSON 对象，键为全部 check=true 的 ID。每项给出 ok、独立确认的原样 answer 和 evidence。
示例用反向换算和位移回代验证，并要求题解完整字符串与被检验的值和方向相符。

~~~python
import json
from fractions import Fraction as F

t, v = F("0.25"), F("4.8")
print(json.dumps({
    "q1a": {"ok": t * 1000 == 250, "answer": rf"答：${float(t)}\,\mathrm{{s}}$。",
            "evidence": "0.25 s × 1000 = 250 ms"},
    "q1b": {"ok": v * t == F("1.2") and v > 0,
            "answer": rf"答：${float(v)}\,\mathrm{{m/s}}$，向右。",
            "evidence": "v × t = +1.2 m"}
}))
~~~

代码题可从 sys.argv[1] 读取源稿并与审阅过的待测代码逐字比对，独立测试结果与边界。
浮点用 math.isclose 指定相对和绝对容差，记录误差依据。方程组逐式代回并检查解域和解的完整性。
脚本检查记录结构与答案绑定，独立性、依据和全面性需另行审阅。无程序题时省略 --test。
分批使用独立清单子集与对应答案。最终合并后按总清单重验，不能只检查最后一批。

## 构建与检查

~~~text
python SKILL/scripts/verify.py index.json answers.json --test tests.py --out verified.json
python SKILL/scripts/build.py index.json answers.json --verified verified.json --title "习题解答" --out out
python SKILL/scripts/check.py out --index index.json --answers answers.json --verified verified.json
~~~

- 默认 --mode both。只要一版时构建和检查均加 --mode brief 或 --mode detail。
- 定稿前用 --engine text 生成 Markdown 供确认。--engine source 生成 Markdown 及 TeX，不触发 PDF 检查。
- 默认 --engine auto 优先 xelatex，其次 tectonic。任何题量都无目录，首页接正文，保留两级书签。
- 默认连续排题。--question-pages 每题另起一页。--figure-height 设置单图高度上限，单位 cm，默认 6.5。
- 每次使用独立输出目录。out/brief 和 out/detail 含 part-N.md、part-N.tex、solutions.tex、
  solutions.pdf、编译日志和 manifest.json。交付时分别命名精简版和详细版，TeX 与配图保持同目录。
- check.py 生成各版 audit.json、preview/overview-*.png 和重点页面 page-*.png。非零退出须排查。
  检查题目与小问覆盖、各级标题字号、源稿重建比对、构建文件变更、书签及首页正文、页面实际墨迹边距和字体。
  书签起始页记录为 question_page。预览中逐项核实复杂公式、重复标签、换行、图例和代码缩进。
- 清单或答案修改后旧记录失效。修改测试、依据、图片、模板后也要主动重跑受影响的步骤。
  自动检查无法发现原题未登记的要求，也不能证明解题逻辑正确。保留核验范围与未决事项。

## 交付与复建

在 _work/ 中保留 index.json、answers.json、verified.json，以及有验算时的 tests.py。
题图放 figures/，相对引用。使用 out 作为本次 PDF 构建目录。视觉核对后执行以下命令。

~~~text
python SKILL/scripts/package.py . --out ..
~~~

- 脚本重跑自检，拒绝覆盖同名成品。单版加 --mode brief 或 --mode detail。仅文字时直接整理指定稿件及配图。
- 每份额外依赖重复传 --include，如 --include data.json --include plots.py。只收录重建所需文件。
  不整包收录原始教材、私人资料或缓存。单版源包仍含公共答案数据，按用户分享范围交付。
- 输出标题命名的 PDF、Markdown、figures/（有图时）和题解源稿.zip。源包保留输入、图片、验算程序和记录、
  编译源文件、必要工具及 options.json。配图、验算或正文修改后重新验算和构建。
- 在新目录解压，按 options.json 还原标题、模式、字体、高度和分页选项。用 skill 替代上文 SKILL，
  按验算、构建、检查顺序执行。先审阅再运行程序，核对额外依赖及图像，不依赖原机工作目录。
