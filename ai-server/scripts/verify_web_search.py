"""联网搜索能力验证脚本（本地开发用，真实调用各服务商 API）。

用途：验证「联网搜索配置」从配置读取 → 解密 Key → 调用服务商 API（博查 Bocha / Tavily）→ 结果解析 全链路。
不启动服务，直接调用服务层真实联网（会消耗少量 API 额度）。

运行：
    python scripts/verify_web_search.py                        # 遍历所有用户启用配置，搜索默认问题
    python scripts/verify_web_search.py 查询词                 # 指定查询词（所有启用配置）
    python scripts/verify_web_search.py 查询词 用户名ID        # 仅验证指定用户

输出：
    [配置] provider=bocha user=<uid> count=5 freshness=noLimit
    [OK] 命中 5 条，前 3 条：
      1. 标题 | https://...
    [FAIL] provider=tavily: 错误原因（可进一步诊断服务商响应）
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.web_search_config import WebSearchConfig  # noqa: E402
from app.services.ai.web_search_service import PROVIDER_LABELS, WebSearchService  # noqa: E402


def _list_enabled_configs(db: Session) -> list[WebSearchConfig]:
    """查询所有用户启用的联网搜索配置（每个服务商保留最新一条，按创建时间倒序）。"""
    svc = WebSearchService(db)
    configs: list[WebSearchConfig] = []
    users = {
        c.user_id
        for c in db.query(WebSearchConfig.user_id)
        .filter(WebSearchConfig.delete_status == "0", WebSearchConfig.status == "0")
        .all()
    }
    for uid in users:
        configs.extend(svc._list_active_configs(uid))
    return configs


def _diagnose(cfg: WebSearchConfig, query: str) -> None:
    """二次诊断：解密 Key 并直接请求该服务商，打印完整响应以定位 4xx/5xx 原因。"""
    from app.common.crypto import decrypt_ciphertext  # noqa: PLC0415
    from app.core.config import settings  # noqa: PLC0415
    import httpx  # noqa: PLC0415

    api_key = decrypt_ciphertext(cfg.api_key, settings.model_config_secret_key)
    if not api_key:
        print("  [诊断] API Key 解密失败（密钥变更？请重新保存配置）")
        return
    print(f"  [诊断] 解密后 Key 前缀: {api_key[:6]}*** 长度={len(api_key)}")
    base_url = cfg.base_url or WebSearchService._default_base_url(cfg.provider)
    try:
        if cfg.provider == "tavily":
            payload: dict = {"query": query, "max_results": cfg.count}
            time_range = {
                "noLimit": None, "oneDay": "day", "day": "day", "oneWeek": "week", "week": "week",
                "oneMonth": "month", "month": "month", "oneYear": "year", "year": "year",
            }.get(cfg.freshness or "noLimit")
            if time_range:
                payload["time_range"] = time_range
        else:
            payload = {"query": query, "count": cfg.count, "freshness": cfg.freshness or "noLimit", "summary": True}
        resp = httpx.post(
            base_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=settings.web_search_timeout,
        )
        print(f"  [诊断] HTTP {resp.status_code} 响应: {resp.text[:300]}")
    except Exception as exc:  # noqa: BLE001
        print(f"  [诊断] 请求异常: {exc}")


def main() -> None:
    query = sys.argv[1] if len(sys.argv) > 1 else "杭州今天天气"
    only_user = sys.argv[2] if len(sys.argv) > 2 else None

    db = SessionLocal()
    try:
        configs = _list_enabled_configs(db)
        if not configs:
            print("未找到任何「启用」状态的联网搜索配置。")
            print("请先在管理后台「联网搜索配置」页新增配置并保持启用状态（status=0）。")
            return
        if only_user:
            configs = [c for c in configs if c.user_id == only_user]
            if not configs:
                print(f"用户 {only_user} 没有启用状态的联网搜索配置。")
                return

        svc = WebSearchService(db)
        for cfg in configs:
            print(
                f"[配置] provider={cfg.provider}({PROVIDER_LABELS.get(cfg.provider, cfg.provider)}) "
                f"user={cfg.user_id} count={cfg.count} freshness={cfg.freshness} "
                f"base_url={cfg.base_url or '默认'}"
            )
            results, errors = svc.search(cfg.user_id, query)
            # 仅展示当前服务商对应的结果/错误
            provider_results = [r for r in results if r.get("provider") == cfg.provider]
            provider_errors = [e for e in errors if e.get("provider") == cfg.provider]
            if provider_results:
                print(f"  [OK] 命中 {len(provider_results)} 条，前 {min(3, len(provider_results))} 条：")
                for i, item in enumerate(provider_results[:3]):
                    print(f"    {i + 1}. {item['title']} | {item['url']}")
            else:
                reason = provider_errors[0]["error"] if provider_errors else "无返回结果"
                print(f"  [FAIL] {reason}")
                _diagnose(cfg, query)
    finally:
        db.close()


if __name__ == "__main__":
    main()
