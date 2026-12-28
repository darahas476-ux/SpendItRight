import os, json, joblib
import numpy as np
import pandas as pd

posts = pd.read_csv("data/final_posts.csv", parse_dates=["published_at"])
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

g = posts.groupby("creator_id")
posts["prev_count"]            = g.cumcount()
posts["prev_log_views_mean5"]  = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
posts["prev_log_views_med5"]   = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).median())
posts["prev_log_views_std5"]   = g["log_views"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std()).fillna(0.0)
posts["prev_log_views_mean20"] = g["log_views"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).mean())
posts["prev_like_rate_mean5"]  = g["like_rate"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(posts["like_rate"].median())
posts["prev_comm_rate_mean5"]  = g["comment_rate"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(posts["comment_rate"].median())
posts["days_since_prev"]       = g["published_at"].diff().dt.total_seconds() / 86400.0
posts["log_days_since_prev"]   = np.log1p(posts["days_since_prev"].fillna(posts["days_since_prev"].median()).clip(0, 365))

posts["week"] = posts["published_at"].dt.to_period("W").dt.start_time
all_wk = posts.groupby(["category_name", "week"])["post_id"].count().reset_index(name="post_count").sort_values(["category_name", "week"])
all_wk["wk_lag4"]  = all_wk.groupby("category_name")["post_count"].transform(lambda s: s.shift(1).rolling(4, min_periods=1).mean())
all_wk["wk_lag12"] = all_wk.groupby("category_name")["post_count"].transform(lambda s: s.shift(5).rolling(8, min_periods=1).mean())
all_wk["past_cat_momentum"] = ((all_wk["wk_lag4"] - all_wk["wk_lag12"]) / all_wk["wk_lag12"].clip(lower=1.0)).fillna(0.0).clip(-1.0, 2.0)
posts = posts.merge(all_wk[["category_name", "week", "past_cat_momentum"]], on=["category_name", "week"], how="left")
posts["past_cat_momentum"] = posts["past_cat_momentum"].fillna(0.0)

meta = joblib.load("data/artifacts/influencer_intel_meta.pkl")
cat_vocab = meta["cat_vocab"]

latest = posts.groupby("creator_id").tail(1)
out = {}
for r in latest.itertuples():
    out[r.creator_id] = {
        "prev_count": int(r.prev_count + 1),
        "prev_log_views_mean5": round(float(r.prev_log_views_mean5 if pd.notna(r.prev_log_views_mean5) else r.log_views), 4),
        "prev_log_views_med5":  round(float(r.prev_log_views_med5  if pd.notna(r.prev_log_views_med5)  else r.log_views), 4),
        "prev_log_views_std5":  round(float(r.prev_log_views_std5), 4),
        "prev_log_views_mean20": round(float(r.prev_log_views_mean20 if pd.notna(r.prev_log_views_mean20) else r.log_views), 4),
        "prev_like_rate_mean5": round(float(r.prev_like_rate_mean5), 6),
        "prev_comm_rate_mean5": round(float(r.prev_comm_rate_mean5), 6),
        "log_days_since_prev":  round(float(r.log_days_since_prev), 4),
        "past_cat_momentum":    round(float(r.past_cat_momentum), 4),
        "category_enc":         int(cat_vocab.get(r.category_name, 0)),
        "category_name":        str(r.category_name),
        "default_duration_sec": int(r.duration_seconds) if pd.notna(r.duration_seconds) else 300,
    }

with open("data/artifacts/creator_latest_features.json", "w", encoding="utf-8") as f:
    json.dump(out, f)
print(f"Saved creator_latest_features.json for {len(out)} creators ({os.path.getsize('data/artifacts/creator_latest_features.json')//1024} KB)")
