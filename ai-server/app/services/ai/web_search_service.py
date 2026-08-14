"""联网搜索服务（支持多服务商：博查 Bocha / Tavily）。

职责：
    - 读取用户启用的全部联网搜索配置（每个服务商独立配置/启用）
    - 对每个启用的服务商分别调用其搜索 API，合并结果供 LLM 上下文使用
    - 返回 (合并结果, 失败错误列表)；任一服务商失败仅记录错误，不影响其他服务商与对话链路

健壮性：
    - 未配置 / 未启用 / API Key 无效 / 网络异常 均降级返回空结果，绝不影响主对话链路
    - 超时受 settings.web_search_timeout 控制（默认 5s）

使用示例：
    results, errors = WebSearchService(db).search(user_id, "杭州今天天气")
    # results: [{"title": "...", "url": "...", "snippet": "...", "summary": "...", "site_name": "...", "provider": "bocha"}]
    # errors:  [{"provider": "tavily", "error": "HTTP 401: Invalid API key"}]
"""
import logging
from typing import List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.common.crypto import decrypt_ciphertext
from app.core.config import settings
from app.models.web_search_config import WebSearchConfig, WebSearchUserPref

logger = logging.getLogger("app.web_search")

# 服务商展示名（用于上下文标注与错误提示）
PROVIDER_LABELS = {"bocha": "博查 Bocha", "tavily": "Tavily"}

# Tavily time_range 参数映射（与配置的 freshness 值对齐；None 表示不限时间）
_TAVILY_TIME_RANGE = {
    "noLimit": None,
    "oneDay": "day",
    "day": "day",
    "oneWeek": "week",
    "week": "week",
    "oneMonth": "month",
    "month": "month",
    "oneYear": "year",
    "year": "year",
}


class WebSearchService:
    """联网搜索服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    def search(
        self,
        user_id: str,
        query: str,
        top_k: Optional[int] = None,
        providers: Optional[List[dict]] = None,
    ) -> Tuple[List[dict], List[dict]]:
        """对所有启用的服务商分别联网搜索，返回 (合并结果, 失败错误列表)。

        博查与 Tavily 同时启用时各搜索一次后合并结果；部分服务商失败时，
        成功结果照常返回、失败原因记录于 errors（{provider, error}）。

        Args:
            user_id:   归属用户
            query:     搜索问题（用户原始提问）
            top_k:     结果条数上限（默认取各搜索配置的 count）
            providers: AI 配置勾选的服务商（[{provider, scope}]）；空/None 走默认逻辑
                       （用户级优先、无则按偏好回退共享级）
        """
        if not user_id or not query or not query.strip():
            return [], []
        configs = self._list_active_configs(user_id, providers)
        if not configs:
            # 全部服务商均未开启配置：不尝试搜索（AI 配置开启"联网搜索"时由前端引导配置）
            return [], []

        results: List[dict] = []
        errors: List[dict] = []
        for config in configs:
            provider = config.provider
            label = PROVIDER_LABELS.get(provider, provider)
            api_key = decrypt_ciphertext(config.api_key, settings.model_config_secret_key)
            if not api_key:
                errors.append(
                    {"provider": provider, "error": f"{label} API Key 无效或解密失败，请重新保存搜索配置"}
                )
                logger.warning("联网搜索配置 user=%s provider=%s 的 API Key 无效，跳过联网", user_id, provider)
                continue

            count = top_k if isinstance(top_k, int) and 1 <= top_k <= 10 else config.count
            base_url = config.base_url or self._default_base_url(provider)
            try:
                if provider == "tavily":
                    items = self._search_tavily(base_url, api_key, query, count, config.freshness)
                else:
                    items = self._search_bocha(base_url, api_key, query, count, config.freshness)
                results.extend(items)
            except httpx.HTTPStatusError as exc:
                # 服务商返回 4xx/5xx：优先解析其 message 作为错误详情
                errors.append({"provider": provider, "error": self._http_error_detail(exc)})
                logger.warning("联网搜索失败 user=%s provider=%s: %s", user_id, provider, errors[-1]["error"])
            except Exception as exc:  # noqa: BLE001 - 联网搜索失败降级，不影响对话
                errors.append({"provider": provider, "error": str(exc) or exc.__class__.__name__})
                logger.warning("联网搜索失败 user=%s provider=%s: %s", user_id, provider, exc)
        return results, errors

    # ==================== 各服务商实现 ====================

    @staticmethod
    def _search_bocha(base_url: str, api_key: str, query: str, count: int, freshness: Optional[str]) -> List[dict]:
        """博查 Web Search API：GET webPages.value 列表。"""
        payload = {
            "query": query.strip(),
            "count": count,
            "freshness": freshness or "noLimit",
            "summary": True,
        }
        resp = httpx.post(
            base_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=settings.web_search_timeout,
        )
        resp.raise_for_status()
        pages = ((resp.json().get("data") or {}).get("webPages") or {}).get("value") or []
        results: List[dict] = []
        for item in pages:
            url = str(item.get("url") or "").strip()
            title = str(item.get("name") or "").strip()
            if not url and not title:
                continue
            results.append(
                {
                    "title": title or url,
                    "url": url,
                    "snippet": str(item.get("snippet") or "").strip(),
                    "summary": str(item.get("summary") or "").strip(),
                    "site_name": str(item.get("siteName") or "").strip(),
                    "provider": "bocha",
                }
            )
        return results[:count]

    @staticmethod
    def _search_tavily(base_url: str, api_key: str, query: str, count: int, freshness: Optional[str]) -> List[dict]:
        """Tavily Search API：POST /search，返回 results 列表。"""
        payload: dict = {"query": query.strip(), "max_results": count}
        time_range = _TAVILY_TIME_RANGE.get(freshness or "noLimit")
        if time_range:
            payload["time_range"] = time_range
        resp = httpx.post(
            base_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=settings.web_search_timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        answer = str(data.get("answer") or "").strip()
        results: List[dict] = []
        for item in data.get("results") or []:
            url = str(item.get("url") or "").strip()
            title = str(item.get("title") or "").strip()
            if not url and not title:
                continue
            content = str(item.get("content") or "").strip()
            results.append(
                {
                    "title": title or url,
                    "url": url,
                    "snippet": content,
                    "summary": answer,
                    "site_name": "",
                    "provider": "tavily",
                }
            )
        return results[:count]

    # ==================== 内部工具 ====================

    @staticmethod
    def _default_base_url(provider: str) -> str:
        """服务商默认搜索端点（配置未填 base_url 时使用）。"""
        return settings.tavily_base_url if provider == "tavily" else settings.web_search_base_url

    @staticmethod
    def _http_error_detail(exc: httpx.HTTPStatusError) -> str:
        """从 HTTP 错误响应中提取服务商 message，兜底返回响应体前 200 字符。"""
        try:
            detail = exc.response.json().get("message") or exc.response.text[:200]
        except Exception:  # noqa: BLE001 - 响应体非 JSON 时兜底
            detail = exc.response.text[:200]
        return f"HTTP {exc.response.status_code}: {detail}"

    def _list_active_configs(self, user_id: str, providers: Optional[List[dict]] = None) -> List[WebSearchConfig]:
        """取生效的联网搜索配置。

        providers 为空（AI 配置未勾选服务商）→ 默认逻辑：用户级优先，未配置时按偏好回退共享级；
        providers 非空 → 精确按 AI 配置勾选的 (provider, scope) 取各自最新启用配置，
        绕过默认回退逻辑（"选择共享的 Bocha" 即直接用共享级配置，不用用户级）。
        """
        if providers:
            active: List[WebSearchConfig] = []
            for pick in providers:
                provider = (pick or {}).get("provider")
                scope = (pick or {}).get("scope")
                if not provider or scope not in ("user", "shared"):
                    continue
                row = (
                    self.db.query(WebSearchConfig)
                    .filter(
                        WebSearchConfig.provider == provider,
                        WebSearchConfig.scope == scope,
                        WebSearchConfig.status == "0",
                        WebSearchConfig.delete_status == "0",
                    )
                    .order_by(WebSearchConfig.created_at.desc())
                    .first()
                )
                if row:
                    active.append(row)
            return active

        # ==================== 默认逻辑（未选择服务商） ====================
        # 用户级全部未删除记录（含停用：用于判定该服务商是否已被用户显式覆盖）
        user_rows = (
            self.db.query(WebSearchConfig)
            .filter(
                WebSearchConfig.user_id == user_id,
                WebSearchConfig.scope == "user",
                WebSearchConfig.delete_status == "0",
            )
            .order_by(WebSearchConfig.provider.asc(), WebSearchConfig.created_at.desc())
            .all()
        )
        user_covered = {row.provider for row in user_rows}
        # 用户级启用的配置（生效项，按服务商保留最新一条）
        active: List[WebSearchConfig] = []
        seen: set = set()
        for row in user_rows:
            if row.status != "0" or row.provider in seen:
                continue
            seen.add(row.provider)
            active.append(row)

        # 共享级回退：用户偏好开启时，未覆盖的服务商补充共享级启用配置
        if self._use_shared(user_id):
            shared_rows = (
                self.db.query(WebSearchConfig)
                .filter(
                    WebSearchConfig.scope == "shared",
                    WebSearchConfig.delete_status == "0",
                    WebSearchConfig.status == "0",
                )
                .all()
            )
            for row in shared_rows:
                if row.provider not in user_covered:
                    active.append(row)
        return active

    def _use_shared(self, user_id: str) -> bool:
        """读取用户"共享回退"偏好：默认启用；偏好行 use_shared=0 表示关闭。"""
        pref = self.db.query(WebSearchUserPref).filter(WebSearchUserPref.user_id == user_id).first()
        return pref.use_shared != "0" if pref else True
