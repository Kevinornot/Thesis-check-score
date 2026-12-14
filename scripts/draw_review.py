"""Render the reviewed scorecard as a Chinese PNG with source-linked corrections."""
import re
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

from tally import number


def render(output, regular, bold, data, groups, traces, label, score):
    width = 1720
    margin, right = 80, width - 80
    ink, muted = "#162F40", "#496175"
    navy, teal, rust = "#112F43", "#006B66", "#A34024"
    rule, paper = "#CCD9DF", "#F3F7F8"
    canvas = Image.new("RGB", (width, 960), "#FFFFFF")
    draw = ImageDraw.Draw(canvas)

    @lru_cache(None)
    def font(size, strong):
        return ImageFont.truetype(str(bold if strong else regular), size=size)

    def put(x, y, message, size, color=ink, strong=False, align="la"):
        draw.text((x, y), str(message), font=font(size, strong), fill=color, anchor=align)

    def wrap(message, span, size, strong=False):
        face = font(size, strong)
        lines = []
        line = ""
        for token in re.findall(r"[a-zA-Z0-9.⁻⁺/–%-]+|.", message.replace("\n", " ")):
            if line and face.getlength(line + token) > span and token not in "，。？！）】、”":
                lines.append(line.rstrip())
                line = ""
            if face.getlength(token) > span:
                for c in token:
                    if face.getlength(line + c) > span:
                        lines.append(line)
                        line = ""
                    line += c
            else:
                line += token
        return lines + [line.rstrip()]

    def expand(height):
        nonlocal canvas, draw
        if height <= canvas.height:
            return
        enlarged = Image.new("RGB", (width, height + 500), "white")
        enlarged.paste(canvas)
        canvas = enlarged
        draw = ImageDraw.Draw(canvas)

    def paragraph(x, y, lines, size, step, color=ink, strong=False):
        for n, line in enumerate(lines):
            put(x, y + n * step, line, size, color, strong)

    count = sum(item["level"] is not None for group in groups for item in group["items"])
    possible = sum(g["possible"] for g in groups)
    deficit = number(possible * 4 - sum(g["points"] for g in groups))
    total_count = sum(len(g["items"]) for g in groups)
    scope = {"excerpt": "节选", "chapter": "章节", "full": "全文"}[data["scope"]]
    version = wrap(data["version"], 1070, 24)
    head_end = 176 + 34 * len(version)
    expand(head_end + 700)
    draw.rectangle((0, 0, width, head_end), fill=navy)
    draw.rectangle((0, 0, width, 9), fill="#27B09D")
    put(margin, 35, f"papercheck    /    {scope}模拟盲审", 25, "#ACE6D7", True)
    put(margin, 79, "学位论文评分与扣分溯源", 51, "#FFFFFF", True)
    paragraph(margin, 154, version, 24, 34, "#D9E5ED")
    put(right, 41, f"{label}   ·   已评 {count} / {total_count} 项", 24, "#D9E5ED", False, "ra")
    put(right, 87, score, 65, "#FFFFFF", True, "ra")
    y = head_end + 35
    put(margin, y, "评议项目", 33, ink, True)
    summary = f"可评范围内共扣 {deficit} 分" if possible else "暂无可评细项"
    if label == "可评小计":
        summary += "    ·    未评项不计入分母"
    put(right, y + 6, summary, 24, muted, False, "ra")
    y += 65
    xs = [98, 368, 601, 915, 1100, 1344]
    draw.rectangle((margin, y, right, y + 61), fill="#E8F0F3")
    for x, name in zip(xs, ["评议维度", "标准满分", "得分 / 可评满分", "扣分", "得分率", "扣分编号"]):
        put(x, y + 14, name, 24, muted, True)
    y += 62
    for i, group in enumerate(groups):
        points, cap = group["points"], group["possible"]
        assessed = [it for it in group["items"] if it["level"] is not None]
        basis = "、".join(it["id"] for it in assessed) or "未评"
        tags = [tag for it in assessed for tag in it["refs"]]
        tag_lines = wrap("、".join(tags) or "—", 274, 24, True)
        height = max(92, 40 + len(tag_lines) * 34)
        expand(y + height + 250)
        if i % 2:
            draw.rectangle((margin, y, right, y + height), fill=paper)
        put(xs[0], y + 10, group["name"], 29, ink, True)
        put(xs[0], y + 52, basis, 20, muted)
        put(xs[1], y + 24, group["max"], 29, muted)
        put(xs[2], y + 24, f"{number(points)} / {cap}" if cap else "未评", 29, ink, True)
        missing = cap * 4 - points
        put(xs[3], y + 24, number(missing) if cap else "—", 29, rust if missing else muted, True)
        if cap:
            ratio = points / (cap * 4)
            put(xs[4], y + 10, f"{ratio:.1%}", 25, teal, True)
            left = xs[4]
            draw.rounded_rectangle((left, y + 55, left + 176, y + 67), 6, fill="#D7E4E5")
            if ratio:
                draw.rounded_rectangle((left, y + 55, left + round(176 * ratio), y + 67), 6, fill=teal)
        else:
            put(xs[4], y + 24, "—", 29, muted)
        paragraph(xs[5], y + 24, tag_lines, 24, 34, rust if tags else muted, True)
        y += height
        draw.line((margin, y, right, y), fill=rule, width=2)
    y += 24
    put(margin, y, "细项得分 = 细项满分 × 等级 ÷ 4    ·    同一问题只计一次    ·    复评以修订稿为准", 23, muted)
    y += 66
    if traces:
        put(margin, y, "扣分依据与修改逻辑", 33, ink, True)
        put(right, y + 5, "原文定位   →   为什么扣分   →   怎样修改   →   如何复评", 23, muted, False, "ra")
        y += 70
    for item, issue in traces:
        title = f"{issue['id']}     {item['id']}  {item['label']}"
        deducted = number(4 * item["max"] - item["earned"])
        group_word = "细项合扣" if len(item["refs"]) > 1 else "扣"
        stats = f"等级 {item['level']}/4     得 {number(item['earned'])}/{item['max']} 分     {group_word} {deducted} 分"
        location = wrap(issue["location"], 1480, 23, True)
        excerpt = wrap(issue["excerpt"], 445, 25)
        reason = wrap(issue["reason"], 460, 25)
        change = wrap(issue["revision"], 498, 25)
        check = wrap(issue["verify"], 1390, 24)
        top = y + 79 + 34 * len(location)
        content = top + 48
        bottom = content + 38 * max(len(excerpt), len(reason), len(change)) + 13
        end = bottom + 28 + 36 * len(check)
        expand(end + 160)
        draw.rectangle((margin, y, right, y + 62), fill="#E8F0F3")
        draw.rectangle((margin, y, margin + 7, y + 62), fill=rust)
        put(margin + 22, y + 11, title, 28, ink, True)
        put(right - 18, y + 14, stats, 25, rust, True, "ra")
        paragraph(margin + 20, y + 70, location, 23, 34, muted, True)
        for x, name, lines in [(100, "原文或观测", excerpt), (608, "扣分依据", reason), (1120, "建议改写", change)]:
            put(x, top, name, 24, teal, True)
            paragraph(x, content, lines, 25, 38)
        for x in (577, 1090):
            draw.line((x, top + 4, x, bottom - 11), fill=rule, width=2)
        draw.rectangle((margin, bottom, right, end), fill="#EDF7F4")
        put(100, bottom + 11, "复评条件", 24, teal, True)
        paragraph(242, bottom + 11, check, 24, 36)
        y = end + 34
    expand(y + 85)
    draw.line((margin, y, right, y), fill=rule, width=2)
    put(margin, y + 20, "评分依据    四项诊断量表  /  已评细项按实际满分加总", 22, muted)
    put(right, y + 20, "papercheck", 22, teal, True, "ra")
    canvas.crop((0, 0, width, y + 82)).save(output, format="PNG", dpi=(180, 180))
