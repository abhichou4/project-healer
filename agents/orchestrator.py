import json, os, time
from anthropic import Anthropic
from skills import knowledge_search, audit
import state

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

TOOLS = [
    {
        "name": "search_knowledge",
        "description": "Search the operational knowledge base for matching past incidents and runbooks. Returns results with confidence scores.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query based on incident signals and error message"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "check_loop_status",
        "description": "Check if this (service, error_type) combination has exceeded the max retry limit. Must call before routing to any sub-agent in EDIT mode.",
        "input_schema": {
            "type": "object",
            "properties": {
                "service": {"type": "string"},
                "error_type": {"type": "string"}
            },
            "required": ["service", "error_type"]
        }
    },
    {
        "name": "route_to_resolver",
        "description": "Route this incident to the Known Incident Resolver sub-agent. Use when knowledge search returns confidence >= 0.75 and the matched incident has a resolution recipe.",
        "input_schema": {
            "type": "object",
            "properties": {
                "incident": {"type": "object", "description": "The full incident dict"},
                "matched_incident_id": {"type": "string", "description": "ID of the matched incident from knowledge search"}
            },
            "required": ["incident", "matched_incident_id"]
        }
    },
    {
        "name": "route_to_bug_fixer",
        "description": "Route this incident to the Code Bug Fixer sub-agent. Use when no high-confidence match exists and the incident has a stack trace pointing to code.",
        "input_schema": {
            "type": "object",
            "properties": {
                "incident": {"type": "object", "description": "The full incident dict"},
                "repository": {"type": "string", "description": "GitHub repo in owner/repo format"}
            },
            "required": ["incident", "repository"]
        }
    },
    {
        "name": "send_notification",
        "description": "Send a notification with the final outcome summary.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "incident_id": {"type": "string"}
            },
            "required": ["message", "incident_id"]
        }
    }
]

def _execute_tool(name: str, inputs: dict, incident: dict, mode: str, base_url: str) -> str:
    if name == "search_knowledge":
        results = knowledge_search.search_knowledge(inputs["query"])
        return json.dumps([{"content": r.content[:300], "source": r.source, "confidence": r.confidence, "metadata": r.metadata} for r in results])
    
    elif name == "check_loop_status":
        result = state.check_loop(inputs["service"], inputs["error_type"])
        if not result["allowed"]:
            state.set_mode("KILLED")
        return json.dumps(result)
    
    elif name == "route_to_resolver":
        from agents.resolver import run_resolver
        result = run_resolver(inputs["incident"], inputs["matched_incident_id"], mode, base_url)
        return json.dumps(result)
    
    elif name == "route_to_bug_fixer":
        from agents.bug_fixer import run_bug_fixer
        result = run_bug_fixer(inputs["incident"], inputs.get("repository", os.getenv("GITHUB_REPO", "abhichou4/healer-demo-app")))
        return json.dumps(result)
    
    elif name == "send_notification":
        webhook = os.getenv("SLACK_WEBHOOK_URL")
        if webhook:
            import httpx
            httpx.post(webhook, json={"text": f"*[Healer]* {inputs['incident_id']}: {inputs['message']}"})
        print(f"[NOTIFICATION] {inputs['incident_id']}: {inputs['message']}")
        return json.dumps({"sent": True})
    
    return json.dumps({"error": f"Unknown tool: {name}"})

def run_orchestrator(incident: dict, mode: str = None, base_url: str = "http://localhost:8000") -> dict:
    if mode is None:
        mode = state.get_mode()
    if mode == "KILLED":
        return {"error": "Kill switch active — all autonomous actions suspended"}
    
    incident_id = incident.get("incident_id", "UNKNOWN")
    start = time.time()
    
    system = f"""You are Healer, an autonomous SRE orchestrator agent.

CURRENT MODE: {mode}
ENVIRONMENT: {incident.get('environment', 'unknown')}

Your job:
1. Analyze the incoming incident
2. Call search_knowledge to find matching past incidents
3. If confidence >= 0.75 AND matched incident has a resolution: call check_loop_status, then route_to_resolver
4. If confidence < 0.75 OR no resolution exists AND there's a stack trace: route_to_bug_fixer
5. If confidence is medium (0.5-0.74): in ASK mode, surface the partial match; in EDIT mode, still route to resolver if resolution exists
6. Send a notification with the outcome
7. Never take any direct action yourself — only route to sub-agents

Safety: In EDIT mode, always call check_loop_status before routing. If it returns allowed=false, stop immediately.

Be decisive. Make one routing decision based on what you find. Do not loop indefinitely."""

    messages = [{"role": "user", "content": f"New incident received:\n\n{json.dumps(incident, indent=2)}"}]
    reasoning_trace = []
    final_text = "Processing complete"
    
    while True:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=system,
            tools=TOOLS,
            messages=messages
        )
        
        if response.stop_reason == "end_turn":
            final_text = next((b.text for b in response.content if hasattr(b, "text")), "Processing complete")
            break
        
        if response.stop_reason == "tool_use":
            tool_calls = [b for b in response.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": response.content})
            
            tool_results = []
            for tc in tool_calls:
                result = _execute_tool(tc.name, tc.input, incident, mode, base_url)
                reasoning_trace.append({"tool": tc.name, "input": tc.input, "result": result[:200]})
                audit.log_entry(incident_id, "orchestrator", tc.name, str(tc.input)[:300], result[:300], mode)
                tool_results.append({"type": "tool_result", "tool_use_id": tc.id, "content": result})
            
            messages.append({"role": "user", "content": tool_results})
            continue
        
        break
    
    duration_ms = int((time.time() - start) * 1000)
    return {
        "incident_id": incident_id,
        "mode": mode,
        "reasoning_trace": reasoning_trace,
        "summary": final_text,
        "duration_ms": duration_ms
    }
