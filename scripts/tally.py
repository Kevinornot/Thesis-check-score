"""Calculate scores from reviewer-assigned levels for the default thesis rubric."""
import argparse
import json
from pathlib import Path


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复字段或细项：{key}")
        result[key] = value
    return result


def number(quarter_units):
    return f"{quarter_units / 4:g}"


def scored_groups(request, rubric):
    if not isinstance(request, dict) or set(request) != {"scope", "levels"}:
        raise ValueError("输入须包含 scope 和 levels")
    scope, levels = request["scope"], request["levels"]
    if scope not in ("full", "chapter", "excerpt") or not isinstance(levels, dict):
        raise ValueError("scope 或 levels 格式无效")
    ids = {item["id"] for group in rubric for item in group["items"]}
    if set(levels) - ids:
        raise ValueError("未知细项：" + "、".join(sorted(set(levels) - ids)))
    if scope == "full" and set(levels) != ids:
        raise ValueError("整稿模式须列齐所有细项；不能判断的填 null")
    if any(v is not None and (type(v) is not int or not 0 <= v <= 4) for v in levels.values()):
        raise ValueError("等级须为 0 至 4 的整数，或 null")
    groups = []
    for group in rubric:
        points = possible = 0
        items = []
        for item in group["items"]:
            key, cap = item["id"], item["max"]
            grade = levels.get(key)
            earned = None if grade is None else cap * grade
            if earned is not None:
                points += earned
                possible += cap
            items.append({**item, "level": grade, "earned": earned})
        groups.append({**group, "items": items, "points": points, "possible": possible})
    return groups


def tally(request, rubric):
    total_points = total_possible = 0
    lines = []
    for group in scored_groups(request, rubric):
        points, possible = group["points"], group["possible"]
        detail = []
        for item in group["items"]:
            key = item["id"]
            if item["level"] is None:
                detail.append(f"{key} 未评")
            else:
                detail.append(f"{key} L{item['level']} {number(item['earned'])}/{item['max']}")
        total_points += points
        total_possible += possible
        subtotal = f"{number(points)}/{possible}" if possible else "未评"
        lines.append(f"{group['name']}（满分 {group['max']}）　{subtotal}　" + "，".join(detail))
    if request["scope"] == "full" and total_possible == 100:
        lines.append(f"整稿模拟总分　{number(total_points)}/100")
    elif total_possible:
        lines.append(f"可评小计　{number(total_points)}/{total_possible}（局部结果，不折算整稿总分）")
    else:
        lines.append("所有细项未评，无可评小计")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "references" / "rubric.json"
    try:
        rubric = json.loads(source.read_text(encoding="utf-8"))
        request = json.loads(args.record.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        print(tally(request, rubric))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
