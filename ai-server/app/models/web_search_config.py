"""联网搜索配置 ORM 模型。

表 ai_web_search_config 记录联网搜索服务配置（当前为博查 Bocha / Tavily），
供 AI 配置开启"联网搜索"后对话前实时检索网页。API Key 以 AES-256-GCM 密文存储。

作用域（scope）两级模型：
    - user   用户级：归属某用户（user_id 非空），"我的配置"
    - shared 共享级：平台公共配置（user_id 为空），由超级管理员维护；
      用户未配置某服务商时，可按用户偏好回退使用共享配置（见 ai_web_search_user_pref）
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Integer, String

from app.db.base import Base


class WebSearchConfig(Base):
    """联网搜索配置表 ai_web_search_config。

    provider      服务商标识（bocha-博查；预留 tavily 等可插拔扩展）
    scope         作用域：user-用户级（归属 user_id）/ shared-共享级（user_id 为空）
    api_key       用户提交的 API Key，AES-GCM 加密后存储（密文）
    base_url      搜索 API 端点，空则使用默认（settings.web_search_base_url）
    count         每次搜索返回条数（1-10）
    freshness     时间过滤：noLimit/oneDay/oneWeek/oneMonth/oneYear
    status        状态：0-启用 1-停用
    """

    __tablename__ = "ai_web_search_config"
    __table_args__ = {"comment": "联网搜索配置表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤，实现"我的搜索配置"；共享级为空
    user_id = Column(String(50), nullable=True, index=True, comment="归属用户ID（Node网关透传，共享级为空）")
    # 作用域：user-用户级（默认）/ shared-共享级（平台公共配置，仅超级管理员维护）
    scope = Column(String(10), nullable=False, default="user", comment="作用域: user-用户级 / shared-共享级")
    provider = Column(String(50), nullable=False, default="bocha", comment="服务商标识（bocha-博查）")
    # API Key 密文（AES-GCM），绝不明文落库
    api_key = Column(String(500), nullable=False, comment="API Key（AES-GCM 加密存储）")
    base_url = Column(String(500), nullable=True, comment="搜索 API 端点（空则用默认）")
    count = Column(Integer, nullable=False, default=5, comment="每次搜索返回条数（1-10）")
    freshness = Column(String(20), nullable=False, default="noLimit", comment="时间过滤: noLimit/oneDay/oneWeek/oneMonth/oneYear")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-启用 1-停用")
    remark = Column(String(500), nullable=True, comment="备注")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class WebSearchUserPref(Base):
    """联网搜索用户偏好表 ai_web_search_user_pref。

    记录"用户级未配置时是否回退使用共享级配置"的开关（按用户一行）：
        use_shared = 1（默认）：用户级无某服务商配置时，自动回退共享级配置联网
        use_shared = 0        ：只使用用户级配置，不启用共享回退
    未插入记录视为启用（默认行为），用户在页面显式关闭时写入一行。
    """

    __tablename__ = "ai_web_search_user_pref"
    __table_args__ = {"comment": "联网搜索用户偏好表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    user_id = Column(String(50), nullable=False, unique=True, index=True, comment="归属用户ID（Node网关透传）")
    # 是否回退使用共享级配置：1-启用（默认） 0-关闭
    use_shared = Column(String(1), nullable=False, default="1", comment="是否回退使用共享配置: 0-否 1-是（默认）")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")
