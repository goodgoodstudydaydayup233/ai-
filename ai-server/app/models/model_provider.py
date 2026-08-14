"""AI 服务商（供应商）ORM 模型。

表 ai_model_provider 记录可选的 LLM 服务商元数据（全局共享，无用户归属），
供前端"模型配置"页服务商下拉与 Base URL / 推荐模型联动使用。
模型配置页的 API Key 归属按用户隔离，此处为公共字典表。
"""
import json
from datetime import datetime
from typing import List

from sqlalchemy import BigInteger, Column, DateTime, Integer, String, Text

from app.db.base import Base


class ModelProvider(Base):
    """AI 服务商表 ai_model_provider。

    provider            服务商标识（唯一，入库到 ai_model_config.provider）
    label               显示名称
    default_base_url    默认 OpenAI 兼容 Base URL
    default_models      推荐模型列表（TEXT 存 JSON 数组字符串）
    sort                排序（越小越靠前）
    status              状态：0-启用 1-停用（停用后新建模型配置不可选）
    """

    __tablename__ = "ai_model_provider"
    __table_args__ = {"comment": "AI 服务商字典表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    provider = Column(String(50), nullable=False, unique=True, comment="服务商标识")
    label = Column(String(100), nullable=False, comment="显示名称")
    default_base_url = Column(String(500), nullable=True, comment="默认 OpenAI 兼容 Base URL")
    # 推荐模型列表：JSON 数组字符串，如 ["gpt-4o", "gpt-4o-mini"]
    default_models = Column(Text, nullable=True, comment="推荐模型列表（JSON 数组）")
    sort = Column(Integer, nullable=False, default=0, comment="排序")
    status = Column(String(1), nullable=False, default="0", comment="状态: 0-启用 1-停用")
    remark = Column(String(500), nullable=True, comment="备注")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")

    # ==================== JSON 字段工具 ====================

    def get_models(self) -> List[str]:
        """解析 default_models 为列表；非法 JSON 返回空列表。"""
        if not self.default_models:
            return []
        try:
            data = json.loads(self.default_models)
            return data if isinstance(data, list) else []
        except (ValueError, TypeError):
            return []

    def set_models(self, models: List[str]) -> None:
        """将模型列表序列化为 JSON 存储。"""
        self.default_models = json.dumps([m for m in models if m], ensure_ascii=False)
