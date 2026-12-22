import os
import httpx

async def explain_diagnosis(diagnosis: dict) -> dict:
    base_url=os.getenv("LLM_BASE_URL","").rstrip("/")
    api_key=os.getenv("LLM_API_KEY","")
    model=os.getenv("LLM_MODEL","")
    if not (base_url and api_key and model):
        return {"enabled":False,"explanation":None,"note":"LLM is not configured; deterministic diagnosis remains available."}
    prompt=("Explain the incident evidence for an SRE operator. Separate observed facts from hypotheses. Do not invent evidence or authorize remediation. Return plain text.\\n\\n"+f"Evidence JSON: {diagnosis}")
    async with httpx.AsyncClient(timeout=15.0) as client:
        response=await client.post(f"{base_url}/chat/completions",headers={"Authorization":f"Bearer {api_key}"},json={"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.1})
        response.raise_for_status(); data=response.json()
    return {"enabled":True,"explanation":data["choices"][0]["message"]["content"],"note":"LLM output is advisory only; it cannot authorize or execute remediation."}
