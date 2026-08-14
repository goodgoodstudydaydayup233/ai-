"""文档管理路由。

@路由前缀 /v1/kb/{kb_id}/documents
@接口
    - POST   /v1/kb/{kb_id}/documents             上传文档（multipart，kb.py 已实现，含异步解析向量化）
    - GET    /v1/kb/{kb_id}/documents             文档列表（分页，kb.py 已实现）
    - DELETE /v1/documents/{doc_id}               删除文档（连带清理 Milvus 向量）
    - POST   /v1/documents/{doc_id}/reparse       重新解析（重新走解析→分片→向量化→入库）
    - POST   /v1/kb/{kb_id}/documents/search      向量相似度检索（返回命中分片与来源文档名）
    - GET    /v1/documents/{doc_id}/download      下载原始文档（归属校验后返回文件流）
@解析流水线（后台）
    文件落盘 -> 文本抽取(parse) -> 分片(chunk) -> 向量化(embedding) -> 写入 Milvus
"""
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.common.exceptions import ForbiddenException, NotFoundException, ValidationFailedException
from app.core.config import settings
from app.models.kb import Kb, KbDocument
from app.schemas.kb import RenameDocumentRequest
from app.services.ai.document_processor import process_document_task
from app.services.ai.embedding_service import embedding_service
from app.services.ai.vector_store import get_backend
from app.services.kb_service import KbService

router = APIRouter(tags=["文档"])


class SearchRequest(BaseModel):
    """向量检索请求体。"""

    query: str = ...
    top_k: Optional[int] = None


class SearchHit(BaseModel):
    """检索命中结果项。"""

    doc_id: int
    file_name: str = ""
    chunk_index: int
    content: str
    distance: float
    kb_id: int


class SearchResponse(BaseModel):
    """检索响应体。"""

    list: List[SearchHit]


def _get_document(db: Session, doc_id: int, user_id: str, is_admin: bool = False) -> KbDocument:
    """按可见性查询文档（读）：用户级文档仅本人（超级管理员不受限）；共享级知识库文档全员可见，不存在抛 404。"""
    doc = db.query(KbDocument).filter(KbDocument.id == doc_id).first()
    if not doc:
        raise NotFoundException("文档不存在")
    kb = db.get(Kb, doc.kb_id)
    if kb and kb.scope == "shared":
        return doc
    if doc.user_id != user_id and not is_admin:
        raise NotFoundException("文档不存在")
    return doc


def _get_document_writable(db: Session, doc_id: int, user_id: str, is_admin: bool) -> KbDocument:
    """按写权限查询文档：可见性之上，共享级知识库文档仅超级管理员可维护。"""
    doc = _get_document(db, doc_id, user_id, is_admin)
    kb = db.get(Kb, doc.kb_id)
    if kb and kb.scope == "shared" and not is_admin:
        raise ForbiddenException("共享级知识库文档仅超级管理员可维护")
    return doc


@router.delete("/documents/{doc_id}", summary="删除文档（连带清理向量与物理文件）")
def delete_document(
    doc_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """删除文档：清理 MySQL 元数据、向量库（Milvus/Chroma）分片与物理文件。

    共享级知识库文档仅超级管理员可删（网关透传 X-Admin 校验）。
    """
    KbService(db).delete_document(user["user_id"], doc_id, user["is_admin"])
    return {"message": "删除成功"}


@router.put("/documents/{doc_id}/rename", summary="重命名文档")
def rename_document(
    doc_id: int,
    data: RenameDocumentRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """重命名文档：仅更新展示名（存储文件与向量不变，扩展名需与原类型一致）。

    共享级知识库文档仅超级管理员可重命名。
    """
    return KbService(db).rename_document(user["user_id"], doc_id, data.file_name, user["is_admin"])


@router.post("/documents/{doc_id}/reparse", summary="重新解析文档")
def reparse_document(
    doc_id: int,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """重新解析：状态置 pending 后重新触发后台解析流水线。

    共享级知识库文档仅超级管理员可触发重新解析。
    """
    doc = _get_document_writable(db, doc_id, user["user_id"], user["is_admin"])
    doc.parse_status = "pending"
    doc.parse_detail = None
    db.commit()
    background_tasks.add_task(process_document_task, doc.id)
    return {"message": "已加入重新解析队列", "doc_id": doc.id}


@router.post("/kb/{kb_id}/documents/search", response_model=SearchResponse, summary="向量相似度检索")
def search_documents(
    kb_id: int,
    data: SearchRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """在指定知识库内做语义检索，返回最相关的分片（为聊天 RAG 提供上下文）。

    使用示例：
        POST /v1/kb/1/documents/search
        {"query": "什么是知识库", "top_k": 5}
    """
    # 校验知识库可见性（用户级仅本人 / 共享级全员，超级管理员不受限），并按该知识库选定的向量库后端做检索
    # （向量过滤使用知识库归属者 user_id：共享级归属创建者，全员检索命中其全部文档）
    kb = KbService(db).get_kb(user["user_id"], kb_id, user["is_admin"])
    if not data.query or not data.query.strip():
        raise ValidationFailedException("检索关键词不能为空")

    query_vector = embedding_service.encode_query(data.query)
    hits = get_backend(kb.vector_backend).search(kb.user_id, kb_id, query_vector, top_k=data.top_k)
    # 补充来源文档名（file_name），供前端展示"原始文档地址"
    return {"list": [_with_file_name(db, hit) for hit in hits]}


@router.get("/documents/{doc_id}/download", summary="下载原始文档")
def download_document(
    doc_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """下载原始文档：校验归属后返回文件流（inline 预览，文件名与上传时一致）。超级管理员不受归属限制。

    前端使用示例：
        window.open(`/v1/documents/${docId}/download`)  // 或经 Node 网关透传下载
    """
    doc = _get_document(db, doc_id, user["user_id"], user["is_admin"])
    file_path = Path(settings.upload_dir) / doc.file_path
    if not file_path.exists():
        raise NotFoundException("原始文件不存在或已被清理")
    # content_disposition_type=inline 便于浏览器直接预览（PDF/图片/文本）
    return FileResponse(
        str(file_path),
        media_type="application/octet-stream",
        filename=doc.file_name,
        content_disposition_type="inline",
    )


def _with_file_name(db: Session, hit: dict) -> dict:
    """为检索命中项补充来源文档名。"""
    doc = db.query(KbDocument.file_name).filter(KbDocument.id == hit["doc_id"]).first()
    hit["file_name"] = doc[0] if doc else ""
    return hit
