"""文档文本抽取服务。

将上传的原始文件（PDF / Word / Markdown / TXT）解析为纯文本，
供后续分片与向量化阶段使用。

支持格式：
    - pdf      依赖 pypdf，逐页抽取文本
    - docx     依赖 python-docx，抽取段落与表格文本
    - md/txt   按 UTF-8 读取（兼容 GBK 兜底）

使用示例：
    text = ParserService.extract("data/uploads/1/ab12.pdf", "pdf")
"""
import logging
from pathlib import Path
from typing import Optional

from app.common.exceptions import BusinessException

logger = logging.getLogger("app.parser")


class ParserService:
    """文档文本抽取服务。"""

    # 文本抽取支持的文件类型（与上传白名单对齐）
    SUPPORTED_TYPES = {"pdf", "docx", "md", "markdown", "txt"}

    @classmethod
    def extract(cls, file_path: str, file_type: str) -> str:
        """按文件类型抽取纯文本。

        Args:
            file_path: 已落盘的原始文件绝对路径
            file_type: 小写扩展名（如 pdf / docx / md / txt）

        Returns:
            抽取出的纯文本（自动去除多余空白）

        Raises:
            BusinessException: 文件不存在或类型不支持
        """
        path = Path(file_path)
        if not path.exists():
            raise BusinessException(f"文件不存在：{file_path}")

        handler = cls._get_handler(file_type)
        try:
            text = handler(path)
        except Exception as exc:
            logger.exception("文档解析失败: %s (%s)", file_path, file_type)
            raise BusinessException(f"文档解析失败：{exc}") from exc

        return cls._clean_text(text)

    # ==================== 内部工具 ====================

    @classmethod
    def _get_handler(cls, file_type: str):
        """按类型分发解析器。"""
        file_type = (file_type or "").lower()
        if file_type not in cls.SUPPORTED_TYPES:
            raise BusinessException(f"不支持解析的文件类型：{file_type or '未知'}")
        return {
            "pdf": cls._extract_pdf,
            "docx": cls._extract_docx,
            "md": cls._extract_text,
            "markdown": cls._extract_text,
            "txt": cls._extract_text,
        }[file_type]

    @staticmethod
    def _extract_pdf(path: Path) -> str:
        """PDF 文本抽取：逐页提取，页间用换行分隔。"""
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = []
        for page in reader.pages:
            text = page.extract_text() or ""
            pages.append(text)
        return "\n".join(pages)

    @staticmethod
    def _extract_docx(path: Path) -> str:
        """Word 文本抽取：段落 + 表格文本。"""
        import docx  # python-docx

        document = docx.Document(str(path))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)

    @staticmethod
    def _extract_text(path: Path) -> str:
        """纯文本抽取：UTF-8 优先，GBK 兜底。"""
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return path.read_text(encoding="gbk", errors="replace")

    @staticmethod
    def _clean_text(text: str) -> str:
        """清洗文本：折叠多余空白、去除首尾空白。"""
        lines = (line.strip() for line in text.splitlines())
        cleaned = "\n".join(line for line in lines if line)
        return cleaned.strip()
