import os, json, math
import numpy as np

ART_DIR = os.path.join(os.path.dirname(__file__), "data", "artifacts")

class LivePostSimulator:
    def __init__(self):
        self.ready = False
        self.features = {}
        self.q80 = 0.7799
        try:
            import joblib
            self.meta = joblib.load(os.path.join(ART_DIR, "influencer_intel_meta.pkl"))
            self.tree = joblib.load(os.path.join(ART_DIR, "tree_model.pkl"))["model"]
            self.eng  = joblib.load(os.path.join(ART_DIR, "engagement_model.pkl"))["model"]
            with open(os.path.join(ART_DIR, "creator_latest_features.json"), encoding="utf-8") as f:
                self.features = json.load(f)
            with open(os.path.join(ART_DIR, "upgrade_metrics.json"), encoding="utf-8") as f:
                self.q80 = float(json.load(f)["benchmark_views"]["q80_halfwidth_3model"])
            self.ready = True
            print(f"[LivePostSimulator] Ready (LightGBM Views + Engagement, {len(self.features)} creators)")
        except Exception as e:
            print(f"[LivePostSimulator] Disabled ({e})")

    def predict(self, creator_id: str, title: str, duration_seconds: int = 300, publish_hour: int = 18, tags_count: int = 8):
        if not self.ready or creator_id not in self.features:
            return None
        st = self.features[creator_id]
        t = (title or "").strip()
        title_len = len(t)
        desc_len = max(120, title_len * 3)
        has_q = float("?" in t)
        has_ex = float("!" in t)
        upper_ratio = sum(1 for c in t if c.isupper()) / max(title_len, 1)
        log_dur = math.log1p(max(0, int(duration_seconds)))
        hr, dow, mon = int(publish_hour) % 24, 4, 12

        raw_map = {
            "prev_count": st["prev_count"],
            "prev_log_views_mean5": st["prev_log_views_mean5"],
            "prev_log_views_med5": st["prev_log_views_med5"],
            "prev_log_views_std5": st["prev_log_views_std5"],
            "prev_log_views_mean20": st["prev_log_views_mean20"],
            "prev_like_rate_mean5": st["prev_like_rate_mean5"],
            "prev_comm_rate_mean5": st["prev_comm_rate_mean5"],
            "log_days_since_prev": st["log_days_since_prev"],
            "title_len": title_len,
            "desc_len": desc_len,
            "tag_count": int(tags_count),
            "has_question": has_q,
            "has_exclaim": has_ex,
            "upper_ratio": upper_ratio,
            "log_duration": log_dur,
            "hour_sin": math.sin(2 * math.pi * hr / 24), "hour_cos": math.cos(2 * math.pi * hr / 24),
            "dow_sin": math.sin(2 * math.pi * dow / 7),   "dow_cos": math.cos(2 * math.pi * dow / 7),
            "mon_sin": math.sin(2 * math.pi * mon / 12),  "mon_cos": math.cos(2 * math.pi * mon / 12),
            "past_cat_momentum": st["past_cat_momentum"],
        }
        num_cols = self.meta["num_cols"]
        x_raw = np.array([[raw_map[c] for c in num_cols]], dtype=np.float32)
        x_scaled = np.clip(self.meta["scaler"].transform(x_raw), -8, 8).astype(np.float32)
        cat_arr = np.array([[float(st["category_enc"])]], dtype=np.float32)

        resid_views = float(self.tree.predict(np.hstack([x_scaled, cat_arr]))[0])
        pred_log_mid = st["prev_log_views_mean5"] + resid_views
        pred_mid = float(np.expm1(np.clip(pred_log_mid, 0, 22)))
        pred_low = float(np.expm1(np.clip(pred_log_mid - self.q80, 0, 22)))
        pred_high = float(np.expm1(np.clip(pred_log_mid + self.q80, 0, 22)))
        baseline = float(np.expm1(np.clip(st["prev_log_views_mean5"], 0, 22)))

        # Engagement model used unscaled NUM_COLS + category_enc
        prev_log_eng = math.log1p(max(0.0, min(50.0, st["prev_like_rate_mean5"] * 100.0)))
        resid_eng = float(self.eng.predict(np.hstack([x_raw, cat_arr]))[0])
        pred_eng_pct = float(np.expm1(np.clip(prev_log_eng + resid_eng, 0, 4)))

        signals = []
        signals.append(f"Format: {'Short (≤60s)' if duration_seconds <= 62 else f'{duration_seconds//60}m video'}")
        signals.append(f"Title length: {title_len} chars")
        if has_q: signals.append("Question hook (?)")
        if has_ex: signals.append("Exclamation hook (!)")
        if upper_ratio > 0.25: signals.append("High caps emphasis")

        return {
            "creator_id": creator_id,
            "title": t,
            "duration_seconds": int(duration_seconds),
            "baseline_views": round(baseline),
            "pred_low": round(pred_low),
            "pred_mid": round(pred_mid),
            "pred_high": round(pred_high),
            "delta_vs_baseline_pct": round(((pred_mid / max(baseline, 1.0)) - 1.0) * 100, 1),
            "pred_eng_pct": round(pred_eng_pct, 2),
            "signals": signals,
            "model_used": "LightGBM Views + Engagement (live inference)",
        }
