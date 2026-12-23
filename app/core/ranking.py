from app.core.constants import SECONDARY_RATIO_THRESHOLD
from app.schemas import TypeReport


def classify_types(types: list[TypeReport]) -> dict[str, list[TypeReport]]:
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
    ranked = classify_types(types)["ranked"]
    return "、".join(f"{item.resolved_name} {item.ratio:g}%" for item in ranked)


def format_role_summary(types: list[TypeReport]) -> str:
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
