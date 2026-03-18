# Docker 安装与适配指南

本文档说明如何使用 Docker 安装、运行 AI Scientist，以及在哪些步骤可以更换 AI 模型。

---

## 一、前置要求

- 已安装 [Docker](https://docs.docker.com/get-docker/)
- （推荐）Linux + NVIDIA GPU，并安装 [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html) 以便在容器内使用 GPU

---

## 二、构建镜像

项目提供两种构建方式，任选其一。

### 方式 A：使用仓库内 Dockerfile（从 GitHub 拉取代码）

在**项目根目录**执行：

```bash
docker build -f experimental/Dockerfile -t ai-scientist:latest .
```

当前 `experimental/Dockerfile` 会在镜像内执行 `git clone https://github.com/SakanaAI/AI-Scientist.git`，因此镜像是基于上游仓库的版本，**不包含你本地的修改**。

### 方式 B：使用本地代码构建（便于适配与修改）

若你改动了代码或配置，希望镜像内使用**当前目录**的代码，请使用本地构建用 Dockerfile：

```bash
docker build -f experimental/Dockerfile.local -t ai-scientist:local .
```

构建时会：
- 将当前目录（`.`）复制到镜像内，**不**再执行 `git clone`
- 在镜像内准备数据并跑各模板的 baseline（`run_0` + `plot.py`）

这样你在本地的修改会直接体现在容器中，便于适配。

---

## 三、环境变量与 API Key（按所用模型配置）

运行容器前，必须根据你选择的 **主模型** 设置对应 API Key。下面列出常见组合。

| 主模型类型 | 环境变量 | 示例 |
|-----------|----------|------|
| **OpenAI** (GPT-4o, o1 等) | `OPENAI_API_KEY` | PowerShell：`$env:OPENAI_API_KEY="sk-..."`（bash：`export OPENAI_API_KEY="sk-..."`） |
| **Anthropic** (Claude) | `ANTHROPIC_API_KEY` | PowerShell：`$env:ANTHROPIC_API_KEY="sk-ant-..."`（bash：`export ANTHROPIC_API_KEY="sk-ant-..."`） |
| **DeepSeek** | `DEEPSEEK_API_KEY` | PowerShell：`$env:DEEPSEEK_API_KEY="..."`（bash：`export DEEPSEEK_API_KEY="..."`） |
| **Google Gemini** | `GEMINI_API_KEY` | PowerShell：`$env:GEMINI_API_KEY="..."`（bash：`export GEMINI_API_KEY="..."`） |
| **OpenRouter** (如 Llama) | `OPENROUTER_API_KEY` | PowerShell：`$env:OPENROUTER_API_KEY="..."`（bash：`export OPENROUTER_API_KEY="..."`） |
| **Bedrock (Claude)** | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION_NAME` | 按 AWS 文档配置 |
| **Vertex AI (Claude)** | `CLOUD_ML_REGION`, `ANTHROPIC_VERTEX_PROJECT_ID` 等 | 按 GCP 文档配置 |

可选（文献检索）：

- Semantic Scholar：`S2_API_KEY`
- OpenAlex：`OPENALEX_MAIL_ADDRESS`，运行时加 `--engine openalex`

**重要**：  
- 主流程（想点子、做实验、写论文）用的是你在命令行里通过 `--model` 指定的模型，所以必须为该模型配置上面对应的 Key。  
- 论文**审稿（Review）** 步骤目前固定使用 **OpenAI GPT-4o**（见下文「可更改 AI 模型的位置」），若启用审稿，需同时配置 `OPENAI_API_KEY`。

---

## 四、运行容器

### 4.1 一键运行（推荐先试跑）

将 `OPENAI_API_KEY` 和镜像名替换为你的值后执行：

```bash
export OPENAI_API_KEY="your-openai-key"

docker run --rm \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -v "$(pwd)/templates:/app/AI-Scientist/templates" \
  -v "$(pwd)/results:/app/AI-Scientist/results" \
  ai-scientist:latest \
  --model "gpt-4o-2024-05-13" \
  --experiment nanoGPT_lite \
  --num-ideas 2
```

Windows（PowerShell）等价写法：

```powershell
$env:OPENAI_API_KEY = "your-openai-key"

docker run --rm `
  -e OPENAI_API_KEY=$env:OPENAI_API_KEY `
  -v "$(Get-Location)\templates:/app/AI-Scientist/templates" `
  -v "$(Get-Location)\results:/app/AI-Scientist/results" `
  ai-scientist:latest `
  --model "gpt-4o-2024-05-13" `
  --experiment nanoGPT_lite `
  --num-ideas 2
```

- `-v .../templates`：把宿主机的 `templates` 挂载进容器，便于在宿主机查看/修改模板。
- `-v .../results`：结果写回宿主机 `results`，避免丢在容器里。

若使用**本地构建**的镜像，把 `ai-scientist:latest` 换成 `ai-scientist:local` 即可。

### 4.2 使用 GPU

若宿主机有 NVIDIA GPU，并已安装 NVIDIA Container Toolkit：

```bash
docker run --rm --gpus all \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -v "$(pwd)/templates:/app/AI-Scientist/templates" \
  -v "$(pwd)/results:/app/AI-Scientist/results" \
  ai-scientist:latest \
  --model "gpt-4o-2024-05-13" \
  --experiment nanoGPT_lite \
  --num-ideas 2
```

Windows（PowerShell）等价写法（Docker Desktop + NVIDIA GPU 支持情况下）：

```powershell
docker run --rm --gpus all `
  -e OPENAI_API_KEY=$env:OPENAI_API_KEY `
  -v "$(Get-Location)\templates:/app/AI-Scientist/templates" `
  -v "$(Get-Location)\results:/app/AI-Scientist/results" `
  ai-scientist:latest `
  --model "gpt-4o-2024-05-13" `
  --experiment nanoGPT_lite `
  --num-ideas 2
```

### 4.3 多 GPU 并行

例如使用 2 个 GPU 并行跑 2 个 idea：

```bash
docker run --rm --gpus all \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -v "$(pwd)/templates:/app/AI-Scientist/templates" \
  -v "$(pwd)/results:/app/AI-Scientist/results" \
  ai-scientist:latest \
  --model "gpt-4o-2024-05-13" \
  --experiment nanoGPT_lite \
  --num-ideas 2 \
  --parallel 2
```

Windows（PowerShell）等价写法：

```powershell
docker run --rm --gpus all `
  -e OPENAI_API_KEY=$env:OPENAI_API_KEY `
  -v "$(Get-Location)\templates:/app/AI-Scientist/templates" `
  -v "$(Get-Location)\results:/app/AI-Scientist/results" `
  ai-scientist:latest `
  --model "gpt-4o-2024-05-13" `
  --experiment nanoGPT_lite `
  --num-ideas 2 `
  --parallel 2
```

### 4.4 交互式进入容器调试

```bash
docker run -it --rm \
  -e OPENAI_API_KEY="$OPENAI_API_KEY" \
  -v "$(pwd)/templates:/app/AI-Scientist/templates" \
  -v "$(pwd)/results:/app/AI-Scientist/results" \
  --entrypoint /bin/bash \
  ai-scientist:latest
```

Windows（PowerShell）等价写法：

```powershell
docker run -it --rm `
  -e OPENAI_API_KEY=$env:OPENAI_API_KEY `
  -v "$(Get-Location)\templates:/app/AI-Scientist/templates" `
  -v "$(Get-Location)\results:/app/AI-Scientist/results" `
  --entrypoint /bin/bash `
  ai-scientist:latest
```

进入后可在容器内执行：

```bash
python launch_scientist.py --model "gpt-4o-2024-05-13" --experiment nanoGPT_lite --num-ideas 2
```

---

## 五、可更改 AI 模型的位置（重要）

在安装与适配过程中，有两处和「用哪个 AI 模型」有关，请务必区分。

### 5.1 主流程模型（可完全由你选择）

**位置**：运行 `launch_scientist.py` 时的命令行参数 `--model`。

**作用**：该模型用于：

- 生成研究想法（idea generation）
- 与 Aider 协作完成实验代码（experiments）
- 撰写论文（writeup）时的 LLM 调用

**如何更改**：  
在 `docker run ...` 的最后，把 `--model "..."` 换成你想用的模型 ID。支持列表以代码为准，见 `ai_scientist/llm.py` 中的 `AVAILABLE_LLMS`。例如：

```bash
# 使用 Claude
--model "claude-3-5-sonnet-20241022"

# 使用 DeepSeek
--model "deepseek-chat"

# 使用 Gemini（需在容器内配置 GEMINI_API_KEY）
--model "gemini-1.5-pro"
```

使用非 OpenAI 模型时，除了传对应的 API Key 环境变量（见第三节），无需改 Docker 镜像本身。

**小结**：  
- 安装/适配 Docker 时，**主流程用哪个模型**完全由你在运行时通过 `--model` 和环境变量决定，无需改镜像或代码。

---

### 5.2 论文审稿（Review）模型（当前固定，若需更改需改代码）

**位置**：`launch_scientist.py` 中调用 `perform_review(...)` 的两处（约 267–276 行与 292–301 行）。

**当前行为**：  
审稿步骤**写死**为：

- `model="gpt-4o-2024-05-13"`
- `client=openai.OpenAI()`

即：无论你 `--model` 选的是什么，**论文审稿始终使用 OpenAI GPT-4o**。因此：

- 若启用审稿，容器内必须能访问 OpenAI API（即设置 `OPENAI_API_KEY`）。
- 若你希望审稿也改用其他模型（例如 Claude 或 Gemini），需要修改 `launch_scientist.py` 中上述两处，传入你想要的 `model` 和对应的 `client`。  
  此时若使用「方式 B」本地构建镜像，改完代码后重新构建即可：  
  `docker build -f experimental/Dockerfile.local -t ai-scientist:local .`

**小结**：  
- 安装与适配 Docker 时，**审稿用哪款模型**当前不能通过命令行或环境变量切换，只能改代码（并可选地用本地 Docker 镜像固化你的修改）。

---

## 六、常用参数速查

| 参数 | 含义 | 示例 |
|------|------|------|
| `--model` | 主流程使用的 LLM（见 5.1） | `--model "gpt-4o-2024-05-13"` |
| `--experiment` | 模板名称 | `nanoGPT_lite`, `2d_diffusion`, `grokking` |
| `--num-ideas` | 生成的 idea 数量 | `--num-ideas 2` |
| `--parallel` | 并行进程数（多 GPU 时使用） | `--parallel 2` |
| `--engine` | 文献检索引擎 | `semanticscholar`（默认）, `openalex` |
| `--skip-idea-generation` | 跳过想法生成，使用已有 ideas | 需已有 `ideas.json` |
| `--skip-novelty-check` | 跳过新颖性检查 | 加快调试 |

---

## 七、适配时挂载与构建建议

- **只改模板或看结果**：挂载 `templates` 和 `results` 即可（见第四节），无需改镜像。
- **改 Python 代码或依赖**：  
  - 修改代码后使用 `experimental/Dockerfile.local` 重新构建：  
    `docker build -f experimental/Dockerfile.local -t ai-scientist:local .`  
  - 再使用 `ai-scientist:local` 按第四节方式运行，并可通过 `--model` 选择主流程模型。

按上述步骤即可完成基于 Docker 的安装与适配；需要更换模型时，主流程用 `--model` 与对应 API Key，审稿部分如需更换则需改 `launch_scientist.py` 并可选地使用本地镜像。
