"""分片管理路由（骨架，接口规划见下）。

@路由前缀 /v1/documents/{doc_id}/chunks
@接口规划
    - GET    /v1/documents/{doc_id}/chunks      分片列表（分页，查看切分结果）
    - PUT    /v1/chunks/{chunk_id}              编辑分片文本（编辑后触发重向量化）
    - DELETE /v1/chunks/{chunk_id}              删除分片
@说明
    - 分片是检索的最小单元，文本与向量一一对应
    - 修改分片需同步更新 Milvus 中的向量，保证检索一致性
"""
from fastapi import APIRouter

router = APIRouter(tags=["分片"])
