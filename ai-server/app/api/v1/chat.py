"""对话路由（面向 AI 配置预览对话场景）。

@路由前缀 /v1/chat
@接口
    - POST /v1/chat/stream  流式问答（SSE），Node 网关透传，供 AI 配置页"边配边聊"预览
    - POST /v1/chat/stream  会话模式（请求体携带 session_id 时）：消息落库至 ai_chat_message，
        并自动更新会话标题/消息计数/最后消息时间，供对话页会话记录回看
@问答流水线（RAG + 长期记忆）
    问题 -> 长期记忆语义召回（可选） -> Milvus 向量检索 top-k -> 组装上下文
        -> 用户模型配置（OpenAI 兼容）流式生成 -> SSE 返回
@说明
    - 预览对话（不传 session_id）不落库会话；每次按请求体中的表单参数实时调用
    - 启用长期记忆（chat_config_id 关联的配置 has_long_memory=1）时：
        对话前召回相关记忆注入上下文；对话正常结束后按频率（每 N 轮）异步抽取新记忆
    - 客户端中断时（Node 透传层断开），SSE 生成器停止，资源自动释放，且不触发记忆抽取
"""
import json
import logging
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.common.exceptions import BusinessException
from app.db.session import SessionLocal
from app.schemas.chat import ChatStreamRequest
from app.services.ai.llm_service import LLMService, extract_text_content
from app.services.ai.memory_service import MemoryService
from app.services.chat_session_service import ChatSessionService
from app.services.statistics_service import apply_event

logger = logging.getLogger(__name__)

router = APIRouter(tags=["对话"], prefix="/chat")

# 长期记忆抽取线程池：后台低优执行，不阻塞对话响应
_memory_executor = ThreadPoolExecutor(max_workers=4)


def _run_memory_extract(user_id: str, chat_config_id: int, model_config_id: int, messages: list) -> None:
    """后台执行长期记忆抽取（独立数据库会话，异常静默不影响主链路）。"""
    db = SessionLocal()
    try:
        MemoryService(db).extract_from_conversation(user_id, chat_config_id, model_config_id, messages)
    except Exception as exc:  # noqa: BLE001 - 后台任务异常仅记录
        logger.warning("长期记忆异步抽取异常 user=%s config=%s: %s", user_id, chat_config_id, exc)
    finally:
        db.close()


@router.post("/stream", summary="流式对话（SSE）")
def stream_chat(
    data: ChatStreamRequest,
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """基于用户模型配置与 AI 配置参数发起流式对话，返回 text/event-stream。

    SSE 事件格式：
        data: {"status":"正在检索知识库…"}     处理阶段状态（可多条，正文开始前按顺序下推）
        data: {"content":"部分回复"}           增量内容
        data: {"thinking":"部分思考"}          模型思考增量（可选，show_thinking 开启且模型返回时）
        data: {"references":[...]}             知识库参考文件（可选，开启"返回参考文件"时返回）
        data: {"web_errors":[...]}             联网搜索失败列表（可选，开启"返回联网搜索失败"且失败时返回）
        data: {"sources":[...]}                联网搜索来源（可选，开启"联网搜索"与"返回联网搜索链接"时返回）
        data: {"error":"错误信息"}             中途错误
        data: [DONE]                          结束标记
    """
    user_id = user["user_id"]
    # 校验：最后一条消息必须为用户提问
    if data.messages[-1].role != "user":
        raise HTTPException(status_code=400, detail="最后一条消息必须为用户提问")
    # 提取最近一轮 user 消息用于 RAG 检索，过滤后仅保留 user/assistant 历史。
    # content 支持纯文本或 OpenAI 多模态数组（model_dump 转为 dict 供 SDK/检索使用）。
    messages = [m.model_dump() for m in data.messages]
    # 文本版消息（长期记忆抽取用）：多模态消息仅保留 text 块，图片块忽略
    text_messages = [
        {"role": m["role"], "content": extract_text_content(m.get("content", ""))} for m in messages
    ]

    # 会话模式（对话页带 session_id）：校验会话归属并保存本次用户消息，供会话记录回看
    if data.session_id:
        session_service = ChatSessionService(db)
        # 校验会话存在且归属本人（不存在/越权时抛 404/403，阻止写入他人会话）
        session_service.get_session(user_id, data.session_id)
        session_service.add_message(
            user_id, data.session_id, "user", extract_text_content(messages[-1].get("content", "")),
        )

    try:
        result = LLMService(db).stream_chat(
            user_id=user_id,
            model_config_id=data.model_config_id,
            system_prompt=data.system_prompt,
            kb_ids=data.kb_ids,
            messages=messages,
            temperature=data.temperature,
            max_tokens=data.max_tokens,
            chat_config_id=data.chat_config_id,
        )
        stream = result.stream
        references = result.references
        sources = result.sources
        show_thinking = result.show_thinking
        web_errors = result.web_errors
        status_events = result.status_events
    except BusinessException as exc:
        # 模型配置/参数校验类错误在流建立前抛出，直接返回 400
        raise HTTPException(status_code=400, detail=exc.message)

    def event_generator():
        """流式生成 SSE 事件；正文前先按序下推处理阶段状态；结束前发送知识库参考文件；
        正常结束后按频率触发长期记忆异步抽取。会话模式（session_id）时落库助手回复。"""
        completed = False
        # 会话模式落库用：累积正文/思考，随 meta 一并保存
        assistant_content: list = []
        assistant_thinking: list = []
        try:
            # 处理阶段状态（如"正在检索知识库…""正在整合资料生成回答…"），正文开始前按序下推
            for status in status_events:
                status_payload = json.dumps({"status": status}, ensure_ascii=False)
                yield f"data: {status_payload}\n\n"
            for chunk in stream:
                if not getattr(chunk, "choices", None):
                    continue
                delta = chunk.choices[0].delta
                # 思考内容（reasoning_content）：仅 show_thinking 开启时下推，未开启则丢弃
                if show_thinking and delta:
                    thinking = None
                    if hasattr(delta, "reasoning_content"):
                        thinking = delta.reasoning_content
                    # 部分 SDK 将未声明字段放入 model_extra，兼容兜底
                    if not thinking and getattr(delta, "model_extra", None):
                        thinking = delta.model_extra.get("reasoning_content")
                    if thinking:
                        assistant_thinking.append(thinking)
                        payload = json.dumps({"thinking": thinking}, ensure_ascii=False)
                        yield f"data: {payload}\n\n"
                if delta and delta.content:
                    assistant_content.append(delta.content)
                    payload = json.dumps({"content": delta.content}, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
            # 知识库参考文件（AI 配置开启"返回参考文件"且命中时返回，供前端展示下载入口）
            if references:
                ref_payload = json.dumps({"references": references}, ensure_ascii=False)
                yield f"data: {ref_payload}\n\n"
            # 联网搜索失败（AI 配置开启"返回联网搜索失败"且部分/全部服务商失败时返回，含 AI 解释）
            if web_errors:
                web_err_payload = json.dumps({"web_errors": web_errors}, ensure_ascii=False)
                yield f"data: {web_err_payload}\n\n"
            # 联网搜索来源（AI 配置开启"联网搜索"且命中时返回，供前端展示可点击链接）
            if sources:
                src_payload = json.dumps({"sources": sources}, ensure_ascii=False)
                yield f"data: {src_payload}\n\n"
            yield "data: [DONE]\n\n"
            completed = True
        except Exception as exc:  # noqa: BLE001 - 流式中途错误转为 SSE error 事件
            logger.warning("流式对话中断 user=%s: %s", user_id, exc)
            error_payload = json.dumps({"error": f"对话中断：{str(exc)[:100]}"}, ensure_ascii=False)
            yield f"data: {error_payload}\n\n"
            yield "data: [DONE]\n\n"
        finally:
            # 统计埋点：对话正常完成即计一次对话次数（客户端中断/中途异常时 completed=False 不计数）
            if completed:
                apply_event(db, user_id, user.get("username"), "chat")
            # 会话模式：保存助手回复（正常完成或中断已有内容均保存，供切换会话后回看）
            if data.session_id:
                meta: dict = {}
                if assistant_thinking:
                    meta["thinking"] = "".join(assistant_thinking)
                if references:
                    meta["references"] = references
                if sources:
                    meta["sources"] = sources
                if web_errors:
                    meta["web_errors"] = web_errors
                try:
                    ChatSessionService(db).add_message(
                        user_id, data.session_id, "assistant",
                        "".join(assistant_content), meta or None,
                    )
                except Exception as exc:  # noqa: BLE001 - 落库失败不影响响应
                    logger.warning("会话消息落库失败 session=%s: %s", data.session_id, exc)
            # 仅正常完成且配置了长期记忆时，记录轮数并按频率触发异步抽取
            if completed and data.chat_config_id:
                try:
                    should_extract = MemoryService(db).record_round(user_id, data.chat_config_id)
                    if should_extract:
                        _memory_executor.submit(
                            _run_memory_extract,
                            user_id,
                            data.chat_config_id,
                            data.model_config_id,
                            text_messages,
                        )
                except Exception as exc:  # noqa: BLE001 - 抽取触发异常不影响响应
                    logger.warning("长期记忆抽取触发失败 user=%s: %s", user_id, exc)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 Nginx 缓冲，保证 SSE 实时性
        },
    )
