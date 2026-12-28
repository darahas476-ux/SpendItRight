from pathlib import Path

p = Path("optimizer.py")
s = p.read_text(encoding="utf-8").replace("\r\n", "\n")

old_v = '''    ("beauty_skincare", ("sunscreen","skincare","skin","beauty","makeup","spf","serum","cream","hair","shampoo","perfume","cosmetic","glow"),
     {"howto & style", "people & blogs"}, {"gaming","news & politics","autos & vehicles","pets & animals","sports","science & technology"},
     ("skin","skincare","sunscreen","beauty","makeup","glow","hair","routine","grwm","fashion","college","haul","vlog","lifestyle","review"),
     ("free fire","garena","bgmi","pubg","minecraft","modi","politics","news","trailer","teaser","iphone","unboxing","cricket")),'''

new_v = '''    ("beauty_skincare", ("sunscreen","skincare","skin","beauty","makeup","spf","serum","cream","hair","shampoo","perfume","cosmetic","glow"),
     {"howto & style", "people & blogs"}, {"gaming","news & politics","autos & vehicles","pets & animals","sports","science & technology"},
     ("skin","skincare","sunscreen","beauty","makeup","glow","hair","routine","grwm","fashion","college","haul","vlog","lifestyle","outfit","summer"),
     ("free fire","garena","bgmi","pubg","minecraft","modi","politics","news","trailer","teaser","iphone","unboxing","cricket","recipe","cooking","biryani","kitchen","wedding","marriage","birthday")),'''

old_sc = '                score = 1.6 if cat in pref_cats else 0.70'
new_sc = '                score = 2.6 if (cat == "howto & style" and any(v[0] == "beauty_skincare" for v in matched)) else (1.5 if cat in pref_cats else 0.70)'

old_memo = '''        if r["audit_status"] == "review_recommended":
            return f"Capped at 1 cautious test post. Forecast sits {pct_vs:+.0f}% vs recent baseline with prior variance worth checking.{top_txt}"
        return f"Back for {posts} post{'s' if posts > 1 else ''}. Forecast sits {pct_vs:+.0f}% vs recent baseline in a {r['trend_label']} niche ({r['pred_eng_pct']:.1f}% est. like rate).{top_txt}"'''

new_memo = '''        fit_note = "Direct category & topic fit for this brief." if r["category"].lower() in ("howto & style", "science & technology", "sports", "education") else "Backed for campus/youth demographic reach and cost efficiency."
        if r["audit_status"] == "review_recommended":
            return f"Capped at 1 cautious test post. {fit_note} Forecast sits {pct_vs:+.0f}% vs recent baseline with prior variance worth checking.{top_txt}"
        return f"Back for {posts} post{'s' if posts > 1 else ''}. {fit_note} Forecast sits {pct_vs:+.0f}% vs recent baseline in a {r['trend_label']} niche ({r['pred_eng_pct']:.1f}% est. like rate).{top_txt}"'''

assert old_v in s and old_sc in s and old_memo in s, "Anchor missing—let me know!"
s = s.replace(old_v, new_v).replace(old_sc, new_sc).replace(old_memo, new_memo)
p.write_text(s, encoding="utf-8")
print("Patched optimizer.py cleanly!")
