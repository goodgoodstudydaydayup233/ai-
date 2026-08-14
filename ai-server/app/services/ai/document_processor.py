"""文档处理流水线：解析 → 分片 → 向量化 → 写入 Milvus。

上传完成后由后台任务触发，处理结果更新到文档表 parse_status：
    pending  →  parsing（处理中）→  success（成功）/ failed（失败）

使用示例（上传接口触发后台任务）：
    from fastapi import BackgroundTasks
    tasks.add_task(process_document_task, doc_id)

说明：
    - 独立 Session 处理，避免复用请求生命周期内的会话
    - 任一环节失败将状态置为 failed 并记录错误，不影响其他文档
"""
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.kb import Kb, KbDocument
from app.services.ai.chunker_service import ChunkerService
from app.services.ai.embedding_service import embedding_service
from app.services.ai.vector_store import get_backend
from app.services.ai.parser_service import ParserService

logger = logging.getLogger("app.processor")


def process_document_task(doc_id: int) -> None:
    """后台任务入口：处理单个文档并更新解析状态（吞掉异常，置为 failed）。"""
    db = SessionLocal()
    try:
        _process_document(db, doc_id)
    except Exception as exc:
        logger.exception("文档处理失败 (doc_id=%s): %s", doc_id, exc)
        _mark_failed(db, doc_id, str(exc))
    finally:
        db.close()


def _process_document(db: Session, doc_id: int) -> None:
    """核心处理流程：解析 → 分片 → 向量化 → 写入 Milvus。"""
    doc = db.get(KbDocument, doc_id)
    if not doc:
        logger.warning("文档不存在，跳过处理: doc_id=%s", doc_id)
        return

    _mark_status(db, doc_id, "parsing", "解析文本中")

    # 1. 解析：原始文件 → 纯文本
    file_path = Path(settings.upload_dir) / doc.file_path
    text = ParserService.extract(str(file_path), doc.file_type or "")
    if not text:
        raise ValueError("文档解析结果为空，无可分片内容")

    # 2. 分片：长文本 → 分片列表
    _mark_status(db, doc_id, "parsing", "分片中")
    chunks = ChunkerService.split(text)
    if not chunks:
        raise ValueError("分片结果为空")

    # 3. 向量化：分片 → 向量
    _mark_status(db, doc_id, "parsing", "向量化中")
    vectors = embedding_service.encode_documents(chunks)

    # 4. 写入向量库（使用知识库创建时选定的后端：Milvus / Chroma，先清旧向量保证重解析幂等）
    _mark_status(db, doc_id, "parsing", "写入向量库中")
    kb = db.get(Kb, doc.kb_id)
    backend = get_backend(kb.vector_backend if kb else None)
    backend.delete_by_doc(doc.id)
    inserted = backend.insert_chunks(
        user_id=doc.user_id, kb_id=doc.kb_id, doc_id=doc.id, chunks=chunks, vectors=vectors
    )

    # 5. 更新文档状态（成功后清空阶段明细）
    doc.parse_status = "success"
    doc.parse_detail = None
    doc.chunk_count = inserted
    db.commit()
    logger.info("文档处理完成: doc_id=%s chunks=%s", doc.id, inserted)


def _mark_status(db: Session, doc_id: int, status: str, detail: Optional[str] = None) -> None:
    """更新文档解析状态与阶段明细（detail 供前端展示当前子步骤/失败原因）。"""
    doc = db.get(KbDocument, doc_id)
    if doc:
        doc.parse_status = status
        if detail is not None:
            doc.parse_detail = detail
        db.commit()


def _mark_failed(db: Session, doc_id: int, message: str) -> None:
    """文档处理失败：状态置为 failed，具体异常落库供前端展示（超长截断）。"""
    _mark_status(db, doc_id, "failed", message[:1000])
    logger.warning("文档解析失败 (doc_id=%s): %s", doc_id, message)
