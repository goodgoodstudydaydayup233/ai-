"""端到端冒烟验证脚本（本地开发用，不纳入 pytest）。

流程：模拟文档处理流水线 解析→分片→向量化→写入 Milvus→检索，
验证 Milvus 连接、Embedding 模型与检索全链路可用。
运行：python scripts/smoke_milvus.py
"""
import sys
import tempfile
from pathlib import Path

# 确保可从项目根目录导入 app 包
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.ai.chunker_service import ChunkerService
from app.services.ai.embedding_service import embedding_service
from app.services.ai.milvus_service import milvus_service
from app.services.ai.parser_service import ParserService

TEXT = """人工智能知识库是企业智能问答系统的核心组件。
它通过解析文档、向量化存储与语义检索，为用户提供准确的知识问答能力。
Milvus 是一个高性能的向量数据库，支持大规模向量检索。
本地 Embedding 模型将文本转换为语义向量。"""


def main() -> None:
    # 1. 解析（模拟 txt 文件）
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as f:
        f.write(TEXT)
        tmp = f.name
    text = ParserService.extract(tmp, "txt")
    print("[1] 解析完成, 字符数:", len(text))

    # 2. 分片
    chunks = ChunkerService.split(text)
    print("[2] 分片数量:", len(chunks))

    # 3. 向量化
    vectors = embedding_service.encode_documents(chunks)
    print("[3] 向量化完成, 维度:", len(vectors[0]))

    # 4. 写入 Milvus
    milvus_service.ensure_collection()
    inserted = milvus_service.insert_chunks("u100", kb_id=9999, doc_id=9999, chunks=chunks, vectors=vectors)
    print("[4] 写入 Milvus:", inserted, "条")

    # 5. 检索
    qvec = embedding_service.encode_query("什么是知识库？")
    hits = milvus_service.search("u100", 9999, qvec, top_k=3)
    print("[5] 检索结果:")
    for hit in hits:
        print("   -", hit["content"][:30], "...", "score:", round(hit["distance"], 4))

    # 6. 清理
    milvus_service.delete_by_doc(9999)
    Path(tmp).unlink(missing_ok=True)
    print("[6] 清理完成")


if __name__ == "__main__":
    main()
