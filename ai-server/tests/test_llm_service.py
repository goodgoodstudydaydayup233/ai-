"""LLM 对话服务测试（不发起真实 LLM 调用，覆盖配置校验与参数组装）。"""
import pytest
from openai import OpenAI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.crypto import encrypt_plaintext
from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.core.config import settings
from app.db.base import Base
from app.models.model_config import ModelConfig
from app.schemas.chat import ChatMessage, ChatStreamRequest
from app.services.ai.llm_service import LLMService


@pytest.fixture()
def db():
    """sqlite 内存库会话：手工建 ai_model_config / ai_model_provider 表（INTEGER 主键）。"""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_model_config (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id VARCHAR(50) NOT NULL,
                scope VARCHAR(10) NOT NULL DEFAULT 'user',
                provider VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                model_name VARCHAR(100) NOT NULL,
                api_key VARCHAR(500) NOT NULL,
                base_url VARCHAR(500),
                is_default VARCHAR(1) NOT NULL DEFAULT '0',
                support_image VARCHAR(1) NOT NULL DEFAULT '0',
                status VARCHAR(1) NOT NULL DEFAULT '0',
                remark VARCHAR(500),
                delete_status VARCHAR(1) NOT NULL DEFAULT '0',
                created_by VARCHAR(50),
                updated_by VARCHAR(50),
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            """
            CREATE TABLE ai_model_provider (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider VARCHAR(50) NOT NULL UNIQUE,
                label VARCHAR(100) NOT NULL,
                default_base_url VARCHAR(500),
                default_models TEXT,
                sort INTEGER NOT NULL DEFAULT 0,
                status VARCHAR(1) NOT NULL DEFAULT '0',
                remark VARCHAR(500),
                delete_status VARCHAR(1) NOT NULL DEFAULT '0',
                created_by VARCHAR(50),
                updated_by VARCHAR(50),
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO ai_model_provider (provider, label, default_base_url, created_at, updated_at) VALUES ('deepseek', 'DeepSeek', 'https://api.deepseek.com/v1', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()

    secret = settings.model_config_secret_key
    session.add_all(
        [
            ModelConfig(
                user_id="user1",
                provider="deepseek",
                name="默认模型",
                model_name="deepseek-chat",
                api_key=encrypt_plaintext("sk-test-123", secret),
                base_url=None,  # 测试兜底到服务商默认
                status="0",
            ),
            ModelConfig(
                user_id="user1",
                provider="deepseek",
                name="停用模型",
                model_name="deepseek-chat",
                api_key=encrypt_plaintext("sk-test-123", secret),
                status="1",
            ),
            ModelConfig(
                user_id="user2",
                provider="deepseek",
                name="他人模型",
                model_name="deepseek-chat",
                api_key=encrypt_plaintext("sk-test-123", secret),
                status="0",
            ),
        ]
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


def _request(**overrides):
    """构造合法请求体。"""
    data = dict(
        model_config_id=1,
        system_prompt="你是客服。",
        kb_ids=[],
        temperature=0.7,
        max_tokens=2048,
        messages=[ChatMessage(role="user", content="你好")],
    )
    data.update(overrides)
    return ChatStreamRequest(**data)


def test_schema_requires_messages():
    with pytest.raises(ValueError):
        ChatStreamRequest(model_config_id=1, system_prompt="x", messages=[])
    # model_config_id 必填
    with pytest.raises(ValueError):
        ChatStreamRequest(system_prompt="x", messages=[ChatMessage(role="user", content="hi")])
    # 允许合法请求（最后一条为 user）
    assert _request().model_config_id == 1


def test_stream_chat_config_not_found(db):
    with pytest.raises(NotFoundException):
        LLMService(db).stream_chat("user1", 999, "x", [], [{"role": "user", "content": "hi"}], 0.7, 2048)


def test_stream_chat_disabled_config(db):
    with pytest.raises(NotFoundException):
        LLMService(db).stream_chat("user1", 2, "x", [], [{"role": "user", "content": "hi"}], 0.7, 2048)


def test_stream_chat_not_owned(db):
    with pytest.raises(NotFoundException):
        LLMService(db).stream_chat("user1", 3, "x", [], [{"role": "user", "content": "hi"}], 0.7, 2048)


def test_stream_chat_missing_user(db):
    with pytest.raises(UnauthorizedException):
        LLMService(db).stream_chat("", 1, "x", [], [{"role": "user", "content": "hi"}], 0.7, 2048)


def test_chat_message_empty_content_normalized():
    """空数组 content 应归一化为空字符串（兼容前端撤回等边界残留，避免 422 阻塞对话）。"""
    assert ChatMessage(role="user", content=[]).content == ""
    assert ChatMessage(role="assistant", content="").content == ""
    # 非空多模态数组不受影响
    msg = ChatMessage(role="user", content=[{"type": "image_url", "image_url": {"url": "data:image/png;base64,x"}}])
    assert msg.content[0].image_url.url.endswith("x")


def test_multimodal_large_image_url():
    """多模态图片 base64 url（超 200k 字符）应通过校验：前端单图 ≤5MB 编码后约 690 万字符。"""
    big_url = "data:image/png;base64," + "A" * 1_000_000  # 约 100 万字符，模拟真实内联图片
    msg = ChatMessage(
        role="user",
        content=[
            {"type": "text", "text": "描述这张图片"},
            {"type": "image_url", "image_url": {"url": big_url}},
        ],
    )
    # pydantic union 解析：图片块应还原为 ChatContentImage 模型
    assert msg.content[1].image_url.url == big_url


def test_stream_chat_parallel_retrieval(db, monkeypatch):
    """知识库检索经并行线程池执行且结果正确注入上下文；空流正常结束不报错（不发起真实 LLM）。"""
    class FakeCompletions:
        def create(self, **kwargs):
            return iter([])  # 空流，避免真实 LLM 调用

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.chat = type("_Chat", (), {"completions": FakeCompletions()})()

    class FakeDb:
        def close(self):
            pass

    monkeypatch.setattr("app.services.ai.llm_service.OpenAI", FakeClient)
    # 并行任务使用独立会话：替换 SessionLocal 为假对象，避免测试触碰真实数据库
    monkeypatch.setattr("app.services.ai.llm_service.SessionLocal", lambda: FakeDb())
    # 替换 _build_context（线程内真实实现会查询 Kb/向量库），固定返回参考上下文
    monkeypatch.setattr(
        LLMService,
        "_build_context",
        lambda self, *a, **k: ("参考上下文", [{"doc_id": 1, "file_name": "手册.pdf"}]),
    )

    result = LLMService(db).stream_chat(
        "user1", 1, "system-x", [1], [{"role": "user", "content": "测试问题"}], 0.7, 2048
    )
    assert result.references == [{"doc_id": 1, "file_name": "手册.pdf"}]
    assert list(result.stream) == []


def test_last_user_message(db):
    svc = LLMService(db)
    messages = [
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "在的"},
        {"role": "user", "content": "我的问题"},
    ]
    assert svc._last_user_message(messages) == "我的问题"
    assert svc._last_user_message([{"role": "assistant", "content": "仅回复"}]) == ""


def test_extract_text_content_multimodal():
    """多模态 content 数组仅提取文本块（图片块忽略），供检索/记忆等环节使用。"""
    from app.services.ai.llm_service import extract_text_content

    # 纯文本原样返回
    assert extract_text_content("你好") == "你好"
    # 多模态数组：提取 text 块，忽略 image_url 块
    content = [
        {"type": "text", "text": "描述一下这张图片"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,xxx"}},
    ]
    assert extract_text_content(content) == "描述一下这张图片"
    # 空文本块 / 未知结构不报错
    assert extract_text_content([{"type": "text", "text": ""}, {"type": "image_url", "image_url": {}}]) == ""
    assert extract_text_content([1, "直接文本"]) == "直接文本"
    assert extract_text_content(None) == "None"


def test_last_user_message_multimodal(db):
    """最后一条用户消息为多模态数组时，query 取文本块内容。"""
    svc = LLMService(db)
    messages = [
        {"role": "user", "content": "你好"},
        {"role": "user", "content": [{"type": "text", "text": "分析这个图表"}, {"type": "image_url", "image_url": {"url": "data:..."}}]},
    ]
    assert svc._last_user_message(messages) == "分析这个图表"


def test_provider_base_url_fallback(db):
    svc = LLMService(db)
    assert svc._get_provider_base_url("deepseek") == "https://api.deepseek.com/v1"
    assert svc._get_provider_base_url("not-exist") is None


def test_strip_code_fence():
    """去除模型输出中 ```json 代码块包裹。"""
    svc = LLMService.__new__(LLMService)
    assert svc._strip_code_fence('```json\n["a","b"]\n```') == '["a","b"]'
    assert svc._strip_code_fence('["a"]') == '["a"]'


def test_expand_queries_parses_json(db, monkeypatch):
    """语义扩充：模型返回 JSON 数组时正确解析，并去重且剔除与原文相同的查询。"""
    svc = LLMService(db)
    model = db.query(ModelConfig).first()

    class _Resp:
        class _Choice:
            class _Msg:
                content = '```json\n["你好吗","您最近如何","你好吗","你好"]\n```'

            message = _Msg()

        choices = [_Choice()]

    client = OpenAI(api_key="sk-test", base_url="http://localhost")
    monkeypatch.setattr(client.chat.completions, "create", lambda *a, **k: _Resp())
    result = svc._expand_queries(client, model, "你好", 3)
    assert result == ["你好吗", "您最近如何"]


def test_expand_queries_failure_returns_empty(db, monkeypatch):
    """语义扩充：调用失败时降级返回空列表（按原问题检索，不阻塞对话）。"""
    svc = LLMService(db)
    model = db.query(ModelConfig).first()

    def _boom(*args, **kwargs):
        raise RuntimeError("network error")

    client = OpenAI(api_key="sk-test", base_url="http://localhost")
    monkeypatch.setattr(client.chat.completions, "create", _boom)
    assert svc._expand_queries(client, model, "你好", 2) == []
    assert svc._expand_queries(client, model, "你好", 0) == []
    assert svc._expand_queries(client, model, "", 2) == []


def test_explain_web_error():
    """联网搜索失败解释：按服务商给出针对性说明（余额不足/Key 无效/限流/超时/未知）。"""
    svc = LLMService.__new__(LLMService)
    cases = {
        ("bocha", "HTTP 403: You do not have enough money or package quota"): (
            "403",
            "余额或套餐额度不足",
        ),
        ("tavily", "HTTP 401: Invalid API key"): ("401", "API Key 无效"),
        ("bocha", "HTTP 429: Too many requests"): ("429", "限流"),
        ("tavily", "HTTPSConnectionPool timeout"): ("", "网络异常或服务超时"),
        ("bocha", "未知错误"): ("", "服务暂时不可用"),
    }
    for (provider, raw), (code, keyword) in cases.items():
        result = svc._explain_web_error(provider, raw)
        assert result["provider"] == provider
        assert result["code"] == code
        assert result["message"]
        assert keyword in result["explanation"], result["explanation"]
