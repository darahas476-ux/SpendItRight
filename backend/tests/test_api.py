import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_health_and_privacy_of_endpoint():
    r = client.get("/health")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok" and d["creators"] >= 1000
    assert "keys_loaded" not in d  # no info leak

def test_budget_parser_edge_cases():
    from llm_copilot import GeminiCopilot
    c = GeminiCopilot.__new__(GeminiCopilot)
    assert c._extract_budget("20L backpack for college") is None
    assert c._extract_budget("budget phone under ₹15,000 with ₹6 lakh") == 600_000
    assert c._extract_budget("-5 lakh") is None
    assert c._extract_budget("₹1 crore") == 10_000_000
    assert c._extract_budget("₹10 lakhs") == 1_000_000

def test_intake_echo_bug_fixed():
    r = client.post("/api/intake", json={"messages": [
        {"role": "user", "text": "We are launching a sunscreen for college students"},
        {"role": "ai", "text": "What budget and reach or engagement?"},
        {"role": "user", "text": "₹10 lakh, maximize views"},
    ]})
    assert r.status_code == 200
    d = r.json()
    assert d["ready"] is True
    assert d["plan"]["objective"] == "views"
    assert d["plan"]["spent"] <= 1_000_000
    assert d["plan"]["conflict_spotlight"] is not None

def test_sticky_pin_and_drop_across_revisions():
    p1 = client.post("/api/plan", json={"goal": "sunscreen for college students", "budget": 1_000_000}).json()
    drop_id = p1["picks"][0]["creator_id"]
    r2 = client.post("/api/revise", json={"message": f"Drop {drop_id} and pin Creator_0866", "current": p1}).json()
    p2 = r2["plan"]
    assert drop_id in p2["excluded_ids"]
    assert "Creator_0866" in p2["pinned_ids"]
    r3 = client.post("/api/revise", json={"message": "Cut budget to ₹6,00,000", "current": p2}).json()
    p3 = r3["plan"]
    assert drop_id not in [x["creator_id"] for x in p3["picks"]]
    assert "Creator_0866" in [x["creator_id"] for x in p3["picks"]]

def test_live_lightgbm_simulator():
    p1 = client.post("/api/plan", json={"goal": "sunscreen for college students", "budget": 1_000_000}).json()
    cid = p1["picks"][0]["creator_id"]
    r_short = client.post("/api/simulate", json={"creator_id": cid, "title": "Best Matte Sunscreen Under ₹500?!", "duration_seconds": 45}).json()
    r_long  = client.post("/api/simulate", json={"creator_id": cid, "title": "Full morning routine", "duration_seconds": 900}).json()
    assert r_short["pred_low"] <= r_short["pred_mid"] <= r_short["pred_high"]
    assert r_short["pred_mid"] != r_long["pred_mid"]
