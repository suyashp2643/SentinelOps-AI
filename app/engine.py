from collections import defaultdict

RUNBOOKS = [
 { "id":"RB-DB-001", "title":"Database connection saturation", "keywords":["database","connection","pool","timeout","postgres"], "steps":["Check database availability and connection saturation.","Inspect recent deployment and connection-pool changes.","Recycle only the affected test worker after approval.","Verify connection success rate and API latency."], "action":"restart_test_worker" },
 { "id":"RB-API-002", "title":"API elevated 5xx responses", "keywords":["api","http 500","5xx","gateway","upstream","error"], "steps":["Check upstream dependency health and recent release changes.","Compare error rate by route and deployment version.","Use the approved deployment workflow if a release regression is confirmed.","Verify 5xx rate and latency return to baseline."], "action":"recycle_test_service" },
 { "id":"RB-CERT-003", "title":"Certificate expiry or TLS handshake errors", "keywords":["certificate","tls","ssl","handshake","expiry"], "steps":["Inspect certificate subject, issuer, chain and expiry metadata.","Confirm the replacement certificate is issued and approved.","Deploy through the certificate-management workflow.","Verify the TLS handshake from a synthetic client."], "action":"refresh_test_certificate" },
 { "id":"RB-CPU-004", "title":"Sustained CPU saturation", "keywords":["cpu","load","latency","saturation","throttle"], "steps":["Identify the process and correlate CPU with request volume.","Inspect recent configuration or deployment changes.","Scale or restart only through an approved operational change.","Verify CPU and latency after the action."], "action":"restart_test_worker" }
]
ALLOWED_ACTIONS = {"restart_test_worker","recycle_test_service","refresh_test_certificate"}

def correlate(events, window_seconds=300):
    buckets = defaultdict(list)
    for event in events: buckets[(event["service"], event["correlation_key"])].append(event)
    groups = []
    for items in buckets.values():
        items.sort(key=lambda x: x["occurred_at"]); current = []
        for item in items:
            if current and (item["occurred_at"]-current[-1]["occurred_at"]).total_seconds() > window_seconds:
                groups.append(current); current=[]
            current.append(item)
        if current: groups.append(current)
    return groups

def retrieve_runbook(text):
    terms = set(text.lower().replace("/"," ").replace("-"," ").split())
    ranked=[]
    for book in RUNBOOKS:
        score=len(terms & set(book["keywords"])) / max(1,len(book["keywords"]))
        ranked.append((score,book))
    score,book=max(ranked,key=lambda x:x[0])
    return {"runbook":book,"score":round(score,3)} if score > 0 else {"runbook":None,"score":0.0}

def diagnose(events):
    text=" ".join(f'{e["service"]} {e["event_type"]} {e["message"]}' for e in events)
    match=retrieve_runbook(text)
    return {"event_count":len(events),"critical_event_count":sum(e["severity"]=="critical" for e in events),"hypothesis":"Related symptoms detected; validate the matching runbook and dependency health." if match["runbook"] else "Insufficient runbook evidence; continue manual investigation.","runbook_id":match["runbook"]["id"] if match["runbook"] else None,"runbook_title":match["runbook"]["title"] if match["runbook"] else None,"runbook_steps":match["runbook"]["steps"] if match["runbook"] else [],"recommended_action":match["runbook"]["action"] if match["runbook"] else None,"retrieval_score":match["score"],"evidence_event_ids":[e["id"] for e in events]}
