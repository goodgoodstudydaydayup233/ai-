"""知识库与文档 ORM 模型。

表结构设计（Python 侧数据自管，与 Node 服务无共享表，便于整体迁移）：
    ai_kb            知识库表
    ai_kb_document   知识库文档表（文件元数据；解析状态供后续分片向量化阶段使用）
"""
from datetime import datetime

from sqlalchemy import BigInteger, Column, DateTime, Integer, String

from app.db.base import Base


class Kb(Base):
    """知识库表 ai_kb。"""

    __tablename__ = "ai_kb"
    __table_args__ = {"comment": "知识库表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    # 作用域：user-用户级（仅本人可见/维护）/ shared-共享级（平台公共，全员可见，仅超级管理员维护）
    # 共享级知识库的 user_id 存创建者（超级管理员），向量检索/级联清理均以该归属者路由，保证一致性
    scope = Column(String(10), nullable=False, default="user", server_default="user", comment="作用域: user-用户级 / shared-共享级")
    # 数据归属：Node 网关透传的用户ID，所有查询按此过滤，实现"我的知识库"
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID（Node网关透传）")
    name = Column(String(100), nullable=False, comment="知识库名称")
    description = Column(String(500), nullable=True, comment="知识库描述")
    # 向量库后端：创建时由用户选择 milvus / chroma；auto 为历史数据兜底（按全局配置解析）
    # 同一知识库全部向量操作（写入/检索/删除）固定使用该后端，保证数据一致
    vector_backend = Column(String(20), nullable=False, default="auto", comment="向量库后端: auto/milvus/chroma")
    delete_status = Column(String(1), nullable=False, default="0", comment="删除状态: 0-未删除 1-已删除")
    disabled = Column(String(1), nullable=False, default="0", comment="禁用状态: 0-启用 1-禁用")
    created_by = Column(String(50), nullable=True, comment="创建者")
    updated_by = Column(String(50), nullable=True, comment="更新者")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class KbDocument(Base):
    """知识库文档表 ai_kb_document。

    记录上传文件的元数据；file_path 为相对存储路径，后续解析/向量化阶段据此读取文件。
    parse_status 取值：pending-待解析 / parsing-解析中 / success-成功 / failed-失败
    """

    __tablename__ = "ai_kb_document"
    __table_args__ = {"comment": "知识库文档表"}

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment="ID")
    kb_id = Column(BigInteger, nullable=False, index=True, comment="所属知识库ID")
    user_id = Column(String(50), nullable=False, index=True, comment="归属用户ID")
    file_name = Column(String(255), nullable=False, comment="原始文件名")
    # 相对路径（相对 settings.upload_dir），形如 {kb_id}/{uuid}_{文件名}
    file_path = Column(String(500), nullable=False, comment="存储相对路径")
    file_size = Column(Integer, nullable=False, default=0, comment="文件大小（字节）")
    # 小写扩展名，如 pdf / docx / md / txt
    file_type = Column(String(20), nullable=True, comment="文件类型（小写扩展名）")
    parse_status = Column(String(20), nullable=False, default="pending", comment="解析状态: pending/parsing/success/failed")
    # 解析阶段明细：parsing 时为当前子步骤（解析文本中/分片中/向量化中/写入向量库中），
    # failed 时为具体异常信息，success/pending 时为 NULL
    parse_detail = Column(String(1000), nullable=True, comment="解析阶段明细/失败原因")
    chunk_count = Column(Integer, nullable=False, default=0, comment="分片数量（向量化后填充）")
    created_at = Column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")
