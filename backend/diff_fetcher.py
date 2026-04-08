"""
diff_fetcher.py
Fetches the diff, changed files, and a sample of repo
source files (for memory indexing) from GitHub.
"""

import os
from github import Github, GithubException
from dataclasses import dataclass, field


_gh = None


def _get_github():
    global _gh
    if _gh is None:
        _gh = Github(os.getenv("GITHUB_TOKEN"))
    return _gh


@dataclass
class PRData:
    number: int
    title: str
    author: str
    url: str
    repo_full_name: str
    base_branch: str
    head_branch: str
    additions: int
    deletions: int
    diff_text: str
    changed_files: list[str] = field(default_factory=list)
    file_contents: dict[str, str] = field(default_factory=dict)


SOURCE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".java", ".go", ".rb", ".rs", ".cpp", ".c",
}


def fetch_pr_data(repo_full_name: str, pr_number: int) -> PRData | None:
    try:
        gh   = _get_github()
        repo = gh.get_repo(repo_full_name)
        pr   = repo.get_pull(pr_number)

        # Build combined diff string
        diff_parts = []
        changed_files = []
        file_contents = {}

        for f in pr.get_files():
            changed_files.append(f.filename)
            if f.patch:
                diff_parts.append(f"--- {f.filename}\n{f.patch}")

            # Try to fetch full file content for AST + memory
            ext = "." + f.filename.rsplit(".", 1)[-1] if "." in f.filename else ""
            if ext in SOURCE_EXTENSIONS:
                try:
                    content_file = repo.get_contents(f.filename, ref=pr.head.sha)
                    if isinstance(content_file, list):
                        content_file = content_file[0]
                    decoded = content_file.decoded_content.decode("utf-8", errors="ignore")
                    file_contents[f.filename] = decoded
                except Exception:
                    pass  # file may be deleted or binary

        return PRData(
            number=pr.number,
            title=pr.title,
            author=pr.user.login,
            url=pr.html_url,
            repo_full_name=repo_full_name,
            base_branch=pr.base.ref,
            head_branch=pr.head.ref,
            additions=pr.additions,
            deletions=pr.deletions,
            diff_text="\n".join(diff_parts),
            changed_files=changed_files,
            file_contents=file_contents,
        )

    except GithubException as e:
        print(f"[ReviewIQ] GitHub error fetching PR: {e.status} — {e.data}")
        return None
    except Exception as e:
        print(f"[ReviewIQ] Error fetching PR: {e}")
        return None


def fetch_repo_sample(repo_full_name: str, max_files: int = 30) -> dict[str, str]:
    """
    Fetch a sample of source files from the repo's default branch.
    Used to build the initial codebase memory index.
    """
    try:
        gh      = _get_github()
        repo    = gh.get_repo(repo_full_name)
        tree    = repo.get_git_tree(repo.default_branch, recursive=True)
        files   = {}
        count   = 0

        for item in tree.tree:
            if count >= max_files:
                break
            ext = "." + item.path.rsplit(".", 1)[-1] if "." in item.path else ""
            if item.type == "blob" and ext in SOURCE_EXTENSIONS:
                try:
                    content_file = repo.get_contents(item.path)
                    if isinstance(content_file, list):
                        continue
                    decoded = content_file.decoded_content.decode("utf-8", errors="ignore")
                    files[item.path] = decoded
                    count += 1
                except Exception:
                    pass

        return files
    except Exception as e:
        print(f"[ReviewIQ] Error sampling repo: {e}")
        return {}
