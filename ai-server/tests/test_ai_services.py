"""AI 服务组件单元测试（解析 / 分片 / Milvus schema，不依赖真实模型与外部服务）。"""
import pytest

from app.common.exceptions import BusinessException
from app.core.config import settings
from app.services.ai.chunker_service import ChunkerService
from app.services.ai.milvus_service import MilvusService
from app.services.ai.parser_service import ParserService


class TestParserService:
    """文档文本抽取。"""

    def test_extract_txt(self, tmp_path):
        f = tmp_path / "a.txt"
        f.write_text("第一行\n\n第二行  ", encoding="utf-8")
        assert ParserService.extract(str(f), "txt") == "第一行\n第二行"

    def test_extract_markdown(self, tmp_path):
        f = tmp_path / "b.md"
        f.write_text("# 标题\n\n正文内容", encoding="utf-8")
        assert "标题" in ParserService.extract(str(f), "md")

    def test_extract_missing_file(self, tmp_path):
        with pytest.raises(BusinessException) as exc:
            ParserService.extract(str(tmp_path / "none.pdf"), "pdf")
        assert "文件不存在" in exc.value.message

    def test_unsupported_type(self, tmp_path):
        f = tmp_path / "a.exe"
        f.write_text("x")
        with pytest.raises(BusinessException) as exc:
            ParserService.extract(str(f), "exe")
        assert "不支持解析" in exc.value.message


class TestChunkerService:
    """文本分片。"""

    def test_split_produces_chunks(self):
        text = "这是一段用于测试分片的文本内容。" * 40
        chunks = ChunkerService.split(text)
        assert len(chunks) >= 1
        assert all(isinstance(c, str) and c for c in chunks)

    def test_chunk_size_not_exceed_config(self):
        text = "这是一段用于测试分片大小限制的文本。" * 200
        chunks = ChunkerService.split(text)
        # 单个分片长度不超过 chunk_size + 分隔符误差
        assert all(len(c) <= settings.chunk_size + 50 for c in chunks)

    def test_empty_text_returns_empty(self):
        assert ChunkerService.split("") == []


class TestMilvusService:
    """Milvus schema 构建（不连接真实服务）。"""

    def test_schema_fields(self):
        service = MilvusService()
        schema = service._build_schema()
        fields = {f.name: f for f in schema.fields}
        assert "embedding" in fields
        assert "user_id" in fields
        assert "content" in fields
        # 主键与自增
        assert fields["id"].is_primary
        assert fields["id"].auto_id

    def test_output_fields_include_content(self):
        assert "content" in MilvusService.OUTPUT_FIELDS
