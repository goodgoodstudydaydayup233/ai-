"""长期记忆管理路由。

@路由前缀 /v1/memories（由 api_router 统一挂载）
@接口（身份由 Node 网关透传 X-User-Id / X-Username；管理员透传 X-Admin: 1）
    - GET    /v1/memories                分页列表（支持按 AI 配置 / 关键字 / 用户过滤）
    - GET    /v1/memories/{memory_id}    记忆详情
    - POST   /v1/memories                新增记忆（手动记录，同步写入向量）
    - PUT    /v1/memories/{memory_id}    更新记忆（内容变更时重建向量）
    - DELETE /v1/memories/{memory_id}    软删记忆（同步删除向量）
@数据范围
    - 普通用户：仅本人数据（user_id 过滤参数被忽略，防越权）
    - 管理员（网关注入 X-Admin: 1）：不传 user_id 查全部用户，传 user_id 查指定用户；
      响应附带归属 user_id 与 AI 配置名称，供管理页区分"哪个用户 / 哪个 AI 配置"
@说明
    - 对话自动抽取（source=auto）由 /v1/chat/stream 在流式结束后后台触发
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.schemas.common import PageResult
from app.schemas.memory import MemoryCreate, MemoryResponse, MemoryUpdate
from app.services.ai.memory_service import MemoryService

router = APIRouter(tags=["长期记忆"], prefix="/memories")


@router.get("", response_model=PageResult[MemoryResponse], summary="记忆列表（分页）")
def list_memories(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    chat_config_id: Optional[int] = Query(default=None, description="按 AI 配置过滤"),
    keyword: Optional[str] = Query(default="", max_length=200, description="记忆内容关键字"),
    user_id: Optional[str] = Query(default=None, description="按归属用户过滤（仅管理员生效）"),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """记忆条目分页列表：普通用户仅本人；管理员可查全部或指定用户（供管理页区分归属）。"""
    return MemoryService(db).list_memories(
        user["user_id"], chat_config_id, keyword, page, page_size,
        is_admin=user["is_admin"], target_user_id=user_id,
    )


@router.post("/cleanup", summary="清理过期记忆")
def cleanup_expired_memories(
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """手动触发清理：软删所有超过保留天数的记忆并移除向量（保留天数取各 AI 配置 memory_retention_days，0 永久保留）。

    与每小时定时任务共用同一清理逻辑，便于在「长期记忆」页面即时生效。
    """
    cleaned = MemoryService(db).cleanup_expired()
    return {"message": f"已清理 {cleaned} 条过期记忆", "cleaned": cleaned}


@router.get("/{memory_id}", response_model=MemoryResponse, summary="记忆详情")
def get_memory_detail(
    memory_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """记忆条目详情（普通用户校验归属；管理员可查看任意用户记忆）。"""
    return MemoryService(db).get_memory(user["user_id"], memory_id, is_admin=user["is_admin"])


@router.post("", response_model=MemoryResponse, summary="新增记忆")
def create_memory(
    data: MemoryCreate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """手动新增一条记忆（同步向量化，供对话召回）。"""
    return MemoryService(db).create_memory(user["user_id"], data)


@router.put("/{memory_id}", response_model=MemoryResponse, summary="更新记忆")
def update_memory(
    memory_id: int,
    data: MemoryUpdate,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """更新记忆条目；内容变更时重建向量。管理员可维护他人记忆。"""
    return MemoryService(db).update_memory(user["user_id"], memory_id, data, is_admin=user["is_admin"])


@router.delete("/{memory_id}", summary="删除记忆")
def delete_memory(
    memory_id: int,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """软删记忆条目并移除向量。管理员可删除他人记忆。"""
    MemoryService(db).delete_memory(user["user_id"], memory_id, is_admin=user["is_admin"])
    return {"message": "删除成功"}
