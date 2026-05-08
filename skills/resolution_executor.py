import httpx, re, time, subprocess
from dataclasses import dataclass
from typing import Any

@dataclass
class ResolutionResult:
    success: bool
    output: str
    verification_result: str
    duration_ms: int
    action_type: str

def _extract_params(template: Any, incident: dict) -> Any:
    if isinstance(template, str):
        def replacer(m):
            field = m.group(1)
            return str(incident.get(field, incident.get("signals", {}) if isinstance(incident.get("signals"), dict) else m.group(0)))
        return re.sub(r'\{\{extract:(\w+)\}\}', replacer, template)
    elif isinstance(template, dict):
        return {k: _extract_params(v, incident) for k, v in template.items()}
    return template

def execute_resolution(resolution: dict, incident: dict, mode: str, base_url: str = "http://localhost:8000") -> ResolutionResult:
    start = time.time()
    res_type = resolution.get("type", "api_call")
    
    if mode == "ASK":
        return ResolutionResult(
            success=True,
            output=f"[ASK MODE] Would execute: {res_type} — {resolution.get('endpoint', resolution.get('command', 'action'))}",
            verification_result="Not executed (ASK mode)",
            duration_ms=0,
            action_type=res_type
        )
    
    if res_type == "api_call":
        method = resolution.get("method", "POST").upper()
        endpoint = _extract_params(resolution.get("endpoint", ""), incident)
        params = _extract_params(resolution.get("params", {}), incident)
        url = f"{base_url}{endpoint}"
        
        with httpx.Client(timeout=10) as client:
            if method == "POST":
                resp = client.post(url, json=params)
            else:
                resp = client.get(url)
        
        output = resp.text
        duration_ms = int((time.time() - start) * 1000)
        
        # Verification
        verification_result = "Not verified"
        if "verification" in resolution:
            v = resolution["verification"]
            v_endpoint = _extract_params(v.get("endpoint", ""), incident)
            v_resp = httpx.get(f"{base_url}{v_endpoint}", timeout=5)
            v_data = v_resp.json()
            expected = v.get("expect_value")
            field = v.get("expect_field")
            actual = v_data.get(field)
            verification_result = f"✓ {field}={actual}" if actual == expected else f"✗ expected {field}={expected}, got {actual}"
        
        return ResolutionResult(success=resp.status_code < 400, output=output, verification_result=verification_result, duration_ms=duration_ms, action_type=res_type)
    
    elif res_type == "service_restart":
        service = _extract_params(resolution.get("service", "unknown-service"), incident)
        time.sleep(0.5)
        duration_ms = int((time.time() - start) * 1000)
        return ResolutionResult(
            success=True,
            output=f"[STUB] Pod {service} restarted. Heap: 98% → 41%. Uptime reset.",
            verification_result="✓ Service healthy (stub)",
            duration_ms=duration_ms,
            action_type=res_type
        )
    
    elif res_type == "script":
        time.sleep(0.3)
        duration_ms = int((time.time() - start) * 1000)
        return ResolutionResult(
            success=True,
            output=f"[STUB] Script executed: {resolution.get('command', 'unknown')}. Exit code: 0",
            verification_result="✓ Script succeeded (stub)",
            duration_ms=duration_ms,
            action_type=res_type
        )
    
    return ResolutionResult(success=False, output=f"Unknown resolution type: {res_type}", verification_result="N/A", duration_ms=0, action_type=res_type)
