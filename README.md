# 明照

明照是一个面向日常困惑的 AI 反思伙伴。它借鉴已审核的龙泉寺历史问答中的观察方法，但不冒充僧侣或原作者；默认用现代生活语言帮助用户区分事实、情绪、执着和可行动部分。

这是第一版可运行原型，包含：

- 轻量 RAG：SQLite 语料库、字符 n-gram 与 embedding 混合召回；索引同时编码具体处境、心理困局、转念方向和核心洞见；
- 语料隔离：默认只使用 A 类，B 类只有人工现代化改写后才可进入，C 类永不进入，D 类仅在“佛教修学”模式使用；
- 安全前置：自伤、暴力、医疗和法律财务问题会绕过历史语料；
- 会话、洞见卡片、回答模式和用户反馈；
- React + FastAPI 的完整交互界面。

## 本地运行

需要 Python 3.11+ 和 Node.js 20+。

```bash
cp .env.example .env
python -m pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

在 `.env` 中至少填写：

```text
BUBBLEAI_LLM_API_KEY=...
BUBBLEAI_CHAT_MODEL=...
```

启动后端：

```bash
PYTHONPATH=backend python -m uvicorn app.main:app --reload --port 8000
```

另开终端启动前端：

```bash
cd frontend
npm run dev
```

浏览器打开 `http://localhost:3000`。首次启动后端时会自动把审核后的 CSV 导入 `runtime/bubbleai.db`。

## 可选的 embedding 索引

没有 embedding 时，系统会使用本地字符、心理困局和具体处境标签混合检索。需要提升语义召回时，在 `.env` 中设置 `BUBBLEAI_EMBEDDING_MODEL`，并运行：

```bash
PYTHONPATH=backend python backend/scripts/build_embedding_index.py
```

索引是一个本地压缩 `.npz` 文件，运行时由 NumPy 直接计算余弦相似度，不需要向量数据库。

## 验证

```bash
cd backend
python -m pytest -q

cd ../frontend
npm run build
```

后端健康检查为 `GET /health`，无模型密钥时仍可检查语料检索和安全路由；普通对话会明确返回未配置模型。

## 当前边界

- 自动语料分级仍是初筛，投产前应完成人工复核与版权确认；
- 目前不保存跨会话的个人画像，也不自动修改提示词；
- 系统不能替代医疗、心理、法律或紧急援助。
