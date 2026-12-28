import re, json, time
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error
from scipy.stats import spearmanr
from llm_copilot import GeminiCopilot

copilot = GeminiCopilot()
assert copilot.enabled, "No Gemini API key found!"

ens3 = pd.read_csv("data/artifacts/ensemble3_test_predictions.csv")
df = ens3.sample(min(120, len(ens3)), random_state=42).copy()
df["recent_avg_views_input"] = np.expm1(np.clip(df["prev_log_views_mean5"], 0, 22)).round(0)

llm_guesses = {}
for start in range(0, len(df), 20):
    chunk = df.iloc[start:start+20]
    rows_txt = "\n".join(
        f"- {r.post_id} | cat={r.category_name} | past_posts={int(r.prev_count)} | recent_5_avg_views={int(r.recent_avg_views_input)}"
        for r in chunk.itertuples()
    )
    prompt = (
        "Predict the integer view count for each upcoming YouTube video using ONLY the pre-post stats below.\n"
        "Return STRICT JSON ONLY mapping post_id -> integer views (no commas, no markdown).\n\n" + rows_txt
    )
    txt = ""
    for attempt in range(3):
        try:
            txt = copilot._call(prompt)
            break
        except Exception as e:
            print(f"Retry {attempt+1} on batch {start//20+1}: {e}")
            time.sleep(2)
    clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt.strip())
    try:
        parsed = json.loads(clean)
        llm_guesses.update({k: float(str(v).replace(",", "")) for k, v in parsed.items()})
    except Exception:
        for pid, val in re.findall(r'(Post_\d+)"?\s*:\s*"?([\d,]+)', clean):
            llm_guesses[pid] = float(val.replace(",", ""))
    print(f"Batch {start//20 + 1}: collected {len(llm_guesses)}/{len(df)}")
    time.sleep(0.5)

df["llm_pred_views"] = df["post_id"].map(llm_guesses)
df = df.dropna(subset=["llm_pred_views"]).copy()

y_true = df["log_views"].values
y_avg  = df["prev_log_views_mean5"].values
y_llm  = np.log1p(df["llm_pred_views"].clip(lower=1).values)
y_ens  = df["pred_log_blend3"].values

res = {
    "n_posts": int(len(df)),
    "recent_avg": {"log_mae": round(float(mean_absolute_error(y_true, y_avg)), 4), "spearman": round(float(spearmanr(y_true, y_avg).correlation), 4)},
    "llm_gemini_guess": {"log_mae": round(float(mean_absolute_error(y_true, y_llm)), 4), "spearman": round(float(spearmanr(y_true, y_llm).correlation), 4)},
    "our_3model_ensemble": {"log_mae": round(float(mean_absolute_error(y_true, y_ens)), 4), "spearman": round(float(spearmanr(y_true, y_ens).correlation), 4)},
}
with open("data/artifacts/llm_baseline_results.json", "w") as f:
    json.dump(res, f, indent=2)
df.to_csv("data/artifacts/llm_baseline_scored.csv", index=False)
print("\n=== CHECK #2B UPDATED ===", json.dumps(res, indent=2))
