# study-skills

面向课程学习和考试复习的 Agent 技能库。每个技能独立放在 `skills/<技能名>/` 下，包含自己的 `SKILL.md`、脚本和参考资料。

## course-notes-maker

[课程复习笔记](skills/course-notes-maker/SKILL.md) 根据课件、教材和已有笔记整理考试重点，逐节核对遗漏，导出适合打印的黑白 A4 PDF。

默认分三阶段协作。

1. 盘点资料，梳理章节、重点和详略，等你确认大纲。
2. 按节写作，核对课件小结、教材和已有文字稿，标注疑点，等你确认正文。
3. 用 LaTeX 排版并自检。默认首页直接进入正文，保留两级书签。成品 PDF 单独交付，过程文件集中放在 _work/course-notes/。

可以指定章节、题型或跳过已完成的阶段。

## course-problem-solver

[课程习题解答](skills/course-problem-solver/SKILL.md) 参照课件和教材解答课后习题、作业、例题或往年试卷。支持 PDF、PPTX、图片和纯文本题目，也可以只问一道题或一个小问。

默认分三阶段协作。

1. 逐题列出题号、小问、题图和出处，核对符号与解题约定，给出一道题的精简版和详细版样例，等你确认。
2. 按章或每批 5–10 题求解，用 Python 独立验算计算结果和代码逻辑。若有参考答案，逐题比对并说明差异，等你确认正文。
3. 从同一份源稿生成两版黑白 A4 PDF，首页直接进入正文，保留两级书签，核对题号、小问、答案和排版，生成预览图。

精简版保留考场作答所需的步骤和结论，详细版按教材例题连贯讲解，沿用原题小问，把选式理由和易错点融入推导，在题末汇总出处。可以只要其中一版或可编辑文字稿，也可以明确要求跳过确认。

## 安装与调用

**Codex** 在对话中发送以下请求。安装后在下一轮对话中调用。如果已经安装同名技能，先检查现有版本，安装器会拒绝覆盖。

> 使用 $skill-installer 从 GitHub 仓库 aritob/study-skills 的 main 分支安装 skills/course-notes-maker。

> 使用 $skill-installer 从 GitHub 仓库 aritob/study-skills 的 main 分支安装 skills/course-problem-solver。

**其他支持 SKILL.md 的 Agent** 克隆仓库，将所需的 `skills/course-notes-maker/` 或 `skills/course-problem-solver/` 整个目录复制到该 Agent 的技能搜索目录，保留 `scripts/` 和 `references/`。按客户端要求重新加载技能。

```sh
git clone https://github.com/aritob/study-skills.git
```

在课程资料所在目录打开 Agent，按客户端的语法调用技能。Codex 示例

> 使用 $course-notes-maker 整理当前目录的课件和教材。先列出考试重点、章节大纲和详略建议，等我确认。

> 使用 $course-problem-solver 参照当前目录的课件和教材解答整份习题。先列出题目清单、符号约定和疑点，再选一道题展示精简版和详细版，等我确认。

## 运行依赖

使用 Python 3.10 或更高版本，安装脚本所需的库。

```sh
python -m pip install lxml "PyMuPDF>=1.24.3" Pillow
```

- `inventory.py` 用 lxml 读取 PPTX，用 PyMuPDF 提取 PDF 文字和页面预览。扫描页需另行 OCR 并核对原图。
- `crop.py` 按预览图坐标裁剪原图。习题解答版还支持从截图裁剪并转为灰度。
- `verify.py` 仅用于习题解答，使用 Python 标准库运行针对题目编写的验算程序，记录结果。只运行已审阅的可信程序。
- `build.py` 用 Pillow 处理图片。编译需 XeLaTeX 和 `ctex` 等宏包，或 Tectonic。默认优先使用宋体、Cambria 和 Consolas，可指定本机替代字体。
- `check.py` 用 PyMuPDF 和 Pillow 检查 PDF、生成预览和核验报告。知识点覆盖和复杂公式仍需对照原始资料复核。

习题解答的 plot.py 可从数据绘制灰度阶梯图、折线图和矢量图，需要 matplotlib 3.6 或更高版本。package.py 复查 PDF 后单独交付成品和题解源稿包，中间文件留在 _work/。

## 格式与模板

- 课程复习笔记 [章节稿语法、示例及脚本命令](skills/course-notes-maker/references/format.md) · [LaTeX 模板](skills/course-notes-maker/references/print.tex)
- 课程习题解答 [题目清单、双版样例及验算命令](skills/course-problem-solver/references/format.md) · [LaTeX 模板](skills/course-problem-solver/references/print.tex)
