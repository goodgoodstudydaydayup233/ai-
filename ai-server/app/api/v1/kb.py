"""知识库管理路由。

@路由前缀 /v1/kb（由 api_router 统一挂载）
@接口
    - POST   /v1/kb                   创建知识库（同步创建存储目录）
    - GET    /v1/kb                   知识库列表（分页，附带文档数量）
    - GET    /v1/kb/{kb_id}           知识库详情
    - PUT    /v1/kb/{kb_id}           更新知识库
    - DELETE /v1/kb/{kb_id}           删除知识库（级联清理向量/文件/记录/目录/AI配置关联）
    - POST   /v1/kb/{kb_id}/documents 上传文档（multipart，按知识库分目录存储，异步解析向量化）
    - GET    /v1/kb/{kb_id}/documents 文档列表（分页）
@权限说明
    - 用户身份由 Node 网关透传（X-User-Id / X-Username），此处仅做数据归属过滤
"""
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.common import PageResult
from app.schemas.kb import DocumentResponse, KbCreate, KbResponse, KbUpdate
from app.services.ai.document_processor import process_document_task
from app.services.kb_service import KbService

router = APIRouter(tags=["知识库"], prefix="/kb")


@router.get("/vector-backends", summary="向量库后端可用性")
def list_vector_backends(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """探测 Milvus / Chroma 两个向量库后端的可用状态，供创建知识库时前端禁用不可用项。

    返回结构：
        {
            "milvus": {"available": bool, "reason": Optional[str]},
            "chroma": {"available": bool, "reason": Optional[str]},
        }
    不可用时 reason 为具体原因文案（依赖未安装 / 服务不可达 / 初始化失败等），可直接展示。
    """
    from app.services.ai.vector_store import backend_status

    return backend_status()


@router.post("", response_model=KbResponse, summary="创建知识库")
def create_kb(
    data: KbCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """创建知识库：落库并同步创建对应存储目录。

    scope=shared（共享级）为平台公共知识库，仅超级管理员可创建（网关透传 X-Admin 校验）。
    """
    return KbService(db).create_kb(user["user_id"], data, user["is_admin"])


@router.get("", response_model=PageResult[KbResponse], summary="知识库列表（分页）")
def list_kbs(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """知识库分页列表：普通用户仅本人（含共享级）；管理员可查全部或指定用户（供管理页筛选区分）。"""
    return KbService(db).list_kbs(
        user["user_id"], page, page_size,
        is_admin=user["is_admin"], target_user_id=user_id,
    )


@router.get("/{kb_id}", response_model=KbResponse, summary="知识库详情")
def get_kb_detail(
    kb_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """知识库详情（含文档数量）。超级管理员可查看任意用户的知识库。"""
    return KbService(db).get_kb_detail(user["user_id"], kb_id, user["is_admin"])


@router.put("/{kb_id}", response_model=KbResponse, summary="更新知识库")
def update_kb(
    kb_id: int,
    data: KbUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新知识库名称 / 描述（共享级仅超级管理员可改）。"""
    return KbService(db).update_kb(user["user_id"], kb_id, data, user["is_admin"])


@router.delete("/{kb_id}", summary="删除知识库")
def delete_kb(
    kb_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """删除知识库：级联清理向量库（Milvus/Chroma）、物理文件、文档记录、
    存储目录，并清理所有 AI 配置中的关联引用（共享级仅超级管理员可删）。
    """
    return KbService(db).delete_kb(user["user_id"], kb_id, user["is_admin"])


@router.post("/{kb_id}/documents", response_model=DocumentResponse, summary="上传文档")
async def upload_document(
    kb_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="待上传文件"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """上传文档：按知识库分目录保存文件，记录元数据并触发异步解析向量化。

    共享级知识库仅超级管理员可上传（网关透传 X-Admin 校验）。
    """
    doc = KbService(db).upload_document(user["user_id"], kb_id, file, user["is_admin"])
    # 后台解析流水线：解析 → 分片 → 向量化 → 写入 Milvus
    background_tasks.add_task(process_document_task, doc.id)
    return doc


@router.get("/{kb_id}/documents", response_model=PageResult[DocumentResponse], summary="文档列表（分页）")
def list_documents(
    kb_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """知识库文档分页列表。超级管理员可查看任意用户知识库的文档。"""
    return KbService(db).list_documents(user["user_id"], kb_id, page, page_size, user["is_admin"])
