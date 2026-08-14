"""AI 模型配置业务服务。

职责：
    - 模型配置的增删改查（按网关透传 user_id 做数据隔离）
    - API Key AES-GCM 加密落库，响应统一脱敏（掩码）
    - 同用户"默认模型"互斥（is_default=1 全局唯一）
    - 服务商白名单校验（provider 必须为 ai_model_provider 启用的服务商）

企业级安全约束：
    - API Key 绝不明文入库；响应一律返回掩码，不暴露任何明文片段
    - 删除采用软删（delete_status=1），保留审计痕迹
"""
from __future__ import annotations  # 兼容 Python 3.8：注解延迟求值

from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.common.crypto import decrypt_ciphertext, encrypt_plaintext, mask_secret
from app.common.exceptions import (
    BusinessException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.config import settings
from app.models.model_config import ModelConfig
from app.schemas.model_config import (
    ModelConfigCreate,
    ModelConfigResponse,
    ModelConfigUpdate,
    ProviderOption,
)
from app.services.model_provider_service import ModelProviderService


class ModelConfigService:
    """模型配置服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db
        self.secret = settings.model_config_secret_key

    # ==================== 服务商元数据 ====================

    def list_providers(self) -> list[ProviderOption]:
        """返回启用的服务商选项列表（读库，供前端下拉联动）。"""
        return ModelProviderService(self.db).list_active()

    # ==================== 模型配置 CRUD ====================

    def create_config(self, user_id: str, data: ModelConfigCreate, is_admin: bool = False) -> ModelConfigResponse:
        """创建模型配置：校验 → 加密 API Key → 落库（默认模型互斥）。

        作用域：scope=shared（共享级）为平台公共模型，仅超级管理员可创建（网关透传 X-Admin 校验）；
        共享级归属创建者 user_id，is_default 恒为 0（默认模型仅限用户级）。
        """
        self._ensure_user(user_id)
        scope = (data.scope or "user").strip().lower()
        if scope == "shared":
            self._ensure_admin(is_admin)
        elif scope != "user":
            raise BusinessException(f"不支持的作用域：{scope}")
        if scope == "shared" and data.is_default:
            raise BusinessException("共享级模型配置不可设为默认（默认模型仅限用户级）")
        self._validate_provider(data.provider)
        if data.is_default:
            self._clear_default(user_id)

        config = ModelConfig(
            user_id=user_id,
            scope=scope,
            name=data.name.strip(),
            provider=data.provider,
            model_name=data.model_name.strip(),
            api_key=encrypt_plaintext(data.api_key, self.secret),
            base_url=data.base_url.strip() if data.base_url else None,
            is_default="1" if data.is_default else "0",
            support_image=data.support_image,
            status=data.status,
            remark=data.remark,
            created_by=user_id,
        )
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def list_configs(
        self,
        user_id: str,
        page: int,
        page_size: int,
        keyword: str = "",
        provider: str = "",
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
        usable_only: bool = False,
    ) -> dict:
        """模型配置分页列表（本人用户级 + 全员可见的共享级），支持名称/模型名关键字与服务商过滤。

        数据范围（管理员视角区分"哪个用户"的模型配置）：
            - 普通用户：本人用户级 + 共享级（忽略 target_user_id，防越权）
            - 管理员（网关注入 X-Admin: 1）：target_user_id 有值则查该用户的用户级 + 共享级，
              否则查全部用户数据（含所有用户级与共享级）
            - usable_only=True（对话预览等"选模型即用"场景）：无论是否管理员，只返回当前用户
              可实际对话的模型（本人用户级 + 共享级），避免管理员看到他人 user-level 模型后
              选中对话被 _get_model_config 归属校验拒绝
        """
        self._ensure_user(user_id)
        query = self.db.query(ModelConfig).filter(ModelConfig.delete_status == "0")
        if usable_only:
            query = query.filter(or_(ModelConfig.user_id == user_id, ModelConfig.scope == "shared"))
        elif is_admin:
            if target_user_id:
                query = query.filter(or_(ModelConfig.user_id == target_user_id, ModelConfig.scope == "shared"))
        else:
            query = query.filter(or_(ModelConfig.user_id == user_id, ModelConfig.scope == "shared"))
        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(or_(ModelConfig.name.like(like), ModelConfig.model_name.like(like)))
        if provider:
            query = query.filter(ModelConfig.provider == provider)

        total = query.count()
        items = (
            query.order_by(ModelConfig.is_default.desc(), ModelConfig.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [self._to_response(item) for item in items]
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def get_config(self, user_id: str, config_id: int, is_admin: bool = False) -> ModelConfigResponse:
        """模型配置详情（校验归属；超级管理员不受限）。"""
        config = self._get_config(user_id, config_id, is_admin)
        return self._to_response(config)

    def update_config(
        self, user_id: str, config_id: int, data: ModelConfigUpdate, is_admin: bool = False
    ) -> ModelConfigResponse:
        """更新模型配置；api_key 留空表示不修改，其余字段按需覆盖。

        共享级仅超级管理员可改，且禁止将共享级设为默认。
        """
        config = self._get_config_writable(user_id, config_id, is_admin)

        if data.provider is not None:
            self._validate_provider(data.provider)
            config.provider = data.provider
        if data.name is not None:
            config.name = data.name.strip()
        if data.model_name is not None:
            config.model_name = data.model_name.strip()
        if data.api_key:
            config.api_key = encrypt_plaintext(data.api_key, self.secret)
        if data.base_url is not None:
            config.base_url = data.base_url.strip() or None
        if data.status is not None:
            config.status = data.status
        if data.support_image is not None:
            config.support_image = data.support_image
        if data.remark is not None:
            config.remark = data.remark

        # 默认模型：共享级恒为 0（不允许设默认）；用户级设默认时清除同用户其他默认
        if data.is_default is True:
            if config.scope == "shared":
                raise BusinessException("共享级模型配置不可设为默认（默认模型仅限用户级）")
            self._clear_default(user_id, exclude_id=config.id)
            config.is_default = "1"
        elif data.is_default is False:
            config.is_default = "0"

        config.updated_by = user_id
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def delete_config(self, user_id: str, config_id: int, is_admin: bool = False) -> None:
        """软删模型配置（共享级仅超级管理员可删）。若删除的是默认模型，
        自动将剩余启用配置中最新的一条设为默认。"""
        config = self._get_config_writable(user_id, config_id, is_admin)
        config.delete_status = "1"
        config.updated_by = user_id

        if config.is_default == "1":
            fallback = (
                self.db.query(ModelConfig)
                .filter(
                    ModelConfig.user_id == user_id,
                    ModelConfig.delete_status == "0",
                    ModelConfig.id != config.id,
                    ModelConfig.status == "0",
                )
                .order_by(ModelConfig.created_at.desc())
                .first()
            )
            if fallback:
                fallback.is_default = "1"
        self.db.commit()

    # ==================== 内部工具 ====================

    def _get_config(self, user_id: str, config_id: int, is_admin: bool = False) -> ModelConfig:
        """查询模型配置（读）：用户级仅本人可见，共享级全员可见，超级管理员不受限；不存在时抛 404。"""
        self._ensure_user(user_id)
        query = self.db.query(ModelConfig).filter(
            ModelConfig.id == config_id,
            ModelConfig.delete_status == "0",
        )
        if not is_admin:
            query = query.filter(or_(ModelConfig.user_id == user_id, ModelConfig.scope == "shared"))
        config = query.first()
        if not config:
            raise NotFoundException("模型配置不存在")
        return config

    def _get_config_writable(self, user_id: str, config_id: int, is_admin: bool = False) -> ModelConfig:
        """查询模型配置并校验资源归属边界：用户级仅本人（超级管理员不受限），共享级依赖网关注入的授权声明（X-Admin: 1）。

        说明：is_admin 是 server 网关判定超管后注入的授权声明，本服务只消费它做
        "共享级资源是否允许维护"的数据边界校验，不做任何角色/菜单判断。
        """
        config = self._get_config(user_id, config_id, is_admin)
        if config.scope == "shared" and not is_admin:
            raise ForbiddenException("共享级模型配置仅超级管理员可维护")
        return config

    def _validate_provider(self, provider: str) -> None:
        """服务商白名单校验（必须为 ai_model_provider 中启用的服务商）。"""
        if not ModelProviderService(self.db).exists_active(provider):
            raise BusinessException(f"服务商「{provider}」不存在或已停用，请先在模型配置页配置服务商")

    def _clear_default(self, user_id: str, exclude_id: Optional[int] = None) -> None:
        """清除同用户下其他默认配置，保证默认唯一。"""
        query = self.db.query(ModelConfig).filter(
            ModelConfig.user_id == user_id,
            ModelConfig.delete_status == "0",
            ModelConfig.is_default == "1",
        )
        if exclude_id is not None:
            query = query.filter(ModelConfig.id != exclude_id)
        query.update({ModelConfig.is_default: "0"}, synchronize_session=False)

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    @staticmethod
    def _ensure_admin(is_admin: bool) -> None:
        """共享级资源的数据边界校验：仅当网关注入授权声明（X-Admin: 1）时放行。

        本服务不做"谁是超管"判断（权限判断统一在 server 网关），只消费其注入的
        授权声明以保护共享级资源不被普通用户维护（防越权）。
        """
        if not is_admin:
            raise ForbiddenException("共享级模型配置仅超级管理员可维护")

    def _to_response(self, config: ModelConfig) -> ModelConfigResponse:
        """ORM 对象转响应体：api_key 仅返回掩码；support_image 来自模型配置本身（多模态能力）。"""
        # 兜底脱敏：即使密文因密钥变更无法解密，也返回"已加密"占位而非原始密文
        plain = decrypt_ciphertext(config.api_key, self.secret)
        masked = mask_secret(plain) if plain else "已加密"
        return ModelConfigResponse(
            id=config.id,
            user_id=config.user_id,
            name=config.name,
            provider=config.provider,
            model_name=config.model_name,
            scope=config.scope,
            support_image=config.support_image == "1",
            api_key=masked,
            base_url=config.base_url,
            is_default=config.is_default == "1",
            status=config.status,
            remark=config.remark,
            created_at=config.created_at,
            updated_at=config.updated_at,
        )
