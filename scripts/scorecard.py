"""Produce an auditable Markdown score table and an optional preview using the default rubric."""
import argparse
import json
import os
from pathlib import Path

from tally import number, scored_groups, unique_keys


def require_text(obj, keys):
    for key in keys:
        if not isinstance(obj.get(key), str) or not obj[key].strip():
            raise ValueError(f"缺少非空文本字段 {key}")


def review(data):
    if not isinstance(data, dict):
        raise ValueError("需要评分记录对象")
    require_text(data, ["version", "scope"])
    rubric = json.loads((Path(__file__).resolve().parents[1] / "references" / "rubric.json").read_text("utf-8"))
    groups = scored_groups({"scope": data["scope"], "levels": data.get("levels")}, rubric)
    awarded = [item for group in groups for item in group["items"] if item["level"] is not None]
    report = data.get("evidence")
    if not isinstance(report, dict) or set(report) != {item["id"] for item in awarded}:
        raise ValueError("每个已评项须有且仅有一份 evidence 记录，未评项不计分")
    traces = []
    ids, sources = set(), set()
    for item in awarded:
        key = item["id"]
        record = report[key]
        if not isinstance(record, dict):
            raise ValueError(f"{key} 证据记录格式错误")
        require_text(record, ["basis"])
        item["basis"] = record["basis"]
        issues = record.get("issues", [])
        if not isinstance(issues, list) or bool(issues) != (item["level"] < 4):
            raise ValueError(f"{key} 的扣分与溯源不一致")
        item["refs"] = []
        for issue in issues:
            if not isinstance(issue, dict):
                raise ValueError(f"{key} 问题格式错误")
            require_text(issue, ["id", "location", "excerpt", "reason", "revision", "verify"])
            tag = issue["id"]
            source = tuple("".join(issue[field].split()) for field in ("location", "excerpt"))
            if tag in ids or source in sources:
                raise ValueError(f"{tag} 编号或原文定位重复，请合并同一问题")
            ids.add(tag)
            sources.add(source)
            item["refs"].append(tag)
            traces.append((item, issue))
    total = sum(group["points"] for group in groups)
    possible = sum(group["possible"] for group in groups)
    complete = data["scope"] == "full" and possible == sum(group["max"] for group in groups)
    label = "整稿模拟总分" if complete else "可评小计"
    score = f"{number(total)} / {possible}" if possible else "未评"
    return groups, traces, label, score


def cell(text):
    return str(text).replace("|", "｜").replace("\n", " ")


def markdown(data, groups, traces, label, score):
    rows = ["# 博士学位论文模拟盲审", "", data["version"], "", f"**{label}　{score}**", "",
            "| 评议项目 | 标准满分 | 可评满分 | 得分 | 扣分 | 得分率 | 扣分编号 |",
            "|---|---:|---:|---:|---:|---:|---|"]
    for group in groups:
        possible, points = group["possible"], group["points"]
        ids = [tag for item in group["items"] for tag in item.get("refs", [])]
        values = [possible, number(points), number(possible * 4 - points), f"{25 * points / possible:.1f}%"] if possible else ["未评"] * 4
        values = [group["name"], group["max"], *values, "、".join(ids) or "—"]
        rows.append("| " + " | ".join(map(cell, values)) + " |")
    rows.extend(["", "## 细项与依据", "", "| 细项 | 等级 | 得分 / 满分 | 扣分 | 原文依据 | 问题编号 |", "|---|---:|---:|---:|---|---|"])
    for group in groups:
        for item in group["items"]:
            name = item["id"] + " " + item["label"]
            if item["level"] is None:
                rows.append(f"| {name} | 未评 | — | — | — | — |")
                continue
            details = [name, item["level"], f"{number(item['earned'])} / {item['max']}",
                       number(item["max"] * 4 - item["earned"]), item["basis"], "、".join(item["refs"]) or "—"]
            rows.append("| " + " | ".join(map(cell, details)) + " |")
    if traces:
        rows.extend(["", "## 扣分溯源与修改逻辑", "", "同一细项下的多个问题共同解释一次扣分。"])
    for item, issue in traces:
        rows.extend(["", f"### {issue['id']} · {item['id']} {item['label']}", "",
                     f"**位置**　{issue['location']}", "", f"**原文或观测**　{issue['excerpt']}", "",
                     f"**判断依据**　{issue['reason']}", "", f"**建议修改**　{issue['revision']}", "",
                     f"**复评条件**　{issue['verify']}"])
    return "\n".join(rows) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path)
    parser.add_argument("--md", type=Path)
    parser.add_argument("--png", type=Path)
    parser.add_argument("--font", type=Path)
    parser.add_argument("--bold", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.record.read_text("utf-8-sig"), object_pairs_hook=unique_keys)
        results = review(data)
        text = markdown(data, *results)
        if args.md:
            args.md.write_text(text, encoding="utf-8")
        else:
            print(text)
        if args.png:
            from draw_review import render
            fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            render(args.png, args.font or fonts / "msyh.ttc", args.bold or args.font or fonts / "msyhbd.ttc", data, *results)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
