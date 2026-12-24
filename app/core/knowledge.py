"""五行理论知识的分层运行时资料。

完整版文档见 docs/five-elements-knowledge.md，只作维护和核对底稿，不直接注入。
运行时由“常驻核心理论基线 + 按问题命中的精简知识卡”两层组成：
基线保证整体评价类问题始终有理论依据，知识卡补充具体类型、舌象和出处细节。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeCard:
    # 一张可注入的知识卡：主题、触发词、精简内容和可引用的经典出处。
    key: str
    title: str
    keywords: tuple[str, ...]
    content: str
    source: str


# 理论来源与五行定义：用于回答概念、出处和权威性问题。
COMMON_CARD = KnowledgeCard(
    key="common",
    title="五行通识与理论来源",
    keywords=(
        "什么是五行",
        "五行是什么",
        "金木水火土是什么",
        "五行来源",
        "来自哪里",
        "资料来源",
        "依据是什么",
        "理论依据",
        "是否权威",
        "权威吗",
        "黄帝内经",
        "出处",
    ),
    content=(
        "五行指木、火、土、金、水，是《黄帝内经》用来归纳自然与人体功能规律 "
        "的理论模型，并非五种具体物质。人体五脏俱全，故报告以五型占比反映倾向 "
        "分布：最高者为主导，其次为兼夹。"
    ),
    source=(
        "《黄帝内经·素问·阴阳应象大论》：天有四时五行，人有五脏，化五气，"
        "以生喜怒悲忧恐；体质分类见《灵枢·阴阳二十五人》先立五形。"
    ),
)

# 五型基础卡：按型名、脏腑或典型形体/情志词触发，不承载个人指标。
METAL_CARD = KnowledgeCard(
    key="metal",
    title="金型（对应肺）",
    keywords=("金型", "金行", "肺", "皮毛"),
    content=(
        "金对应肺：肺为相傅之官、气之本，主呼吸与气机宣降、输布津液；"
        "开窍于鼻，主皮毛，在志为忧，在味为辛。"
    ),
    source=(
        "《素问·六节藏象论》：肺者，气之本，魄之处也，其华在毛，其充在皮；"
        "《素问·灵兰秘典论》：肺者，相傅之官，治节出焉。"
    ),
)

WOOD_CARD = KnowledgeCard(
    key="wood",
    title="木型（对应肝）",
    keywords=("木型", "木行", "肝", "筋", "怒"),
    content=(
        "木对应肝：肝为将军之官，主疏泄与藏血，是调节全身气机的枢纽；"
        "开窍于目，主筋、其华在爪，在志为怒。"
    ),
    source=(
        "《素问·六节藏象论》：肝者，罢极之本，魂之居也，其华在爪，其充在筋；"
        "《素问·灵兰秘典论》：肝者，将军之官，谋虑出焉。"
    ),
)

WATER_CARD = KnowledgeCard(
    key="water",
    title="水型（对应肾）",
    keywords=("水型", "水行", "肾", "骨", "恐"),
    content=(
        "水对应肾：肾主蛰、主封藏，为精之处，是先天精气之本；"
        "开窍于耳，主骨生髓、其华在发，在志为恐。"
    ),
    source=(
        "《素问·六节藏象论》：肾者，主蛰，封藏之本，精之处也，其华在发，"
        "其充在骨；《素问·灵兰秘典论》：肾者，作强之官，伎巧出焉。"
    ),
)

FIRE_CARD = KnowledgeCard(
    key="fire",
    title="火型（对应心）",
    keywords=("火型", "火行", "心", "血脉"),
    content=(
        "火对应心：心为君主之官，主血脉与藏神；开窍于舌，其华在面、"
        "其充在血脉，在志为喜。"
    ),
    source=(
        "《素问·六节藏象论》：心者，生之本，神之变也，其华在面，其充在血脉；"
        "《素问·灵兰秘典论》：心者，君主之官也，神明出焉。"
    ),
)

EARTH_CARD = KnowledgeCard(
    key="earth",
    title="土型（对应脾胃）",
    keywords=("土型", "土行", "脾", "脾胃", "肌肉"),
    content=(
        "土对应脾胃：脾胃为仓廪之官、仓廪之本，是后天运化水谷、化生气血之源；"
        "开窍于口，主肌肉、其华在唇四白，在志为思。"
    ),
    source=(
        "《素问·六节藏象论》：脾、胃者，仓廪之本，营之居也，其华在唇四白，"
        "其充在肌；《素问·灵兰秘典论》：脾胃者，仓廪之官，五味出焉。"
    ),
)

# 舌象依据卡：解释为什么舌象可以作为报告中整份共用的观察依据。
TONGUE_CARD = KnowledgeCard(
    key="tongue",
    title="舌象观察依据",
    keywords=("舌象是什么", "为什么看舌", "舌象依据", "为什么观察舌"),
    content=(
        "中医认为脏腑之气上荣于舌，故通过舌色、苔状、苔质、齿痕等外在舌象，"
        "可以辅助判断体内气血津液与寒热湿燥的状态，即以表知里。"
    ),
    source=(
        "《素问·阴阳应象大论》：心主舌，在窍为舌，并提出以表知里；"
        "形体分类与从外知内见《灵枢·阴阳二十五人》。"
    ),
)

# 五型知识卡
TYPE_CARDS = (METAL_CARD, WOOD_CARD, WATER_CARD, FIRE_CARD, EARTH_CARD)
ALL_CARDS = (COMMON_CARD, *TYPE_CARDS, TONGUE_CARD)

# 单轮最多补充三张知识卡，避免输入过长稀释当前答案。
MAX_CARDS = 3

# 常驻核心理论基线：只放整体评价必需的共同原则，具体类型细节由知识卡补充。
CORE_THEORY_BASELINE = (
    "五行是《黄帝内经》归纳自然与人体功能关系的理论模型，五型占比反映体质倾向，不是疾病分类。"
    "《素问·六节藏象论》讲“平气”无太过、无不及；"
    "《素问·生气通天论》讲“阴平阳秘，精神乃治”，理想状态是整体调和。"
    "五型占比不是健康评分，不是越平均越好，也没有固定最佳比例，低占比不等于需要进补。"
)


def select_knowledge_cards(question: str) -> list[KnowledgeCard]:
    # 关键词只负责检索参考资料，不参与意图分类或回答策略路由。
    text = question.strip()
    if not text:
        return []

    selected: list[KnowledgeCard] = []

    def add(card: KnowledgeCard) -> None:
        if card.key not in {item.key for item in selected}:
            selected.append(card)

    if any(keyword in text for keyword in COMMON_CARD.keywords) or (
        "五行" in text and "什么" in text
    ):
        add(COMMON_CARD)

    for card in TYPE_CARDS:
        if any(keyword in text for keyword in card.keywords):
            add(card)

    if any(keyword in text for keyword in TONGUE_CARD.keywords):
        add(TONGUE_CARD)

    return selected[:MAX_CARDS]


def format_knowledge_reference(cards: list[KnowledgeCard]) -> str:
    # 将检索到的知识卡拼成供模型参考的独立消息，强调其不能覆盖当前报告。
    lines = [
        "以下为五行知识背景参考资料，仅用于解释概念及出处，"
        "不得覆盖当前报告内容，不得据此编造未提供的指标或作疾病诊断。"
        "出处只写篇名，不得输出任何网址或链接："
    ]
    for card in cards:
        lines.append(f"【{card.title}】{card.content} 出处：{card.source}")
    return "\n".join(lines)
