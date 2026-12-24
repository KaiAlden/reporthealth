"""追问与总览的字数限制，以及总览超限时的句末收尾。"""

import re

# 除总览外，所有追问正文的硬上限（含标点）。
MAX_CHAT_ANSWER_CHARS = 150
# 总览正文的硬上限（含标点）；提示词目标是 450–650 字符。
MAX_OVERVIEW_ANSWER_CHARS = 800
# 服务默认值，配置、提示词和测试共用，避免多处各写一份。
DEFAULT_CHAT_HISTORY_MESSAGES = 8
DEFAULT_CHAT_MAX_TOKENS = 450

# 句末标点后允许紧跟引号、括号等收尾符号，避免截断在符号之前。
_SENTENCE_END_RE = re.compile(r"[。！？!?；;](?:[”’」』）》】\]]*)")


def next_sentence_end(text: str) -> int:
    """返回第一处完整句末的位置（可直接用于切片）；没有句末标点时返回 -1。"""
    match = _SENTENCE_END_RE.search(text)
    return match.end() if match is not None else -1


def fit_overview_text(
    text: str,
    max_chars: int = MAX_OVERVIEW_ANSWER_CHARS,
) -> str:
    """未超限原样返回；超限时优先在完整句子处收尾，否则用省略号兜底。"""
    normalized = text.strip()
    if len(normalized) <= max_chars:
        return normalized

    prefix = normalized[:max_chars]
    cut_at = 0
    # 找到上限内的最后一个完整句末，保留其后的收尾符号。
    for match in _SENTENCE_END_RE.finditer(prefix):
        cut_at = match.end()
    if cut_at > 0:
        return prefix[:cut_at].rstrip()
    return prefix[: max_chars - 1].rstrip() + "…"
