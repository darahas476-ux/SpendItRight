import os, re, json, time
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sklearn.metrics import mean_absolute_error
from scipy.stats import spearmanr
from google import genai
from google.genai import types

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

df = pd.read_csv("data/artifacts/llm_baseline_sample.csv")
ens3 = pd.read_csv("data/artifacts/ensemble3_test_predictions.csv")
df = df.merge(ens3[["post_id", "pred_log_blend3"]], on="post_id", how="left")

llm_guesses = {}
for start in range(0, len(df), 10):  # batches of 10 = rock-solid JSON
    chunk = df.iloc[start:start+10]
    rows_txt = "\n".join(
        f"- {r.post_id} | cat={r.category_name} | past_posts={int(r.prev_count)} | "
        f"recent_5_avg_views={int(r.recent_avg_views_input)} | cat_momentum={r.past_cat_momentum:.3f}"
        for r in chunk.itertuples()
    )
    prompt = (
        "Predict the integer view count for each upcoming YouTube video using ONLY the pre-post stats below.\n"
        "Return a JSON object mapping post_id to integer views (no commas inside numbers).\n\n" + rows_txt
    )
    r = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0),
    )
    txt = (r.text or "").strip()
    try:
        parsed = json.loads(txt)
        llm_guesses.update({k: float(str(v).replace(",", "")) for k, v in parsed.items()})
    except Exception:
        # Regex fallback if any minor formatting quirk remains
        for pid, val in re.findall(r'(Post_\d+)"?\s*:\s*"?([\d,]+)', txt):
            llm_guesses[pid] = float(val.replace(",", ""))
    print(f"Batch {start//10 + 1}: collected {len(llm_guesses)}/{len(df)}")
    time.sleep(0.5)

df["llm_pred_views"] = df["post_id"].map(llm_guesses)
df = df.dropna(subset=["llm_pred_views"]).copy()

y_true = np.log1p(df["views"].values)
y_avg  = np.log1p(df["recent_avg_views_input"].values)
y_llm  = np.log1p(df["llm_pred_views"].clip(lower=1).values)
y_ens  = df["pred_log_blend3"].fillna(np.log1p(df["pred_views_mid"])).values

res = {
    "n_posts": int(len(df)),
    "recent_avg": {"log_mae": round(float(mean_absolute_error(y_true, y_avg)), 4), "spearman": round(float(spearmanr(y_true, y_avg).correlation), 4)},
    "llm_gemini_guess": {"log_mae": round(float(mean_absolute_error(y_true, y_llm)), 4), "spearman": round(float(spearmanr(y_true, y_llm).correlation), 4)},
    "our_3model_ensemble": {"log_mae": round(float(mean_absolute_error(y_true, y_ens)), 4), "spearman": round(float(spearmanr(y_true, y_ens).correlation), 4)},
}
with open("data/artifacts/llm_baseline_results.json", "w") as f:
    json.dump(res, f, indent=2)
df.to_csv("data/artifacts/llm_baseline_scored.csv", index=False)

print("\n=== CHECK #2 COMPLETE: ALL 3 ON SAME", len(df), "UNSEEN POSTS ===")
print(json.dumps(res, indent=2))