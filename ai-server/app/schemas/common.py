"""通用请求/响应模型（分页等）。"""
from typing import Generic, List, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    """通用分页返回结构。

    使用示例（结合业务模型声明具体响应类型）：
        @router.get("", response_model=PageResult[KbResponse])
        def list_kbs(...):
            return {"list": [...], "total": 10, "page": 1, "page_size": 10}
    """

    list: List[T]
    total: int
    page: int
    page_size: int
