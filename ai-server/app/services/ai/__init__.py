"""AI 能力组件包（规划，后续步骤逐个实现）。

| 文件                | 职责                                          |
| ------------------- | --------------------------------------------- |
| embedding_service   | 本地 Embedding 模型加载与向量化（sentence-transformers） |
| vector_store        | 统一向量存储入口（Milvus/Chroma 双后端，auto 自动回退） |
| milvus_service      | Milvus 向量库后端实现（集合管理、写入/删除/相似度检索） |
| llm_service         | 在线 LLM 调用（OpenAI 兼容协议，支持流式）    |
| parser_service      | 文档文本抽取（PDF / Word / Markdown / TXT）   |
| chunker_service     | 文本分片（按标题/段落/固定长度，保留元数据）  |

使用规范：
    - 业务代码统一从 vector_store 导入（如 from app.services.ai.vector_store import vector_store），
      不直接依赖 milvus_service，便于后端可插拔切换。
    - 后端选择由 settings.vector_store_backend 控制：auto 优先 Milvus、失败回退 Chroma。

依赖安装：pip install -e ".[ai]"（开发）或 pip install -r requirements.txt（部署）
"""
