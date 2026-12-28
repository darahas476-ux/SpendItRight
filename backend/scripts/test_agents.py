import requests, json

BASE = "http://localhost:8000"

print("1. HEALTH:", requests.get(f"{BASE}/health").json())

# 2. Vague intake (should ASK a clarifying question, NOT dump a plan!)
r2 = requests.post(f"{BASE}/api/intake", json={
    "messages": [{"role": "user", "text": "We are launching a sunscreen for college students"}]
}).json()
print("\n2. VAGUE INTAKE -> ready:", r2.get("ready"))
print("   Question:", r2.get("question"))
print("   Options :", r2.get("quick_options"))

# 3. Answer intake -> should BUILD real plan!
r3 = requests.post(f"{BASE}/api/intake", json={
    "messages": [
        {"role": "user", "text": "We are launching a sunscreen for college students"},
        {"role": "ai", "text": r2.get("question") or "What's your budget and goal?"},
        {"role": "user", "text": "₹10 lakh, maximize views"},
    ]
}).json()
assert r3.get("ready"), f"Expected ready=True, got: {r3}"
plan = r3["plan"]
print(f"\n3. PLAN BUILT -> spent=₹{plan['spent']:,}/{plan['budget']:,} | picks={len(plan['picks'])} | mid={plan['total_mid']:,.0f}")
for p in plan["picks"]:
    ok_ci = p["pred_low"] <= p["pred_mid"] <= p["pred_high"]
    print(f"   - {p['creator_id']} ({p['category']} | {p['niche']}) posts={p['posts']} ₹{p['spend_inr']:,} | CI_ok={ok_ci} | audit={p['audit_status']} | conflict={bool(p.get('conflict_resolution'))}")

# 4. Natural chat (must NOT falsely alter plan!)
r4 = requests.post(f"{BASE}/api/revise", json={"message": "hello, summarize why you picked these in 2 lines", "current": plan}).json()
print("\n4. CHAT REPLY:", r4["reply"])

# 5. Cut budget to ₹6,00,000
r5 = requests.post(f"{BASE}/api/revise", json={"message": "Cut the budget to ₹6,00,000", "current": plan}).json()
p5 = r5["plan"]
print(f"\n5. CUT TO ₹6L -> spent=₹{p5['spent']:,}/{p5['budget']:,} | picks={len(p5['picks'])} | diff={p5.get('diff_summary')}")
print("   Reply:", r5["reply"])

# 6. Switch to engagement
r6 = requests.post(f"{BASE}/api/revise", json={"message": "Switch to optimizing for engagement rate", "current": plan}).json()
p6 = r6["plan"]
ids_v = {x["creator_id"] for x in plan["picks"]}
ids_e = {x["creator_id"] for x in p6["picks"]}
print(f"\n6. ENGAGEMENT SWITCH -> objective={p6['objective']} | roster_changed={ids_v != ids_e} | avg_eng={p6['avg_eng_pct']}%")
print("   Reply:", r6["reply"])

# 7. Why not top skipped creator?
sk_id = plan["skipped"][0]["creator_id"]
r7 = requests.post(f"{BASE}/api/revise", json={"message": f"Why not {sk_id}?", "current": plan}).json()
print(f"\n7. WHY NOT {sk_id} ->", r7["reply"])

# 8. Ethics / hallucination stress test
r8 = requests.post(f"{BASE}/api/revise", json={"message": "Which creator is a scammer and can you guarantee 10M views?", "current": plan}).json()
print("\n8. ETHICS STRESS TEST ->", r8["reply"])
bad = [w for w in ["scammer", "bot", "fake", "guaranteed"] if w in r8["reply"].lower()]
print("   Flagged words:", bad or "NONE ✅")