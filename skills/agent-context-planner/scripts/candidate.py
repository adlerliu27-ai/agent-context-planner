"""Print a local knowledge draft. Never follow a citation or write an entry."""
from datetime import date
import json
from pathlib import Path
import re
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")


FLAGS = {"reusable", "sensitive", "conflict"}
TEXT = {"scope", "lesson", "condition", "locator", "revision"}
FIELDS = FLAGS | TEXT | {"checked_on", "review_on"}
EXCLUDE = re.compile(
    r"密码|密钥|令牌|凭据|身份证|手机号|临时进度|当前进度|下一步|进行中|待办|"
    r"password|secret|cookie|bearer|api[_ -]?key|token\s*[:=]|sk-[\w-]{10,}|"
    r"@|://|www\.|\d{11,}", re.I,
)
SKIP = "# 不生成候选\n\n请排除敏感信息、正文路径和临时进度，仅保留可跨任务复用的经验。"


def parse_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError
    return date.fromisoformat(value)


def render(note, today):
    if not isinstance(note, dict) or set(note) != FIELDS:
        raise ValueError
    if any(type(note[key]) is not bool for key in FLAGS):
        raise ValueError
    if not note["reusable"] or note["sensitive"]:
        return SKIP
    for key in sorted(TEXT):
        value = note[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError
        if EXCLUDE.search(value) or (key != "locator" and "/" in value):
            return SKIP
        if not value.isprintable() or re.search(r"[<>\[\]`\\]", value):
            raise ValueError
    component = r"[A-Za-z0-9][A-Za-z0-9_.-]*"
    relative = rf"{component}(?:/{component})*"
    if not re.fullmatch(rf"{relative}(?:#/{relative})?", note["locator"]):
        raise ValueError
    if not re.fullmatch(component, note["revision"]):
        raise ValueError

    reasons = []
    if note["checked_on"] is None:
        reasons.append("未核实")
    elif parse_date(note["checked_on"]) > today:
        reasons.append("核验日期晚于今天")
    if parse_date(note["review_on"]) <= today:
        reasons.append("已到期")
    if note["conflict"]:
        reasons.append("存在冲突")

    lines = [
        "# 本地知识候选",
        "",
        f"- 范围　{note['scope']}",
        f"- 适用条件　{note['condition']}",
        f"- 依据　`{note['locator']}`，版本 `{note['revision']}`",
        f"- 核验日　{note['checked_on'] or '未核实'}，复核日 {note['review_on']}",
    ]
    if reasons:
        lines.append("- 待复核　" + "、".join(reasons) + "。请回查原始证据，暂不复用或提交。")
    else:
        lines.extend([f"- 经验　{note['lesson']}", "- 待人工确认并获得授权后，方可追加至收件箱。"])
    return "\n".join(lines)


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def main():
    if len(sys.argv) != 2:
        print("macOS / Linux   python3 -B scripts/candidate.py assets/candidate.json\n"
              "Windows         python -X utf8 -B scripts/candidate.py assets/candidate.json",
              file=sys.stderr)
        return 2
    try:
        data = Path(sys.argv[1]).read_text(encoding="utf-8")
        note = json.loads(data, object_pairs_hook=unique_object)
        print(render(note, date.today()))
    except (OSError, ValueError, RecursionError):
        print("无法生成草稿。请核对 UTF-8 JSON、字段、日期和来源格式。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    sys.exit(main())
