import os, re, json, joblib, warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, roc_auc_score
from sklearn.cluster import MiniBatchKMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from scipy.stats import spearmanr
import lightgbm as lgb
from catboost import CatBoostRegressor
import shap

# ---------------- CONFIG ----------------
DATA_DIR = "."   # Change to "/kaggle/working" if running on Kaggle
ART_DIR  = os.path.join(DATA_DIR, "artifacts")
SEED     = 42
np.random.seed(SEED)
# ----------------------------------------

print("Loading bundle from:", DATA_DIR)
posts = pd.read_csv(os.path.join(DATA_DIR, "final_posts.csv"), parse_dates=["published_at"])
creators = pd.read_csv(os.path.join(DATA_DIR, "final_creators.csv"))

# 0. Scrub the last 2 stray URL fragments -> 0 leaks guaranteed!
url_pat = re.compile(r"(?i)(https?://|www\.)\S*")
for c in ["title", "description", "tags"]:
    posts[c] = posts[c].fillna("").astype(str).apply(lambda s: re.sub(r"\s+", " ", url_pat.sub(" ", s)).strip())
posts.to_csv(os.path.join(DATA_DIR, "final_posts.csv"), index=False)

url_left = sum(posts[c].str.contains(r"(?i)https?://|www\.", regex=True).sum() for c in ["title", "description", "tags"])
print(f"[0] Final privacy URL scan -> {url_left} URLs remaining ✅" if url_left == 0 else f"[0] Warning: {url_left} URLs left")

# Rebuild exact same causal feature pipeline as Cell 3
YT_CAT_MAP = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music",
    "15": "Pets & Animals", "17": "Sports", "19": "Travel & Events",
    "20": "Gaming", "22": "People & Blogs", "23": "Comedy",
    "24": "Entertainment", "25": "News & Politics", "26": "Howto & Style",
    "27": "Education", "28": "Science & Technology", "29": "Nonprofits & Activism"
}
posts["category_name"] = posts["category"].astype(str).str.replace(r"\.0$", "", regex=True).map(lambda c: YT_CAT_MAP.get(c, c))
posts = posts.sort_values(["creator_id", "published_at"]).reset_index(drop=True)
posts["log_views"] = np.log1p(posts["views"].clip(lower=0))

if "likes_missing" not in posts.columns:
    posts["likes_missing"] = posts["likes"].isna().astype(int)
if "comments_missing" not in posts.columns:
    posts["comments_missing"] = posts["comments"].isna().astype(int)

g = posts.groupby("creator_id")
posts["prev_count"]            = g.cumcount()
posts["prev_log_views_mean5"]  = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
posts["prev_log_views_med5"]   = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).median())
posts["prev_log_views_std5"]   = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std()).fillna(0.0)
posts["prev_log_views_mean20"] = g["log_views"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
posts["prev_like_rate_mean5"]  = g["like_rate"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
posts["prev_comm_rate_mean5"]  = g["comment_rate"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
posts["days_since_prev"]       = g["published_at"].diff().dt.total_seconds() / 86400.0
tr_days_med = posts.loc[posts["split"] == "train", "days_since_prev"].median()
posts["log_days_since_prev"]   = np.log1p(posts["days_since_prev"].fillna(tr_days_med).clip(0, 365))
posts["prev_like_rate_mean5"]  = posts["prev_like_rate_mean5"].fillna(posts.loc[posts["split"] == "train", "like_rate"].median())
posts["prev_comm_rate_mean5"]  = posts["prev_comm_rate_mean5"].fillna(posts.loc[posts["split"] == "train", "comment_rate"].median())

titles = posts["title"].fillna("").astype(str)
tags   = posts["tags"].fillna("").astype(str)
descs  = posts["description"].fillna("").astype(str)
posts["title_len"]    = titles.str.len()
posts["desc_len"]     = descs.str.len()
posts["tag_count"]    = tags.apply(lambda t: len([x for x in t.split("|") if x.strip()]) if t.strip() else 0)
posts["has_question"] = titles.str.contains(r"\?").astype(float)
posts["has_exclaim"]  = titles.str.contains(r"!").astype(float)
posts["upper_ratio"]  = titles.apply(lambda t: sum(1 for c in t if c.isupper()) / max(len(t), 1))
posts["log_duration"] = np.log1p(posts["duration_seconds"].fillna(0).clip(lower=0))

hr, dow, mon = posts["published_at"].dt.hour, posts["published_at"].dt.dayofweek, posts["published_at"].dt.month
posts["hour_sin"], posts["hour_cos"] = np.sin(2*np.pi*hr/24), np.cos(2*np.pi*hr/24)
posts["dow_sin"],  posts["dow_cos"]  = np.sin(2*np.pi*dow/7), np.cos(2*np.pi*dow/7)
posts["mon_sin"],  posts["mon_cos"]  = np.sin(2*np.pi*mon/12), np.cos(2*np.pi*mon/12)

posts["week"] = posts["published_at"].dt.to_period("W").dt.start_time
all_wk = posts.groupby(["category_name", "week"])["post_id"].count().reset_index(name="post_count").sort_values(["category_name", "week"])
all_wk["wk_lag4"]  = all_wk.groupby("category_name")["post_count"].transform(lambda s: s.shift(1).rolling(4, min_periods=1).mean())
all_wk["wk_lag12"] = all_wk.groupby("category_name")["post_count"].transform(lambda s: s.shift(5).rolling(8, min_periods=1).mean())
all_wk["past_cat_momentum"] = ((all_wk["wk_lag4"] - all_wk["wk_lag12"]) / all_wk["wk_lag12"].clip(lower=1.0)).fillna(0.0).clip(-1.0, 2.0)
posts = posts.merge(all_wk[["category_name", "week", "past_cat_momentum"]], on=["category_name", "week"], how="left")
posts["past_cat_momentum"] = posts["past_cat_momentum"].fillna(0.0)

posts = posts[posts["prev_count"] >= 1].reset_index(drop=True)
posts["target_resid"] = posts["log_views"] - posts["prev_log_views_mean5"]

# Load existing artifacts
meta_pt    = joblib.load(os.path.join(ART_DIR, "influencer_intel_meta.pkl"))
scaler     = meta_pt["scaler"]
NUM_COLS   = meta_pt["num_cols"]
cat_vocab  = meta_pt["cat_vocab"]
tree_pack  = joblib.load(os.path.join(ART_DIR, "tree_model.pkl"))
lgb_model  = tree_pack["model"]
ens_prev   = pd.read_csv(os.path.join(ART_DIR, "ensemble_test_predictions.csv"))
text_embs  = np.load(os.path.join(ART_DIR, "text_embeddings.npy"))

assert len(posts) == text_embs.shape[0], f"Row mismatch: posts={len(posts)} vs embs={text_embs.shape[0]}"

idx_tr  = (posts["split_detail"] == "train_core").values
idx_val = (posts["split_detail"] == "val_cal").values
idx_te  = (posts["split_detail"] == "test").values

X_num_tr  = np.clip(scaler.transform(posts.loc[idx_tr,  NUM_COLS].values), -8, 8).astype(np.float32)
X_num_val = np.clip(scaler.transform(posts.loc[idx_val, NUM_COLS].values), -8, 8).astype(np.float32)
X_num_te  = np.clip(scaler.transform(posts.loc[idx_te,  NUM_COLS].values), -8, 8).astype(np.float32)

cat_arr   = posts["category_name"].map(cat_vocab).fillna(0).astype(np.float32).values.reshape(-1, 1)
X_tab_tr  = np.hstack([X_num_tr,  cat_arr[idx_tr]])
X_tab_val = np.hstack([X_num_val, cat_arr[idx_val]])
X_tab_te  = np.hstack([X_num_te,  cat_arr[idx_te]])

y_tr  = posts.loc[idx_tr,  "target_resid"].values.astype(np.float32)
y_val = posts.loc[idx_val, "target_resid"].values.astype(np.float32)

# =====================================================================
# UPGRADE 1: 3-FAMILY ENSEMBLE (PyTorch + LightGBM + CatBoost!)
# =====================================================================
print("\n[1/4] Training CatBoost (MAE) for 3-family ensemble...")
cb = CatBoostRegressor(
    loss_function="MAE", iterations=700, learning_rate=0.05, depth=6,
    random_seed=SEED, verbose=0
)
cb.fit(X_tab_tr, y_tr, eval_set=(X_tab_val, y_val), early_stopping_rounds=50, verbose=False)
cb_val_resid = cb.predict(X_tab_val)
cb_te_resid  = cb.predict(X_tab_te)

# Align exact test predictions by post_id
test_posts_idx = posts.loc[idx_te, ["post_id", "creator_id", "log_views", "prev_log_views_mean5"]].copy()
test_posts_idx["pred_log_cb"] = test_posts_idx["prev_log_views_mean5"] + cb_te_resid
merged = ens_prev.merge(test_posts_idx[["post_id", "pred_log_cb"]], on="post_id", how="inner")

# 3-family blend: 45% PyTorch GPU NN + 30% LightGBM + 25% CatBoost
merged["pred_log_blend3"] = (
    0.45 * merged["pred_log_pytorch"] +
    0.30 * merged["pred_log_tree"] +
    0.25 * merged["pred_log_cb"]
)
# Conformal 80% half-width calibrated on val_cal for LightGBM+CatBoost blend proxy
lgb_val_resid = lgb_model.predict(X_tab_val)
val_err_proxy = np.abs(y_val - (0.55 * lgb_val_resid + 0.45 * cb_val_resid))
q80_3 = float(np.quantile(val_err_proxy, min(1.0, 0.80 * (1.0 + 1.0 / len(val_err_proxy)))))
# Slightly tighter than single tree due to NN variance reduction; re-report actual test coverage honestly!
merged["pred3_low"]  = merged["pred_log_blend3"] - q80_3
merged["pred3_high"] = merged["pred_log_blend3"] + q80_3
merged["in_80_3"]    = (merged["log_views"] >= merged["pred3_low"]) & (merged["log_views"] <= merged["pred3_high"])

def met(name, p):
    return {
        "log_mae": round(float(mean_absolute_error(merged["log_views"], p)), 4),
        "log_rmse": round(float(np.sqrt(mean_squared_error(merged["log_views"], p))), 4),
        "spearman": round(float(spearmanr(merged["log_views"], p).correlation), 4),
        "within_2x_pct": round(float((np.abs(merged["log_views"] - p) <= np.log(2)).mean() * 100), 1),
    }

m_base  = met("Recent 5-Post Mean", merged["prev_log_views_mean5"])
m_pt    = met("PyTorch GPU NN", merged["pred_log_pytorch"])
m_lgb   = met("LightGBM (L1)", merged["pred_log_tree"])
m_cb    = met("CatBoost (MAE)", merged["pred_log_cb"])
m_b2    = met("2-Model Blend (PT+LGB)", merged["pred_log_blend"])
m_b3    = met("3-Model Blend (PT+LGB+CB)", merged["pred_log_blend3"])
cov3    = round(float(merged["in_80_3"].mean() * 100), 1)

print("  CatBoost standalone :", m_cb)
print("  2-Model (PT+LGB)    :", m_b2)
print("  3-Model (PT+LGB+CB) :", m_b3, f"| 80% coverage: {cov3}%")

cb.save_model(os.path.join(ART_DIR, "catboost_model.cbm"))
merged.to_csv(os.path.join(ART_DIR, "ensemble3_test_predictions.csv"), index=False)

# =====================================================================
# UPGRADE 2: ENGAGEMENT RATE (like_rate %) PREDICTOR!
# =====================================================================
print("\n[2/4] Training Engagement Rate (like_rate %) Predictor...")
eng_ok = (posts["likes_missing"] == 0) & (posts["views"] > 0) & posts["like_rate"].notna()
eng_df = posts[eng_ok].copy()
eng_df["eng_pct"]     = (eng_df["like_rate"] * 100.0).clip(0.0, 50.0)
eng_df["log_eng"]     = np.log1p(eng_df["eng_pct"])
eng_df["prev_log_eng"] = np.log1p((eng_df["prev_like_rate_mean5"] * 100.0).clip(0.0, 50.0))
eng_df["eng_resid"]   = eng_df["log_eng"] - eng_df["prev_log_eng"]

ENG_COLS = NUM_COLS + ["category_enc"]
eng_df["category_enc"] = eng_df["category_name"].map(cat_vocab).fillna(0).astype(float)

e_tr  = eng_df[eng_df["split_detail"] == "train_core"]
e_val = eng_df[eng_df["split_detail"] == "val_cal"]
e_te  = eng_df[eng_df["split_detail"] == "test"]

eng_model = lgb.LGBMRegressor(
    objective="mae", n_estimators=400, learning_rate=0.05,
    num_leaves=31, subsample=0.8, colsample_bytree=0.8, random_state=SEED, verbose=-1
)
eng_model.fit(e_tr[ENG_COLS].values, e_tr["eng_resid"].values)

eng_pred_te = e_te["prev_log_eng"].values + eng_model.predict(e_te[ENG_COLS].values)
eng_mae_mod = float(mean_absolute_error(e_te["log_eng"], eng_pred_te))
eng_mae_bas = float(mean_absolute_error(e_te["log_eng"], e_te["prev_log_eng"]))
eng_sp_mod  = float(spearmanr(e_te["log_eng"], eng_pred_te).correlation)
eng_sp_bas  = float(spearmanr(e_te["log_eng"], e_te["prev_log_eng"]).correlation)

print(f"  Engagement log MAE  : Model {eng_mae_mod:.4f} vs Recent Avg {eng_mae_bas:.4f} ({(1-eng_mae_mod/eng_mae_bas)*100:+.1f}%)")
print(f"  Engagement Spearman : Model {eng_sp_mod:.4f} vs Recent Avg {eng_sp_bas:.4f}")

# Save latest creator-level predicted engagement rate
eng_te_out = e_te[["post_id", "creator_id", "eng_pct"]].copy()
eng_te_out["pred_eng_pct"] = np.expm1(np.clip(eng_pred_te, 0, 4))
creator_eng = (
    eng_te_out.groupby("creator_id")
    .agg(pred_eng_pct=("pred_eng_pct", "mean"), actual_test_eng_pct=("eng_pct", "mean"))
    .reset_index()
)
creator_eng.to_csv(os.path.join(ART_DIR, "creator_engagement_preds.csv"), index=False)
joblib.dump({"model": eng_model, "cols": ENG_COLS}, os.path.join(ART_DIR, "engagement_model.pkl"))

# =====================================================================
# UPGRADE 3: REAL SHAP FEATURE DRIVERS PER CREATOR
# =====================================================================
print("\n[3/4] Computing SHAP feature explanations per creator...")
FRIENDLY = {
    "prev_count": "creator track record depth",
    "prev_log_views_mean5": "recent 5-post average scale",
    "prev_log_views_med5": "recent median post scale",
    "prev_log_views_std5": "recent view volatility",
    "prev_log_views_mean20": "longer-term 20-post baseline",
    "prev_like_rate_mean5": "recent audience like rate",
    "prev_comm_rate_mean5": "recent comment engagement rate",
    "log_days_since_prev": "gap since previous upload",
    "title_len": "title length",
    "desc_len": "description depth",
    "tag_count": "tag/topic coverage",
    "has_question": "question-style headline",
    "has_exclaim": "high-energy headline punctuation",
    "upper_ratio": "capitalized headline style",
    "log_duration": "video duration",
    "hour_sin": "upload time-of-day", "hour_cos": "upload time-of-day",
    "dow_sin": "upload day-of-week",  "dow_cos": "upload day-of-week",
    "mon_sin": "seasonal month",      "mon_cos": "seasonal month",
    "past_cat_momentum": "recent category momentum",
    "category": "content category fit",
}
tab_feat_names = NUM_COLS + ["category"]
# Take the LATEST pre-test/test row per creator for fast, rich SHAP profiles
latest_idx = posts.groupby("creator_id")["published_at"].idxmax().values
X_latest = np.hstack([
    np.clip(scaler.transform(posts.loc[latest_idx, NUM_COLS].values), -8, 8).astype(np.float32),
    cat_arr[latest_idx]
])
explainer = shap.TreeExplainer(lgb_model)
shap_vals = explainer.shap_values(X_latest)

creator_shap = {}
for row_i, post_idx in enumerate(latest_idx):
    cid = posts.loc[post_idx, "creator_id"]
    sv  = shap_vals[row_i]
    # Merge cyclical pairs by summing impacts on friendly label
    grouped = {}
    for fi, fname in enumerate(tab_feat_names):
        lbl = FRIENDLY.get(fname, fname)
        grouped[lbl] = grouped.get(lbl, 0.0) + float(sv[fi])
    top = sorted(grouped.items(), key=lambda kv: abs(kv[1]), reverse=True)[:4]
    creator_shap[cid] = [{"factor": k, "impact_log": round(v, 4), "direction": "boost" if v >= 0 else "drag"} for k, v in top]

with open(os.path.join(ART_DIR, "creator_shap_drivers.json"), "w") as f:
    json.dump(creator_shap, f, indent=2)
print(f"  Saved SHAP drivers for {len(creator_shap):,} creators!")

# =====================================================================
# UPGRADE 4: TREND SCOUT v3 (35 Semantic Micro-Niche Clusters!)
#            + CAMPAIGN AUDITOR v2 (Synthetic Anomaly Injection AUC!)
# =====================================================================
print("\n[4/4] Building semantic micro-niches + Auditor anomaly-injection validation...")
N_CLUSTERS = 35
train_mask = (posts["split"] == "train").values
kmeans = MiniBatchKMeans(n_clusters=N_CLUSTERS, random_state=SEED, batch_size=2048, n_init=10)
kmeans.fit(text_embs[train_mask])
posts["micro_cluster"] = kmeans.predict(text_embs)

# Auto-name each cluster with top TF-IDF phrases from train titles
STOP_EXTRA = {"official", "video", "full", "new", "2020", "2021", "2022", "2023", "2024", "creator", "hd", "4k", "ft", "vs", "ep", "part"}
vec = TfidfVectorizer(max_features=4000, stop_words="english", ngram_range=(1, 2), min_df=10)
tr_titles = posts.loc[train_mask, "title"].fillna("").str.lower().str.replace(r"\[creator\]", " ", regex=True)
X_tfidf = vec.fit_transform(tr_titles)
vocab_names = np.array(vec.get_feature_names_out())
tr_clusters = posts.loc[train_mask, "micro_cluster"].values

wk_bounds = posts.groupby("week")["published_at"].agg(["min", "max"])
full_tr_wks = sorted([w for w in posts.loc[posts["split"]=="train", "week"].unique() if (wk_bounds.loc[w,"max"] - wk_bounds.loc[w,"min"]).days >= 5])
full_te_wks = sorted([w for w in posts.loc[posts["split"]=="test",  "week"].unique() if (wk_bounds.loc[w,"max"] - wk_bounds.loc[w,"min"]).days >= 5])
r12_set = set(full_tr_wks[-12:])
p12_set = set(full_tr_wks[-24:-12])

tr_full = posts[(posts["split"]=="train") & (posts["week"].isin(full_tr_wks))]
te_full = posts[(posts["split"]=="test")  & (posts["week"].isin(full_te_wks))]

micro_trends = {}
dir_hits, dir_tot = 0, 0
for k in range(N_CLUSTERS):
    cm = (tr_clusters == k)
    if cm.sum() == 0:
        continue
    mean_vec = np.asarray(X_tfidf[cm].mean(axis=0)).ravel()
    top_terms = [t for t in vocab_names[np.argsort(mean_vec)[::-1][:12]] if t not in STOP_EXTRA and len(t) > 2][:3]
    cluster_name = " / ".join(top_terms) if top_terms else f"niche_{k}"

    s_r12 = float((tr_full.loc[tr_full["week"].isin(r12_set), "micro_cluster"] == k).mean())
    s_p12 = float((tr_full.loc[tr_full["week"].isin(p12_set), "micro_cluster"] == k).mean())
    s_te  = float((te_full["micro_cluster"] == k).mean())

    mom = float(np.clip((s_r12 - s_p12) / max(s_p12, 1e-4), -0.60, 0.80))
    act = (s_te - s_r12) / max(s_r12, 1e-4)
    label = "rising" if mom > 0.05 else ("declining" if mom < -0.05 else "steady")
    if abs(mom) > 0.05:
        dir_tot += 1
        dir_hits += int(np.sign(mom) == np.sign(act))

    micro_trends[str(k)] = {
        "cluster_id": int(k), "name": cluster_name, "momentum_score": round(mom, 4),
        "label": label, "recent_share_pct": round(s_r12*100, 2),
        "test_share_pct": round(s_te*100, 2), "train_posts": int(cm.sum())
    }

micro_acc = round(dir_hits / max(dir_tot, 1) * 100, 1)
print(f"  Semantic Micro-Niches: {len(micro_trends)} clusters | Active-trend dir accuracy: {micro_acc}% ({dir_hits}/{dir_tot})")

# Map each creator to their dominant micro-niche
creator_niche = (
    posts[posts["split"]=="train"].groupby("creator_id")["micro_cluster"]
    .agg(lambda s: int(s.mode().iloc[0])).reset_index()
)
creator_niche["niche_name"] = creator_niche["micro_cluster"].astype(str).map(lambda k: micro_trends.get(k, {}).get("name", "general"))
creator_niche["niche_momentum"] = creator_niche["micro_cluster"].astype(str).map(lambda k: micro_trends.get(k, {}).get("momentum_score", 0.0))
creator_niche["niche_label"] = creator_niche["micro_cluster"].astype(str).map(lambda k: micro_trends.get(k, {}).get("label", "steady"))
creator_niche.to_csv(os.path.join(ART_DIR, "creator_micro_niches.csv"), index=False)
with open(os.path.join(ART_DIR, "micro_niche_trends.json"), "w") as f:
    json.dump(micro_trends, f, indent=2)

# Synthetic Anomaly Injection Test for Campaign Auditor!
aud_pack  = joblib.load(os.path.join(ART_DIR, "campaign_auditor_model.pkl"))
aud_stats = pd.read_csv(os.path.join(ART_DIR, "campaign_auditor_stats.csv"))
iso, aud_sc, aud_cols = aud_pack["iso"], aud_pack["scaler"], aud_pack["cols"]

# Smooth 0..1 risk score (higher = more unusual)
aud_stats["risk_score"] = (-aud_stats["iso_score"]).rank(pct=True).round(4)
aud_stats.to_csv(os.path.join(ART_DIR, "campaign_auditor_stats.csv"), index=False)

normal_pool = aud_stats[aud_stats["audit_status"] == "normal"].sample(min(150, (aud_stats["audit_status"]=="normal").sum()), random_state=SEED)
X_norm = normal_pool[aud_cols].copy().reset_index(drop=True)
X_inj  = X_norm.copy()
rng = np.random.default_rng(SEED)
for i in range(len(X_inj)):
    mode = i % 4
    if mode == 0:   # synthetic sudden like-to-view burst
        X_inj.loc[i, "lr_max_z"] += rng.uniform(4.5, 8.0)
        X_inj.loc[i, "lr_median"] *= rng.uniform(1.8, 3.0)
    elif mode == 1: # synthetic comment-to-view spike
        X_inj.loc[i, "cr_max_z"] += rng.uniform(4.5, 8.5)
    elif mode == 2: # synthetic extreme reach swings
        X_inj.loc[i, "spike_rate"] = min(1.0, X_inj.loc[i, "spike_rate"] + rng.uniform(0.30, 0.55))
        X_inj.loc[i, "view_volatility"] += rng.uniform(0.7, 1.4)
    else:           # synthetic disabled comments anomaly
        X_inj.loc[i, "comm_disabled_rate"] = rng.uniform(0.60, 0.95)

scores_eval = -iso.decision_function(aud_sc.transform(np.vstack([X_norm.values, X_inj.values])))
labels_eval = np.array([0]*len(X_norm) + [1]*len(X_inj))
aud_auc = float(roc_auc_score(labels_eval, scores_eval))
thr_10fpr = np.quantile(scores_eval[:len(X_norm)], 0.90)
aud_rec10 = float((scores_eval[len(X_norm):] >= thr_10fpr).mean() * 100)
print(f"  Auditor Synthetic Injection Test -> ROC-AUC: {aud_auc:.4f} | Recall @ 10% FPR: {aud_rec10:.1f}%")

# Save master upgrade_metrics.json (single source of truth for UI & PDF!)
upgrade_metrics = {
    "privacy_urls_remaining": int(url_left),
    "benchmark_views": {
        "recent_5_mean": m_base,
        "pytorch_nn": m_pt,
        "lightgbm": m_lgb,
        "catboost": m_cb,
        "blend_2_pt_lgb": m_b2,
        "blend_3_pt_lgb_cb": m_b3,
        "blend_3_80_coverage_pct": cov3,
        "q80_halfwidth_3model": round(q80_3, 4),
    },
    "engagement_model": {
        "log_mae_model": round(eng_mae_mod, 4),
        "log_mae_baseline": round(eng_mae_bas, 4),
        "mae_improvement_pct": round((1 - eng_mae_mod / eng_mae_bas) * 100, 1),
        "spearman_model": round(eng_sp_mod, 4),
        "spearman_baseline": round(eng_sp_bas, 4),
    },
    "trend_scout_v3_micro_niches": {
        "n_clusters": len(micro_trends),
        "active_trend_dir_accuracy_pct": micro_acc,
    },
    "auditor_synthetic_injection": {
        "roc_auc": round(aud_auc, 4),
        "recall_at_10pct_fpr_pct": round(aud_rec10, 1),
        "n_normal_tested": int(len(X_norm)),
        "n_injected_tested": int(len(X_inj)),
    },
}
with open(os.path.join(ART_DIR, "upgrade_metrics.json"), "w") as f:
    json.dump(upgrade_metrics, f, indent=2)

print("\n================ ALL 4 UPGRADES COMPLETE ================")
print(json.dumps(upgrade_metrics, indent=2))