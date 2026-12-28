# study-skills

面向课程学习和考试复习的 Agent 技能库。每个技能独立放在 `skills/<技能名>/` 下，包含自己的 `SKILL.md`、脚本和参考资料。

## course-notes-maker

[课程复习笔记](skills/course-notes-maker/SKILL.md) 根据课件、教材和已有笔记整理考试重点，逐节核对遗漏，导出适合打印的黑白 A4 PDF。

默认分三阶段协作。

1. 盘点资料，梳理章节、重点和详略，等你确认大纲。
2. 按节写作，核对课件小结、教材和已有文字稿，标注疑点，等你确认正文。
3. 用 LaTeX 排版并自检，检查目录、书签、页码、公式、代码和图表。

可以指定章节、题型或跳过已完成的阶段。

## 安装与调用

**Codex** 在对话中发送以下请求。安装后在下一轮对话中调用。如果已经安装同名技能，先检查现有版本，安装器会拒绝覆盖。

> 使用 $skill-installer 从 GitHub 仓库 aritob/study-skills 的 main 分支安装 skills/course-notes-maker。

**其他支持 SKILL.md 的 Agent** 克隆仓库，将 `skills/course-notes-maker/` 整个目录复制到该 Agent 的技能搜索目录，保留 `scripts/` 和 `references/`。按客户端要求重新加载技能。

```sh
git clone https://github.com/aritob/study-skills.git
```

在课程资料所在目录打开 Agent，按客户端的语法调用技能。Codex 示例

> 使用 $course-notes-maker 整理当前目录的课件和教材。先列出考试重点、章节大纲和详略建议，等我确认。

## 运行依赖

使用 Python 3.10 或更高版本，安装脚本所需的库。

```sh
python -m pip install lxml PyMuPDF Pillow
```

- `inventory.py` 用 lxml 读取 PPTX，用 PyMuPDF 提取 PDF 文字和页面预览。扫描页需另行 OCR 并核对原图。
- `build.py` 用 Pillow 处理图片。编译需 XeLaTeX 和 `ctex` 等宏包，或 Tectonic。默认优先使用宋体、Cambria 和 Consolas，可指定本机替代字体。
- `check.py` 用 PyMuPDF 和 Pillow 检查 PDF、生成预览和核验报告。知识点覆盖和复杂公式仍需对照原始资料复核。

[章节稿语法、示例及脚本命令](skills/course-notes-maker/references/format.md) · [LaTeX 模板](skills/course-notes-maker/references/print.tex)
