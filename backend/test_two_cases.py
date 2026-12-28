import requests

API = "https://spenditright.onrender.com"

cases = [
    ("Case 1 (Sunscreen)", "We are launching a sunscreen for college students and we have ₹10 lakh"),
    ("Case 2 (Fitness)",   "We are launching a high-protein fitness drink for gym goers and we have ₹10 lakh"),
    ("Case 3 (Tech)",      "We are launching a budget 5G smartphone under ₹15000 and we have ₹10 lakh"),
]

results = {}
for name, prompt in cases:
    r = requests.post(f"{API}/api/intake", json={"messages": [{"role": "user", "text": prompt}]}, timeout=45).json()
    p = r["plan"]
    ids = [x["creator_id"] for x in p["picks"]]
    results[name] = set(ids)
    print(f"\n=== {name} ===")
    print(f"Spent: ₹{p['spent']:,} | Mid Views: {p['total_mid']:,.0f} | Eng: {p['avg_eng_pct']}% | Picks ({len(ids)}):")
    for x in p["picks"]:
        print(f"  - {x['creator_id']} | {x['category']} | {x['niche']} | ₹{x['spend_inr']:,}")

print("\nOverlap Sunscreen vs Fitness:", len(results["Case 1 (Sunscreen)"] & results["Case 2 (Fitness)"]), "creators")
print("Overlap Sunscreen vs Tech   :", len(results["Case 1 (Sunscreen)"] & results["Case 3 (Tech)"]), "creators")
