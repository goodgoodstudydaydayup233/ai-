"""查询意图门控（IntentGate）单元测试。

覆盖：
    - 联网搜索门控（should_search）：问候/闲聊、简单算术、纯创作不触发；
      时效信息（新闻/天气/行情/年份）、明确搜索动作触发；无法确定时默认允许。
    - 知识库检索门控（should_retrieve）：与联网搜索共用同一套意图规则，
      问候/闲聊/算术/纯创作同样跳过，知识型问题（如文档相关内容）允许检索。
"""
import pytest

from app.services.ai.intent_gate import IntentGate


# ==================== 不应触发检索 / 搜索（跳过） ====================

@pytest.mark.parametrize(
    "query",
    [
        "",
        " ",
        "好",
        "你好",
        "您好呀",
        "嗨，在吗",
        "hello",
        "早上好",
        "谢谢",
        "再见",
        "你是谁",
        "你能做什么",
        "1+1=?",
        "2*3=6 对吗",
        "3.5×2",
        "帮我写一篇散文",
        "写一段关于秋天的文字",
        "总结一下这篇文章",
        "翻译一下这句话",
        "介绍一下你自己",
        "继续",
        "好的",
    ],
)
def test_skip_no_external(query: str):
    """明显无需外部资料的输入：联网搜索与知识库检索均跳过。"""
    assert IntentGate.should_search(query) is False
    assert IntentGate.should_retrieve(query) is False


# ==================== 应触发联网搜索 ====================

@pytest.mark.parametrize(
    "query",
    [
        "今天杭州的天气怎么样",
        "最新新闻有哪些",
        "2026年奥斯卡获奖名单",
        "帮我查一下今天的股市行情",
        "最近的金价是多少",
        "搜一下2026年世界杯",
        "查查今天的汇率",
        "本周有什么大事发生",
        "帮我联网查一下小米新品发布会",
    ],
)
def test_trigger_web_search(query: str):
    """需要实时/时效信息的输入触发联网搜索。"""
    assert IntentGate.should_search(query) is True


# ==================== 应触发知识库检索 ====================

@pytest.mark.parametrize(
    "query",
    [
        "你们产品的保修期是多久",
        "这家公司的退货政策是什么",
        "文档里提到的新品规格有哪些",
        "请根据知识库回答：续费流程",
    ],
)
def test_trigger_kb_retrieve(query: str):
    """知识型/文档类问题触发知识库检索（无需时效信息）。"""
    assert IntentGate.should_retrieve(query) is True


# ==================== 复合句优先级（时效词优先于闲聊词） ====================

def test_timeliness_word_wins_over_greeting():
    """"你好，今天天气怎么样" 命中时效词，应先于问候词触发。"""
    assert IntentGate.should_search("你好，今天杭州天气怎么样") is True
    assert IntentGate.should_retrieve("你好，今天杭州天气怎么样") is True


# ==================== 无法确定时默认允许 ====================

@pytest.mark.parametrize(
    "query",
    [
        "马斯克是谁",
        "如何优化数据库性能",
        "量子计算的基本原理",
    ],
)
def test_unknown_default_allow(query: str):
    """无法确定是否需外部信息时，联网搜索与知识库检索均默认允许（不漏信息）。"""
    assert IntentGate.should_search(query) is True
    assert IntentGate.should_retrieve(query) is True
