"""联网搜索配置业务服务。

职责：
    - 联网搜索配置的增删改查（按网关透传 user_id 做数据隔离）
    - 共享级配置维护（scope=shared，仅超级管理员可改，供全员回退使用）
    - 用户"共享回退"偏好开关（默认启用）
    - API Key AES-GCM 加密落库，响应统一脱敏（掩码）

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
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
    ValidationFailedException,
)
from app.core.config import settings
from app.models.web_search_config import WebSearchConfig, WebSearchUserPref
from app.schemas.web_search_config import (
    WebSearchConfigCreate,
    WebSearchConfigResponse,
    WebSearchConfigUpdate,
    WebSearchPrefResponse,
)


class WebSearchConfigService:
    """联网搜索配置服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db
        self.secret = settings.model_config_secret_key

    # ==================== 配置 CRUD ====================

    def create_config(self, user_id: str, data: WebSearchConfigCreate) -> WebSearchConfigResponse:
        """创建联网搜索配置：加密 API Key 后落库。"""
        self._ensure_user(user_id)

        config = WebSearchConfig(
            user_id=user_id,
            scope="user",
            provider=data.provider,
            api_key=encrypt_plaintext(data.api_key, self.secret),
            base_url=data.base_url.strip() if data.base_url else None,
            count=data.count,
            freshness=data.freshness,
            status=data.status,
            remark=data.remark,
            created_by=user_id,
        )
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def list_configs(self, user_id: str, page: int, page_size: int, keyword: str = "") -> dict:
        """联网搜索配置分页列表（仅本人数据），支持服务商/备注关键字过滤。"""
        self._ensure_user(user_id)
        query = self.db.query(WebSearchConfig).filter(
            WebSearchConfig.user_id == user_id,
            WebSearchConfig.scope == "user",
            WebSearchConfig.delete_status == "0",
        )
        if keyword:
            like = f"%{keyword.strip()}%"
            query = query.filter(or_(WebSearchConfig.provider.like(like), WebSearchConfig.remark.like(like)))

        total = query.count()
        items = (
            query.order_by(WebSearchConfig.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        result = [self._to_response(item) for item in items]
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def get_config(self, user_id: str, config_id: int) -> WebSearchConfigResponse:
        """联网搜索配置详情（校验归属）。"""
        config = self._get_config(user_id, config_id)
        return self._to_response(config)

    def update_config(self, user_id: str, config_id: int, data: WebSearchConfigUpdate) -> WebSearchConfigResponse:
        """更新联网搜索配置；api_key 留空表示不修改，其余字段按需覆盖。"""
        config = self._get_config(user_id, config_id)

        if data.provider is not None:
            config.provider = data.provider
        if data.api_key:
            config.api_key = encrypt_plaintext(data.api_key, self.secret)
        if data.base_url is not None:
            config.base_url = data.base_url.strip() or None
        if data.count is not None:
            config.count = data.count
        if data.freshness is not None:
            config.freshness = data.freshness
        if data.status is not None:
            config.status = data.status
        if data.remark is not None:
            config.remark = data.remark

        config.updated_by = user_id
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def delete_config(self, user_id: str, config_id: int) -> None:
        """软删联网搜索配置。"""
        config = self._get_config(user_id, config_id)
        config.delete_status = "1"
        config.updated_by = user_id
        self.db.commit()

    # ==================== 当前配置（多服务商场景，每服务商至多一条） ====================

    def list_current(self, user_id: str) -> list[WebSearchConfigResponse]:
        """当前用户可见的全部联网搜索配置（用户级 + 共享级，页面多表单回显）。

        说明：返回用户级配置（每服务商至多一条生效记录）与共享级配置（每服务商至多一条）。
        响应携带 scope 字段，前端据此区分"我的配置 / 共享配置"（共享级只读，超级管理员可维护）。

        Args:
            user_id: 归属用户
        """
        self._ensure_user(user_id)
        rows = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.delete_status == "0",
                or_(WebSearchConfig.user_id == user_id, WebSearchConfig.scope == "shared"),
            )
            .order_by(
                WebSearchConfig.scope.desc(),  # user 在 shared 前展示
                WebSearchConfig.provider.asc(),
                WebSearchConfig.updated_at.desc(),
                WebSearchConfig.id.desc(),  # updated_at 并列时按 id 取最新，保证确定性
            )
            .all()
        )
        # 同一 (scope, provider) 保留最新一条（历史重复记录仅取最新）
        seen: set = set()
        result: list[WebSearchConfigResponse] = []
        for row in rows:
            key = (row.scope, row.provider)
            if key in seen:
                continue
            seen.add(key)
            result.append(self._to_response(row))
        return result

    def save(self, user_id: str, data: WebSearchConfigUpdate) -> WebSearchConfigResponse:
        """保存指定服务商的联网搜索配置（按 provider upsert）。

        每个服务商独立维护一份配置：已有该 provider 的配置则更新（api_key 留空不修改），
        无则创建（api_key 必填）。

        Args:
            user_id: 归属用户
            data:    配置项（provider 必填，其余可留空）
        """
        self._ensure_user(user_id)
        provider = (data.provider or "bocha").strip()
        current = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.user_id == user_id,
                WebSearchConfig.scope == "user",
                WebSearchConfig.provider == provider,
                WebSearchConfig.delete_status == "0",
            )
            .order_by(WebSearchConfig.updated_at.desc())
            .first()
        )
        if current:
            return self.update_config(user_id, current.id, data)
        if not data.api_key:
            raise ValidationFailedException(f"首次配置 {provider} 必须填写 API Key")
        return self.create_config(
            user_id,
            WebSearchConfigCreate(
                provider=provider,
                api_key=data.api_key,
                base_url=data.base_url,
                count=data.count if data.count is not None else 5,
                freshness=data.freshness or "noLimit",
                status=data.status or "0",
                remark=data.remark,
            ),
        )

    def delete_current(self, user_id: str, provider: str) -> None:
        """软删指定服务商的联网搜索配置（未配置时抛 404）。"""
        self._ensure_user(user_id)
        row = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.user_id == user_id,
                WebSearchConfig.scope == "user",
                WebSearchConfig.provider == provider,
                WebSearchConfig.delete_status == "0",
            )
            .order_by(WebSearchConfig.updated_at.desc())
            .first()
        )
        if not row:
            raise NotFoundException(f"未找到 {provider} 联网搜索配置")
        row.delete_status = "1"
        row.updated_by = user_id
        self.db.commit()

    # ==================== 共享级配置（平台公共，超级管理员维护） ====================

    def save_shared(self, is_admin: bool, provider: str, data: WebSearchConfigUpdate) -> WebSearchConfigResponse:
        """保存共享级服务商配置（按 provider upsert，仅超级管理员）。

        共享级配置即平台公共联网搜索能力：任何用户按偏好回退均可使用。
        api_key 留空表示不修改原 Key。

        Args:
            is_admin: 网关透传的管理员标识（X-Admin: 1）
            provider: 服务商标识（以路由路径参数为准：bocha / tavily）
            data:     配置项（api_key 必填仅限首次，其余可留空）
        """
        self._ensure_admin(is_admin)
        provider = provider.strip()
        current = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.scope == "shared",
                WebSearchConfig.provider == provider,
                WebSearchConfig.delete_status == "0",
            )
            .order_by(WebSearchConfig.updated_at.desc())
            .first()
        )
        if current:
            # 更新共享配置：api_key 留空不修改
            if data.api_key:
                current.api_key = encrypt_plaintext(data.api_key, self.secret)
            for field in ("base_url", "count", "freshness", "status", "remark"):
                value = getattr(data, field)
                if value is not None:
                    setattr(current, field, value)
            current.updated_by = "shared"
            self.db.commit()
            self.db.refresh(current)
            return self._to_response(current)
        if not data.api_key:
            raise ValidationFailedException(f"首次配置共享级 {provider} 必须填写 API Key")
        config = WebSearchConfig(
            user_id=None,
            scope="shared",
            provider=provider,
            api_key=encrypt_plaintext(data.api_key, self.secret),
            base_url=data.base_url.strip() if data.base_url else None,
            count=data.count if data.count is not None else 5,
            freshness=data.freshness or "noLimit",
            status=data.status or "0",
            remark=data.remark,
            created_by="shared",
        )
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        return self._to_response(config)

    def delete_shared(self, is_admin: bool, provider: str) -> None:
        """软删共享级服务商配置（仅超级管理员，未配置时抛 404）。"""
        self._ensure_admin(is_admin)
        row = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.scope == "shared",
                WebSearchConfig.provider == provider,
                WebSearchConfig.delete_status == "0",
            )
            .first()
        )
        if not row:
            raise NotFoundException(f"未找到共享级 {provider} 联网搜索配置")
        row.delete_status = "1"
        row.updated_by = "shared"
        self.db.commit()

    @staticmethod
    def _ensure_admin(is_admin: bool) -> None:
        """共享级资源的数据边界校验：仅当网关注入授权声明（X-Admin: 1）时放行。

        本服务不做"谁是超管"判断（权限判断统一在 server 网关），只消费其注入的
        授权声明以保护共享配置不被普通用户维护（防越权）。
        """
        if not is_admin:
            raise ForbiddenException("共享级联网搜索配置仅超级管理员可维护")

    # ==================== 用户偏好（共享回退开关） ====================

    def get_pref(self, user_id: str) -> WebSearchPrefResponse:
        """读取用户"共享回退"偏好（默认启用，未落库即视为启用）。"""
        self._ensure_user(user_id)
        pref = self.db.query(WebSearchUserPref).filter(WebSearchUserPref.user_id == user_id).first()
        return WebSearchPrefResponse(use_shared=pref.use_shared != "0" if pref else True)

    def set_pref(self, user_id: str, use_shared: bool) -> WebSearchPrefResponse:
        """设置用户"共享回退"偏好（upsert 语义）。

        启用（默认行为）：删除偏好行回退默认，无需持久化；
        关闭：落库 use_shared=0。
        """
        self._ensure_user(user_id)
        pref = self.db.query(WebSearchUserPref).filter(WebSearchUserPref.user_id == user_id).first()
        if use_shared:
            if pref:
                self.db.delete(pref)
                self.db.commit()
            return WebSearchPrefResponse(use_shared=True)
        if not pref:
            pref = WebSearchUserPref(user_id=user_id, use_shared="0")
            self.db.add(pref)
        else:
            pref.use_shared = "0"
        self.db.commit()
        return WebSearchPrefResponse(use_shared=False)

    # ==================== 内部工具 ====================

    def _get_config(self, user_id: str, config_id: int) -> WebSearchConfig:
        """查询用户级配置 ORM 对象，不存在或非本人数据时抛 404。"""
        self._ensure_user(user_id)
        config = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.id == config_id,
                WebSearchConfig.user_id == user_id,
                WebSearchConfig.scope == "user",
                WebSearchConfig.delete_status == "0",
            )
            .first()
        )
        if not config:
            raise NotFoundException("联网搜索配置不存在")
        return config

    @staticmethod
    def _ensure_user(user_id: Optional[str]) -> None:
        """网关身份校验：未透传 X-User-Id 时拒绝访问。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")

    def _to_response(self, config: WebSearchConfig) -> WebSearchConfigResponse:
        """ORM 对象转响应体：api_key 仅返回掩码。"""
        # 兜底脱敏：即使密文因密钥变更无法解密，也返回"已加密"占位而非原始密文
        plain = decrypt_ciphertext(config.api_key, self.secret)
        masked = mask_secret(plain) if plain else "已加密"
        return WebSearchConfigResponse(
            id=config.id,
            provider=config.provider,
            scope=config.scope,
            api_key=masked,
            base_url=config.base_url,
            count=config.count,
            freshness=config.freshness,
            status=config.status,
            remark=config.remark,
            created_at=config.created_at,
            updated_at=config.updated_at,
        )
