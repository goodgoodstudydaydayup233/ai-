"""长期记忆服务（对标豆包 / ChatGPT Memory 的"抽取式记忆"范式）。

职责：
    - 记忆条目的增删改查（管理页入口，按 user_id + chat_config_id 隔离）
    - 记忆内容向量化写入 Milvus 记忆集合；新增/更新/删除时同步维护向量
    - 对话流式结束后异步抽取关键信息（频率限制：每 N 轮最多抽取一次）
    - 对话前语义召回相关记忆，注入系统提示词

安全与健壮性：
    - 管理类操作一律按当前 user_id 过滤，防止越权访问他人记忆
    - 记忆是否按用户隔离（memory_isolated）由 AI 配置控制：
        开启（默认）-> 每个用户独立记忆；关闭 -> 该配置记忆跨用户共享召回
    - LLM 抽取失败 / 向量化失败均降级为静默（不影响主对话链路）
"""
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import List, Optional

from openai import OpenAI
from sqlalchemy.orm import Session

from app.common.crypto import decrypt_ciphertext
from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.core.config import settings
from app.models.chat_config import ChatConfig
from app.models.memory import Memory, MemoryExtractState
from app.models.model_config import ModelConfig
from app.schemas.memory import MemoryCreate, MemoryResponse, MemoryUpdate
from app.services.ai.embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

# 记忆类型可选值（管理页下拉用）
MEMORY_CATEGORIES = ("user_profile", "fact", "preference", "general")

# 抽取去重阈值：新候选与已有记忆语义相似度 >= 该值（COSINE）视为重复跳过
MEMORY_DUP_THRESHOLD = 0.95

# 抽取 prompt：约束 LLM 输出结构化 JSON 数组
_EXTRACT_PROMPT = """你是一名长期记忆助手。请阅读以下用户与 AI 的对话，提取其中值得长期记住的信息。
值得记住的信息包括：用户的个人信息、长期偏好、重要事实、明确交代的待办等。
不要提取一次性、临时、与本次问答强相关的内容。

要求：
1. 每条记忆必须是完整、独立、可直接管理的一句话
2. 不要编造对话中不存在的信息
3. 如果没有值得记住的信息，返回空数组 []
4. 严格返回合法 JSON 数组，格式：
[{"content": "记忆内容", "category": "user_profile|fact|preference|general", "importance": 1-100}]

对话内容：
"""


class MemoryService:
    """长期记忆服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 增删改查（管理页） ====================

    def list_memories(
        self,
        user_id: str,
        chat_config_id: Optional[int],
        keyword: str = "",
        page: int = 1,
        page_size: int = 10,
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
    ) -> dict:
        """记忆条目分页列表，支持按配置/关键字过滤。

        数据范围（管理员视角区分"哪个用户"的长期记忆）：
            - 普通用户：仅本人数据（忽略 target_user_id，防越权）
            - 管理员（网关注入 X-Admin: 1）：target_user_id 有值则查指定用户，否则查全部用户
        返回条目附带归属 user_id 与 AI 配置名称，供管理页展示区分。
        """
        self._ensure_user(user_id)
        query = self.db.query(Memory).filter(Memory.delete_status == "0")
        if is_admin:
            if target_user_id:
                query = query.filter(Memory.user_id == target_user_id)
        else:
            query = query.filter(Memory.user_id == user_id)
        if chat_config_id:
            query = query.filter(Memory.chat_config_id == chat_config_id)
        if keyword:
            query = query.filter(Memory.content.like(f"%{keyword.strip()}%"))

        total = query.count()
        items = (
            query.order_by(Memory.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        # 批量查询记忆涉及 AI 配置的名称与向量库后端映射，避免逐条 N+1 查询
        info_map = self._config_info_map({m.chat_config_id for m in items})
        return {
            "list": [self._to_response(item, info_map.get(item.chat_config_id)) for item in items],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def get_memory(self, user_id: str, memory_id: int, is_admin: bool = False) -> MemoryResponse:
        """记忆详情（默认校验归属；管理员可查看他人记忆）。"""
        self._ensure_user(user_id)
        memory = self._get_memory(user_id, memory_id, is_admin)
        return self._to_response(memory, self._config_info_map({memory.chat_config_id}).get(memory.chat_config_id))

    def create_memory(self, user_id: str, data: MemoryCreate) -> MemoryResponse:
        """新增记忆条目（手动）：校验归属配置 → 落库 → 写入向量。"""
        self._ensure_user(user_id)
        self._ensure_config_exists(data.chat_config_id)

        memory = Memory(
            user_id=user_id,
            chat_config_id=data.chat_config_id,
            content=data.content.strip(),
            category=self._normalize_category(data.category),
            importance=data.importance,
            source=data.source,
            status="0",
            created_by=user_id,
        )
        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)
        self._sync_vector(user_id, memory)
        return self._to_response(memory, self._config_info_map({memory.chat_config_id}).get(memory.chat_config_id))

    def update_memory(self, user_id: str, memory_id: int, data: MemoryUpdate, is_admin: bool = False) -> MemoryResponse:
        """更新记忆条目：内容变更时重建向量（先删旧向量再写新向量）。管理员可维护他人记忆。"""
        memory = self._get_memory(user_id, memory_id, is_admin)
        content_changed = False
        if data.content is not None:
            memory.content = data.content.strip()
            content_changed = True
        if data.category is not None:
            memory.category = self._normalize_category(data.category)
        if data.importance is not None:
            memory.importance = data.importance
        if data.status is not None:
            memory.status = data.status
            if memory.status == "1":
                # 停用：同时移除向量，避免继续被召回
                self._remove_vector(memory)
                content_changed = False
        memory.updated_by = user_id
        self.db.commit()
        self.db.refresh(memory)

        if content_changed and memory.status == "0":
            self._remove_vector(memory)
            self._sync_vector(user_id, memory)
        return self._to_response(memory, self._config_info_map({memory.chat_config_id}).get(memory.chat_config_id))

    def delete_memory(self, user_id: str, memory_id: int, is_admin: bool = False) -> None:
        """软删记忆条目并移除向量。管理员可删除他人记忆。"""
        memory = self._get_memory(user_id, memory_id, is_admin)
        memory.delete_status = "1"
        memory.updated_by = user_id
        self.db.commit()
        self._remove_vector(memory)

    # ==================== 过期清理（TTL） ====================

    def cleanup_expired(self) -> int:
        """清理所有超过保留天数的记忆（软删 + 移除向量），返回清理条数。

        保留天数取自记忆归属 AI 配置的 memory_retention_days（0 表示永久保留）。
        供每小时定时任务与「长期记忆」页面手动触发使用（全局清理，不区分用户）。
        """
        now = datetime.now()
        # 配置 id -> 保留天数 映射（仅启用长期记忆且未删除的配置参与判定）
        configs = (
            self.db.query(ChatConfig.id, ChatConfig.memory_retention_days)
            .filter(ChatConfig.delete_status == "0", ChatConfig.has_long_memory == "1")
            .all()
        )
        retention_map = {cid: (days or 0) for cid, days in configs}
        if not retention_map:
            return 0

        # 分批扫描全部未删除记忆，避免一次性加载过多
        expired_ids: List[int] = []
        batch, page = 200, 1
        while True:
            rows = (
                self.db.query(Memory.id, Memory.created_at, Memory.chat_config_id)
                .filter(Memory.delete_status == "0")
                .order_by(Memory.id.asc())
                .offset((page - 1) * batch)
                .limit(batch)
                .all()
            )
            if not rows:
                break
            for mid, created_at, config_id in rows:
                days = retention_map.get(config_id, 0)
                if days > 0 and created_at and (now - created_at) >= timedelta(days=days):
                    expired_ids.append(mid)
            if len(rows) < batch:
                break
            page += 1

        cleaned = 0
        for mid in expired_ids:
            memory = (
                self.db.query(Memory)
                .filter(Memory.id == mid, Memory.delete_status == "0")
                .first()
            )
            if not memory:
                continue
            memory.delete_status = "1"
            self.db.commit()
            self._remove_vector(memory)
            cleaned += 1
        if cleaned:
            logger.info("长期记忆过期清理完成，清理 %s 条", cleaned)
        return cleaned

    # ==================== 抽取频率控制 ====================

    def record_round(self, user_id: str, chat_config_id: int) -> bool:
        """对话轮数 +1，返回是否达到抽取频率（每 memory_extract_interval 轮一次）。

        抽取频率为配置项 memory_extract_interval（默认 5）。
        配置不存在或未启用长期记忆时返回 False。
        """
        if not user_id or not chat_config_id:
            return False
        config = (
            self.db.query(ChatConfig)
            .filter(ChatConfig.id == chat_config_id, ChatConfig.delete_status == "0")
            .first()
        )
        if not config or config.has_long_memory != "1":
            return False
        interval = max(1, config.memory_extract_interval or 5)

        state = (
            self.db.query(MemoryExtractState)
            .filter(
                MemoryExtractState.user_id == user_id,
                MemoryExtractState.chat_config_id == chat_config_id,
            )
            .first()
        )
        if not state:
            state = MemoryExtractState(user_id=user_id, chat_config_id=chat_config_id)
            self.db.add(state)
        state.round_count = (state.round_count or 0) + 1
        if state.round_count - (state.last_extract_round or 0) >= interval:
            state.last_extract_round = state.round_count
            state.last_extract_at = datetime.now()
            self.db.commit()
            return True
        self.db.commit()
        return False

    # ==================== 对话抽取（后台异步） ====================

    def extract_from_conversation(
        self,
        user_id: str,
        chat_config_id: int,
        model_config_id: int,
        messages: List[dict],
    ) -> int:
        """从对话中抽取值得记住的信息并写入记忆库，返回新增条数。

        Args:
            user_id:         触发对话的用户
            chat_config_id:  当前 AI 配置
            model_config_id: 用于抽取的模型配置（与该配置对话模型一致）
            messages:        [{role, content}, ...] 最近对话（含本轮用户问题与 AI 回复）
        """
        try:
            candidates = self._llm_extract(model_config_id, messages)
        except Exception as exc:  # noqa: BLE001 - 抽取失败静默降级
            logger.warning("记忆抽取调用失败 user=%s config=%s: %s", user_id, chat_config_id, exc)
            return 0

        added = 0
        for item in candidates:
            try:
                if self._add_if_new(user_id, chat_config_id, item):
                    added += 1
            except Exception as exc:  # noqa: BLE001 - 单条写入失败不影响其余条目
                logger.warning("记忆写入失败 user=%s config=%s: %s", user_id, chat_config_id, exc)
        if added:
            logger.info("长期记忆抽取完成 user=%s config=%s 新增=%s", user_id, chat_config_id, added)
        return added

    # ==================== 对话召回（注入上下文） ====================

    def recall(
        self,
        user_id: str,
        chat_config_id: int,
        query: str,
        isolated: bool = True,
        top_k: Optional[int] = None,
        extra_queries: Optional[List[str]] = None,
    ) -> Optional[str]:
        """语义召回相关记忆，组装为上下文段落（供 system prompt 注入）。

        支持多查询召回（extra_queries 为语义扩充生成的扩展查询）：
        对每个查询分别检索后按内容合并去重，再按 top_k 截断。
        任一环节异常均返回 None（降级为无记忆对话），不影响主流程。
        """
        if not chat_config_id or not query:
            return None
        top_k = top_k if isinstance(top_k, int) and top_k > 0 else settings.milvus_search_top_k
        queries = [query] + [q for q in (extra_queries or []) if q]

        try:
            backend = self._memory_backend(chat_config_id)
            # 多查询召回相互独立，并行执行以缩短召回等待（各查询独立 embedding + 向量检索）
            with ThreadPoolExecutor(max_workers=min(8, len(queries))) as pool:
                hits_list = list(
                    pool.map(
                        lambda q: self._recall_single_query(backend, user_id, chat_config_id, q, top_k, isolated),
                        queries,
                    )
                )
            seen: set = set()
            contents: List[str] = []
            for hits in hits_list:
                for hit in hits:
                    content = (hit.get("content") or "").strip()
                    if content and content not in seen:
                        seen.add(content)
                        contents.append(content)
            contents = contents[:top_k]
        except Exception:  # noqa: BLE001 - 记忆召回失败降级
            logger.warning("记忆召回失败 user=%s config=%s，降级为无记忆对话", user_id, chat_config_id)
            return None
        if not contents:
            return None
        parts = ["以下是与用户相关的长期记忆（来自历史对话），请结合记忆自然地服务用户：", *contents]
        return "\n".join(parts)

    @staticmethod
    def _recall_single_query(backend, user_id: str, chat_config_id: int, query: str, top_k: int, isolated: bool):
        """单查询记忆召回：返回该查询的命中列表（供 recall 并行调用）。"""
        query_vector = EmbeddingService().encode_query(query)
        return backend.search_memories(
            user_id=user_id,
            chat_config_id=chat_config_id,
            query_vector=query_vector,
            top_k=top_k,
            isolated=isolated,
        )

    # ==================== 内部工具 ====================

    def _get_memory(self, user_id: str, memory_id: int, is_admin: bool = False) -> Memory:
        """查询记忆 ORM 对象。

        - 普通用户：仅本人数据，否则 404
        - 管理员（is_admin=True）：允许访问任意用户记忆（供管理页维护他人记忆）
        """
        query = self.db.query(Memory).filter(Memory.id == memory_id, Memory.delete_status == "0")
        if not is_admin:
            query = query.filter(Memory.user_id == user_id)
        memory = query.first()
        if not memory:
            raise NotFoundException("记忆条目不存在")
        return memory

    def _config_info_map(self, config_ids: set) -> dict:
        """批量查询 AI 配置 ID -> {name, memory_vector_backend} 映射（返回空集时直接返回空 dict）。

        名称与记忆向量库后端一并取回，供管理页展示"该条记忆来自 Chroma 还是 Milvus"。
        """
        if not config_ids:
            return {}
        rows = (
            self.db.query(ChatConfig.id, ChatConfig.name, ChatConfig.memory_vector_backend)
            .filter(ChatConfig.id.in_(config_ids))
            .all()
        )
        return {cid: {"name": name, "backend": backend} for cid, name, backend in rows}

    def _memory_backend(self, chat_config_id: int):
        """按 AI 配置选定的记忆向量库后端解析后端实例（记忆与知识库后端解耦）。

        记忆向量的全部读写/召回均路由到该配置创建时选定的后端（memory_vector_backend）；
        auto 由 get_backend 按全局配置探测解析（Milvus 可达则 Milvus，否则 Chroma）。
        查询失败/配置不存在时回退全局配置，保证历史配置（无该字段）行为不变。
        """
        from app.services.ai.vector_store import get_backend  # 延迟导入，避免强依赖向量库

        backend_name = None
        if chat_config_id:
            row = (
                self.db.query(ChatConfig.memory_vector_backend)
                .filter(ChatConfig.id == chat_config_id)
                .first()
            )
            if row:
                backend_name = row[0]
        return get_backend(backend_name)

    def _ensure_config_exists(self, chat_config_id: int) -> None:
        """校验记忆归属的 AI 配置存在（管理页仅记录，不强制归属，兼容共享配置场景）。"""
        config = (
            self.db.query(ChatConfig.id)
            .filter(ChatConfig.id == chat_config_id, ChatConfig.delete_status == "0")
            .first()
        )
        if not config:
            raise BusinessException("关联的 AI 配置不存在或已删除")

    def _add_if_new(self, user_id: str, chat_config_id: int, item: dict) -> bool:
        """抽取条目去重后写入：文本完全相同跳过；语义高相似跳过；否则落库 + 向量。"""
        content = str(item.get("content") or "").strip()
        if not content:
            return False
        # 1) 文本级去重（同用户同配置范围内）
        duplicate = (
            self.db.query(Memory.id)
            .filter(
                Memory.user_id == user_id,
                Memory.chat_config_id == chat_config_id,
                Memory.delete_status == "0",
                Memory.content == content,
            )
            .first()
        )
        if duplicate:
            return False
        # 2) 语义级去重：与已有记忆检索命中且相似度超阈值
        try:
            query_vector = EmbeddingService().encode_query(content)
            hits = self._memory_backend(chat_config_id).search_memories(
                user_id=user_id,
                chat_config_id=chat_config_id,
                query_vector=query_vector,
                top_k=1,
                isolated=True,
            )
            if hits and float(hits[0].get("distance", 0)) >= MEMORY_DUP_THRESHOLD:
                return False
        except Exception:  # noqa: BLE001 - 语义去重失败时回退为仅文本去重
            pass

        category = self._normalize_category(item.get("category"))
        try:
            importance = max(0, min(100, int(item.get("importance", 50))))
        except (TypeError, ValueError):
            importance = 50
        memory = Memory(
            user_id=user_id,
            chat_config_id=chat_config_id,
            content=content,
            category=category,
            importance=importance,
            source="auto",
            status="0",
            created_by=user_id,
        )
        self.db.add(memory)
        self.db.commit()
        self.db.refresh(memory)
        self._sync_vector(user_id, memory)
        return True

    def _llm_extract(self, model_config_id: int, messages: List[dict]) -> List[dict]:
        """调用用户模型配置（非流式）从对话中抽取记忆条目，返回结构化列表。"""
        config = self._get_model_config(model_config_id)
        api_key = decrypt_ciphertext(config.api_key, settings.model_config_secret_key)
        if not api_key:
            raise BusinessException("模型配置缺少 API Key")
        base_url = config.base_url or self._provider_base_url(config.provider)
        if not base_url:
            raise BusinessException("模型配置缺少 Base URL")

        # 对话文本：角色前缀 + 内容，供 LLM 理解
        lines = [f"{'用户' if m.get('role') == 'user' else 'AI'}: {m.get('content', '')}" for m in messages]
        conversation = "\n".join(lines[-20:])  # 限制最近 20 条，控制上下文长度

        client = OpenAI(api_key=api_key, base_url=base_url, timeout=settings.llm_timeout, max_retries=0)
        resp = client.chat.completions.create(
            model=config.model_name,
            messages=[
                {"role": "system", "content": _EXTRACT_PROMPT},
                {"role": "user", "content": conversation},
            ],
            temperature=0.2,
            max_tokens=1500,
        )
        text = resp.choices[0].message.content or "[]"
        return self._parse_json_array(text)

    def _get_model_config(self, model_config_id: int) -> ModelConfig:
        """查询启用中的模型配置（抽取用，不校验归属：对话用户可能使用共享配置）。"""
        config = (
            self.db.query(ModelConfig)
            .filter(ModelConfig.id == model_config_id, ModelConfig.delete_status == "0", ModelConfig.status == "0")
            .first()
        )
        if not config:
            raise NotFoundException("模型配置不存在或未启用")
        return config

    def _provider_base_url(self, provider: str) -> Optional[str]:
        """服务商默认 Base URL 兜底。"""
        from app.models.model_provider import ModelProvider

        row = self.db.query(ModelProvider).filter(ModelProvider.provider == provider).first()
        return row.default_base_url if row else None

    @staticmethod
    def _parse_json_array(text: str) -> List[dict]:
        """鲁棒解析 LLM 输出的 JSON 数组（兼容 ```json 包裹与首尾噪声）。"""
        cleaned = text.strip()
        # 去掉可能的 markdown 代码块包裹
        fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", cleaned, re.S)
        if fence:
            cleaned = fence.group(1)
        else:
            start, end = cleaned.find("["), cleaned.rfind("]")
            if start != -1 and end > start:
                cleaned = cleaned[start : end + 1]
        try:
            data = json.loads(cleaned)
            return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
        except (ValueError, TypeError):
            logger.warning("记忆抽取 JSON 解析失败，原文: %.200s", text)
            return []

    @staticmethod
    def _normalize_category(category: str) -> str:
        """规范化记忆类型，非法值回退为 general。"""
        return category if category in MEMORY_CATEGORIES else "general"

    def _sync_vector(self, user_id: str, memory: Memory) -> None:
        """将记忆内容向量化并写入配置选定的向量后端（向量化失败仅告警，不影响条目保存）。"""
        try:
            vector = EmbeddingService().encode_documents([memory.content])[0]
            self._memory_backend(memory.chat_config_id).insert_memory_vector(
                user_id=user_id,
                chat_config_id=memory.chat_config_id,
                memory_id=memory.id,
                content=memory.content,
                vector=vector,
            )
        except Exception:  # noqa: BLE001 - Milvus/Embedding 不可用时降级
            logger.warning("记忆向量化失败 memory_id=%s，仅保留文本记录", memory.id)

    def _remove_vector(self, memory: Memory) -> None:
        """移除某记忆条目的向量（删除/停用/更新内容时调用，失败仅告警）。

        按记忆归属 AI 配置选定的后端清理，保证写入与清理后端一致。
        """
        try:
            self._memory_backend(memory.chat_config_id).delete_memory_vector(memory.id)
        except Exception:  # noqa: BLE001
            logger.warning("记忆向量删除失败 memory_id=%s", memory.id)

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    @staticmethod
    def _to_response(memory: Memory, config_info: Optional[dict] = None) -> MemoryResponse:
        """ORM 对象转响应体。

        Args:
            memory: 记忆 ORM 对象
            config_info: 归属 AI 配置信息 {name, backend}（服务端关联返回，
                供管理页展示归属配置名与该条记忆来自 Chroma / Milvus 哪个向量库）
        """
        info = config_info or {}
        return MemoryResponse(
            id=memory.id,
            user_id=memory.user_id,
            chat_config_id=memory.chat_config_id,
            chat_config_name=info.get("name"),
            memory_vector_backend=info.get("backend"),
            content=memory.content,
            category=memory.category,
            importance=memory.importance,
            source=memory.source,
            status=memory.status,
            created_at=memory.created_at,
            updated_at=memory.updated_at,
        )
