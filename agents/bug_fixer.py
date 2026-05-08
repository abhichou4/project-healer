import json, os, time, re
from anthropic import Anthropic
from skills import code_search, pr_creator, audit

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

TOOLS = [
    {
        "name": "get_file_at_line",
        "description": "Read a source file centred around a specific line number, with surrounding context.",
        "input_schema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string"},
                "path": {"type": "string"},
                "line": {"type": "integer"},
                "context_lines": {"type": "integer", "default": 25}
            },
            "required": ["repo", "path", "line"]
        }
    },
    {
        "name": "get_file_contents",
        "description": "Read the full contents of a source file.",
        "input_schema": {
            "type": "object",
            "properties": {"repo": {"type": "string"}, "path": {"type": "string"}},
            "required": ["repo", "path"]
        }
    },
    {
        "name": "search_code",
        "description": "Search the codebase for relevant symbols, method names, or patterns.",
        "input_schema": {
            "type": "object",
            "properties": {"repo": {"type": "string"}, "query": {"type": "string"}},
            "required": ["repo", "query"]
        }
    },
    {
        "name": "create_pull_request",
        "description": "Create a fix branch and open a PR with the generated patch.",
        "input_schema": {
            "type": "object",
            "properties": {
                "repo": {"type": "string"},
                "incident_id": {"type": "string"},
                "rca": {"type": "string"},
                "file_path": {"type": "string"},
                "original_lines": {"type": "array", "items": {"type": "string"}},
                "fixed_lines": {"type": "array", "items": {"type": "string"}},
                "explanation": {"type": "string"},
                "citations": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["repo", "incident_id", "rca", "file_path", "original_lines", "fixed_lines", "explanation", "citations"]
        }
    }
]

def _parse_stack_trace(incident: dict) -> tuple[str, int]:
    stack = incident.get("stack_trace", incident.get("message", ""))
    match = re.search(r'at com\.example\.(\w+)\.(\w+)\((\w+\.java):(\d+)\)', stack)
    if match:
        class_name = match.group(1)
        line = int(match.group(4))
        path = f"src/main/java/com/example/{class_name}.java"
        return path, line
    return "src/main/java/com/example/OrderService.java", 142

def run_bug_fixer(incident: dict, repo: str) -> dict:
    incident_id = incident.get("incident_id", "UNKNOWN")
    start = time.time()
    
    file_path, line_num = _parse_stack_trace(incident)
    
    system = """You are the Healer Code Bug Fixer sub-agent.

Your context is ONLY the codebase — you read code from GitHub and generate fixes.
You do NOT have access to operational runbooks or resolution scripts.

Steps:
1. Call get_file_at_line to read the code at the crash location
2. Read related files if needed (e.g. data classes referenced in the crash)
3. Identify the root cause clearly — be specific about why the NPE/exception occurs
4. Generate a minimal, surgical fix — change as few lines as possible
5. Call create_pull_request with the patch

The fix must be a real code change. Be precise about original_lines (exact lines from the file) and fixed_lines (the replacement).

Always produce a clear RCA explaining WHY this bug exists and WHEN it manifests."""

    messages = [{"role": "user", "content": f"""Analyze and fix this bug.

Incident: {json.dumps(incident, indent=2)}

Suspected file: {file_path}, around line {line_num}
Repository: {repo}

Read the code, understand the bug, generate a fix, and create a PR."""}]

    reasoning_trace = []
    pr_result = None
    final_text = ""

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8192,
            system=system,
            tools=TOOLS,
            messages=messages
        )
        
        if response.stop_reason == "end_turn":
            final_text = next((b.text for b in response.content if hasattr(b, "text")), "")
            break
        
        if response.stop_reason == "tool_use":
            tool_calls = [b for b in response.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            
            for tc in tool_calls:
                if tc.name == "get_file_at_line":
                    result = code_search.get_file_at_line(tc.input["repo"], tc.input["path"], tc.input["line"], tc.input.get("context_lines", 25))
                elif tc.name == "get_file_contents":
                    result = code_search.get_file_contents(tc.input["repo"], tc.input["path"])
                elif tc.name == "search_code":
                    results = code_search.search_code(tc.input["repo"], tc.input["query"])
                    result = json.dumps([{"path": r.path, "content": r.content[:500]} for r in results])
                elif tc.name == "create_pull_request":
                    patch = pr_creator.PatchSpec(
                        file_path=tc.input["file_path"],
                        original_lines=tc.input["original_lines"],
                        fixed_lines=tc.input["fixed_lines"],
                        explanation=tc.input["explanation"]
                    )
                    pr = pr_creator.create_fix_pr(tc.input["repo"], tc.input["incident_id"], tc.input["rca"], patch, tc.input.get("citations", []))
                    pr_result = {"pr_url": pr.pr_url, "pr_number": pr.pr_number, "branch": pr.branch}
                    result = json.dumps(pr_result)
                else:
                    result = json.dumps({"error": f"Unknown tool: {tc.name}"})
                
                reasoning_trace.append({"tool": tc.name, "input": {k: v for k, v in tc.input.items() if k not in ["original_lines", "fixed_lines"]}, "result": str(result)[:200]})
                audit.log_entry(incident_id, "bug_fixer", tc.name, str(tc.input)[:300], str(result)[:300], "EDIT")
                tool_results.append({"type": "tool_result", "tool_use_id": tc.id, "content": str(result)})
            
            messages.append({"role": "user", "content": tool_results})
            continue
        break
    
    return {
        "agent": "bug_fixer",
        "incident_id": incident_id,
        "repository": repo,
        "reasoning_trace": reasoning_trace,
        "summary": final_text,
        "pr": pr_result,
        "duration_ms": int((time.time() - start) * 1000)
    }
