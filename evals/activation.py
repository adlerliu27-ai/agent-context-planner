"""Offline routing probe. No host configuration or automatic execution."""
import re
import sys


def suggest(request):
    """Teaching baseline for short Chinese prompts, never a permission check."""
    clean = re.sub(r'“[^”]*”|「[^」]*」|"[^"]*"|\x60[^\x60]*\x60', '', request)
    if re.search(r"翻译|润色|定义|不要|无需|禁止", clean):
        return "direct"
    for label, pattern in (
        ("resume", r"恢复.{0,10}(会话|任务|进度)|检查点.{0,6}(接续|继续)"),
        ("checkpoint", r"(保存|记录).{0,6}(进度|检查点)"),
        ("evaluate", r"(比较|评估|评测).{0,8}(token|用量|额度|策略)"),
        ("design", r"(规划|设计).{0,10}(agent|智能体)"),
        ("focus", r"(精简|筛选|管理).{0,8}上下文"),
    ):
        if re.search(pattern, clean, re.I):
            return label
    return "direct"


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)
    # Wording probes include hard negatives and paraphrases outside the unit tests.
    prompts = [
        ("direct", "计算 81 除以 9"),
        ("direct", "翻译「保存进度」"),
        ("direct", "请润色这段 Agent 设计说明"),
        ("direct", "提取一句原文"),
        ("direct", "这句日志写着保存进度，是什么意思？"),
        ("focus", "帮我精简本轮上下文"),
        ("evaluate", "比较三种策略"),
        ("design", "规划一个智能体"),
        ("resume", "恢复上次任务"),
        ("checkpoint", "保存当前进度"),
        ("resume", "昨天没做完，接着来"),
    ]
    for target, prompt in prompts:
        actual = suggest(prompt)
        print("OK" if actual == target else "MISS", target, actual, prompt)
