"""查询意图门控（query understanding）。

职责
    判断用户输入是否"需要检索外部资料"，为两类场景提供统一的零成本快路径：
    1. 联网搜索（should_search）：是否需要实时/时效信息；
    2. 知识库检索（should_retrieve）：是否需要检索关联文档。

背景
    联网搜索与知识库向量检索都有外部成本与延迟，且对"问候/闲聊/简单算术/纯创作"
    等输入没有收益。主流 AI 助手（豆包 / GPT 类）通过"工具调用前的意图判断"
    自主决定是否检索外部资料。本模块以零成本的规则实现该意图判断，作为第一道闸门
    （配置 WEB_SEARCH_GATE / KB_RETRIEVE_GATE=false 可分别关闭）。

决策逻辑（按优先级，两个场景共用）
    1. 明确需要外部信息（新闻/天气/行情/最新…或明确要求搜索）→ 允许检索
    2. 明显无需检索（问候/闲聊/简单算术/纯创作指令）→ 跳过
    3. 无法确定 → 允许检索（宁可多查，不漏信息）

使用示例
    >>> IntentGate.should_search("你好")
    False
    >>> IntentGate.should_retrieve("你好")
    False
    >>> IntentGate.should_search("1+1=?")
    False
    >>> IntentGate.should_retrieve("1+1=?")
    False
    >>> IntentGate.should_search("今天杭州的天气怎么样")
    True
    >>> IntentGate.should_retrieve("你们产品的保修期是多久")
    True
    >>> IntentGate.should_search("帮我查一下2026年奥斯卡获奖名单")
    True
    >>> IntentGate.should_search("帮我写一篇散文")
    False
"""
import re

# 年份（如 2026 年）是时效性信息的最强信号
_YEAR_RE = re.compile(r"20\d{2}\s*年")

# 纯算术/数字表达式：如 "1+1=?"、"2*3.5" 无需检索
_ARITHMETIC_RE = re.compile(r"[\d\s+\-*/×÷().,%:：?？=]+$")

# 命中即允许检索（时效信息 / 明确搜索动作触发词）
_NEED_EXTERNAL_WORDS = (
    # 新闻 / 资讯
    "新闻", "资讯", "热搜", "头条", "快讯", "热点", "时事", "官宣", "爆料",
    # 天气 / 自然事件
    "天气", "气温", "台风", "地震", "预警",
    # 行情 / 金融 / 价格
    "股市", "股价", "行情", "涨幅", "跌幅", "汇率", "油价", "金价", "房价", "基金", "财报",
    # 时效限定
    "最新", "实时", "今日", "今天", "昨天", "本周", "本月",
    # 事件 / 榜单 / 上市
    "比分", "赛果", "名单", "榜单", "排行榜", "发布会", "预售", "开售", "开票", "新品",
    # 明确搜索动作
    "搜索", "搜一下", "查一下", "查查", "帮我查", "上网查", "联网查", "查询",
)

# 命中即跳过检索（明显无需外部信息）
_SKIP_WORDS = (
    # 问候 / 打招呼
    "你好", "您好", "嗨", "哈喽", "早上好", "中午好", "下午好", "晚上好", "晚安", "早安",
    "在吗", "在不在", "好久不见", "hello", "hi",
    # 客套 / 确认
    "谢谢", "多谢", "感谢", "再见", "拜拜", "辛苦了", "好的", "好嘞", "明白", "知道了", "没问题",
    # 身份 / 能力咨询
    "你是谁", "你能做什么", "你会什么", "介绍一下自己", "自我介绍", "你叫什么",
    # 创作 / 解释 / 总结类指令（凭模型知识即可回答）
    "写一篇", "写一段", "写个", "写一份", "写一首", "创作", "生成", "总结一下", "概括",
    "翻译", "改写", "润色", "解释一下", "介绍一下", "详细说说", "举例说明", "举例", "简述", "概述",
    # 收尾 / 衔接
    "继续", "接着说", "再说一遍", "重复一下", "对吧", "对不对", "对吗", "听懂了吗",
)


class IntentGate:
    """查询意图门控（纯规则实现，静态方法，无状态）。"""

    # ==================== 对外入口 ====================

    @staticmethod
    def should_search(query: str) -> bool:
        """联网搜索门控：输入是否需要实时/时效信息。

        Args:
            query: 用户最后一条消息文本（可为空）

        Returns:
            True-执行联网搜索；False-跳过（凭模型知识直接回答）
        """
        return IntentGate._evaluate(query)

    @staticmethod
    def should_retrieve(query: str) -> bool:
        """知识库检索门控：输入是否需要检索关联文档。

        与联网搜索共用同一套意图规则（问候/闲聊/算术/纯创作均跳过）。

        Args:
            query: 用户最后一条消息文本（可为空）

        Returns:
            True-执行知识库检索；False-跳过（凭模型知识直接回答）
        """
        return IntentGate._evaluate(query)

    # ==================== 内部实现 ====================

    @staticmethod
    def _evaluate(query: str) -> bool:
        """统一决策：时效触发词 > 明显闲聊/创作跳过词 > 默认允许。

        先查"需要"再查"跳过"，保证"你好，今天天气怎么样"这类复合句能正确触发。
        """
        q = (query or "").strip().lower()
        if not q or len(q) < 2:
            return False
        # 简单算术 / 纯数字表达式
        if _ARITHMETIC_RE.fullmatch(q):
            return False
        # 命中时效信息触发词 → 允许检索
        if _YEAR_RE.search(q) or any(w in q for w in _NEED_EXTERNAL_WORDS):
            return True
        # 命中明显无需检索的词 → 跳过
        if any(w in q for w in _SKIP_WORDS):
            return False
        # 无法确定 → 允许检索（不漏信息）
        return True
