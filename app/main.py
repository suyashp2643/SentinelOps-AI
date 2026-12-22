from datetime import datetime, timezone, timedelta
from secrets import token_urlsafe
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST
from .domain import EventIn, ApprovalRequest, ExecuteRequest, VerifyRequest, IncidentStatus
from .engine import correlate, diagnose, ALLOWED_ACTIONS
from .ai_assist import explain_diagnosis

app=FastAPI(title="OpsTrace",version="0.1.0",description="Evidence-based incident correlation and approval-controlled recovery demo")
EVENTS=[]; INCIDENTS={}; APPROVALS={}; NEXT_EVENT_ID=1; NEXT_INCIDENT_ID=1
EVENTS_INGESTED=Counter("opstrace_events_ingested_total","Number of events ingested",["service","severity"])
INCIDENTS_OPEN=Gauge("opstrace_open_incidents","Current open incidents")
REMEDIATIONS=Counter("opstrace_remediations_total","Remediation attempts",["action","result"])

@app.get("/health")
def health(): return {"status":"ok","service":"opstrace"}

@app.post("/events",status_code=202)
def ingest_event(payload: EventIn):
    global NEXT_EVENT_ID,NEXT_INCIDENT_ID
    event={"id":NEXT_EVENT_ID,**payload.model_dump(exclude={"occurred_at"}),"occurred_at":payload.timestamp()}; NEXT_EVENT_ID+=1; EVENTS.append(event)
    EVENTS_INGESTED.labels(service=event["service"],severity=event["severity"].value).inc()
    for group in correlate(EVENTS):
        ids={e["id"] for e in group}; existing=next((inc for inc in INCIDENTS.values() if ids & set(inc["event_ids"])),None)
        if existing: existing["event_ids"]=sorted(set(existing["event_ids"])|ids); existing["updated_at"]=datetime.now(timezone.utc)
        else:
            iid=NEXT_INCIDENT_ID; NEXT_INCIDENT_ID+=1
            INCIDENTS[iid]={"id":iid,"service":group[0]["service"],"correlation_key":group[0]["correlation_key"],"event_ids":sorted(ids),"status":IncidentStatus.open.value,"created_at":datetime.now(timezone.utc),"updated_at":datetime.now(timezone.utc),"timeline":[{"type":"incident.opened","at":datetime.now(timezone.utc).isoformat()}],"remediation":None}
    INCIDENTS_OPEN.set(sum(x["status"] in {"open","investigating"} for x in INCIDENTS.values()))
    return {"event_id":event["id"],"accepted":True}

@app.get("/events")
def list_events(limit:int=100):
    if limit<1 or limit>500: raise HTTPException(400,"limit must be between 1 and 500")
    return EVENTS[-limit:]

@app.get("/incidents")
def list_incidents(): return list(INCIDENTS.values())

@app.get("/incidents/{incident_id}")
def get_incident(incident_id:int):
    item=INCIDENTS.get(incident_id)
    if not item: raise HTTPException(404,"Incident not found")
    return item

@app.get("/incidents/{incident_id}/diagnosis")
def incident_diagnosis(incident_id:int):
    item=get_incident(incident_id); ev=[e for e in EVENTS if e["id"] in item["event_ids"]]
    return {"incident_id":incident_id,**diagnose(ev)}

@app.get("/incidents/{incident_id}/diagnosis/ai")
async def ai_incident_explanation(incident_id:int):
    item=get_incident(incident_id); ev=[e for e in EVENTS if e["id"] in item["event_ids"]]; baseline=diagnose(ev)
    return {"incident_id":incident_id,"baseline":baseline,"ai_assistance":await explain_diagnosis(baseline)}

@app.post("/incidents/{incident_id}/remediation/approve")
def approve_remediation(incident_id:int,payload:ApprovalRequest):
    item=get_incident(incident_id); result=diagnose([e for e in EVENTS if e["id"] in item["event_ids"]])
    if payload.action not in ALLOWED_ACTIONS: raise HTTPException(400,"Action is not in the remediation allow-list")
    if payload.action!=result["recommended_action"]: raise HTTPException(409,"Requested action does not match the evidence-backed recommendation")
    token=token_urlsafe(24); APPROVALS[token]={"incident_id":incident_id,"action":payload.action,"operator":payload.operator,"expires_at":datetime.now(timezone.utc)+timedelta(minutes=10),"used":False}
    item["timeline"].append({"type":"remediation.approved","action":payload.action,"operator":payload.operator,"at":datetime.now(timezone.utc).isoformat()})
    return {"approval_token":token,"expires_in_seconds":600,"action":payload.action}

@app.post("/incidents/{incident_id}/remediation/execute")
def execute_remediation(incident_id:int,payload:ExecuteRequest):
    item=get_incident(incident_id); approval=APPROVALS.get(payload.approval_token)
    if not approval or approval["incident_id"]!=incident_id: raise HTTPException(403,"Valid approval token required")
    if approval["used"]: raise HTTPException(409,"Approval token has already been used")
    if approval["expires_at"]<datetime.now(timezone.utc): raise HTTPException(403,"Approval token expired")
    if approval["operator"]!=payload.operator: raise HTTPException(403,"Approval operator mismatch")
    approval["used"]=True; item["status"]=IncidentStatus.mitigated.value
    item["remediation"]={"action":approval["action"],"operator":payload.operator,"result":"simulated_success","executed_at":datetime.now(timezone.utc).isoformat()}
    item["timeline"].append({"type":"remediation.executed",**item["remediation"]})
    REMEDIATIONS.labels(action=approval["action"],result="simulated_success").inc()
    INCIDENTS_OPEN.set(sum(x["status"] in {"open","investigating"} for x in INCIDENTS.values()))
    return {"incident_id":incident_id,"action":approval["action"],"result":"simulated_success","requires_verification":True}

@app.post("/incidents/{incident_id}/verify")
def verify_recovery(incident_id:int,payload:VerifyRequest):
    item=get_incident(incident_id)
    if not item.get("remediation"): raise HTTPException(409,"No remediation has been executed")
    item["timeline"].append({"type":"health.verification","healthy":payload.healthy,"note":payload.observed_note,"at":datetime.now(timezone.utc).isoformat()})
    item["status"]=IncidentStatus.resolved.value if payload.healthy else IncidentStatus.investigating.value
    INCIDENTS_OPEN.set(sum(x["status"] in {"open","investigating"} for x in INCIDENTS.values()))
    return {"incident_id":incident_id,"status":item["status"],"healthy":payload.healthy}

@app.get("/metrics")
def metrics(): return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)

@app.post("/demo/reset")
def reset_demo():
    global NEXT_EVENT_ID,NEXT_INCIDENT_ID
    EVENTS.clear(); INCIDENTS.clear(); APPROVALS.clear(); NEXT_EVENT_ID=1; NEXT_INCIDENT_ID=1; INCIDENTS_OPEN.set(0)
    return {"reset":True}
