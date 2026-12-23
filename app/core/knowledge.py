"""五行知识背景精简卡与按需匹配。

完整版文档见 docs/five-elements-knowledge.md，本文件只存运行时用的
精简卡片：用户问到五行通识或某一型含义时，才把命中的卡片注入
追问提示词；总览和普通报告追问不注入，避免冲淡当前报告结论。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeCard:
    key: str
    title: str
    keywords: tuple[str, ...]
    content: str
    source: str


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

BALANCE_CARD = KnowledgeCard(
    key="balance",
    title="五行占比是否越平均越好与最佳状态",
    keywords=(
        "越平均越好",
        "平均越好",
        "平均吗",
        "平衡",
        "最好的情况",
        "最好状态",
        "理想比例",
        "正常比例",
        "越高越好",
        "占比高好",
        "占比低",
        "要补吗",
        "需要补",
    ),
    content=(
        "五行占比不是越平均越好，也没有“各占20%最好”的固定标准，不能把占比"
        "当成健康评分。每个人先天禀赋不同，本来就会有主导倾向；真正理想的状态"
        "是整体调和、无太过也无不及，判断重点看报告中是否出现明显偏颇与不适表现，"
        "低占比也不需要硬补。"
    ),
    source=(
        "《素问·六节藏象论》：平气何如？无过者也；"
        "《素问·生气通天论》：阴平阳秘，精神乃治；"
        "《灵枢·阴阳二十五人》：先立五形，金木水火土，形色相得者为协调良好。"
    ),
)

TYPE_CARDS = (METAL_CARD, WOOD_CARD, WATER_CARD, FIRE_CARD, EARTH_CARD)
ALL_CARDS = (COMMON_CARD, *TYPE_CARDS, TONGUE_CARD, BALANCE_CARD)

MAX_CARDS = 4


def select_knowledge_cards(question: str) -> list[KnowledgeCard]:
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

    if any(keyword in text for keyword in BALANCE_CARD.keywords):
        add(BALANCE_CARD)

    for card in TYPE_CARDS:
        if any(keyword in text for keyword in card.keywords):
            add(card)

    if any(keyword in text for keyword in TONGUE_CARD.keywords):
        add(TONGUE_CARD)

    return selected[:MAX_CARDS]


def format_knowledge_reference(cards: list[KnowledgeCard]) -> str:
    lines = [
        "以下为五行知识背景参考资料，仅用于解释概念及出处，"
        "不得覆盖当前报告内容，不得据此编造未提供的指标或作疾病诊断。"
        "出处只写篇名，不得输出任何网址或链接："
    ]
    for card in cards:
        lines.append(f"【{card.title}】{card.content} 出处：{card.source}")
    return "\n".join(lines)
