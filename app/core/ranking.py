from app.core.constants import SECONDARY_RATIO_THRESHOLD
from app.schemas import TypeReport


def classify_types(types: list[TypeReport]) -> dict[str, list[TypeReport]]:
    # 按占比降序取第一名为导型；其余达到 20% 的为兼夹型，其余为轻度型。
    ranked = sorted(types, key=lambda item: item.ratio, reverse=True)
    dominant = ranked[:1]
    secondary = [item for item in ranked[1:] if item.ratio >= SECONDARY_RATIO_THRESHOLD]
    mild = [item for item in ranked[1:] if item.ratio < SECONDARY_RATIO_THRESHOLD]
    return {
        "ranked": ranked,
        "dominant": dominant,
        "secondary": secondary,
        "mild": mild,
    }


def format_ratio_summary(types: list[TypeReport]) -> str:
    # 生成供提示词直接引用的“型名 + 占比”摘要，不在此做业务判断。
    ranked = classify_types(types)["ranked"]
    return "、".join(f"{item.resolved_name} {item.ratio:g}%" for item in ranked)


def format_role_summary(types: list[TypeReport]) -> str:
    # 用“无”占位空分组，让模型能明确区分主导、兼夹和轻度三层。
    groups = classify_types(types)

    def names(items: list[TypeReport]) -> str:
        if not items:
            return "无"
        return "、".join(f"{item.resolved_name} {item.ratio:g}%" for item in items)

    return (
        f"主导型：{names(groups['dominant'])}\n"
        f"兼夹型：{names(groups['secondary'])}\n"
        f"轻度型：{names(groups['mild'])}"
    )
