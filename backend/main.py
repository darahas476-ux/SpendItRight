from typing import Dict, Any, List
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from optimizer import CampaignEngine
from llm_copilot import GeminiCopilot

app = FastAPI(title="Spend It Right API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

engine = CampaignEngine()
copilot = GeminiCopilot()

class IntakeReq(BaseModel):
    messages: List[Dict[str, str]]

class PlanReq(BaseModel):
    goal: str
    budget: int = 1_000_000
    objective: str = "views"
    exclude_flagged: bool = False

class ReviseReq(BaseModel):
    message: str
    current: Dict[str, Any]
    history: List[Dict[str, str]] = []   # ← NEW: conversational memory from frontend

@app.get("/health")
def health():
    return {
        "status": "ok",
        "creators": int(len(engine.pool)),
        "gemini": copilot.enabled,
        "keys_loaded": len(copilot.clients),
        "active_key": copilot.active_idx + 1 if copilot.enabled else 0,
        "model": copilot.active_model,
    }

@app.get("/api/metrics")
def metrics():
    return engine.metrics

@app.post("/api/intake")
def intake(req: IntakeReq):
    decision = copilot.intake_check(req.messages)
    if not decision["ready"]:
        return {"ready": False, "question": decision["question"], "quick_options": decision["quick_options"]}
    plan = engine.build_plan(decision["goal"], decision["budget"], decision["objective"], decision["exclude_flagged"])
    plan["clarify"] = None
    # ← NEW: real Gemini strategist opening note (frontend falls back to summary if absent)
    return {"ready": True, "plan": plan, "note": copilot.brief_note(decision["goal"], plan)}

@app.post("/api/plan")
def create_plan(req: PlanReq):
    return engine.build_plan(req.goal, req.budget, req.objective, req.exclude_flagged)

def _pick_chat_widgets(msg: str) -> List[Dict[str, Any]]:
    low = msg.lower()
    out = []
    if any(k in low for k in ("trend", "topic", "niche", "rising", "momentum", "growing")):
        out.append({"type": "trend_bars"})
    if any(k in low for k in ("reach", "view", "range", "sure", "confiden", "interval", "chart", "graph")):
        out.append({"type": "reach_bars"})
    if any(k in low for k in ("split", "allocat", "share", "breakdown", "spend", "percent")):
        out.append({"type": "budget_split"})
    return out[:1]

@app.post("/api/revise")
def revise_plan(req: ReviseReq):
    cur = req.current
    intent = copilot.parse_revision(
        req.message, int(cur.get("budget", 1_000_000)),
        cur.get("objective", "views"), bool(cur.get("exclude_flagged", False))
    )
    if intent["action"] == "why_not" and intent["why_not"]:
        target = engine.lookup_creator(intent["why_not"], int(cur.get("budget", 1_000_000)))
        if target and cur.get("picks"):
            vs = cur["picks"][0]
            reply = f"{target['creator_id']} ({target['category']}): {target['reason']} Pred {target['pred_mid']:,.0f} vs {vs['creator_id']}'s {vs['pred_mid']:,.0f} at ₹{target['price_inr']:,} (simulated)."
            return {"plan": cur, "reply": reply, "comparison": {"target": target, "vs": vs}, "widgets": []}
    if intent["action"] == "chat":
        # ← NEW: pass conversational memory to strategist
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
    # ← NEW: pass both prior plan + history so write_reply can reference what changed
    return {"plan": updated, "reply": copilot.write_reply(req.message, updated, cur, req.history), "widgets": widgets}