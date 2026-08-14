"""AI 助手配置 ORM 模型。

表 ai_chat_config 记录用户创建的 AI 助手/角色配置（人设、记忆轮数、关联知识库等），
供后续 AI 对话能力使用（对话时按配置加载人设与知识库检索）。

字段说明：
    system_prompt    人设/系统提示词（对话前注入）
    memory_rounds    记忆上下文轮数（多轮对话保留最近 N 轮）
    kb_ids           关联知识库 ID 列表（TEXT 存 JSON 数组），对话时对其实施 RAG 检索
    has_long_memory  是否创建该 AI 的长期记忆（本期仅占位，尚未实现）
    greeting         开场白（可选）
    temperature      生成温度（0-2）
    max_tokens       单次最大输出 token 数
    is_default       默认 AI 配置（同用户唯一），对话未指定时使用
"""
import json
from datetime import datetime
from typing import List

from sqlalchemy import BigInteger, Column, DateTime, Float, Integer, String, Text

from app.db.base import Base


class ChatConfig(Base):
    """AI 助手配置表 ai_chat_config。"""

    __tablename__ = "ai_chat_config"
    __table_args__ = {"comment": "AI 助手配置表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    name = Column(String(100), nullable=False, comment="AI 配置名称")
    # 人设：对话前注入的系统提示词
    system_prompt = Column(Text, nullable=False, comment="人设/系统提示词")
    memory_rounds = Column(Integer, nullable=False, default=10, comment="记忆上下文轮数")
    # 关联知识库 ID 列表：JSON 数组字符串
    kb_ids = Column(Text, nullable=True, comment="关联知识库ID列表（JSON 数组）")
    # 长期记忆：启用后对话中自动抽取关键信息存入 ai_memory（频率与隔离维度见下）
    has_long_memory = Column(String(1), nullable=False, default="0", comment="是否启用长期记忆: 0-否 1-是")
    # 记忆抽取频率：每累计 N 轮对话触发一次异步抽取（防止频繁调用 LLM）
    memory_extract_interval = Column(Integer, nullable=False, default=5, comment="记忆抽取频率（每 N 轮对话抽取一次）")
    # 记忆是否按用户隔离：0-共享（所有用户共用一份记忆） 1-隔离（每个用户独立记忆）
    memory_isolated = Column(String(1), nullable=False, default="1", comment="记忆是否按用户隔离: 0-共享 1-隔离")
    # 记忆保留天数：超过该天数自动清理（0 表示永久保留），由每小时定时任务执行
    memory_retention_days = Column(Integer, nullable=False, default=30, comment="记忆保留天数（0=永久保留，默认30天）")
    # 记忆向量库后端：auto/milvus/chroma。auto 按全局配置探测解析；创建时可选，创建后不可改
    # （防止切换后端导致存量记忆向量与召回目标不一致）。全部记忆向量操作固定路由到该后端。
    memory_vector_backend = Column(String(20), nullable=False, default="auto", comment="记忆向量库后端: auto/milvus/chroma")
    # ============ 检索配置（RAG 召回模式） ============
    # 知识库检索配置
    kb_top_k = Column(Integer, nullable=False, default=3, comment="知识库检索条数（top-k）")
    kb_expansion = Column(String(1), nullable=False, default="0", comment="知识库检索是否语义扩充: 0-否 1-是")
    kb_expansion_times = Column(Integer, nullable=False, default=2, comment="知识库检索语义扩充次数")
    kb_citations = Column(String(1), nullable=False, default="0", comment="知识库回答是否返回参考文件: 0-否 1-是")
    # 记忆检索配置
    memory_top_k = Column(Integer, nullable=False, default=5, comment="记忆召回条数（top-k）")
    memory_expansion = Column(String(1), nullable=False, default="0", comment="记忆召回是否语义扩充: 0-否 1-是")
    memory_expansion_times = Column(Integer, nullable=False, default=2, comment="记忆召回语义扩充次数")
    # 联网搜索：对话前实时检索网页补充时效性信息（需用户在联网搜索配置中配置 API Key）
    web_search = Column(String(1), nullable=False, default="0", comment="对话是否启用联网搜索: 0-否 1-是")
    # 联网搜索返回条数：NULL-未设置（取搜索配置的 count），1-10 显式覆盖
    web_top_k = Column(Integer, nullable=True, comment="联网搜索返回条数（NULL=取搜索配置 count）")
    # 联网搜索服务商选择：JSON 数组 [{"provider":"bocha","scope":"user"}...]；NULL/空=默认逻辑（全部启用服务商）
    web_providers = Column(Text, nullable=True, comment="联网搜索服务商选择（JSON 数组，含 scope；空=默认逻辑）")
    # 输出开关：是否把模型思考过程（reasoning_content）通过 SSE thinking 事件下推
    show_thinking = Column(String(1), nullable=False, default="0", comment="对话是否返回思考内容: 0-否 1-是")
    # 输出开关：是否把联网搜索结果来源链接（sources）下推给前端展示
    web_citations = Column(String(1), nullable=False, default="0", comment="对话是否返回联网搜索链接: 0-否 1-是")
    # 输出开关：联网搜索失败时是否把错误与解释下推给前端（默认不返回，避免打扰用户）
    web_error_feedback = Column(String(1), nullable=False, default="0", comment="对话是否返回联网搜索失败: 0-否 1-是")
    greeting = Column(String(500), nullable=True, comment="开场白")
    temperature = Column(Float, nullable=False, default=0.7, comment="生成温度（0-2）")
    max_tokens = Column(Integer, nullable=False, default=2048, comment="最大输出 token 数")
    is_default = Column(String(1), nullable=False, default="0", comment="是否默认: 0-否 1-是")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-启用 1-停用")
    remark = Column(String(500), nullable=True, comment="备注")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # ==================== JSON 字段工具 ====================

    def get_kb_ids(self) -> List[int]:
        """解析关联知识库 ID 列表；非法 JSON 返回空列表。"""
        if not self.kb_ids:
            return []
        try:
            data = json.loads(self.kb_ids)
            return [int(x) for x in data] if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def set_kb_ids(self, ids: List[int]) -> None:
        """将知识库 ID 列表序列化为 JSON 存储（去空、去重、保序）。"""
        seen = set()
        cleaned = []
        for x in ids:
            if x and x not in seen:
                seen.add(x)
                cleaned.append(int(x))
        self.kb_ids = json.dumps(cleaned) if cleaned else None

    def get_web_providers(self) -> List[dict]:
        """解析联网搜索服务商选择列表（[{"provider","scope"}]）；非法/空返回空列表。"""
        if not self.web_providers:
            return []
        try:
            data = json.loads(self.web_providers)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def set_web_providers(self, picks: List[dict]) -> None:
        """将服务商选择列表序列化为 JSON 存储（去空、去重、保序）；空列表存 NULL（走默认逻辑）。"""
        if not picks:
            self.web_providers = None
            return
        seen = set()
        cleaned: List[dict] = []
        for p in picks:
            provider = str(p.get("provider") or "").strip()
            scope = str(p.get("scope") or "").strip()
            key = (provider, scope)
            if provider and scope and key not in seen:
                seen.add(key)
                cleaned.append({"provider": provider, "scope": scope})
        self.web_providers = json.dumps(cleaned) if cleaned else None
