import json, os, time
from anthropic import Anthropic
from skills import knowledge_search, resolution_executor, audit

client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

TOOLS = [
    {
        "name": "get_incident_details",
        "description": "Get full details of a past incident including its resolution recipe.",
        "input_schema": {"type": "object", "properties": {"incident_id": {"type": "string"}}, "required": ["incident_id"]}
    },
    {
        "name": "search_knowledge",
        "description": "Search operational knowledge base for additional context.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    },
    {
        "name": "execute_resolution",
        "description": "Execute the resolution recipe for this incident.",
        "input_schema": {
            "type": "object",
            "properties": {
                "resolution": {"type": "object", "description": "The resolution dict from the incident record"},
                "incident": {"type": "object", "description": "The incident context for param extraction"}
            },
            "required": ["resolution", "incident"]
        }
    }
]

def run_resolver(incident: dict, matched_incident_id: str, mode: str, base_url: str = "http://localhost:8000") -> dict:
    incident_id = incident.get("incident_id", "UNKNOWN")
    start = time.time()
    
    system = f"""You are the Healer Known Incident Resolver.

MODE: {mode}
Your context is ONLY the operational knowledge base — past incidents and runbooks.
You do NOT have access to code.

Steps:
1. Call get_incident_details to retrieve the full resolution recipe for the matched incident
2. Review the resolution and verify it applies to the current incident
3. In EDIT mode: call execute_resolution with the recipe and current incident (for param extraction)
4. In ASK mode: describe what the resolution would be without executing
5. Return a structured summary with: rca, resolution_taken, citations, outcome

Be precise. Extract the right params from the incident context."""

    messages = [{"role": "user", "content": f"Resolve this incident. Matched past incident: {matched_incident_id}\n\nCurrent incident:\n{json.dumps(incident, indent=2)}"}]
    reasoning_trace = []
    result_summary = {}
    final_text = ""

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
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
                if tc.name == "get_incident_details":
                    data = knowledge_search.get_incident_by_id(tc.input["incident_id"])
                    result = json.dumps(data or {"error": "Not found"})
                elif tc.name == "search_knowledge":
                    results = knowledge_search.search_knowledge(tc.input["query"])
                    result = json.dumps([{"content": r.content[:300], "source": r.source, "confidence": r.confidence} for r in results])
                elif tc.name == "execute_resolution":
                    res = resolution_executor.execute_resolution(tc.input["resolution"], tc.input["incident"], mode, base_url)
                    result = json.dumps({"success": res.success, "output": res.output, "verification": res.verification_result, "duration_ms": res.duration_ms})
                    result_summary = {"success": res.success, "output": res.output, "verification": res.verification_result}
                else:
                    result = json.dumps({"error": f"Unknown tool: {tc.name}"})
                
                reasoning_trace.append({"tool": tc.name, "input": tc.input, "result": result[:200]})
                audit.log_entry(incident_id, "resolver", tc.name, str(tc.input)[:300], result[:300], mode)
                tool_results.append({"type": "tool_result", "tool_use_id": tc.id, "content": result})
            
            messages.append({"role": "user", "content": tool_results})
            continue
        break
    
    return {
        "agent": "resolver",
        "incident_id": incident_id,
        "matched_incident": matched_incident_id,
        "mode": mode,
        "reasoning_trace": reasoning_trace,
        "summary": final_text,
        "result": result_summary,
        "duration_ms": int((time.time() - start) * 1000)
    }
