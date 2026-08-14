"""AI 助手配置业务服务。

职责：
    - AI 助手配置的增删改查（按网关透传 user_id 做数据隔离）
    - 关联知识库归属校验（仅允许关联本人未删除的知识库）
    - 同用户"默认配置"互斥（is_default=1 全局唯一）
    - 人设 / 记忆轮数 / 温度 / 最大 token 等参数校验

说明：
    - has_long_memory（长期记忆）字段已开放，但本期仅占位，尚未实现
    - 删除采用软删（delete_status=1），保留审计痕迹
"""
import json
from typing import List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.models.chat_config import ChatConfig
from app.models.kb import Kb
from app.schemas.chat_config import ChatConfigCreate, ChatConfigResponse, ChatConfigUpdate, WebProviderPick


class ChatConfigService:
    """AI 助手配置服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 创建 / 更新 ====================

    def create_config(self, user_id: str, data: ChatConfigCreate, is_admin: bool = False) -> ChatConfigResponse:
        """创建 AI 配置：校验关联知识库归属 → 解析记忆向量后端 → 落库（默认配置互斥）。"""
        self._ensure_user(user_id)
        self._validate_kb_ids(user_id, data.kb_ids, is_admin)
        if data.is_default:
            self._clear_default(user_id)

        # 记忆向量库后端：auto 解析为实际后端，显式 milvus/chroma 校验可用性后落库
        memory_backend = self._resolve_memory_backend(data.memory_vector_backend)
        config = ChatConfig(
            user_id=user_id,
            name=data.name.strip(),
            system_prompt=data.system_prompt.strip(),
            memory_rounds=data.memory_rounds,
            greeting=data.greeting,
            temperature=data.temperature,
            max_tokens=data.max_tokens,
            is_default="1" if data.is_default else "0",
            has_long_memory="1" if data.has_long_memory else "0",
            memory_extract_interval=data.memory_extract_interval,
            memory_isolated="1" if data.memory_isolated else "0",
            memory_retention_days=data.memory_retention_days,
            memory_vector_backend=memory_backend,
            kb_top_k=data.kb_top_k,
            kb_expansion="1" if data.kb_expansion else "0",
            kb_expansion_times=data.kb_expansion_times,
            kb_citations="1" if data.kb_citations else "0",
            memory_top_k=data.memory_top_k,
            memory_expansion="1" if data.memory_expansion else "0",
            memory_expansion_times=data.memory_expansion_times,
            web_search="1" if data.web_search else "0",
            web_top_k=data.web_top_k,
            show_thinking="1" if data.show_thinking else "0",
            web_citations="1" if data.web_citations else "0",
            web_error_feedback="1" if data.web_error_feedback else "0",
            status=data.status,
            remark=data.remark,
            created_by=user_id,
        )
        config.set_kb_ids(data.kb_ids)
        config.set_web_providers([p.model_dump() for p in (data.web_providers or [])])
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def update_config(self, user_id: str, config_id: int, data: ChatConfigUpdate, is_admin: bool = False) -> ChatConfigResponse:
        """更新 AI 配置；字段可选，按需覆盖。"""
        config = self._get_config(user_id, config_id)

        if data.name is not None:
            config.name = data.name.strip()
        if data.system_prompt is not None:
            config.system_prompt = data.system_prompt.strip()
        if data.memory_rounds is not None:
            config.memory_rounds = data.memory_rounds
        if data.kb_ids is not None:
            self._validate_kb_ids(user_id, data.kb_ids, is_admin)
            config.set_kb_ids(data.kb_ids)
        if data.has_long_memory is not None:
            config.has_long_memory = "1" if data.has_long_memory else "0"
        if data.memory_extract_interval is not None:
            config.memory_extract_interval = data.memory_extract_interval
        if data.memory_isolated is not None:
            config.memory_isolated = "1" if data.memory_isolated else "0"
        if data.memory_retention_days is not None:
            config.memory_retention_days = data.memory_retention_days
        if data.kb_top_k is not None:
            config.kb_top_k = data.kb_top_k
        if data.kb_expansion is not None:
            config.kb_expansion = "1" if data.kb_expansion else "0"
        if data.kb_expansion_times is not None:
            config.kb_expansion_times = data.kb_expansion_times
        if data.kb_citations is not None:
            config.kb_citations = "1" if data.kb_citations else "0"
        if data.memory_top_k is not None:
            config.memory_top_k = data.memory_top_k
        if data.memory_expansion is not None:
            config.memory_expansion = "1" if data.memory_expansion else "0"
        if data.memory_expansion_times is not None:
            config.memory_expansion_times = data.memory_expansion_times
        if data.web_search is not None:
            config.web_search = "1" if data.web_search else "0"
        if "web_top_k" in data.model_fields_set:
            # 显式传入（含 null 清除）：覆盖或恢复为取搜索配置条数
            config.web_top_k = data.web_top_k
        if "web_providers" in data.model_fields_set:
            # 显式传入（含 [] 清除）：覆盖或恢复默认逻辑
            config.set_web_providers([p.model_dump() for p in (data.web_providers or [])])
        if data.show_thinking is not None:
            config.show_thinking = "1" if data.show_thinking else "0"
        if data.web_citations is not None:
            config.web_citations = "1" if data.web_citations else "0"
        if data.web_error_feedback is not None:
            config.web_error_feedback = "1" if data.web_error_feedback else "0"
        if data.greeting is not None:
            config.greeting = data.greeting
        if data.temperature is not None:
            config.temperature = data.temperature
        if data.max_tokens is not None:
            config.max_tokens = data.max_tokens
        if data.status is not None:
            config.status = data.status
        if data.remark is not None:
            config.remark = data.remark

        # 默认配置互斥：设为默认时清除其他默认；显式取消默认则置 0
        if data.is_default is True:
            self._clear_default(user_id, exclude_id=config.id)
            config.is_default = "1"
        elif data.is_default is False:
            config.is_default = "0"

        config.updated_by = user_id
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    # ==================== 查询 / 删除 ====================

    def list_configs(
        self,
        user_id: str,
        page: int,
        page_size: int,
        keyword: str = "",
        status: str = "",
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
    ) -> dict:
        """AI 配置分页列表（默认仅本人数据），支持名称/人设关键字与状态过滤。

        数据范围（管理员视角区分"哪个用户"的 AI 配置）：
            - 普通用户：仅本人数据（忽略 target_user_id，防越权）
            - 管理员（网关注入 X-Admin: 1）：target_user_id 有值则查指定用户，否则查全部用户数据
        """
        self._ensure_user(user_id)
        query = self.db.query(ChatConfig).filter(ChatConfig.delete_status == "0")
        if is_admin:
            if target_user_id:
                query = query.filter(ChatConfig.user_id == target_user_id)
        else:
            query = query.filter(ChatConfig.user_id == user_id)
        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(or_(ChatConfig.name.like(like), ChatConfig.system_prompt.like(like)))
        if status:
            query = query.filter(ChatConfig.status == status)

        total = query.count()
        items = (
            query.order_by(ChatConfig.is_default.desc(), ChatConfig.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [self._to_response(item) for item in items]
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def get_config(self, user_id: str, config_id: int, is_admin: bool = False) -> ChatConfigResponse:
        """AI 配置详情（校验归属；超级管理员不受限）。"""
        return self._to_response(self._get_config(user_id, config_id, is_admin))

    def delete_config(self, user_id: str, config_id: int, is_admin: bool = False) -> None:
        """软删 AI 配置。若删除默认配置，自动回退为最新启用配置。超级管理员不受限。"""
        config = self._get_config(user_id, config_id, is_admin)
        config.delete_status = "1"
        config.updated_by = user_id

        if config.is_default == "1":
            fallback = (
                self.db.query(ChatConfig)
                .filter(
                    ChatConfig.user_id == user_id,
                    ChatConfig.delete_status == "0",
                    ChatConfig.id != config.id,
                    ChatConfig.status == "0",
                )
                .order_by(ChatConfig.created_at.desc())
                .first()
            )
            if fallback:
                fallback.is_default = "1"
        self.db.commit()

    def remove_kb_references(self, kb_id: int) -> int:
        """删除知识库后，清理所有 AI 配置中的关联引用。

        合理性设计：知识库被删除后，若 AI 配置仍引用已不存在的 kb_id，
        会导致对话 RAG 检索指向空库。此处将 kb_id 从各配置的 kb_ids 中剔除
        （空则置 None），保证"关联知识库"下拉与配置数据始终有效。

        注意：共享级知识库可能被任意用户引用，故不做用户过滤；
        用户级知识库因创建时已校验归属，也只可能被本人引用，统一清理是安全的。

        Returns:
            受影响（被清理引用）的 AI 配置数量。
        """
        configs = (
            self.db.query(ChatConfig)
            .filter(
                ChatConfig.delete_status == "0",
                ChatConfig.kb_ids.isnot(None),
            )
            .all()
        )
        affected = 0
        for config in configs:
            ids = config.get_kb_ids()
            if kb_id in ids:
                config.set_kb_ids([x for x in ids if x != kb_id])
                affected += 1
        if affected:
            self.db.commit()
        return affected

    # ==================== 内部工具 ====================

    def _get_config(self, user_id: str, config_id: int, is_admin: bool = False) -> ChatConfig:
        """查询 AI 配置 ORM 对象，不存在时抛 404；归属校验（超级管理员不受限）。"""
        self._ensure_user(user_id)
        query = self.db.query(ChatConfig).filter(ChatConfig.id == config_id, ChatConfig.delete_status == "0")
        if not is_admin:
            query = query.filter(ChatConfig.user_id == user_id)
        config = query.first()
        if not config:
            raise NotFoundException("AI 配置不存在")
        return config

    def _validate_kb_ids(self, user_id: str, kb_ids: List[int], is_admin: bool = False) -> None:
        """关联知识库归属校验：必须为本人未删除的知识库或全员可见的共享级知识库（超级管理员不受归属限制）。"""
        if not kb_ids:
            return
        query = self.db.query(Kb.id).filter(Kb.delete_status == "0", Kb.id.in_(kb_ids))
        if not is_admin:
            query = query.filter(or_(Kb.user_id == user_id, Kb.scope == "shared"))
        valid = {r[0] for r in query.all()}
        invalid = [str(x) for x in set(kb_ids) - valid]
        if invalid:
            raise BusinessException(f"关联知识库不存在或无权访问：{', '.join(invalid)}")

    @staticmethod
    def _resolve_memory_backend(backend: Optional[str]) -> str:
        """解析并校验记忆向量库后端，返回实际后端名（milvus / chroma）。

        - auto / 空：按全局配置探测解析为实际后端（历史行为，不校验可用性）
        - 显式 milvus / chroma：创建前校验该后端当前可用，不可用抛出带原因的 400
        """
        from app.services.ai.vector_store import validate_backend  # 延迟导入，避免强依赖向量库

        return validate_backend(backend)

    def _clear_default(self, user_id: str, exclude_id: Optional[int] = None) -> None:
        """清除同用户下其他默认配置，保证默认唯一。"""
        query = self.db.query(ChatConfig).filter(
            ChatConfig.user_id == user_id,
            ChatConfig.delete_status == "0",
            ChatConfig.is_default == "1",
        )
        if exclude_id is not None:
            query = query.filter(ChatConfig.id != exclude_id)
        query.update({ChatConfig.is_default: "0"}, synchronize_session=False)

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    def _to_response(self, config: ChatConfig) -> ChatConfigResponse:
        """ORM 对象转响应体：附带关联知识库名称（仅展示用）。"""
        kb_ids = config.get_kb_ids()
        kb_names: List[str] = []
        if kb_ids:
            name_map = {r[0]: r[1] for r in self.db.query(Kb.id, Kb.name).filter(Kb.id.in_(kb_ids)).all()}
            kb_names = [name_map.get(kid, "") for kid in kb_ids]
        # 服务商选择：非法条目容错跳过，避免脏数据导致响应校验失败
        web_providers: List[WebProviderPick] = []
        for p in config.get_web_providers():
            try:
                web_providers.append(WebProviderPick(**p))
            except (ValueError, TypeError):  # noqa: BLE001 - 脏数据容错
                continue
        return ChatConfigResponse(
            id=config.id,
            user_id=config.user_id,
            name=config.name,
            system_prompt=config.system_prompt,
            memory_rounds=config.memory_rounds,
            kb_ids=kb_ids,
            kb_names=[n for n in kb_names if n],
            has_long_memory=config.has_long_memory == "1",
            memory_extract_interval=config.memory_extract_interval,
            memory_isolated=config.memory_isolated == "1",
            memory_retention_days=config.memory_retention_days or 0,
            memory_vector_backend=config.memory_vector_backend or "auto",
            kb_top_k=config.kb_top_k or 3,
            kb_expansion=config.kb_expansion == "1",
            kb_expansion_times=config.kb_expansion_times or 2,
            kb_citations=config.kb_citations == "1",
            memory_top_k=config.memory_top_k or 5,
            memory_expansion=config.memory_expansion == "1",
            memory_expansion_times=config.memory_expansion_times or 2,
            web_search=config.web_search == "1",
            web_top_k=config.web_top_k,
            web_providers=web_providers,
            show_thinking=config.show_thinking == "1",
            web_citations=config.web_citations == "1",
            web_error_feedback=config.web_error_feedback == "1",
            greeting=config.greeting,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            is_default=config.is_default == "1",
            status=config.status,
            remark=config.remark,
            created_at=config.created_at,
            updated_at=config.updated_at,
        )
