# 明照（BubbleAI）

明照是一个面向日常困惑的 AI 反思伙伴。项目从龙泉寺历史问答中提取“如何转念”和“如何表达”，但不冒充僧侣或原作者；安全、医疗、法律和现实边界始终高于历史语料。

当前实现版本：**v0.4**。

## 当前能力

- 轻量 RAG：SQLite + NumPy，本地保存语料与 embedding，不依赖向量数据库；
- 困局检索 `dilemma-v2`：同时匹配具体处境、心理困局、转念方向、核心洞见和字面相似度；
- 上下文检索：最近两轮用户表达参与语义召回，当前一句决定主要困局；
- 语料分层：A/B/C/D 分层隔离，普通模式不使用 D 类宗教修学语料；
- 安全前置：自伤、暴力、医疗、法律财务等问题完全绕过历史语料；
- 两阶段生成：先得到内容判断，再以最相近语料和主题范本为句法骨架重写；
- 三种回答方式：点一句、想深一点、给个练习；行动和洞见卡都不是默认必选项；
- SQLite 会话、历史消息、检索记录和用户反馈；
- React + FastAPI Web 界面。

## 当前架构

```text
用户问题
  → 安全路由
  → 当前处境与心理困局画像
  → A/B 生活语料或 D 类修学语料过滤
  → 混合检索（embedding + 困局 + 场景 + 字面 + 主题）
  → 内容回答
  → 语料句法骨架重写（普通安全问题）
  → 最终安全校验
  → 会话与检索记录
```

主要目录：

- `backend/app/services/corpus.py`：运行时语料入库规则；
- `backend/app/services/profiling.py`：困局和场景画像；
- `backend/app/services/retriever.py`：混合检索；
- `backend/app/services/chat.py`：上下文、生成、语气重写和安全校验；
- `prompts/mingzhao_system_v0.4.md`：当前角色提示词；
- `data/round2/`：清洗语料、审核样本和评测集；
- `frontend/`：Web 界面。

## 语料入库规则

离线清洗共得到 4,669 条唯一记录；自动分层为 A 2,204、B 1,628、C 286、D 551。

运行时并不会把 4,669 条全部装入检索库：

| 分层 | 运行时规则 |
|---|---|
| A | 无风险标签、无不安全归因时进入检索库 |
| B | 只有填写 `modern_answer_human` 后才进入；使用人工改写答案 |
| C | 永不进入生成检索库 |
| D | 可入库，但仅在用户主动开启“佛教修学”模式时可召回 |

当前 CSV 尚无合格的 B 类人工改写，因此运行库实际为 **2,755 条（A + D）**；默认生活模式只会召回 A 类。

自动分层仍是初筛。当前 importer 尚未强制要求 `human_review_status=已审核`，所以不能把“已入库”理解为已经完成人工安全、版权或教义审核。

## 本地运行

需要 Python 3.11+ 和 Node.js 20+。

```bash
cp .env.example .env
python -m pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

`.env` 至少需要：

```text
BUBBLEAI_LLM_API_KEY=...
BUBBLEAI_LLM_BASE_URL=https://api.openai.com/v1
BUBBLEAI_CHAT_MODEL=...
BUBBLEAI_EMBEDDING_MODEL=text-embedding-3-small
```

启动后端：

```bash
PYTHONPATH=backend python -m uvicorn app.main:app --reload --port 8000
```

启动前端：

```bash
cd frontend
npm run dev
```

打开 `http://localhost:3000`。

## 构建 embedding 索引

```bash
PYTHONPATH=backend python backend/scripts/build_embedding_index.py
```

脚本会重新应用入库规则，为每条语料生成处境、困局、转念和核心洞见文本，再写入 `runtime/corpus_embeddings.npz`。当前索引版本为 `dilemma-v2`。

若索引不存在或版本不匹配，系统会降级到本地字面、困局、场景和主题混合检索。

## 接口

- `GET /health`：语料量、模型状态和索引版本；
- `POST /api/chat`：普通 JSON 对话；
- `POST /api/chat/stream`：SSE 状态事件与最终结果；当前不是逐 token 流式输出；
- `POST /api/retrieval/preview`：调试召回结果；
- `/api/sessions`：会话管理；
- `POST /api/feedback`：回答反馈。

## 验证

```bash
cd backend
python -m pytest -q

cd ../frontend
npm run build
```

当前后端有 11 项测试，覆盖语料隔离、风险绕过、困局画像、模型参数、语气改写和消息持久化。

## 当前边界

- 语料作者、出处、版权和逐条安全审核仍未完成；
- 困局标签和场景标签基于规则，可能过度匹配或遗漏；
- 风格重写会增加一次模型调用的延迟和成本；
- 安全路由仍以关键词规则为主，不能替代正式安全系统；
- 没有跨会话用户画像、自动提示词进化或模型微调；
- 系统不能替代医疗、心理、法律或紧急援助。
