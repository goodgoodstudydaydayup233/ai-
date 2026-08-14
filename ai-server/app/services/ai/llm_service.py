"""LLM 对话服务（OpenAI 兼容协议，支持 SSE 流式）。

职责：
    - 从 ai_model_config 读取用户模型配置并解密 API Key，校验归属与启用状态
    - 关联知识库 RAG 检索：对最后一条用户消息做 Milvus 向量检索，结果拼入上下文
    - 长期记忆召回：配置启用记忆时，语义检索相关记忆注入上下文
    - 检索配置（RAG 召回模式，来自 ai_chat_config）：
        * kb_top_k / memory_top_k          知识库检索 / 记忆召回条数
        * kb_expansion / memory_expansion + 对应 *_times   语义扩充（LLM 生成多查询分别召回合并）
        * kb_citations          回答时是否返回参考文件地址（SSE references 事件）
    - 调用 OpenAI 兼容接口流式生成（openai SDK，stream=True）
    - 面向"配置预览对话"场景：不落库会话，每次请求按当前表单参数实时调用

安全与健壮性：
    - API Key 仅解密于内存，不落日志
    - LLM 调用异常统一转为 BusinessException 友好提示（网关透传展示）
    - RAG / 记忆召回 / 语义扩充失败均降级，不阻塞主流程
"""
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Tuple

from openai import OpenAI
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.common.crypto import decrypt_ciphertext
from app.common.exceptions import BusinessException, NotFoundException, UnauthorizedException
from app.core.config import settings
from app.db.session import SessionLocal
from app.models.chat_config import ChatConfig
from app.models.kb import Kb, KbDocument
from app.models.model_config import ModelConfig
from app.models.model_provider import ModelProvider
from app.services.ai.embedding_service import EmbeddingService
from app.services.ai.memory_service import MemoryService
from app.services.ai.vector_store import get_backend
from app.services.ai.intent_gate import IntentGate
from app.services.ai.web_search_service import WebSearchService
from app.services.statistics_service import apply_event

logger = logging.getLogger(__name__)

# 前置检索（知识库/记忆/联网）并行线程池：三者相互独立，并行执行把发送前等待
# 从"三者之和"降为"三者最大"（各自可能含一次 LLM 语义扩充调用）。
# 线程内任务使用独立数据库会话，避免跨线程共享 SQLAlchemy Session（非线程安全）。
_retrieval_executor = ThreadPoolExecutor(max_workers=8)


def _run_kb_search(user_id: str, kb_ids: List[int], query: str, chat_cfg, client, config):
    """线程内执行知识库检索；内部失败已降级为 (None, [])，异常由调用方兜底。"""
    db = SessionLocal()
    try:
        return LLMService(db)._build_context(user_id, kb_ids, query, chat_cfg, client, config)
    finally:
        db.close()


def _run_memory_recall(user_id: str, chat_config_id: int, query: str, chat_cfg, client, config):
    """线程内执行长期记忆召回；内部失败已降级为 None。"""
    db = SessionLocal()
    try:
        return LLMService(db)._build_memory_context(user_id, chat_config_id, query, chat_cfg, client, config)
    finally:
        db.close()


def _run_web_search(user_id: str, query: str, chat_cfg):
    """线程内执行联网搜索；内部失败已降级为 (None, [], errors)。"""
    db = SessionLocal()
    try:
        return LLMService(db)._build_web_context(user_id, query, chat_cfg)
    finally:
        db.close()


def extract_text_content(content) -> str:
    """从消息 content 中提取纯文本。

    多模态消息 content 为 OpenAI 数组格式（[{"type":"text","text":...},{"type":"image_url",...}]）
    时，仅取 text 块拼接；图片块忽略。供检索 query、意图门控、长期记忆抽取等
    只关心文本的环节使用。
    """
    if isinstance(content, str):
        return content
    if isinstance(content, (list, tuple)):
        parts = []
        for part in content:
            if isinstance(part, dict):
                if part.get("type") == "text" and part.get("text"):
                    parts.append(str(part["text"]))
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts)
    return str(content)


@dataclass
class ChatStreamResult:
    """流式对话结果。

    Attributes:
        stream:        openai SDK 流式迭代器（由调用方消费）
        references:    知识库参考文件列表（kb_citations 开启且命中时返回），每项 {doc_id, file_name}
        sources:       联网搜索来源列表（web_search 开启、web_citations 开启且命中时返回），每项 {title, url}
        show_thinking: 是否下推模型思考内容（reasoning_content，由 show_thinking 开关控制）
        web_errors:    联网搜索失败信息列表（web_error_feedback 开启且部分/全部服务商失败时返回），
                       每项 {provider, code, message, explanation}，前端据此展示充值与排查提示
        status_events: 处理阶段状态列表（按执行顺序记录，如"正在检索知识库…""正在整合资料生成回答…"），
                       SSE 流开始前一次性下推，供前端展示处理进度
    """

    stream: Iterator[object]
    references: List[dict] = field(default_factory=list)
    sources: List[dict] = field(default_factory=list)
    show_thinking: bool = False
    web_errors: List[dict] = field(default_factory=list)
    status_events: List[str] = field(default_factory=list)


class LLMService:
    """LLM 对话服务，依赖 SQLAlchemy 会话。"""

    def __init__(self, db: Session):
        self.db = db

    def stream_chat(
        self,
        user_id: str,
        model_config_id: int,
        system_prompt: str,
        kb_ids: List[int],
        messages: List[dict],
        temperature: float,
        max_tokens: int,
        chat_config_id: Optional[int] = None,
    ) -> ChatStreamResult:
        """发起流式对话，返回 ChatStreamResult（流 + 参考文件）。

        Args:
            user_id:        归属用户
            model_config_id: 用户启用的模型配置 ID（必填，未配置模型时前端引导先配置）
            system_prompt:  人设/系统提示词（来自 AI 配置表单）
            kb_ids:         关联知识库 ID 列表（可选，用于 RAG 检索）
            messages:       [{role: user|assistant, content}]，仅传最近记忆轮数内的消息
            temperature:    生成温度
            max_tokens:     最大输出 token 数
            chat_config_id: 关联 AI 配置 ID（可选；用于读取 RAG 检索模式与长期记忆召回）

        Raises:
            BusinessException: 模型配置缺失/未启用、API Key 或 Base URL 缺失、LLM 调用失败
        """
        config = self._get_model_config(user_id, model_config_id)
        api_key = decrypt_ciphertext(config.api_key, settings.model_config_secret_key)
        if not api_key:
            raise BusinessException(f"模型配置「{config.name}」缺少 API Key，请重新配置")

        base_url = config.base_url or self._get_provider_base_url(config.provider)
        if not base_url:
            raise BusinessException(f"模型配置「{config.name}」缺少 Base URL，请在模型配置中填写")

        # 读取关联 AI 配置（用于 RAG 检索模式 / 长期记忆召回配置；不存在则按默认值执行）
        chat_cfg = self._get_chat_config(chat_config_id)
        query_text = self._last_user_message(messages)

        # 处理阶段状态：按实际执行的检索/召回/联网步骤顺序记录，SSE 流开始前一次性下推
        status_events: List[str] = ["正在准备模型与对话参数…"]

        # 复用 client：先用于语义扩充的非流式调用，再用于最终流式生成
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=settings.llm_timeout, max_retries=0)

        context = None
        references: List[dict] = []
        memory_context = None
        web_context = None
        web_search_errors: List[dict] = []
        sources: List[dict] = []

        # 知识库检索 / 长期记忆召回 / 联网搜索三者相互独立（仅依赖 query_text），并行执行：
        # 可把发送前等待从"三者之和"降为"三者最大"。各自触发门控（IntentGate）：
        # 问候/闲聊/简单算术/纯创作等输入跳过对应外部检索（可分别用 *_GATE=false 关闭门控）。
        futures: Dict[str, "Future"] = {}
        if kb_ids and (not settings.kb_retrieve_gate or IntentGate.should_retrieve(query_text)):
            status_events.append("正在检索知识库…")
            futures["kb"] = _retrieval_executor.submit(
                _run_kb_search, user_id, kb_ids, query_text, chat_cfg, client, config
            )
        if chat_config_id and chat_cfg and chat_cfg.has_long_memory == "1" and (
            not settings.memory_retrieve_gate or IntentGate.should_retrieve(query_text)
        ):
            status_events.append("正在召回长期记忆…")
            futures["memory"] = _retrieval_executor.submit(
                _run_memory_recall, user_id, chat_config_id, query_text, chat_cfg, client, config
            )
        if chat_cfg and chat_cfg.web_search == "1":
            if not settings.web_search_gate or IntentGate.should_search(query_text):
                status_events.append("正在联网搜索…")
                futures["web"] = _retrieval_executor.submit(_run_web_search, user_id, query_text, chat_cfg)
        else:
            sources = []

        for key, fut in futures.items():
            try:
                result = fut.result()
            except Exception as exc:  # noqa: BLE001 - 检索/召回/搜索异常降级，不阻塞对话
                logger.warning("前置检索任务失败 %s user=%s: %s", key, user_id, exc)
                continue
            if key == "kb" and result:
                context, references = result
            elif key == "memory" and result:
                memory_context = result
            elif key == "web" and result:
                web_context, sources, web_search_errors = result
        # 状态提示：仅实际注入过资料时提示"整合资料"，否则直接进入生成阶段（如纯闲聊输入），
        # 避免无检索时仍显示"正在整合资料生成回答…"造成"卡住"的错觉
        if context or memory_context or web_context:
            status_events.append("正在整合资料生成回答…")
        else:
            status_events.append("正在生成回答…")
        # 输出开关（来自 AI 配置）：思考内容下推；联网来源链接仅在开启"返回联网搜索链接"时下推
        show_thinking = bool(chat_cfg and chat_cfg.show_thinking == "1")
        if not (chat_cfg and chat_cfg.web_citations == "1"):
            sources = []
        # 联网搜索失败反馈：开启"返回联网搜索失败"时，把各失败服务商的原始错误与 AI 解释一并下推
        web_errors: List[dict] = []
        if web_search_errors and chat_cfg and chat_cfg.web_error_feedback == "1":
            web_errors = [self._explain_web_error(provider, error) for provider, error in web_search_errors]

        llm_messages: List[dict] = [{"role": "system", "content": system_prompt}]
        if context:
            llm_messages.append({"role": "system", "content": context})
        if memory_context:
            llm_messages.append({"role": "system", "content": memory_context})
        if web_context:
            llm_messages.append({"role": "system", "content": web_context})
        # 过滤空 content 消息（空字符串/空数组），避免把无内容消息发给模型
        llm_messages.extend(m for m in messages if m.get("content"))

        try:
            stream = client.chat.completions.create(
                model=config.model_name,
                messages=llm_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            return ChatStreamResult(
                stream=stream,
                references=references,
                sources=sources,
                show_thinking=show_thinking,
                web_errors=web_errors,
                status_events=status_events,
            )
        except BusinessException:
            raise
        except Exception as exc:  # noqa: BLE001 - LLM 第三方异常统一转业务异常
            logger.warning("LLM 调用失败 user=%s provider=%s model=%s: %s", user_id, config.provider, config.model_name, exc)
            raise BusinessException(f"模型调用失败（{config.name}）：{self._friendly_error(exc)}")

    # ==================== 检索配置与查询扩展 ====================

    def _get_chat_config(self, chat_config_id: Optional[int]) -> Optional[ChatConfig]:
        """查询关联 AI 配置（用于读取检索模式与记忆配置；不存在返回 None 使用默认值）。"""
        if not chat_config_id:
            return None
        return (
            self.db.query(ChatConfig)
            .filter(ChatConfig.id == chat_config_id, ChatConfig.delete_status == "0")
            .first()
        )

    def _expand_queries(self, client: OpenAI, model_config: ModelConfig, query: str, times: int) -> List[str]:
        """语义扩充：让模型生成 times 个与原始问题语义相近的检索查询。

        用于多查询召回（Multi-Query Retrieval）：对每个查询分别向量检索后合并去重，
        提升长尾表达下的召回效果。任一环节失败返回空列表（退化为按原问题检索）。
        """
        if times < 1 or not query:
            return []
        try:
            resp = client.chat.completions.create(
                model=model_config.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是信息检索助手。请针对用户给出的原始问题，生成若干条"
                            "语义相近但表达方式不同的搜索查询，用于多角度召回资料。"
                            '仅返回 JSON 字符串数组（如 ["查询1","查询2"]），不要输出其他任何内容。'
                        ),
                    },
                    {"role": "user", "content": query},
                ],
                temperature=0.4,
                max_tokens=256,
            )
            text = (resp.choices[0].message.content or "").strip()
            data = json.loads(self._strip_code_fence(text))
            if not isinstance(data, list):
                return []
            result: List[str] = []
            for q in data:
                q = str(q).strip()
                if q and q != query and q not in result:
                    result.append(q)
            return result[:times]
        except Exception as exc:  # noqa: BLE001 - 语义扩充失败降级为原问题检索
            logger.warning("查询语义扩充失败，按原问题检索: %s", exc)
            return []

    @staticmethod
    def _strip_code_fence(text: str) -> str:
        """去除模型输出中 ```json ... ``` 代码块包裹。"""
        t = text.strip()
        if t.startswith("```"):
            lines = t.splitlines()
            if lines and lines[0].strip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            t = "\n".join(lines)
        return t.strip()

    # ==================== 上下文组装 ====================

    @staticmethod
    def _search_kb_hits(info: Tuple, qv: list, top_k: int) -> Tuple[List[str], set]:
        """单次向量检索（一个知识库 × 一个查询向量）：返回 (文本段列表, doc_id 集合)。

        供 _build_context 并行调用；向量库异常由调用方统一降级。
        """
        kb_id, kb_name, backend_name, kb_owner = info  # 归属者：用户级=本人，共享级=创建者
        backend = get_backend(backend_name)
        segs: List[str] = []
        docs: set = set()
        for hit in backend.search(kb_owner, kb_id, qv, top_k=top_k):
            content = (hit.get("content") or "").strip()
            if not content:
                continue
            segs.append(f"[{kb_name}]{content}")
            if hit.get("doc_id"):
                docs.add(int(hit["doc_id"]))
        return segs, docs

    def _retrieve_vectors(self, infos: List[Tuple], vectors: List[list], top_k: int) -> Tuple[List[str], set, bool]:
        """多个知识库 × 多个查询向量并行检索并去重合并。

        返回 (文本段列表, doc_id 集合, 是否实际执行过检索)；向量库异常时降级为 ([], set(), False)。
        """
        if not infos or not vectors:
            return [], set(), False
        tasks: List[Tuple] = [(info, qv, top_k) for info in infos for qv in vectors]
        try:
            with ThreadPoolExecutor(max_workers=min(8, len(tasks))) as pool:
                # 各组合返回 (文本段列表, doc_id 集合)，并行后统一去重合并
                combos = list(pool.map(lambda t: self._search_kb_hits(*t), tasks))
        except Exception:  # noqa: BLE001 - 向量库不可用时降级
            logger.warning("向量库检索失败，本次对话跳过知识库检索")
            return [], set(), False
        seen: set = set()
        segments: List[str] = []
        docs: set = set()
        for segs, ds in combos:
            for seg in segs:
                if seg not in seen:
                    seen.add(seg)
                    segments.append(seg)
            docs |= ds
        return segments, docs, True

    def _build_context(
        self,
        user_id: str,
        kb_ids: List[int],
        query: str,
        chat_cfg: Optional[ChatConfig],
        client: Optional[OpenAI],
        model_config: Optional[ModelConfig],
    ) -> Tuple[Optional[str], List[dict]]:
        """对关联知识库做向量检索并组装参考上下文；返回 (上下文, 参考文件列表)。

        支持配置：kb_top_k（检索条数）、kb_expansion/kb_expansion_times（语义扩充）、
        kb_citations（是否返回参考文件）。任一环节失败均降级返回 (None, [])。

        性能：语义扩充（一次 LLM 调用，秒级）与主查询检索并行执行——主查询不依赖
        扩充结果，扩展查询生成后再补充检索，缩短总等待；多知识库 × 多查询检索内部并行。
        """
        if not kb_ids or not query:
            return None, []
        top_k = chat_cfg.kb_top_k if chat_cfg and chat_cfg.kb_top_k else settings.milvus_search_top_k
        expansion = bool(chat_cfg and chat_cfg.kb_expansion == "1")
        expansion_times = (chat_cfg.kb_expansion_times if chat_cfg and chat_cfg.kb_expansion_times else 2) or 2
        citations = bool(chat_cfg and chat_cfg.kb_citations == "1")

        try:
            # 语义扩充（LLM 生成扩展查询）耗时秒级，先提交到线程池与主查询检索并行
            expansion_future = None
            if expansion and client and model_config:
                expansion_future = _retrieval_executor.submit(
                    self._expand_queries, client, model_config, query, expansion_times
                )
            # 主查询向量（不依赖扩充结果）
            query_vectors = [EmbeddingService().encode_query(query)]
        except Exception:  # noqa: BLE001 - 本地 embedding 加载失败降级
            logger.warning("Embedding 加载失败，本次对话跳过知识库检索")
            return None, []

        # 知识库信息：id / 名称 / 向量库后端 / 归属者（RAG 检索按各知识库选定的后端路由，
        # 归属者 user_id 用于向量过滤——共享级知识库归属创建者，保证全员检索命中全部文档）
        kb_info_map = {
            r[0]: r
            for r in self.db.query(Kb.id, Kb.name, Kb.vector_backend, Kb.user_id)
            .filter(Kb.id.in_(kb_ids), Kb.delete_status == "0")
            .all()
        }
        infos = [kb_info_map[kb_id] for kb_id in kb_ids if kb_id in kb_info_map]

        # 主查询检索（多知识库并行）
        segments, doc_ids, searched = self._retrieve_vectors(infos, query_vectors, top_k)

        # 等待语义扩充结果，仅对扩展查询做补充检索
        if expansion_future:
            try:
                extra_queries = [q for q in (expansion_future.result() or []) if q and q != query]
            except Exception as exc:  # noqa: BLE001 - 扩充失败降级为仅主查询检索
                logger.warning("查询语义扩充失败，按原问题检索: %s", exc)
                extra_queries = []
            if extra_queries:
                with ThreadPoolExecutor(max_workers=min(8, len(extra_queries))) as pool:
                    extra_vectors = list(pool.map(EmbeddingService().encode_query, extra_queries))
                extra_segments, extra_docs, _ = self._retrieve_vectors(infos, extra_vectors, top_k)
                seen = set(segments)
                for seg in extra_segments:
                    if seg not in seen:
                        seen.add(seg)
                        segments.append(seg)
                doc_ids |= extra_docs

        if not searched:
            return None, []
        # 统计埋点：实际执行过向量检索即计一次知识库检索（无身份内部调用由 apply_event 内部跳过）
        apply_event(self.db, user_id, None, "kb_search")

        if not segments:
            return None, []

        parts = [
            "以下是检索到的参考资料，请优先结合资料回答用户问题；若资料与问题无关请忽略：",
            *segments,
        ]
        context = "\n\n".join(parts)

        # 参考文件（doc_id + 文件名），供前端展示下载入口
        references: List[dict] = []
        if citations and doc_ids:
            name_map = {
                r[0]: r[1]
                for r in self.db.query(KbDocument.id, KbDocument.file_name)
                .filter(KbDocument.id.in_(doc_ids))
                .all()
            }
            for doc_id in sorted(doc_ids):
                references.append(
                    {"doc_id": doc_id, "file_name": name_map.get(doc_id) or f"文档{doc_id}"}
                )
        return context, references

    def _build_memory_context(
        self,
        user_id: str,
        chat_config_id: Optional[int],
        query: str,
        chat_cfg: Optional[ChatConfig],
        client: Optional[OpenAI],
        model_config: Optional[ModelConfig],
    ) -> Optional[str]:
        """长期记忆召回：配置启用记忆时，语义检索相关记忆拼入上下文（失败降级为 None）。

        支持配置：memory_top_k（召回条数）、memory_expansion/memory_expansion_times（语义扩充）。
        """
        if not user_id or not chat_config_id or not query:
            return None
        if not chat_cfg or chat_cfg.has_long_memory != "1":
            return None

        top_k = chat_cfg.memory_top_k if chat_cfg.memory_top_k else settings.milvus_search_top_k
        expansion = chat_cfg.memory_expansion == "1"
        expansion_times = (chat_cfg.memory_expansion_times if chat_cfg.memory_expansion_times else 2) or 2

        extra_queries: List[str] = []
        if expansion and client and model_config:
            extra_queries = self._expand_queries(client, model_config, query, expansion_times)

        return MemoryService(self.db).recall(
            user_id,
            chat_config_id,
            query,
            isolated=chat_cfg.memory_isolated == "1",
            top_k=top_k,
            extra_queries=extra_queries,
        )

    def _build_web_context(
        self, user_id: str, query: str, chat_cfg: Optional[ChatConfig]
    ) -> Tuple[Optional[str], List[dict], List[dict]]:
        """联网搜索：配置启用时对所有启用服务商实时检索网页，返回 (上下文, 来源列表, 失败错误列表)。

        博查与 Tavily 同时启用时各自搜索一次后合并结果；部分服务商失败不阻塞：
        成功结果拼入上下文，失败原因逐条返回 errors（{provider, error}），
        供 AI 配置"返回联网搜索失败"下推展示。
        """
        if not user_id or not query or not chat_cfg or chat_cfg.web_search != "1":
            return None, [], []
        search_svc = WebSearchService(self.db)
        # AI 配置级覆盖：web_top_k 未设置时取各搜索配置的 count；web_providers 未勾选时走默认逻辑
        results, errors = search_svc.search(
            user_id,
            query,
            top_k=chat_cfg.web_top_k or None,
            providers=chat_cfg.get_web_providers() or None,
        )
        # 统计埋点：实际执行联网搜索即计一次（无身份内部调用由 apply_event 内部跳过）
        apply_event(self.db, user_id, None, "web_search")
        if not results:
            return None, [], errors

        parts = [
            "以下是实时联网搜索结果（每条附来源链接与服务商）。请用于回答时效性、事实性问题，并自然引用来源；",
            "若用户问题与知识库/记忆相关，优先采信知识库与记忆内容。",
            *[
                f"[{i + 1}]（{item.get('provider', '')}）{item['title']}\n来源: {item['url']}\n摘要: {item['snippet'] or item['summary']}"
                for i, item in enumerate(results)
            ],
        ]
        context = "\n\n".join(parts)
        sources = [{"title": item["title"], "url": item["url"]} for item in results]
        return context, sources, errors

    @staticmethod
    def _explain_web_error(provider: str, error_text: str) -> dict:
        """把指定服务商的联网搜索失败原始错误转换为 {provider, code, message, explanation}。

        以服务端模板生成中文解释（不额外调用 LLM，避免二次失败与额外消耗），
        常见错误（余额不足/Key 无效/限流/网络超时/未配置）给出针对性说明与处理建议。
        """
        code = ""
        message = error_text
        match = re.match(r"HTTP (\d{3}): (.*)", error_text)
        if match:
            code, message = match.group(1), match.group(2)
        lower = f"{code} {message}".lower()
        provider_label = {"bocha": "博查", "tavily": "Tavily"}.get(provider, provider)

        if "403" in lower and any(k in lower for k in ("money", "quota", "balance", "enough")):
            explanation = f"{provider_label}联网搜索账户余额或套餐额度不足，请前往该平台充值或购买套餐后重试。"
        elif "401" in lower or "invalid" in lower or "apikey" in lower or "unauthorized" in lower:
            explanation = f"{provider_label}联网搜索 API Key 无效或未授权，请在「联网搜索配置」中检查并重新填写 API Key。"
        elif "429" in lower or "rate" in lower or "frequent" in lower:
            explanation = f"{provider_label}联网搜索请求过于频繁已被限流，请稍后重试。"
        elif any(k in lower for k in ("connect", "timeout", "timed out")):
            explanation = f"{provider_label}联网搜索网络异常或服务超时，请检查网络连接后重试。"
        elif "未配置" in message or "未启用" in message or "api key 无效" in lower:
            explanation = f"{provider_label}联网搜索未配置或 Key 无效，请在「联网搜索配置」中新增并启用搜索配置。"
        else:
            explanation = f"{provider_label}联网搜索服务暂时不可用，请稍后重试；若持续失败可检查搜索配置是否正确。"
        return {
            "provider": provider,
            "code": code,
            "message": message,
            "explanation": explanation,
        }

    # ==================== 内部工具 ====================

    def _get_model_config(self, user_id: str, model_config_id: int) -> ModelConfig:
        """查询模型配置并校验归属与启用状态。"""
        if not user_id:
            raise UnauthorizedException("缺少用户身份（网关未透传 X-User-Id）")
        config = (
            self.db.query(ModelConfig)
            .filter(
                or_(ModelConfig.user_id == user_id, ModelConfig.scope == "shared"),
                ModelConfig.id == model_config_id,
                ModelConfig.delete_status == "0",
                ModelConfig.status == "0",
            )
            .first()
        )
        if not config:
            raise NotFoundException("模型配置不存在或未启用，请先在「模型配置」中配置并启用")
        return config

    def _get_provider_base_url(self, provider: str) -> Optional[str]:
        """取服务商默认 Base URL（模型配置未填时兜底）。"""
        row = self.db.query(ModelProvider).filter(ModelProvider.provider == provider).first()
        return row.default_base_url if row else None

    def _last_user_message(self, messages: List[dict]) -> str:
        """取最后一条用户消息作为检索 query（多模态消息仅取文本部分）。"""
        for m in reversed(messages):
            if m.get("role") == "user":
                return extract_text_content(m.get("content", "")).strip()
        return ""

    @staticmethod
    def _friendly_error(exc: Exception) -> str:
        """将 LLM 第三方异常转为用户可读的简短信息。"""
        text = str(exc)
        if len(text) > 120:
            text = text[:120] + "…"
        return text or exc.__class__.__name__
