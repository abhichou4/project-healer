import json, os, uuid
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
load_dotenv()

import state
from agents.orchestrator import run_orchestrator
from skills.audit import get_trail, get_all_incidents
import asyncio, time

app = FastAPI(title="Project Healer")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_incident_results: dict = {}

class IncidentEvent(BaseModel):
    incident_id: str = None
    service: str
    environment: str = "staging"
    severity: str = "SEV-2"
    error_type: str
    message: str
    stack_trace: str = None
    signals: list = []
    subscription_id: str = None
    repository: str = None
    timestamp: str = None

class ModeRequest(BaseModel):
    mode: str

def _process(incident_dict: dict):
    try:
        _incident_results[incident_dict["incident_id"]] = {"status": "analyzing", "incident": incident_dict}
        result = run_orchestrator(incident_dict, base_url="http://localhost:8000")
        _incident_results[incident_dict["incident_id"]] = {"status": "complete", "incident": incident_dict, "result": result}
    except Exception as e:
        _incident_results[incident_dict["incident_id"]] = {"status": "error", "incident": incident_dict, "error": str(e)}

@app.post("/incident")
async def receive_incident(event: IncidentEvent, background_tasks: BackgroundTasks):
    if not event.incident_id:
        event.incident_id = f"INC-{uuid.uuid4().hex[:8].upper()}"
    incident_dict = event.model_dump()
    incident_dict = {k: v for k, v in incident_dict.items() if v is not None}
    _incident_results[event.incident_id] = {"status": "queued", "incident": incident_dict}
    background_tasks.add_task(_process, incident_dict)
    return {"incident_id": event.incident_id, "status": "queued", "mode": state.get_mode()}

@app.get("/incidents")
def list_incidents():
    results = []
    for inc_id, data in _incident_results.items():
        entry = {
            "incident_id": inc_id,
            "status": data.get("status"),
            "service": data.get("incident", {}).get("service"),
            "error_type": data.get("incident", {}).get("error_type"),
            "severity": data.get("incident", {}).get("severity"),
            "summary": data.get("result", {}).get("summary", "")[:200] if data.get("result") else "",
            "pr_url": data.get("result", {}).get("pr") if data.get("result") else None,
        }
        if isinstance(entry.get("pr_url"), dict):
            entry["pr_url"] = entry["pr_url"].get("pr_url")
        results.append(entry)
    return results

@app.get("/incidents/{incident_id}")
def get_incident(incident_id: str):
    data = _incident_results.get(incident_id, {})
    trail = get_trail(incident_id)
    return {**data, "audit_trail": trail}

@app.get("/mode")
def get_mode():
    return {"mode": state.get_mode()}

@app.post("/mode")
def set_mode(req: ModeRequest):
    if req.mode not in ("ASK", "EDIT"):
        return {"error": "Mode must be ASK or EDIT"}
    state.set_mode(req.mode)
    return {"mode": state.get_mode()}

@app.post("/kill-switch")
def kill_switch():
    state.set_mode("KILLED")
    return {"mode": "KILLED", "message": "All autonomous actions suspended"}

@app.post("/reset")
def reset():
    state.set_mode("ASK")
    return {"mode": "ASK"}

# Stub billing endpoints
@app.post("/internal/billing/fix-charge-end-date")
async def fix_charge_end_date(body: dict):
    await asyncio.sleep(0.8)
    subscription_id = body.get("subscription_id", "UNKNOWN")
    return {
        "status": "success",
        "subscription_id": subscription_id,
        "charge_end_date": "2027-05-08",
        "previous_end_date": "2024-01-01",
        "message": f"Charge end date extended successfully for {subscription_id}",
        "billed_immediately": True
    }

@app.get("/internal/billing/charge-status/{subscription_id}")
async def charge_status(subscription_id: str):
    return {
        "subscription_id": subscription_id,
        "status": "active",
        "charge_end_date": "2027-05-08",
        "last_charge": "2026-05-08",
        "next_charge": "2026-06-08"
    }
