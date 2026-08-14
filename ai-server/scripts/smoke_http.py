"""HTTP 全链路冒烟验证（本地开发用）。

通过 TestClient 走真实 HTTP 链路：
创建知识库 → 上传文档（触发后台解析向量化）→ 查看文档状态 → 语义检索。
运行：python scripts/smoke_http.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
HEADERS = {"X-User-Id": "http-smoke", "X-Username": "smoke-user"}


def main() -> None:
    # 1. 创建知识库
    resp = client.post("/v1/kb", json={"name": "冒烟知识库"}, headers=HEADERS)
    assert resp.status_code == 200, resp.text
    kb = resp.json()
    print("[1] 创建知识库:", kb["id"], kb["name"])

    # 2. 上传文档（markdown），触发后台解析
    content = """# 企业知识库指南
知识库用于存储和管理企业文档。
文档上传后会被解析、分片并向量化，最终写入向量数据库。
向量检索是智能问答的基础能力。"""
    resp = client.post(
        f"/v1/kb/{kb['id']}/documents",
        files={"file": ("guide.md", content.encode("utf-8"), "text/markdown")},
        headers=HEADERS,
    )
    assert resp.status_code == 200, resp.text
    doc = resp.json()
    print("[2] 上传文档:", doc["id"], doc["file_name"], "status=", doc["parse_status"])

    # 3. 后台任务随 TestClient 同步执行完成，读取文档列表确认解析状态
    resp = client.get(f"/v1/kb/{kb['id']}/documents?page=1&pageSize=10", headers=HEADERS)
    items = resp.json()["list"]
    latest = items[0]
    print("[3] 解析状态:", latest["parse_status"], "chunk_count=", latest["chunk_count"])
    assert latest["parse_status"] == "success", "文档未成功向量化"

    # 4. 语义检索
    resp = client.post(
        f"/v1/kb/{kb['id']}/documents/search",
        json={"query": "什么是知识库？", "top_k": 3},
        headers=HEADERS,
    )
    assert resp.status_code == 200, resp.text
    hits = resp.json()["list"]
    print("[4] 检索命中:", len(hits), "条")
    for hit in hits:
        print("   -", hit["content"][:40], "...", "score:", round(hit["distance"], 4))

    # 5. 清理：删除文档与知识库（连带清理向量）
    resp = client.delete(f"/v1/documents/{doc['id']}", headers=HEADERS)
    assert resp.status_code == 200, resp.text
    print("[5] 清理文档完成")


if __name__ == "__main__":
    main()
