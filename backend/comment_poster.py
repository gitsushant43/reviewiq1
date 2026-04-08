"""
comment_poster.py
Posts ReviewIQ findings as inline PR review comments on GitHub.
Each issue becomes a comment on the exact line it was found.
"""

import os
from github import Github, GithubException
from backend.analyzer import ReviewIssue, ReviewResult
_gh = None


def _get_github():
    global _gh
    if _gh is None:
        _gh = Github(os.getenv("GITHUB_TOKEN"))
    return _gh


SEVERITY_EMOJI = {
    "critical": "🔴",
    "high":     "🟠",
    "medium":   "🟡",
    "low":      "🔵",
}

TYPE_LABEL = {
    "security":     "Security",
    "bug":          "Bug",
    "smell":        "Code smell",
    "architecture": "Architecture",
}

MERGE_LABEL = {
    "block":   "🚫 **Do not merge** — critical issues must be resolved.",
    "caution": "⚠️ **Merge with caution** — review flagged issues.",
    "approve": "✅ **Safe to merge** — no blocking issues found.",
}


def _format_issue_comment(issue: ReviewIssue) -> str:
    emoji = SEVERITY_EMOJI.get(issue.severity, "⚪")
    label = TYPE_LABEL.get(issue.type, issue.type.title())
    return (
        f"{emoji} **ReviewIQ — {label}** `{issue.severity.upper()}`\n\n"
        f"**{issue.title}**\n\n"
        f"{issue.explanation}\n\n"
        f"**Suggested fix:**\n```\n{issue.fix}\n```\n\n"
        f"*Confidence: {int(issue.confidence * 100)}% · Powered by ReviewIQ*"
    )


def _format_summary_comment(result: ReviewResult, pr_number: int) -> str:
    critical = sum(1 for i in result.issues if i.severity == "critical")
    high     = sum(1 for i in result.issues if i.severity == "high")
    medium   = sum(1 for i in result.issues if i.severity == "medium")
    low      = sum(1 for i in result.issues if i.severity == "low")

    merge_msg = MERGE_LABEL.get(result.merge_recommendation, "")

    lines = [
        "## 🤖 ReviewIQ Analysis Report\n",
        f"{merge_msg}\n",
        f"**Summary:** {result.summary}\n",
        "### Issue breakdown\n",
        f"| Severity | Count |",
        f"|----------|-------|",
        f"| 🔴 Critical | {critical} |",
        f"| 🟠 High | {high} |",
        f"| 🟡 Medium | {medium} |",
        f"| 🔵 Low | {low} |",
    ]

    if result.estimated_fix_minutes > 0:
        lines.append(f"\n⏱ **Estimated fix time:** {result.estimated_fix_minutes} minutes")

    lines.append("\n---\n*ReviewIQ AI Co-Pilot · SOLARIS X Hackathon*")
    return "\n".join(lines)


def post_review(repo_full_name: str, pr_number: int, result: ReviewResult):
    """
    Post a summary comment + inline comments on the PR.
    repo_full_name: e.g. "username/myrepo"
    """
    try:
        gh = _get_github()
        repo = gh.get_repo(repo_full_name)
        pr   = repo.get_pull(pr_number)

        # 1. Post overall summary as a PR comment
        summary_body = _format_summary_comment(result, pr_number)
        pr.create_issue_comment(summary_body)

        # 2. Get the latest commit on the PR for inline comments
        commits = list(pr.get_commits())
        if not commits:
            return

        latest_commit = commits[-1]

        # 3. Build inline review comments
        review_comments = []
        for issue in result.issues:
            body = _format_issue_comment(issue)
            review_comments.append({
                "path": issue.file,
                "line": issue.line,
                "body": body,
            })

        # 4. Submit as a single review
        if review_comments:
            event = "REQUEST_CHANGES" if result.merge_recommendation == "block" else "COMMENT"
            pr.create_review(
                commit=latest_commit,
                body=f"ReviewIQ found {len(result.issues)} issue(s).",
                event=event,
                comments=review_comments,
            )

        print(f"[ReviewIQ] Posted {len(review_comments)} inline comments on PR #{pr_number}")

    except GithubException as e:
        print(f"[ReviewIQ] GitHub API error: {e.status} — {e.data}")
    except Exception as e:
        print(f"[ReviewIQ] Error posting review: {e}")
