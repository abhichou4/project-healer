import os
from github import Github, Auth
from dataclasses import dataclass

@dataclass
class CodeResult:
    path: str
    content: str
    url: str
    line_start: int = 0

def _gh():
    return Github(auth=Auth.Token(os.getenv("GITHUB_TOKEN")))

def get_file_contents(repo: str, path: str, ref: str = "main") -> str:
    g = _gh()
    r = g.get_repo(repo)
    try:
        f = r.get_contents(path, ref=ref)
        return f.decoded_content.decode("utf-8")
    except Exception as e:
        return f"Error reading {path}: {e}"

def get_file_at_line(repo: str, path: str, line: int, context_lines: int = 25) -> str:
    content = get_file_contents(repo, path)
    if content.startswith("Error"):
        return content
    lines = content.splitlines()
    start = max(0, line - context_lines - 1)
    end = min(len(lines), line + context_lines)
    numbered = [f"{i+1:4d} | {l}" for i, l in enumerate(lines[start:end], start=start)]
    return "\n".join(numbered)

def search_code(repo: str, query: str) -> list[CodeResult]:
    g = _gh()
    results = g.search_code(f"{query} repo:{repo}")
    out = []
    for item in list(results)[:5]:
        try:
            content = item.decoded_content.decode("utf-8")[:2000]
        except:
            content = "(binary or unreadable)"
        out.append(CodeResult(path=item.path, content=content, url=item.html_url))
    return out
