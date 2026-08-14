"""知识库业务服务。

职责：
    - 知识库：创建 / 分页列表（含文档数）/ 详情 / 更新 / 删除
    - 文档：上传 / 列表 / 删除 / 重命名
    - 创建知识库时同步创建对应存储目录，实现"上传文件与知识库对应"的目录结构
    - 删除知识库：同步清理 向量库（Milvus/Chroma）分片、物理文件、文档记录、
      存储目录，并清理各 AI 配置中的关联引用（保证关联逻辑一致性）

企业级安全约束：
    - 文件扩展名白名单（settings.upload_allowed_exts），超出即拒绝
    - 单文件大小上限（settings.upload_max_size_mb），流式写入超限即中止
    - 存储文件名仅使用 {uuid}{扩展名}，原始文件名只落库，杜绝路径穿越/非法字符

目录结构约定：
    {settings.upload_dir}/{kb_id}/{uuid}{扩展名}

说明：
    - 数据归属：所有查询按网关透传的 user_id 过滤，实现多用户数据隔离
    - 删除采用硬删（文档表无 delete_status 字段），配合向量/文件同步清理保证一致性
"""
import logging
import shutil
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import UploadFile
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.common.exceptions import (
    FileUploadException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
    ValidationFailedException,
)
from app.core.config import settings
from app.models.kb import Kb, KbDocument
from app.schemas.kb import KbCreate, KbResponse, KbUpdate

logger = logging.getLogger("app.kb")


def validate_upload_filename(file_name: str) -> str:
    """校验上传文件名扩展名是否在白名单内，返回小写扩展名（含点）。

    企业级安全：仅允许已知安全扩展名，阻断可执行/未知文件上传。
    """
    ext = Path(file_name).suffix.lower()
    if ext not in settings.upload_allowed_ext_list:
        allowed = ", ".join(settings.upload_allowed_ext_list)
        raise FileUploadException(f"不支持的文件类型：{ext or '无扩展名'}，允许类型：{allowed}")
    return ext


class KbService:
    """知识库服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    # ==================== 知识库 ====================

    def create_kb(self, user_id: str, data: KbCreate, is_admin: bool = False) -> Kb:
        """创建知识库：解析并校验向量库后端 → 落库 → 同步创建对应存储目录。

        流程：插入 ai_kb 记录 → 刷新拿到自增 id → 创建 {upload_dir}/{kb_id} 文件夹

        作用域：scope=shared（共享级）为平台公共知识库，仅超级管理员可创建（网关透传 X-Admin 校验）；
        用户级归属当前用户。共享级 user_id 存创建者，供向量检索/级联清理统一路由。

        向量库后端：
            - 未传或 auto：按全局配置解析为实际后端（milvus/chroma）
            - 显式 milvus/chroma：创建前校验该后端可用，不可用直接拒绝并携带原因，
              避免创建出无法向量化的知识库
        """
        self._ensure_user(user_id)
        scope = (data.scope or "user").strip().lower()
        if scope == "shared":
            self._ensure_admin(is_admin)
        elif scope != "user":
            raise ValidationFailedException(f"不支持的作用域：{scope}")
        backend_name = self._resolve_backend(data.vector_backend)
        kb = Kb(
            user_id=user_id,
            scope=scope,
            name=data.name,
            description=data.description,
            vector_backend=backend_name,
            created_by=user_id,
        )
        self.db.add(kb)
        self.db.commit()
        self.db.refresh(kb)
        # 同步创建知识库对应文件夹
        self._kb_dir(kb.id).mkdir(parents=True, exist_ok=True)
        return kb

    def list_kbs(
        self,
        user_id: str,
        page: int,
        page_size: int,
        is_admin: bool = False,
        target_user_id: Optional[str] = None,
    ) -> dict:
        """知识库分页列表（本人用户级 + 全员可见的共享级），附带每个知识库的文档数量。

        数据范围（管理员视角区分"哪个用户"的知识库）：
            - 普通用户：本人用户级 + 共享级（忽略 target_user_id，防越权）
            - 管理员（网关注入 X-Admin: 1）：target_user_id 有值则查该用户的用户级 + 共享级，
              否则查全部用户数据（含所有用户级与共享级）
        """
        self._ensure_user(user_id)
        query = self.db.query(Kb).filter(Kb.delete_status == "0")
        if is_admin:
            if target_user_id:
                query = query.filter(or_(Kb.user_id == target_user_id, Kb.scope == "shared"))
        else:
            query = query.filter(or_(Kb.user_id == user_id, Kb.scope == "shared"))
        total = query.count()
        items = (
            query.order_by(Kb.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        counts = self._count_documents_by_kb([kb.id for kb in items])
        result: List[KbResponse] = []
        for kb in items:
            item = self._to_response(kb)
            item.file_count = counts.get(kb.id, 0)
            result.append(item)
        return {"list": result, "total": total, "page": page, "page_size": page_size}

    def get_kb_detail(self, user_id: str, kb_id: int, is_admin: bool = False) -> KbResponse:
        """知识库详情（含文档数量）。超级管理员可查看任意用户的知识库。"""
        kb = self.get_kb(user_id, kb_id, is_admin)
        item = self._to_response(kb)
        item.file_count = self.db.query(func.count(KbDocument.id)).filter(KbDocument.kb_id == kb_id).scalar() or 0
        return item

    def update_kb(self, user_id: str, kb_id: int, data: KbUpdate, is_admin: bool = False) -> KbResponse:
        """更新知识库名称 / 描述（共享级仅超级管理员可改）。"""
        kb = self._get_kb_writable(user_id, kb_id, is_admin)
        if data.name is not None:
            kb.name = data.name
        if data.description is not None:
            kb.description = data.description
        kb.updated_by = user_id
        self.db.commit()
        self.db.refresh(kb)
        return self._to_response(kb)

    def delete_kb(self, user_id: str, kb_id: int, is_admin: bool = False) -> dict:
        """删除知识库（级联清理：向量 / 物理文件 / 文档记录 / 存储目录 / AI配置关联）。

        删除顺序设计（保证一致性与可恢复性）：
            1. 清理向量库分片（按 kb 一次性过滤，Milvus/Chroma 双后端，失败仅告警）
            2. 清理文档物理文件与知识库存储目录
            3. 删除文档记录与知识库记录（硬删，保持数据干净）
            4. 清理所有 AI 配置中的关联引用（chat_config.kb_ids 剔除该 kb_id；
               共享知识库可能被任意用户引用，故不做用户过滤）
        """
        kb = self._get_kb_writable(user_id, kb_id, is_admin)
        docs = self.db.query(KbDocument).filter(KbDocument.kb_id == kb.id).all()
        # 1. 向量库：按 kb 一次性清理（使用该知识库选定的后端，归属者 user_id 路由），异常不阻塞删除主流程
        try:
            from app.services.ai.vector_store import get_backend  # 延迟导入，避免强依赖向量库

            get_backend(kb.vector_backend).delete_by_kb(kb.user_id, kb.id)
        except Exception as exc:  # noqa: BLE001 - 向量清理失败不影响知识库删除
            logger.warning("删除知识库 %s 向量失败（已忽略）: %s", kb.id, exc)
        # 2. 物理文件与存储目录
        for doc in docs:
            self._delete_doc_file(doc)
        shutil.rmtree(self._kb_dir(kb.id), ignore_errors=True)
        # 3. 数据库记录
        self.db.query(KbDocument).filter(KbDocument.kb_id == kb.id).delete(
            synchronize_session=False
        )
        self.db.delete(kb)
        self.db.commit()
        # 4. AI 配置关联引用清理（延迟导入避免循环依赖）
        from app.services.chat_config_service import ChatConfigService

        affected = ChatConfigService(self.db).remove_kb_references(kb.id)
        return {"message": "删除成功", "deleted_docs": len(docs), "updated_configs": affected}

    # ==================== 文件上传 ====================

    def upload_document(self, user_id: str, kb_id: int, file: UploadFile, is_admin: bool = False) -> KbDocument:
        """上传文档：校验知识库写权限与文件安全 → 按知识库分目录保存 → 记录元数据。

        安全校验顺序：扩展名白名单 → 内容为空 → 大小上限（流式写入时实时判断）。

        归属设计：共享级知识库仅超级管理员可上传；文档 user_id 统一取知识库归属者
        （创建者），保证向量库写入的 user_id 与检索路由一致，避免多管理员上传导致检索遗漏。
        """
        kb = self._get_kb_writable(user_id, kb_id, is_admin)
        file_name = file.filename or "unnamed"
        ext = validate_upload_filename(file_name)

        # 存储名仅 uuid + 扩展名，原始文件名只入库，避免非法字符/路径穿越
        stored_name = f"{uuid.uuid4().hex}{ext}"
        kb_dir = self._kb_dir(kb.id)
        kb_dir.mkdir(parents=True, exist_ok=True)
        target = kb_dir / stored_name

        size = self._save_stream(file.file, target)
        if size == 0:
            target.unlink(missing_ok=True)
            raise FileUploadException("上传文件内容为空")

        doc = KbDocument(
            kb_id=kb.id,
            user_id=kb.user_id,
            file_name=file_name,
            file_path=f"{kb.id}/{stored_name}",
            file_size=size,
            file_type=ext.lstrip(".") or None,
            parse_status="pending",
        )
        self.db.add(doc)
        self.db.commit()
        self.db.refresh(doc)
        return doc

    def list_documents(
        self, user_id: str, kb_id: int, page: int, page_size: int, is_admin: bool = False
    ) -> dict:
        """知识库文档分页列表（共享级全员可读；按知识库过滤，不限制上传者）。"""
        self.get_kb(user_id, kb_id, is_admin)
        query = self.db.query(KbDocument).filter(KbDocument.kb_id == kb_id)
        total = query.count()
        items = (
            query.order_by(KbDocument.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {"list": items, "total": total, "page": page, "page_size": page_size}

    def delete_document(self, user_id: str, doc_id: int, is_admin: bool = False) -> None:
        """删除文档：同步清理向量库分片（使用所属知识库选定的后端）与物理文件（硬删记录）。

        共享级知识库文档仅超级管理员可删（_get_document 内校验）。
        """
        doc = self._get_document(user_id, doc_id, is_admin)
        # 查询文档所属知识库的向量后端，保证按正确的后端清理向量
        kb = self.db.get(Kb, doc.kb_id)
        backend_name = kb.vector_backend if kb else None
        try:
            from app.services.ai.vector_store import get_backend  # 延迟导入，避免强依赖向量库

            get_backend(backend_name).delete_by_doc(doc.id)
        except Exception as exc:  # noqa: BLE001 - 向量清理失败不影响文档删除
            logger.warning("删除文档 %s 向量失败（已忽略）: %s", doc.id, exc)
        self._delete_doc_file(doc)
        self.db.delete(doc)
        self.db.commit()

    def rename_document(self, user_id: str, doc_id: int, new_name: str, is_admin: bool = False) -> KbDocument:
        """重命名文档：仅更新展示名 file_name（存储文件与向量不变）。

        安全约束：新文件名必须保留与原文件一致的扩展名，防止误改导致
        类型语义混乱（重命名不影响已向量化的分片内容）。
        共享级知识库文档仅超级管理员可重命名。
        """
        doc = self._get_document(user_id, doc_id, is_admin)
        new_name = (new_name or "").strip()
        if not new_name:
            raise ValidationFailedException("文件名不能为空")
        if len(new_name) > 255:
            raise ValidationFailedException("文件名过长（最大 255 字符）")
        new_ext = Path(new_name).suffix.lower().lstrip(".")
        if doc.file_type:
            if not new_ext:
                raise ValidationFailedException("请保留文件扩展名")
            if new_ext != doc.file_type:
                raise ValidationFailedException(f"文件扩展名不可修改（原类型 .{doc.file_type}）")
        doc.file_name = new_name
        self.db.commit()
        self.db.refresh(doc)
        return doc

    # ==================== 内部工具 ====================

    def get_kb(self, user_id: str, kb_id: int, is_admin: bool = False) -> Kb:
        """查询知识库（读）：用户级仅本人可见，共享级全员可见；超级管理员不受归属限制。不存在时抛 404。"""
        self._ensure_user(user_id)
        query = self.db.query(Kb).filter(Kb.id == kb_id, Kb.delete_status == "0")
        if not is_admin:
            query = query.filter(or_(Kb.user_id == user_id, Kb.scope == "shared"))
        kb = query.first()
        if not kb:
            raise NotFoundException("知识库不存在")
        return kb

    def _get_kb_writable(self, user_id: str, kb_id: int, is_admin: bool = False) -> Kb:
        """查询知识库并校验资源归属边界：用户级仅本人（超级管理员不受限），共享级依赖网关注入的授权声明（X-Admin: 1）。

        说明：is_admin 是 server 网关判定超管后注入的授权声明，本服务只消费它做
        "共享级资源是否允许维护"的数据边界校验，不做任何角色/菜单判断。
        """
        kb = self.get_kb(user_id, kb_id, is_admin)
        if kb.scope == "shared" and not is_admin:
            raise ForbiddenException("共享级知识库仅超级管理员可维护")
        return kb

    def _get_document(self, user_id: str, doc_id: int, is_admin: bool = False) -> KbDocument:
        """查询文档 ORM 对象并校验权限（写操作）。

        权限规则：用户级知识库文档仅本人（超级管理员不受限）；共享级知识库文档仅超级管理员可维护。
        """
        self._ensure_user(user_id)
        doc = self.db.query(KbDocument).filter(KbDocument.id == doc_id).first()
        if not doc:
            raise NotFoundException("文档不存在")
        kb = self.db.get(Kb, doc.kb_id)
        if kb and kb.scope == "shared":
            if not is_admin:
                raise ForbiddenException("共享级知识库文档仅超级管理员可维护")
            return doc
        # 用户级文档：本人可维护；超级管理员为最大权限者，可维护任意用户的知识库文档
        if doc.user_id != user_id and not is_admin:
            raise NotFoundException("文档不存在")
        return doc

    @staticmethod
    def _delete_doc_file(doc: KbDocument) -> None:
        """删除文档原始物理文件（不存在或删除失败仅告警，不阻塞删除主流程）。"""
        path = Path(settings.upload_dir) / doc.file_path
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("删除文档物理文件失败 doc_id=%s: %s", doc.id, exc)

    def _kb_dir(self, kb_id: int) -> Path:
        """知识库对应的存储目录。"""
        return Path(settings.upload_dir) / str(kb_id)

    def _count_documents_by_kb(self, kb_ids: List[int]) -> dict:
        """按知识库分组统计文档数量。"""
        if not kb_ids:
            return {}
        rows = (
            self.db.query(KbDocument.kb_id, func.count(KbDocument.id))
            .filter(KbDocument.kb_id.in_(kb_ids))
            .group_by(KbDocument.kb_id)
            .all()
        )
        return {kb_id: count for kb_id, count in rows}

    @staticmethod
    def _save_stream(src, target: Path) -> int:
        """流式落盘并统计字节数，超过大小上限则中止并抛出 413。

        采用分块读写（1MB/块），避免大文件整体载入内存。
        """
        total = 0
        try:
            with target.open("wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > settings.upload_max_size:
                        raise FileUploadException(
                            f"文件超过大小上限：{settings.upload_max_size_mb}MB", status_code=413
                        )
                    out.write(chunk)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return total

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
            raise ForbiddenException("共享级知识库仅超级管理员可维护")

    @staticmethod
    def _resolve_backend(backend: Optional[str]) -> str:
        """解析并校验知识库向量库后端，返回实际后端名（milvus / chroma）。

        - auto / 空：按全局配置解析为实际后端（历史行为，不校验可用性）
        - 显式 milvus / chroma：创建前校验该后端当前可用，不可用抛出带原因的 400
        """
        mode = (backend or settings.vector_store_backend or "auto").strip().lower()
        if mode == "auto":
            from app.services.ai.vector_store import resolve_backend as _resolve

            return _resolve("auto")
        if mode not in ("milvus", "chroma"):
            raise ValidationFailedException(f"不支持的向量库后端：{mode}")
        from app.services.ai.vector_store import backend_status

        item = backend_status()[mode]
        if not item["available"]:
            raise ValidationFailedException(item["reason"] or f"{mode} 向量库当前不可用")
        return mode

    @staticmethod
    def _to_response(kb: Kb) -> KbResponse:
        """ORM 对象转响应体。"""
        return KbResponse(
            id=kb.id,
            name=kb.name,
            description=kb.description,
            scope=kb.scope,
            vector_backend=kb.vector_backend,
            disabled=kb.disabled,
            created_at=kb.created_at,
            updated_at=kb.updated_at,
        )
