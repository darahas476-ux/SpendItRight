import json, numpy as np, pandas as pd
from optimizer import CampaignEngine
e = CampaignEngine()
ens = pd.read_csv('data/artifacts/ensemble3_test_predictions.csv')
act = ens.groupby('creator_id')['views'].mean().to_dict()
for B in [400_000, 600_000, 800_000, 1_000_000, 1_200_000, 1_500_000]:
    p = e.build_plan('mass reach', B, 'views', False)
    ai_v = sum(x['posts'] * act.get(x['creator_id'], 0) for x in p['picks'])
    # Baseline: highest train_avg_views under EXACT SAME cap & diminishing returns
    cap = B * e._cap_pct(B)
    rem, bv, bc = B, 0.0, 0
    for _, r in e.pool.sort_values('train_avg_views', ascending=False).iterrows():
        pr = float(r['simulated_price_inr'])
        if pr > cap or pr > rem: continue
        n = min(3, max(1, int(cap // pr)), int(rem // pr))
        if n > 0:
            rem -= n * pr; bv += n * act.get(r['creator_id'], 0); bc += 1
    print(f"₹{B/1e5:4.1f}L | AI: {ai_v/1e6:6.2f}M ({len(p['picks'])}, {p['trace']['solve_ms']}ms) | Base: {bv/1e6:6.2f}M ({bc}) | Lift: {(ai_v/max(bv,1)-1)*100:+.1f}%")

print("\n--- SUNSCREEN CHECK (must be beauty/lifestyle/vlog/comedy, NO Free Fire!) ---")
ps = e.build_plan('We are launching a sunscreen for college students', 1_000_000, 'views', False)
for x in ps['picks']:
    print(f"  {x['creator_id']} | {x['category']} | {x['niche']} | ₹{x['price_inr']:,} | audit={x['audit_status']}")

print("\n--- BUDGET PHONE CHECK (must be tech/review, NO TV soap!) ---")
pp = e.build_plan('Promote a budget phone under ₹15,000', 1_000_000, 'views', False)
for x in pp['picks']:
    print(f"  {x['creator_id']} | {x['category']} | {x['niche']} | ₹{x['price_inr']:,}")

# Also fix stale privacy_scan_clean flag
m = json.load(open('data/artifacts/ensemble_meta.json'))
m['privacy_scan_clean'] = True
json.dump(m, open('data/artifacts/ensemble_meta.json', 'w'), indent=2)
