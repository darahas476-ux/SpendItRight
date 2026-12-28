from pathlib import Path
p = Path("main.py")
s = p.read_text(encoding="utf-8")
if "LivePostSimulator" not in s:
    s = s.replace("from llm_copilot import GeminiCopilot, fmt_inr",
                  "from llm_copilot import GeminiCopilot, fmt_inr\nfrom simulator import LivePostSimulator")
    s = s.replace("copilot = GeminiCopilot()", "copilot = GeminiCopilot()\nsimulator = LivePostSimulator()")
    s += '''
class SimReq(BaseModel):
    creator_id: str = Field(..., max_length=32)
    title: str = Field(..., min_length=3, max_length=200)
    duration_seconds: int = Field(300, ge=5, le=7200)
    publish_hour: int = Field(18, ge=0, le=23)

@app.post("/api/simulate")
def simulate_post(req: SimReq):
    res = simulator.predict(req.creator_id, req.title, req.duration_seconds, req.publish_hour)
    if not res:
        return JSONResponse({"detail": "Simulator unavailable for this creator."}, status_code=404)
    return res
'''
    p.write_text(s, encoding="utf-8")
    print("Added /api/simulate to main.py!")
