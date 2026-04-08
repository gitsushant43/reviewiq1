"""
slack_notifier.py
Sends a rich Slack Block Kit summary card when a PR is reviewed.
Team leads can triage without opening GitHub.
"""

import os
import httpx


SEVERITY_EMOJI = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}
MERGE_COLOR    = {"block": "#FF4444", "caution": "#FF8C00", "approve": "#4ADE80"}


def send_review_notification(
    pr_title: str,
    pr_number: int,
    pr_url: str,
    repo: str,
    author: str,
    issues: list,
    summary: str,
    merge_recommendation: str,
    estimated_fix_minutes: int,
):
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook_url:
        print("[ReviewIQ] No SLACK_WEBHOOK_URL set, skipping notification.")
        return

    critical = sum(1 for i in issues if i.severity == "critical")
    high     = sum(1 for i in issues if i.severity == "high")
    medium   = sum(1 for i in issues if i.severity == "medium")
    low      = sum(1 for i in issues if i.severity == "low")
    total    = len(issues)

    merge_icon = {"block": "🚫", "caution": "⚠️", "approve": "✅"}.get(merge_recommendation, "❓")
    color      = MERGE_COLOR.get(merge_recommendation, "#888780")

    # Build top issues list
    top_issues_text = ""
    for issue in issues[:3]:
        emoji = SEVERITY_EMOJI.get(issue.severity, "⚪")
        top_issues_text += f"{emoji} *{issue.title}* — `{issue.file}:{issue.line}`\n"

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "🤖 ReviewIQ — PR Analysis Complete"}
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*<{pr_url}|PR #{pr_number}: {pr_title}>*\n{repo} · by {author}"
            }
        },
        {"type": "divider"},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Verdict*\n{merge_icon} {merge_recommendation.upper()}"},
                {"type": "mrkdwn", "text": f"*Issues*\n🔴 {critical}  🟠 {high}  🟡 {medium}  🔵 {low}"},
                {"type": "mrkdwn", "text": f"*Total issues*\n{total}"},
                {"type": "mrkdwn", "text": f"*Est. fix time*\n{estimated_fix_minutes} min"},
            ]
        },
    ]

    if summary:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*AI Summary:*\n{summary[:300]}"}
        })

    if top_issues_text:
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Top issues:*\n{top_issues_text}"}
        })

    blocks.append({
        "type": "actions",
        "elements": [{
            "type": "button",
            "text": {"type": "plain_text", "text": "View PR on GitHub"},
            "url": pr_url,
            "style": "primary",
        }]
    })

    payload = {"attachments": [{"color": color, "blocks": blocks}]}

    try:
        resp = httpx.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        print(f"[ReviewIQ] Slack notification sent for PR #{pr_number}")
    except Exception as e:
        print(f"[ReviewIQ] Slack error: {e}")
