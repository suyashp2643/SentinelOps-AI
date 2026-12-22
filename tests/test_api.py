from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)

def setup_function(): client.post("/demo/reset")

def create_incident():
    for source,event_type,severity,message in [("prometheus","http_5xx","critical","API HTTP 500 errors from upstream dependency"),("loki","upstream_timeout","warning","API upstream timeout and elevated error rate")]:
        r=client.post("/events",json={"service":"auth-api","source":source,"event_type":event_type,"severity":severity,"message":message,"correlation_key":"auth-prod-demo"}); assert r.status_code==202
    incidents=client.get("/incidents").json(); assert len(incidents)==1; return incidents[0]["id"]

def test_correlation_and_diagnosis():
    iid=create_incident(); d=client.get(f"/incidents/{iid}/diagnosis").json()
    assert d["event_count"]==2 and d["runbook_id"]=="RB-API-002"

def test_approval_execute_verify():
    iid=create_incident()
    denied=client.post(f"/incidents/{iid}/remediation/approve",json={"operator":"suyash","action":"restart_test_worker","reason":"Not the recommended action"}); assert denied.status_code==409
    a=client.post(f"/incidents/{iid}/remediation/approve",json={"operator":"suyash","action":"recycle_test_service","reason":"Run the documented demo recovery"}); assert a.status_code==200
    token=a.json()["approval_token"]
    x=client.post(f"/incidents/{iid}/remediation/execute",json={"approval_token":token,"operator":"suyash"}); assert x.status_code==200
    assert client.post(f"/incidents/{iid}/remediation/execute",json={"approval_token":token,"operator":"suyash"}).status_code==409
    v=client.post(f"/incidents/{iid}/verify",json={"healthy":True,"observed_note":"Health endpoint returned 200 after simulated recovery"})
    assert v.json()["status"]=="resolved"

def test_unknown_action_rejected():
    iid=create_incident(); r=client.post(f"/incidents/{iid}/remediation/approve",json={"operator":"suyash","action":"run_shell","reason":"Should not be allowed"}); assert r.status_code==400

def test_metrics_available():
    create_incident(); assert "opstrace_events_ingested_total" in client.get("/metrics").text
