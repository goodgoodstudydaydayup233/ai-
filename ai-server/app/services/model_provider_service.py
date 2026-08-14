"""AI 服务商字典业务服务。

职责：
    - 首次使用时自动写入内置服务商种子数据（表空才写，不覆盖用户修改）
    - 服务商增删改查（后台管理，供 /ai/model-config 页"服务商配置"入口调用）
    - 查询启用服务商列表，供模型配置下拉联动（Base URL / 推荐模型）
    - 服务商白名单校验（新建/编辑模型配置时校验 provider 必须为启用的服务商）

设计说明（企业级）：
    - 服务商为全局字典（无 user_id），与用户级模型配置解耦
    - 删除采用软删；软删/停用后新建模型配置不可选，但已有模型配置不受影响
"""
import json
from typing import List, Optional

from sqlalchemy.orm import Session

from app.common.exceptions import BusinessException, NotFoundException
from app.models.model_provider import ModelProvider
from app.schemas.model_config import (
    ModelProviderCreate,
    ModelProviderResponse,
    ModelProviderUpdate,
    ProviderOption,
)

# 内置服务商种子数据（首次建库自动写入，后台可增删改）
SEED_PROVIDERS: List[dict] = [
    {
        "provider": "openai",
        "label": "OpenAI",
        "default_base_url": "https://api.openai.com/v1",
        "default_models": ["gpt-4o", "gpt-4o-mini", "o3-mini"],
        "sort": 1,
        "remark": "OpenAI 官方接口（OpenAI 兼容协议）",
    },
    {
        "provider": "deepseek",
        "label": "DeepSeek",
        "default_base_url": "https://api.deepseek.com/v1",
        "default_models": ["deepseek-chat", "deepseek-reasoner"],
        "sort": 2,
        "remark": "DeepSeek 官方接口（OpenAI 兼容协议）",
    },
    {
        "provider": "qwen",
        "label": "通义千问（DashScope）",
        "default_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_models": ["qwen-plus", "qwen-max", "qwen-turbo"],
        "sort": 3,
        "remark": "阿里云百炼平台（OpenAI 兼容协议）",
    },
    {
        "provider": "zhipu",
        "label": "智谱 AI（GLM）",
        "default_base_url": "https://open.bigmodel.cn/api/paas/v4",
        "default_models": ["glm-4-plus", "glm-4-air"],
        "sort": 4,
        "remark": "智谱开放平台（OpenAI 兼容协议）",
    },
    {
        "provider": "ollama",
        "label": "Ollama（本地）",
        "default_base_url": "http://localhost:11434/v1",
        "default_models": ["qwen2.5", "llama3.1", "deepseek-r1"],
        "sort": 5,
        "remark": "本地部署 Ollama（OpenAI 兼容协议）",
    },
    {
        "provider": "custom",
        "label": "自定义（OpenAI 兼容）",
        "default_base_url": "",
        "default_models": [],
        "sort": 6,
        "remark": "任意 OpenAI 兼容接口（网关/私有化部署）",
    },
]


class ModelProviderService:
    """服务商字典服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 种子数据 ====================

    def ensure_seed(self) -> None:
        """表空时写入内置服务商种子数据（幂等，不覆盖已有数据）。"""
        if self.db.query(ModelProvider).filter(ModelProvider.delete_status == "0").count() > 0:
            return
        for item in SEED_PROVIDERS:
            row = ModelProvider(
                provider=item["provider"],
                label=item["label"],
                default_base_url=item.get("default_base_url") or None,
                sort=item.get("sort", 0),
                remark=item.get("remark"),
            )
            row.set_models(item.get("default_models") or [])
            self.db.add(row)
        self.db.commit()

    # ==================== 查询 ====================

    def list_active(self) -> List[ProviderOption]:
        """启用的服务商列表（模型配置下拉用），按 sort 升序。"""
        self.ensure_seed()
        rows = (
            self.db.query(ModelProvider)
            .filter(ModelProvider.delete_status == "0", ModelProvider.status == "0")
            .order_by(ModelProvider.sort.asc(), ModelProvider.id.asc())
            .all()
        )
        return [
            ProviderOption(
                value=r.provider,
                label=r.label,
                default_base_url=r.default_base_url or "",
                default_models=r.get_models(),
            )
            for r in rows
        ]

    def list_managed(self) -> List[ModelProviderResponse]:
        """服务商管理列表（含停用，后台配置入口用）。"""
        self.ensure_seed()
        rows = (
            self.db.query(ModelProvider)
            .filter(ModelProvider.delete_status == "0")
            .order_by(ModelProvider.sort.asc(), ModelProvider.id.asc())
            .all()
        )
        return [self._to_response(r) for r in rows]

    def exists_active(self, provider: str) -> bool:
        """校验服务商标识是否存在于启用列表（模型配置白名单）。"""
        self.ensure_seed()
        return (
            self.db.query(ModelProvider)
            .filter(
                ModelProvider.provider == provider,
                ModelProvider.delete_status == "0",
                ModelProvider.status == "0",
            )
            .count()
            > 0
        )

    # ==================== 管理 CRUD ====================

    def create(self, data: ModelProviderCreate) -> ModelProviderResponse:
        """新增服务商（provider 标识唯一）。"""
        self.ensure_seed()
        exists = (
            self.db.query(ModelProvider)
            .filter(ModelProvider.provider == data.provider, ModelProvider.delete_status == "0")
            .first()
        )
        if exists:
            raise BusinessException(f"服务商标识「{data.provider}」已存在")

        row = ModelProvider(
            provider=data.provider.strip(),
            label=data.label.strip(),
            default_base_url=data.default_base_url.strip() if data.default_base_url else None,
            sort=data.sort,
            status=data.status,
            remark=data.remark,
        )
        row.set_models(data.default_models)
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self._to_response(row)

    def update(self, provider_id: int, data: ModelProviderUpdate) -> ModelProviderResponse:
        """更新服务商（字段可选；服务商标识不可修改）。"""
        row = self._get(provider_id)
        if data.label is not None:
            row.label = data.label.strip()
        if data.default_base_url is not None:
            row.default_base_url = data.default_base_url.strip() or None
        if data.default_models is not None:
            row.set_models(data.default_models)
        if data.sort is not None:
            row.sort = data.sort
        if data.status is not None:
            row.status = data.status
        if data.remark is not None:
            row.remark = data.remark
        self.db.commit()
        self.db.refresh(row)
        return self._to_response(row)

    def delete(self, provider_id: int) -> None:
        """软删服务商。已被模型配置引用的服务商允许删除（历史配置不受影响）。"""
        row = self._get(provider_id)
        row.delete_status = "1"
        self.db.commit()

    # ==================== 内部工具 ====================

    def _get(self, provider_id: int) -> ModelProvider:
        """查询服务商 ORM 对象，不存在时抛 404。"""
        row = (
            self.db.query(ModelProvider)
            .filter(ModelProvider.id == provider_id, ModelProvider.delete_status == "0")
            .first()
        )
        if not row:
            raise NotFoundException("服务商不存在")
        return row

    @staticmethod
    def _to_response(row: ModelProvider) -> ModelProviderResponse:
        return ModelProviderResponse(
            id=row.id,
            provider=row.provider,
            label=row.label,
            default_base_url=row.default_base_url,
            default_models=row.get_models(),
            sort=row.sort,
            status=row.status,
            remark=row.remark,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
