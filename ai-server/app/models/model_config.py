"""AI 模型配置 ORM 模型。

表 ai_model_config 记录用户自行上传的 LLM 供应商配置（API Key / Base URL 等），
供后续 AI 对话能力选择模型时使用。API Key 以 AES-256-GCM 密文存储。
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, String

from app.db.base import Base


class ModelConfig(Base):
    """AI 模型配置表 ai_model_config。

    provider      服务商标识（openai / deepseek / qwen / zhipu / ollama / custom）
    name          用户自定义配置别名，如「生产 GPT-4o」
    model_name    具体模型名，如 gpt-4o、deepseek-chat
    api_key       用户提交的 API Key，AES-GCM 加密后存储（密文）
    base_url      OpenAI 兼容 Base URL，空则使用服务商默认
    is_default    是否为默认模型（0/1），同用户下最多一个
    status        状态：0-启用 1-停用
    support_image 是否支持图片输入（多模态）：0-否 1-是（对话页据此提示可上传图片）
    """

    __tablename__ = "ai_model_config"
    __table_args__ = {"comment": "AI 模型配置表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（平台公共模型，全员可见可用，仅超级管理员维护）
    # 共享级配置的 user_id 存创建者（超级管理员），is_default 恒为 0（默认模型仅限用户级）
    scope = Column(String(10), nullable=False, default="user", server_default="user", comment="作用域: user-用户级 / shared-共享级")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤，实现"我的模型配置"
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    provider = Column(String(50), nullable=False, comment="服务商标识")
    name = Column(String(100), nullable=False, comment="配置别名")
    model_name = Column(String(100), nullable=False, comment="模型名")
    # API Key 密文（AES-GCM），绝不明文落库
    api_key = Column(String(500), nullable=False, comment="API Key（AES-GCM 加密存储）")
    base_url = Column(String(500), nullable=True, comment="OpenAI 兼容 Base URL")
    is_default = Column(String(1), nullable=False, default="0", comment="是否默认: 0-否 1-是")
    # 是否支持图片输入（多模态模型）：由用户新建/编辑模型配置时手动设置，默认 0-否
    support_image = Column(String(1), nullable=False, default="0", comment="是否支持图片输入（多模态）: 0-否 1-是")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-启用 1-停用")
    remark = Column(String(500), nullable=True, comment="备注")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")
