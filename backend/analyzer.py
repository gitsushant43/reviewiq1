"""
analyzer.py
The brain of ReviewIQ.
Sends structured context to Claude and parses the JSON response
into actionable review issues.
"""

import json
import os
from dataclasses import dataclass, field
from anthropic import Anthropic
from typing import List


client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """You are ReviewIQ, a senior code reviewer embedded in a CI/CD pipeline.
You receive:
1. A git diff (the exact changes in this PR)
2. AST structure of the changed files (functions, classes, imports)
3. Similar patterns from the same codebase (for context)
4. Blast radius info (which other modules are affected)

Your job is to find REAL issues — not nitpicks. Focus on:
- Security vulnerabilities (SQL injection, hardcoded secrets, XSS, auth bypass)
- Bugs (null pointers, off-by-one, race conditions, unhandled exceptions)
- Code smells (duplicated logic, god functions, magic numbers)
- Architectural violations (tight coupling, circular deps, broken contracts)

RULES:
- Only report issues you are genuinely confident about (confidence >= 0.75)
- Be specific: exact file and line number
- Provide a concrete fix suggestion, not vague advice
- Do NOT flag style issues (formatting, naming conventions)

Return ONLY valid JSON, no markdown, no explanation:
{
  "issues": [
    {
      "file": "relative/path/to/file.py",
      "line": 42,
      "severity": "critical|high|medium|low",
      "type": "security|bug|smell|architecture",
      "title": "Short title (max 60 chars)",
      "explanation": "Why this is a problem (2-3 sentences)",
      "fix": "Concrete fix suggestion with example code if relevant",
      "confidence": 0.92
    }
  ],
  "summary": "One paragraph overall assessment",
  "merge_recommendation": "block|caution|approve",
  "estimated_fix_minutes": 25
}"""


@dataclass
class ReviewIssue:
    file: str
    line: int
    severity: str
    type: str
    title: str
    explanation: str
    fix: str
    confidence: float



@dataclass
class ReviewResult:
    issues: List[ReviewIssue] = field(default_factory=list)
    summary: str = ""
    merge_recommendation: str = "caution"
    estimated_fix_minutes: int = 0
    raw_response: str = ""


def analyze_pr(
    diff: str,
    ast_summary: str,
    codebase_patterns: list[dict],
    blast_radius: dict,
    pr_title: str,
    pr_number: int,
) -> ReviewResult:
    """
    Send PR context to Claude and return structured review result.
    """

    # Format codebase patterns
    patterns_text = ""
    if codebase_patterns:
        patterns_text = "\n\nSIMILAR CODEBASE PATTERNS (for context):\n"
        for p in codebase_patterns[:3]:
            patterns_text += f"\n--- {p['file']} ---\n{p['snippet'][:300]}\n"

    # Format blast radius
    blast_text = f"\nBLAST RADIUS: {blast_radius.get('count', 0)} modules affected"
    if blast_radius.get("affected_modules"):
        mods = ", ".join(blast_radius["affected_modules"][:8])
        blast_text += f" → {mods}"

    user_message = f"""PR #{pr_number}: {pr_title}

GIT DIFF:
{diff[:6000]}

AST STRUCTURE:
{ast_summary}
{patterns_text}
{blast_text}

Analyze this PR and return the JSON review."""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        raw = response.content[0].text
        data = json.loads(raw.replace("```json", "").replace("```", "").strip())

        issues = []
        for item in data.get("issues", []):
            # Filter low-confidence issues
            if item.get("confidence", 0) >= 0.75:
                issues.append(ReviewIssue(
                    file=item.get("file", "unknown"),
                    line=item.get("line", 0),
                    severity=item.get("severity", "medium"),
                    type=item.get("type", "smell"),
                    title=item.get("title", "Issue detected"),
                    explanation=item.get("explanation", ""),
                    fix=item.get("fix", ""),
                    confidence=item.get("confidence", 0.75),
                ))

        return ReviewResult(
            issues=issues,
            summary=data.get("summary", ""),
            merge_recommendation=data.get("merge_recommendation", "caution"),
            estimated_fix_minutes=data.get("estimated_fix_minutes", 0),
            raw_response=raw,
        )

    except json.JSONDecodeError as e:
        return ReviewResult(
            summary=f"Failed to parse AI response: {e}",
            merge_recommendation="caution",
        )
    except Exception as e:
        return ReviewResult(
            summary=f"Analysis error: {e}",
            merge_recommendation="caution",
        )
