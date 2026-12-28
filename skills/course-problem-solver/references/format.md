# 输入、双版示范及命令

## 环境与路径

从课程项目的独立工作目录运行。将下列 SKILL 替换为本技能目录，路径有空格时用双引号包住脚本路径。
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

- group 连续相同的题合并为一章。title 必须含原题号，作为二级目录及书签，公式用单个美元符包围。
- id 全卷唯一且稳定。无小问时删去 parts，把 check、official 放在题对象上，直接用题 ID 写答案。
- 有小问时只为各小问写答案。label 用纯文字编号和短语，保持题内唯一，避免正文再次逐字引用该标签。
- source 和 basis 必填。按需加 statement、figures、conventions、issues、status 或小问来源，供人工跟踪。
  这些附注不会自动印出。须印出的共用条件、待核对项和题图放在 given 或 steps。小问专属出处写入 why。
- check 是 JSON 布尔值。计算、换算、方程和代码一律 true。概念辨析等无需程序验证的单元用 false。
  缺条件时先保留疑点，能做符号或条件性核验就记录范围。无法核验则留作未完成项，不虚报通过。
- 有参考答案则填写 official，必须提供 comparison。差异未决或影响作答时设 disputed 为 true。

answers.json 用题或小问 ID 为键，公共步骤与结论只写一次。

~~~json
{
  "q1a": {
    "steps": "$1\\,\\mathrm{ms}=10^{-3}\\,\\mathrm{s}$。",
    "answer": "答：$0.25\\,\\mathrm{s}$。",
    "why": "速度采用米每秒，先统一时间单位。",
    "expand": "$250\\times10^{-3}=0.25$。",
    "review": "反向乘以一千，检查是否还原毫秒数。"
  },
  "q1b": {
    "steps": "$v_x=\\Delta x/\\Delta t=1.2/0.25$。",
    "answer": "答：$4.8\\,\\mathrm{m/s}$，向右。",
    "why": "用有向位移除以时间，位移沿规定正向。",
    "review": "反代得到原位移，注意速度方向。",
    "comparison": "与书后答案一致。"
  }
}
~~~

精简版依次显示题号、共同条件、小问、steps、answer。示例第（2）问呈现为

> （2）求速度  
> $v_x=\Delta x/\Delta t=1.2/0.25$。  
> 答：$4.8\,\mathrm{m/s}$，向右。

详细版在题干后列 basis，再在每问插入 why、可选 expand、comparison 及 review。相同小问呈现为

> （2）求速度  
> **思路**　用有向位移除以时间，位移沿规定正向。  
> $v_x=\Delta x/\Delta t=1.2/0.25$。  
> 答：$4.8\,\mathrm{m/s}$，向右。  
> **参考答案核对**　与书后答案一致。  
> **易错与检验**　反代得到原位移，注意速度方向。

只交付精简版仍保留 why、review 作为内部复核记录。局部口头追问可直接回答，涉及计算仍须用 Python。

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
- 默认 --engine auto 优先 xelatex，其次 tectonic。--layout compact 跳过目录页，保留书签。
- 每次使用独立输出目录。out/brief 和 out/detail 含 part-N.md、part-N.tex、solutions.tex、
  solutions.pdf、编译日志和 manifest.json。交付时分别命名精简版和详细版，TeX 与配图保持同目录。
- check.py 生成各版 audit.json、preview/overview-*.png 和重点页面 page-*.png。非零退出须排查。
  检查题目与小问覆盖、源稿重建比对、构建文件变更、书签及目录、页面实际墨迹边距和字体。
  书签起始页记录为 question_page。预览中逐项核实复杂公式、重复标签、换行、图例和代码缩进。
- 清单或答案修改后旧记录失效。修改测试、依据、图片、模板后也要主动重跑受影响的步骤。
  自动检查无法发现原题未登记的要求，也不能证明解题逻辑正确。保留核验范围与未决事项。
