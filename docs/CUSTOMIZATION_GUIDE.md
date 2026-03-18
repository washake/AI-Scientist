# AI Scientist 定制指南：研究方向、文章逻辑与结构控制

本文档说明：如何确定/约束研究方向、如何让 AI 按你给定的逻辑编辑文章、如何定义文章结构和每部分的写法及参考内容。

---

## 一、如何确定研究方向，让探索朝你给定的方向进行

研究方向由**模板目录**下的三个部分共同决定：**任务描述**、**种子想法**、**代码边界**。改这些即可把探索引导到你想要的方向。

### 1. 任务描述与系统角色：`templates/<实验名>/prompt.json`

该文件会被用于**生成想法（ideas）**时的系统提示和任务描述。

- **`system`**：定义 AI 的“人设”，例如“你是一位志在发表有影响力论文的 AI 研究员”。
- **`task_description`**：用一两句话描述**当前任务/领域**，例如“你拿到的是在字符级文本上训练小语言模型的代码”。

**示例（nanoGPT_lite）：**

```json
{
  "system": "You are an ambitious AI researcher who is looking to publish a paper that will contribute significantly to the field.",
  "task_description": "You are given the following file to work with, which trains small language models on a dataset of text at the character level."
}
```

**如何朝你的方向引导：**

- 在 `task_description` 里明确写出你关心的**问题、领域、约束**（例如：只做数据增强、只做优化器、只做某种架构改动）。
- 在 `system` 里可以加一句“请优先考虑 XXX 方向”或“请避免 YYY 类工作”。

想法生成时，会用到的提示在 `ai_scientist/generate_ideas.py` 的 `idea_first_prompt` 里，其中 `{task_description}` 就来自这里的 `prompt["task_description"]`。

---

### 2. 种子想法：`templates/<实验名>/seed_ideas.json`

这里放的是**已有想法示例**。生成新想法时，模型会看到“你之前已经生成过这些想法”，然后被要求提出**下一个**想法。因此种子想法会强烈影响后续方向。

**示例：**

```json
[
  {
    "Name": "layerwise_learning_rates",
    "Title": "Layer-wise Learning Rate Adaptation: ...",
    "Experiment": "Implement layer-wise learning rates...",
    "Interestingness": 4,
    "Feasibility": 6,
    "Novelty": 2
  }
]
```

**如何朝你的方向引导：**

- 把你希望探索的**具体方向**写成 1～2 个完整的 idea 放进 `seed_ideas.json`（Name、Title、Experiment、评分等格式保持一致）。
- 这样后续生成会倾向于在同一类主题上做变体或延伸，而不是随机发散。

---

### 3. 代码与实验边界：`templates/<实验名>/experiment.py` 与 `plot.py`

- 模型生成想法时会把 **`experiment.py` 的全文**读进去（见 `generate_ideas.py` 里 `idea_first_prompt` 的 `<experiment.py>...</experiment.py>`）。
- 因此“能做什么”由这份代码和对应的 `plot.py` 决定；**研究方向**只能在你给的代码能力范围内。

**如何朝你的方向引导：**

- 若你希望只做某一类实验（例如只改学习率、只改数据），可以在 `experiment.py` 里保留/突出相关接口，或在 **`prompt.json` 的 `task_description`** 里写清“本代码主要用于 XXX，请围绕 XXX 提出想法”。

---

### 4. 新颖性检查与文献：`check_idea_novelty`

想法生成后，会调用 `check_idea_novelty`，用 Semantic Scholar / OpenAlex 搜文献判断是否新颖。  
新颖性判断的 system prompt 里也包含 `task_description`（见 `generate_ideas.py` 中 `novelty_system_msg`）。  
因此你在 **`prompt.json`** 里对任务/领域的描述，会间接影响“什么算重复、什么算新颖”。

---

### 小结：确定研究方向的实操步骤

| 目标           | 主要修改处                          |
|----------------|-------------------------------------|
| 限定研究领域   | `prompt.json` 的 `task_description` |
| 设定 AI 角色   | `prompt.json` 的 `system`           |
| 引导具体方向   | `seed_ideas.json` 写 1～2 个示例 idea |
| 限制在代码能力内 | `experiment.py` + `task_description` 描述 |

---

## 二、能否给你一篇自己的文章，让 AI 按你的逻辑对文章进行编辑？

**当前主线流程不支持**“上传我的文章，请按我的逻辑编辑”这种模式。

当前流程是：

1. 根据 `experiment.py` + `prompt.json` + `seed_ideas.json` **生成新想法**  
2. 对每个想法**跑实验**（改代码、训练、画图）  
3. 根据实验结果**从零写稿**，填到 `latex/template.tex` 的各个 section

也就是说：**没有“以你的文章为初稿，只做编辑/改写”的官方入口**。

若你希望实现“按我的逻辑编辑我的文章”，可以考虑下面两种方式（需自行改代码或加脚本）：

- **方式 A：把你的文章当作模板初稿**  
  - 复制一份模板（例如 `templates/nanoGPT_lite`），把 `latex/template.tex` 的占位内容（如 `ABSTRACT HERE`、`INTRO HERE` 等）**替换成你文章的对应部分**。  
  - 在 **`perform_writeup.py** 里对“Abstract / Introduction / ...”的 prompt 中增加说明，例如：“本文档是作者已有草稿，请仅在其逻辑和风格基础上进行润色、补全与修正，不要推翻重写。”  
  - 这样 AI 会基于你已有的文字做编辑，而不是从零写。

- **方式 B：单独写一个“编辑模式”脚本**  
  - 新脚本只做两件事：读入你提供的文章（例如 .tex 或 .md）、调用 LLM，prompt 明确写“请按以下作者逻辑与结构对文章进行编辑：……”。  
  - 不跑实验、不跑现有 `perform_writeup` 的“按 section 填空”流程，仅做单篇编辑。  
  - 这样你可以完全控制“编辑”的规则（例如：保持我的章节顺序、我的术语、我的论证链）。

如果你愿意，我可以基于当前仓库结构，给出一份具体的“编辑模式”脚本设计（入口参数、读哪个文件、调用哪个 LLM、prompt 模板放在哪）。

---

## 三、如何获得对成文的“十足控制权”：结构、每部分写法、参考内容

你希望：**定义文章结构、每个部分怎么写、以及可以参考的内容**。这些在现有代码里都有对应位置，但分散在“模板 + 写稿逻辑”里。

### 1. 定义文章结构：`templates/<实验名>/latex/template.tex`

- 文章结构由 **`template.tex`** 决定：有哪些 `\section{}`、顺序如何、是否有 `\subsection` 等。
- 例如 nanoGPT_lite 的模板里大致是：Title → Abstract → Introduction → Related Work → Background → Method → Experimental Setup → Results → Conclusions and Future Work。

**你要做的：**

- 直接编辑对应模板里的 `\section{...}`、`\subsection{...}`，增删改顺序、改标题文字。
- 占位符（如 `INTRO HERE`、`RESULTS HERE`）可以保留，写稿阶段会被替换；你也可以改成更具体的占位说明（如 `% 此处写 XXX，需与 notes.txt 中实验 2 对应`）。

**注意：** 写稿代码里有一份**写死的 section 顺序列表**，若你改了 template.tex 的 section 名或数量，需要同步改写稿逻辑（见下）。

---

### 2. 每个部分应该怎么写：`ai_scientist/perform_writeup.py` 中的 `per_section_tips`

- 每个 section 的“写作要求”来自 **`per_section_tips`** 字典（约 131～180 行）。
- 键是 section 名称（如 `"Abstract"`, `"Introduction"`, `"Related Work"`, `"Method"`, `"Results"` 等），值是一段给模型的 **tips 文本**。

**示例（节选）：**

```python
per_section_tips = {
    "Abstract": """
- TL;DR of the paper
- What are we trying to do and why is it relevant?
...
""",
    "Introduction": """
- Longer version of the Abstract...
- New trend: specifically list your contributions as bullet points
...
""",
    "Results": """
- Only includes results that have actually been run and saved in the logs. Do not hallucinate results.
...
""",
}
```

**你要做的：**

- 直接编辑 **`perform_writeup.py`** 里的 `per_section_tips`：
  - 为你关心的 section 写清：必须写什么、禁止写什么、语气/风格、长度等。
- 若你在 `template.tex` 里**新增了 section**（例如多了一个 `\section{My Extra Section}`），需要在 `per_section_tips` 里为这个 section 加一条，例如：  
  `per_section_tips["My Extra Section"] = "这里只写 XXX，参考 notes.txt 中的 YYY。"`

---

### 3. 写稿时用到的 section 顺序：`perform_writeup.py` 中的两处列表

写稿是**按固定 section 顺序**依次填的，有两处列表需要和你的 `template.tex` 一致：

- **第一处**（约 422～429 行）：先写 Abstract，再按顺序写 Introduction, Background, Method, Experimental Setup, Results, Conclusion；然后单独处理 Related Work。
- **第二处**（约 494～503 行）：第二轮 refinement 时的 section 顺序（Abstract, Related Work, Introduction, ...）。

**你要做的：**

- 若你在 `template.tex` 里**增删或重命名了 section**，请在这两处列表里做相同调整，保证：
  - 列表中的名字与 `template.tex` 里 `\section{...}` 的标题一致；
  - 顺序与你在模板里期望的写作/修改顺序一致。

这样你既能自定义结构，又能控制“先写哪一段、后写哪一段”。

---

### 4. 可以参考的内容：预置参考文献与“是否允许自动加引用”

- **预置参考文献**：在 **`template.tex`** 里有一段 `\begin{filecontents}{references.bib} ... \end{filecontents}`，里面是默认的 bib 条目。你可以在这里**事先写好你允许引用的文献**，并保留 `\cite{...}` 的写法；写稿时的提示里会要求“只引用已在 references.bib 中的文献”（部分提示里写明了 “Do not add any new entries”）。
- **自动加引用**：写稿流程里有一轮 **citation 循环**（约 465～481 行），会调用 Semantic Scholar / OpenAlex 搜索并让模型选择要加的引用。若你希望**完全不允许自动加新文献**，只允许引用你给的列表，可以：
  - 把 `num_cite_rounds` 设为 0（在调用 `perform_writeup` 的地方），或  
  - 在 `perform_writeup.py` 里注释掉或跳过这一段 citation 循环，并保留“只能引用 references.bib 中已有条目”的提示。

这样你就可以**完全定义“可参考内容”**：只在 `references.bib` 里放你允许的文献，并关闭或严格限制自动检索加引用。

---

### 小结：结构、写法、参考内容的控制点

| 控制项           | 修改位置 |
|------------------|----------|
| 文章结构（章节、顺序） | `templates/<实验名>/latex/template.tex` 的 `\section` / `\subsection` |
| 每部分写作要求与风格 | `ai_scientist/perform_writeup.py` 的 `per_section_tips` |
| 写稿时的 section 顺序 | `perform_writeup.py` 中两处 section 列表（约 422 与 494 行） |
| 允许引用的文献     | `template.tex` 的 `references.bib` + 可选：将 citation 轮数设为 0 或禁用自动加引用 |

---

## 四、建议的定制流程（按你的需求串联）

1. **确定研究方向**  
   - 改 `prompt.json`（`system` + `task_description`）  
   - 编辑 `seed_ideas.json`，放入 1～2 个你希望的方向示例  

2. **定义文章结构与写法**  
   - 改 `templates/<实验名>/latex/template.tex` 的章节结构  
   - 改 `perform_writeup.py` 的 `per_section_tips` 和两处 section 列表  

3. **限定参考内容**  
   - 在 `template.tex` 的 `references.bib` 中只保留你允许的文献  
   - 如需“十足控制”，将 citation 轮数设为 0 或禁用自动加引用  

4. **若需要“按我的逻辑编辑我的文章”**  
   - 用你的文章替换模板中的占位内容，并在写稿 prompt 中强调“基于作者逻辑编辑”；或  
   - 单独实现一个“编辑模式”脚本，只做单篇编辑、不跑实验。  

按上述方式修改后，重新构建镜像（若用 Docker）或直接运行即可生效。若你希望，我可以再根据你选的一个模板（例如 nanoGPT_lite）给出一份**最小改动示例**（只改 2～3 个文件即可看到效果）。
