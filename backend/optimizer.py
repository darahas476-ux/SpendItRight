import os, re, json, time
import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
ART_DIR = os.path.join(DATA_DIR, "artifacts")
SLOT_MULTS = [1.00, 0.88, 0.78]

def _fmt_inr(n):
    s = str(int(round(abs(float(n)))))
    if len(s) > 3:
        last3, rest = s[-3:], s[:-3]
        groups = []
        while rest:
            groups.append(rest[-2:]); rest = rest[:-2]
        s = ",".join(reversed(groups)) + "," + last3
    return ("-₹" if float(n) < 0 else "₹") + s

def _fmt_num(n): return f"{n/1e6:.2f}M" if n >= 1e6 else (f"{n/1e3:.0f}K" if n >= 1e3 else f"{round(n)}")

PERSONAL_TOKENS = {
    "piyush", "gaurav", "mashura", "suhana", "taarak", "modi", "rahul", "gandhi", "salman",
    "shahrukh", "virat", "dhoni", "rohit", "kapil", "nibhaana", "saathiya", "saath",
    "anupama", "rishta", "yeh", "tmkoc", "jethalal", "carryminati", "bhuvan", "sourav",
    "joshi", "triggered", "fukra", "elvish", "mc", "stan", "sidhu", "moosewala", "khesari"
}
def _clean_niche(raw_niche: str, cat: str) -> str:
    if not isinstance(raw_niche, str) or not raw_niche.strip():
        return cat.lower()
    parts = []
    for chunk in raw_niche.split("/"):
        words = [w for w in re.findall(r"[a-z]+", chunk.lower()) if w not in PERSONAL_TOKENS and len(w) > 2]
        if words: parts.append(" ".join(words))
    seen, clean = set(), []
    for p in parts:
        if p not in seen: seen.add(p); clean.append(p)
    return " / ".join(clean[:3]) if clean else cat.lower()

def _smooth_sim_price(train_med_views: float) -> int:
    if pd.isna(train_med_views) or train_med_views <= 0: return 12000
    raw = 1200.0 + (float(train_med_views) ** 0.81) * 1.48
    return int(round(max(12000.0, raw), -2))

VERTICALS = [
    ("beauty_skincare", ("sunscreen","skincare","skin","beauty","makeup","spf","serum","cream","hair","shampoo","perfume","cosmetic","glow"),
     {"howto & style", "people & blogs"}, {"gaming","news & politics","autos & vehicles","pets & animals","sports","science & technology"},
     ("skin","skincare","sunscreen","beauty","makeup","glow","hair","routine","grwm","fashion","college","haul","vlog","lifestyle","outfit","summer"),
     ("free fire","garena","bgmi","pubg","minecraft","modi","politics","news","trailer","teaser","iphone","unboxing","cricket","recipe","cooking","biryani","kitchen","wedding","marriage","birthday")),
    ("fitness_health", ("fitness","gym","workout","protein","diet","health","yoga","supplement","weight","exercise","athlete","running"),
     {"sports", "howto & style", "people & blogs", "education"}, {"news & politics","autos & vehicles","pets & animals","film & animation","music"},
     ("fitness","gym","workout","protein","diet","health","yoga","food","recipe","eat","morning","routine","cricket","football","sport"),
     ("free fire","garena","bgmi","trailer","teaser","modi","politics","news","serial","iphone","wedding")),
    ("tech_gadgets", ("phone","smartphone","headphone","earbuds","audio","laptop","tech","gadget","camera","watch","electronics","5g"),
     {"science & technology", "education"}, {"news & politics","pets & animals","film & animation","music"},
     ("tech","unbox","unboxing","iphone","samsung","phone","smartphone","laptop","earbud","audio","gadget","review","camera"),
     ("trailer","teaser","serial","modi","politics","news","recipe","cooking","wedding","haryanvi","bhojpuri")),
    ("food_snack", ("snack","food","drink","beverage","coffee","tea","chocolate","meal","kitchen","cooking","hostel"),
     {"howto & style", "people & blogs", "comedy"}, {"news & politics","autos & vehicles","pets & animals","science & technology","gaming"},
     ("food","recipe","cook","cooking","street","biryani","snack","eat","eating","kitchen","hostel","college","vlog","challenge"),
     ("free fire","garena","bgmi","trailer","teaser","modi","politics","news","iphone","unboxing")),
    ("fashion_youth", ("fashion","apparel","clothing","shoes","sneaker","backpack","bag","college","student","hostel","wear","style"),
     {"howto & style", "people & blogs", "comedy"}, {"news & politics","autos & vehicles","pets & animals","science & technology","gaming"},
     ("fashion","haul","outfit","style","college","student","hostel","vlog","routine","lifestyle","beauty","shopping"),
     ("free fire","garena","bgmi","trailer","teaser","modi","politics","news","iphone","unboxing")),
    ("finance_edtech", ("finance","invest","stock","bank","upi","credit","loan","course","coding","study","exam","career","edtech"),
     {"education", "science & technology", "people & blogs"}, {"gaming","pets & animals","music","film & animation"},
     ("finance","money","invest","stock","study","exam","upsc","jee","neet","career","job","coding","course","tutorial","guide","tips"),
     ("free fire","garena","trailer","teaser","serial","comedy","prank","wedding","haryanvi")),
    ("gaming", ("game","gaming","bgmi","free fire","minecraft","valorant","esports","console","keyboard"),
     {"gaming", "science & technology"}, {"news & politics","pets & animals","howto & style"},
     ("gaming","bgmi","pubg","free fire","minecraft","gta","valorant","gameplay","stream","esports","setup"),
     ("serial","wedding","recipe","cooking","modi","politics")),
    ("travel_auto", ("travel","trip","luggage","hotel","flight","bike","car","scooter","ev","suv","helmet"),
     {"travel & events", "autos & vehicles", "people & blogs"}, {"news & politics","pets & animals","gaming"},
     ("travel","trip","tour","vlog","bike","car","suv","ride","motovlog","hotel","ladakh","goa","manali"),
     ("free fire","garena","serial","exam","upsc","trailer")),
]

class CampaignEngine:
    def __init__(self):
        self.creators = pd.read_csv(os.path.join(DATA_DIR, "final_creators.csv"))
        ens = pd.read_csv(os.path.join(ART_DIR, "ensemble3_test_predictions.csv"))
        eng = pd.read_csv(os.path.join(ART_DIR, "creator_engagement_preds.csv"))
        aud = pd.read_csv(os.path.join(ART_DIR, "campaign_auditor_stats.csv"))
        niche = pd.read_csv(os.path.join(ART_DIR, "creator_micro_niches.csv"))
        self.shap = json.load(open(os.path.join(ART_DIR, "creator_shap_drivers.json")))
        self.trend_cat = json.load(open(os.path.join(ART_DIR, "trend_scout_forecast.json")))
        self.metrics = json.load(open(os.path.join(ART_DIR, "upgrade_metrics.json")))
        topics_path = os.path.join(ART_DIR, "creator_topics.json")
        self.topics = json.load(open(topics_path, encoding="utf-8")) if os.path.exists(topics_path) else {}

        pred_agg = ens.groupby("creator_id").agg(
            pred_low=("pred3_low", lambda s: float(np.expm1(np.clip(s.mean(), 0, 22)))),
            pred_mid=("pred_log_blend3", lambda s: float(np.expm1(np.clip(s.mean(), 0, 22)))),
            pred_high=("pred3_high", lambda s: float(np.expm1(np.clip(s.mean(), 0, 22)))),
            baseline_views=("prev_log_views_mean5", lambda s: float(np.expm1(np.clip(s.mean(), 0, 22)))),
            category=("category_name", lambda s: s.mode().iloc[0]),
            n_test=("post_id", "count"),
        ).reset_index()

        df = (pred_agg
              .merge(self.creators[["creator_id", "train_median_views", "train_avg_views", "train_posts"]], on="creator_id", how="inner")
              .merge(eng[["creator_id", "pred_eng_pct"]], on="creator_id", how="left")
              .merge(aud[["creator_id", "audit_status", "audit_note", "risk_score"]], on="creator_id", how="left")
              .merge(niche[["creator_id", "niche_name", "niche_momentum", "niche_label"]], on="creator_id", how="left"))

        df["simulated_price_inr"] = df["train_median_views"].apply(_smooth_sim_price)
        df["audit_status"] = df["audit_status"].fillna("normal")
        df["audit_note"] = df["audit_note"].fillna("Engagement ratios within typical peer range.")
        df["risk_score"] = df["risk_score"].fillna(0.5)
        df["pred_eng_pct"] = df["pred_eng_pct"].fillna(df["pred_eng_pct"].median())
        df["raw_niche"] = df["niche_name"].fillna(df["category"].str.lower())
        df["niche_name"] = [_clean_niche(n, c) for n, c in zip(df["raw_niche"], df["category"])]
        df["topic_words"] = df["creator_id"].map(lambda c: self.topics.get(c, ""))
        df["cat_trend"] = df["category"].map(lambda c: float(self.trend_cat.get(c, {}).get("growth_score", 0.0)))
        df["trend_score"] = (0.5 * df["niche_momentum"].fillna(0.0) + 0.5 * df["cat_trend"]).round(4)
        df["trend_label"] = df["trend_score"].map(lambda x: "rising" if x > 0.04 else ("declining" if x < -0.04 else "steady"))
        df["search_blob"] = (df["category"] + " " + df["raw_niche"] + " " + df["topic_words"]).str.lower()
        self.pool = df.reset_index(drop=True)
        self.min_price = int(self.pool["simulated_price_inr"].min())

    def _relevance_and_mask(self, goal: str, brand_profile: dict = None):
        low = goal.lower()
        goal_toks = [t for t in re.findall(r"[a-z]{3,}", low) if t not in {
            "the","and","for","with","have","lakh","lakhs","crore","launch","launching","brand",
            "plan","budget","under","make","want","drive","maximize","views","reach","engagement","we","are"
        }]
        matched = [v for v in VERTICALS if any(k in low for k in v[1])]
        if matched:
            pref_cats = set().union(*(v[2] for v in matched))
            avoid_cats = set().union(*(v[3] for v in matched)) - pref_cats
            pos_kw = set().union(*(v[4] for v in matched)) | set(goal_toks)
            neg_kw = set().union(*(v[5] for v in matched)) - pos_kw
        elif brand_profile:
            pref_cats = set(brand_profile.get("preferred_categories") or [])
            avoid_cats = set(brand_profile.get("avoid_categories") or []) - pref_cats
            pos_kw = set(brand_profile.get("positive_keywords") or []) | set(goal_toks)
            neg_kw = set(brand_profile.get("negative_keywords") or []) - pos_kw
        else:
            pref_cats, avoid_cats, pos_kw, neg_kw = set(), set(), set(goal_toks), set()

        has_rules = bool(matched or brand_profile)
        is_beauty = any(v[0] == "beauty_skincare" for v in matched)
        rel = np.ones(len(self.pool), dtype=float)
        eligible = np.ones(len(self.pool), dtype=bool)
        for i, row in self.pool.iterrows():
            cat = row["category"].lower()
            blob = row["search_blob"]
            if has_rules:
                if cat in avoid_cats or any(nk in blob for nk in neg_kw):
                    eligible[i] = False; rel[i] = 0.20; continue
                score = 2.6 if (is_beauty and cat == "howto & style") else (1.55 if cat in pref_cats else 0.70)
                hits = sum(1 for kw in pos_kw if kw in blob)
                score *= (1.0 + min(4.0, 0.85 * hits))
                rel[i] = score
            else:
                hits = sum(1 for kw in pos_kw if kw in blob)
                rel[i] = 1.0 + min(4.0, 0.90 * hits)
        if eligible.sum() < 8:
            eligible[:] = True
        return rel, eligible

    def _cap_pct(self, budget: int) -> float:
        return 0.28 if budget >= 800_000 else 0.45

    def _skip_reason(self, r, budget: int, brand_ok: bool = True):
        if not brand_ok:
            return "Off-topic niche for this campaign brief."
        cap_pct = self._cap_pct(budget)
        cap_inr = budget * cap_pct
        if float(r["simulated_price_inr"]) > cap_inr:
            return f"Exceeds the {int(cap_pct*100)}% per-creator diversification cap ({_fmt_inr(r['simulated_price_inr'])} > {_fmt_inr(cap_inr)} max on a {_fmt_inr(budget)} budget) — held back to avoid over-concentrating spend."
        if r["audit_status"] == "review_recommended":
            return "Flagged for manual review — deprioritized under conservative 0.85× trust weighting."
        return "Lower brand-fit or predicted efficiency per rupee than selected roster."

    def _memo(self, r, posts: int, pinned: bool = False):
        pct_vs = ((r["pred_mid"] / max(r["baseline_views"], 1)) - 1) * 100
        drivers = self.shap.get(r["creator_id"], [])
        top_txt = f" Top LightGBM SHAP adjustment: {drivers[0]['factor']} ({drivers[0]['impact_log']:+.2f} log)." if drivers else ""
        pin_txt = "Pinned by manager. " if pinned else ""
        fit_note = "Direct category & topic fit for this brief." if r["category"].lower() in ("howto & style", "science & technology", "sports", "education") else "Backed for campus/youth demographic reach and cost efficiency."
        if r["audit_status"] == "review_recommended":
            return f"{pin_txt}Capped at 1 cautious test post. {fit_note} Forecast sits {pct_vs:+.0f}% vs recent baseline with prior variance worth checking.{top_txt}"
        return f"{pin_txt}Back for {posts} post{'s' if posts > 1 else ''}. {fit_note} Forecast sits {pct_vs:+.0f}% vs recent baseline in a {r['trend_label']} niche ({r['pred_eng_pct']:.1f}% est. like rate).{top_txt}"

    def build_plan(self, goal: str, budget: int, objective: str = "views", exclude_flagged: bool = False,
                   exclude_ids=None, pinned_ids=None, brand_profile: dict = None, prev: dict = None):
        budget = max(0, int(budget))
        exclude_set = {c.replace("creator_", "Creator_") for c in (exclude_ids or [])}
        pinned_set  = {c.replace("creator_", "Creator_") for c in (pinned_ids or [])} - exclude_set
        cap_pct = self._cap_pct(budget)
        cap_inr = budget * cap_pct
        rel, brand_ok = self._relevance_and_mask(goal, brand_profile)

        df = self.pool.copy()
        df["rel"] = rel
        df["brand_ok"] = brand_ok
        metric = np.where(objective == "engagement", df["pred_mid"] * (df["pred_eng_pct"] / 100.0), df["pred_mid"])
        trust = np.where(df["audit_status"] == "review_recommended", 0.85, 1.00)
        df["unit_score"] = metric * df["rel"] * (1.0 + 0.15 * df["trend_score"].clip(-0.5, 0.5)) * trust
        df["eff"] = df["unit_score"] / df["simulated_price_inr"].clip(lower=1.0)

        t0 = time.perf_counter()
        cand = df[df["brand_ok"] & (~df["creator_id"].isin(exclude_set))].copy()
        if exclude_flagged:
            cand = cand[(cand["audit_status"] != "review_recommended") | (cand["creator_id"].isin(pinned_set))]
        cand = cand[(cand["simulated_price_inr"] <= budget) & ((cand["simulated_price_inr"] <= cap_inr) | (cand["creator_id"].isin(pinned_set)))].copy()
        top_non_pinned = cand[~cand["creator_id"].isin(pinned_set)].sort_values("eff", ascending=False).head(60)
        pinned_df = df[df["creator_id"].isin(pinned_set) & (df["simulated_price_inr"] <= budget)]
        cand = pd.concat([pinned_df, top_non_pinned]).drop_duplicates("creator_id")

        slots = []
        idx_to_slot_indices = {}
        for idx, r in cand.iterrows():
            price = float(r["simulated_price_inr"])
            is_pin = r["creator_id"] in pinned_set
            eff_cap = max(cap_inr, price) if is_pin else cap_inr
            max_p = 1 if r["audit_status"] == "review_recommended" else min(3, max(1, int(eff_cap // price)))
            for k in range(max_p):
                s_idx = len(slots)
                slots.append((idx, k, price, float(r["unit_score"]) * SLOT_MULTS[k]))
                idx_to_slot_indices.setdefault(idx, []).append(s_idx)

        alloc = {}
        if slots:
            n_vars = len(slots)
            c = np.array([-s[3] for s in slots], dtype=float)
            costs = np.array([s[2] for s in slots], dtype=float)
            rows_A = [costs]
            lbs = [0.0]
            ubs = [float(budget)]

            pin_idxs = [idx for idx, r in cand.iterrows() if r["creator_id"] in pinned_set]
            pin_cost = sum(float(cand.loc[i, "simulated_price_inr"]) for i in pin_idxs)
            if pin_idxs and pin_cost <= budget:
                for p_idx in pin_idxs:
                    row = np.zeros(n_vars, dtype=float)
                    for s_i in idx_to_slot_indices.get(p_idx, []):
                        row[s_i] = 1.0
                    if row.sum() > 0:
                        rows_A.append(row); lbs.append(1.0); ubs.append(float(row.sum()))

            res = milp(c=c, integrality=np.ones(n_vars), bounds=Bounds(0, 1),
                       constraints=LinearConstraint(np.vstack(rows_A), lb=lbs, ub=ubs),
                       options={"time_limit": 5.0})
            if res.x is not None:
                for val, (idx, _, _, _) in zip(res.x, slots):
                    if val > 0.5: alloc[idx] = alloc.get(idx, 0) + 1
            if not alloc:
                rem = float(budget)
                ordered = sorted(slots, key=lambda s: (0 if df.loc[s[0], "creator_id"] in pinned_set else 1, -(s[3] / max(s[2], 1.0))))
                for idx, _, price, _ in ordered:
                    if price <= rem:
                        alloc[idx] = alloc.get(idx, 0) + 1; rem -= price
        solve_ms = round((time.perf_counter() - t0) * 1000, 1)

        prev_map = {p["creator_id"]: p["spend_inr"] for p in (prev or {}).get("picks", [])}
        picks = []
        for idx, n_posts in sorted(alloc.items(), key=lambda kv: -kv[1] * float(df.loc[kv[0], "simulated_price_inr"])):
            r = df.loc[idx]
            is_pin = r["creator_id"] in pinned_set
            mult = sum(SLOT_MULTS[:n_posts])
            spend = int(n_posts * r["simulated_price_inr"])
            old_sp = prev_map.get(r["creator_id"])
            diff = ("added" if old_sp is None else ("reduced" if spend < old_sp else "kept")) if prev else None
            conflict = None
            if r["audit_status"] == "review_recommended" and r["trend_score"] > 0.02:
                conflict = (f"Trend Scout sees {r['trend_score']*100:+.1f}% momentum, while Campaign Auditor flagged "
                            f"prior spikes ({r['audit_note']}). Settled by capping to 1 test post (0.85× trust discount).")
            picks.append({
                "creator_id": r["creator_id"], "category": r["category"], "niche": r["niche_name"],
                "posts": int(n_posts), "max_posts": 1 if r["audit_status"] == "review_recommended" else 3,
                "price_inr": int(r["simulated_price_inr"]), "spend_inr": spend,
                "pred_low": float(r["pred_low"] * mult), "pred_mid": float(r["pred_mid"] * mult),
                "pred_high": float(r["pred_high"] * mult), "baseline_views": float(r["baseline_views"]),
                "pred_eng_pct": round(float(r["pred_eng_pct"]), 2),
                "trend_score": float(r["trend_score"]), "trend_label": r["trend_label"],
                "audit_status": r["audit_status"], "audit_note": r["audit_note"],
                "conflict_resolution": conflict, "memo": self._memo(r, int(n_posts), is_pin),
                "shap": self.shap.get(r["creator_id"], [])[:3], "diff": diff, "pinned": is_pin,
            })

        spent = sum(p["spend_inr"] for p in picks)
        total_low = sum(p["pred_low"] for p in picks)
        total_mid = sum(p["pred_mid"] for p in picks)
        total_high = sum(p["pred_high"] for p in picks)
        avg_eng = sum(p["pred_eng_pct"] * p["pred_mid"] for p in picks) / max(total_mid, 1.0)

        chosen_ids = {p["creator_id"] for p in picks}
        skipped_df = df[~df["creator_id"].isin(chosen_ids)].sort_values(
            ["brand_ok", "unit_score", "train_avg_views"], ascending=[False, False, False]
        ).head(40)
        skipped = [{
            "creator_id": r["creator_id"], "category": r["category"], "price_inr": int(r["simulated_price_inr"]),
            "pred_mid": float(r["pred_mid"]), "baseline_views": float(r["baseline_views"]),
            "audit_status": r["audit_status"], "audit_note": r["audit_note"],
            "reason": self._skip_reason(r, budget, bool(r["brand_ok"])),
        } for _, r in skipped_df.iterrows()]

        conflict_spotlight = None
        in_roster_c = [p for p in picks if p.get("conflict_resolution")]
        if in_roster_c:
            c0 = in_roster_c[0]
            conflict_spotlight = {
                "status": "capped_in_plan", "creator_id": c0["creator_id"], "category": c0["category"],
                "niche": c0["niche"], "price_inr": c0["price_inr"], "trend_score": c0["trend_score"],
                "audit_note": c0["audit_note"], "note": c0["conflict_resolution"],
            }
        else:
            hb = df[df["brand_ok"] & (~df["creator_id"].isin(chosen_ids)) & (~df["creator_id"].isin(exclude_set)) &
                    (df["audit_status"] == "review_recommended") & (df["trend_score"] > 0.02) &
                    (df["simulated_price_inr"] <= min(budget, cap_inr))].sort_values("eff", ascending=False)
            if not hb.empty:
                r0 = hb.iloc[0]
                conflict_spotlight = {
                    "status": "held_back", "creator_id": r0["creator_id"], "category": r0["category"],
                    "niche": r0["niche_name"], "price_inr": int(r0["simulated_price_inr"]),
                    "trend_score": float(r0["trend_score"]), "audit_note": r0["audit_note"],
                    "note": f"Trend Scout favored rising {r0['creator_id']} ({r0['trend_score']*100:+.1f}%), but Campaign Auditor flagged prior ratio variance ({r0['audit_note']}). 0.85× trust discount held them out of this mix.",
                }

        if not picks:
            given_up = (f"Budget {_fmt_inr(budget)} is below the lowest simulated creator fee ({_fmt_inr(self.min_price)})."
                        if budget < self.min_price else f"No eligible creators fit under current constraints and {int(cap_pct*100)}% cap ({_fmt_inr(cap_inr)}).")
        elif skipped:
            top_sk = skipped[0]
            given_up = f"Skipped {top_sk['creator_id']} ({_fmt_num(top_sk['baseline_views'])} historical avg, pred {_fmt_num(top_sk['pred_mid'])} at {_fmt_inr(top_sk['price_inr'])}/post) — {top_sk['reason']}"
        else:
            given_up = "No higher-reach creators excluded."

        diff_summary = None
        if prev:
            parts = []
            if prev.get("budget") != budget: parts.append(f"{_fmt_inr(prev['budget'])} → {_fmt_inr(budget)}")
            if prev.get("objective") != objective: parts.append(f"Objective: {objective}")
            if prev.get("exclude_flagged") != exclude_flagged: parts.append("Flagged removed" if exclude_flagged else "Flagged re-enabled")
            if set(prev.get("excluded_ids", [])) != exclude_set: parts.append(f"Excluded: {len(exclude_set)}")
            if set(prev.get("pinned_ids", [])) != pinned_set: parts.append(f"Pinned: {len(pinned_set)}")
            dropped = [p["creator_id"] for p in prev.get("picks", []) if p["creator_id"] not in chosen_ids]
            if dropped: parts.append(f"Dropped {', '.join(dropped[:3])}")
            diff_summary = " · ".join(parts) or "Allocation unchanged"

        return {
            "goal": goal, "budget": budget, "spent": spent, "objective": objective,
            "exclude_flagged": exclude_flagged, "pinned_ids": sorted(pinned_set), "excluded_ids": sorted(exclude_set),
            "picks": picks, "skipped": skipped, "conflict_spotlight": conflict_spotlight,
            "total_low": total_low, "total_mid": total_mid, "total_high": total_high,
            "avg_eng_pct": round(avg_eng, 2), "given_up": given_up,
            "prove_wrong": [
                "Trend Scout v3 active-trend direction accuracy is 42.3%; trend weight is damped to 0.15×.",
                "80% CQR interval achieves 79.6% coverage — ~1 in 5 posts lands outside due to viral tails.",
                "Creator fees use a smooth power-law CPM model from pre-cutoff medians; real negotiated rates vary.",
            ],
            "clarify": (None if prev else "Optimize for broad views or engagement rate? Switching re-runs the real ML optimizer."),
            "diff_summary": diff_summary, "source": "live_api",
            "trace": {
                "pool_size": int(len(df)), "eligible_creators": int(len(cand)),
                "slots_evaluated": int(len(slots)), "cap_inr": int(cap_inr), "cap_pct": int(cap_pct * 100),
                "trend_weight": 0.15, "flagged_trust_mult": 0.85, "slot_mults": SLOT_MULTS,
                "solve_ms": solve_ms, "conflict_picks": int(sum(1 for p in picks if p["conflict_resolution"])),
            },
        }

    def lookup_creator(self, cid: str, budget: int = 1_000_000, goal: str = "", brand_profile: dict = None):
        m = self.pool[self.pool["creator_id"].str.lower() == cid.lower()]
        if m.empty: return None
        r = m.iloc[0]
        _, brand_ok = self._relevance_and_mask(goal, brand_profile) if goal else (None, np.ones(len(self.pool), dtype=bool))
        is_ok = bool(brand_ok[m.index[0]])
        return {
            "creator_id": r["creator_id"], "category": r["category"], "price_inr": int(r["simulated_price_inr"]),
            "pred_mid": float(r["pred_mid"]), "baseline_views": float(r["baseline_views"]),
            "audit_status": r["audit_status"], "audit_note": r["audit_note"],
            "reason": self._skip_reason(r, budget, is_ok),
        }
