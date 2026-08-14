"""ORM 模型包。

各模型继承 app.db.base.Base，统一使用 MySQL 库 ai_kb_server，表名以 ai_ 前缀。
| 文件            | 模型             | 表名                | 说明                     |
| --------------- | ---------------- | ------------------- | ------------------------ |
| kb.py           | Kb               | ai_kb               | 知识库                   |
| kb.py           | KbDocument       | ai_kb_document      | 文档（含解析状态）       |
| chunk.py        | KbChunk          | ai_kb_chunk         | 分片（后续阶段）         |
| chat.py         | ChatSession      | ai_chat_session     | 对话会话（后续阶段）     |
| chat.py         | ChatMessage      | ai_chat_message     | 会话消息（后续阶段）     |
| model_config.py | ModelConfig      | ai_model_config     | 模型配置（API Key 加密） |
| model_provider.py | ModelProvider  | ai_model_provider   | 服务商字典（下拉可选）   |
| chat_config.py  | ChatConfig       | ai_chat_config      | AI 助手配置（人设/记忆/知识库） |
| oper_log.py     | OperLog          | ai_oper_log         | 操作审计日志（写操作留痕）     |

约定：
    - 均包含 id / created_at / updated_at 字段
    - user_id 字段记录归属用户（来自 Node 网关透传的 X-User-Id）
    - 向量本体存于 Milvus，chunk 表仅存文本与元数据
"""
from app.models.chat import ChatMessage, ChatSession
from app.models.chat_config import ChatConfig
from app.models.kb import Kb, KbDocument
from app.models.memory import Memory, MemoryExtractState
from app.models.model_config import ModelConfig
from app.models.model_provider import ModelProvider
from app.models.oper_log import OperLog
from app.models.statistics import StatDaily
from app.models.web_search_config import WebSearchConfig

__all__ = [
    "Kb",
    "KbDocument",
    "ModelConfig",
    "ModelProvider",
    "ChatConfig",
    "ChatSession",
    "ChatMessage",
    "Memory",
    "MemoryExtractState",
    "WebSearchConfig",
    "OperLog",
    "StatDaily",
]
