import os, time
from collections import defaultdict
from typing import Dict, Any, List
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from optimizer import CampaignEngine
from llm_copilot import GeminiCopilot, fmt_inr

app = FastAPI(title="Spend It Right API")

ALLOWED_ORIGINS = [
    "https://spend-it-right-two.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
extra_origin = os.getenv("ALLOWED_ORIGIN", "").strip()
if extra_origin:
    ALLOWED_ORIGINS.append(extra_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

_hits = defaultdict(list)

@app.middleware("http")
async def security_and_ratelimit(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        _hits[ip] = [t for t in _hits[ip] if now - t < 60]
        if len(_hits[ip]) >= 45:
            return JSONResponse({"detail": "Rate limit exceeded. Try again in a minute."}, status_code=429)
        _hits[ip].append(now)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp

engine = CampaignEngine()
copilot = GeminiCopilot()

class IntakeReq(BaseModel):
    messages: List[Dict[str, str]]

class PlanReq(BaseModel):
    goal: str = Field(..., max_length=600)
    budget: int = Field(1_000_000, ge=0, le=50_000_000)
    objective: str = "views"
    exclude_flagged: bool = False

class ReviseReq(BaseModel):
    message: str = Field(..., max_length=600)
    current: Dict[str, Any]
    history: List[Dict[str, str]] = []

@app.get("/health")
def health():
    return {"status": "ok", "creators": int(len(engine.pool)), "gemini": copilot.enabled}

@app.get("/api/metrics")
def metrics():
    return engine.metrics

@app.post("/api/intake")
def intake(req: IntakeReq):
    decision = copilot.intake_check(req.messages[-8:])
    if not decision["ready"]:
        return {"ready": False, "question": decision["question"], "quick_options": decision["quick_options"]}
    plan = engine.build_plan(decision["goal"][:600], decision["budget"], decision["objective"], decision["exclude_flagged"])
    plan["clarify"] = None
    return {"ready": True, "plan": plan, "note": copilot.brief_note(decision["goal"], plan)}

@app.post("/api/plan")
def create_plan(req: PlanReq):
    return engine.build_plan(req.goal, req.budget, req.objective, req.exclude_flagged)

def _pick_chat_widgets(msg: str) -> List[Dict[str, Any]]:
    low = msg.lower()
    if any(k in low for k in ("trend", "topic", "niche", "rising", "momentum", "growing")): return [{"type": "trend_bars"}]
    if any(k in low for k in ("reach", "view", "range", "sure", "confiden", "interval", "chart", "graph")): return [{"type": "reach_bars"}]
    if any(k in low for k in ("split", "allocat", "share", "breakdown", "spend", "percent")): return [{"type": "budget_split"}]
    return []

@app.post("/api/revise")
def revise_plan(req: ReviseReq):
    cur = req.current
    intent = copilot.parse_revision(
        req.message, int(cur.get("budget", 1_000_000)),
        cur.get("objective", "views"), bool(cur.get("exclude_flagged", False))
    )
    if intent["action"] == "why_not" and intent["why_not"]:
        target = engine.lookup_creator(intent["why_not"], int(cur.get("budget", 1_000_000)), cur.get("goal", ""))
        if target and cur.get("picks"):
            vs = cur["picks"][0]
            reply = f"{target['creator_id']} ({target['category']}): {target['reason']} Pred {target['pred_mid']:,.0f} vs {vs['creator_id']}'s {vs['pred_mid']:,.0f} at {fmt_inr(target['price_inr'])} (simulated)."
            return {"plan": cur, "reply": reply, "comparison": {"target": target, "vs": vs}, "widgets": []}
    if intent["action"] == "chat":
        return {"plan": cur, "reply": copilot.reply_chat(req.message, cur, req.history), "widgets": _pick_chat_widgets(req.message)}
    updated = engine.build_plan(
        cur.get("goal", ""), intent["budget"], intent["objective"],
        intent["exclude_flagged"], intent["exclude_ids"], prev=cur
    )
    widgets = [{
        "type": "budget_diff",
        "before_budget": int(cur.get("budget", 0)), "after_budget": int(updated["budget"]),
        "before_spent": int(cur.get("spent", 0)), "after_spent": int(updated["spent"]),
        "before_mid": float(cur.get("total_mid", 0)), "after_mid": float(updated["total_mid"]),
        "before_eng": float(cur.get("avg_eng_pct", 0)), "after_eng": float(updated["avg_eng_pct"]),
        "before_count": int(len(cur.get("picks", []))), "after_count": int(len(updated["picks"])),
    }]
    return {"plan": updated, "reply": copilot.write_reply(req.message, updated, cur, req.history), "widgets": widgets}