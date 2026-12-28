from pathlib import Path
import re

p = Path("llm_copilot.py")
s = p.read_text(encoding="utf-8").replace("\r\n", "\n")

new_extract = '''    def _extract_budget(self, text: str):
        cleaned = re.sub(r"\\b(?:under|below|around|priced at)\\s*₹?\\s*[\\d,]+(?:\\.\\d+)?\\s*(?:k|lakhs?|lacs?|crores?|cr)?\\b", " ", text, flags=re.I)
        cleaned = re.sub(r"(?<!\\w)-\\s*₹?\\s*[\\d,]+(?:\\.\\d+)?\\s*(?:k|lakhs?|lacs?|crores?|cr)?", " ", cleaned, flags=re.I)
        m_cr = re.search(r"₹?\\s*(\\d+(?:\\.\\d+)?)\\s*(?:crores?|cr)\\b", cleaned, re.I)
        if m_cr: return int(float(m_cr.group(1)) * 10_000_000)
        m_l = re.search(r"(?:₹?\\s*(\\d+(?:\\.\\d+)?)\\s*(?:lakhs?|lacs?)|₹\\s*(\\d+(?:\\.\\d+)?)\\s*l)\\b", cleaned, re.I)
        if m_l: return int(float(m_l.group(1) or m_l.group(2)) * 100_000)
        m_k = re.search(r"₹\\s*(\\d+(?:\\.\\d+)?)\\s*k\\b", cleaned, re.I)
        if m_k: return int(float(m_k.group(1)) * 1_000)
        m_r = re.search(r"₹\\s*([\\d,]+)", cleaned)
        if m_r:
            val = int(m_r.group(1).replace(",", ""))
            if val >= 1000: return val
        m_bare = re.search(r"\\b(\\d{5,8})\\b", cleaned)
        if m_bare: return int(m_bare.group(1))
        return None'''

new_brief = '''    def brief_note(self, goal: str, plan: dict) -> str:
        if not plan["picks"]:
            return plan.get("given_up", "Budget is below the lowest simulated creator fee—try raising your budget.")
        n_picks = len(plan["picks"])
        top = plan["picks"][0]
        fallback = (
            f"Anchored your {fmt_inr(plan['budget'])} brief around {n_picks} creators "
            f"({fmt_inr(plan['spent'])} allocated, simulated). {top['creator_id']} leads with "
            f"{fmt_views(top['pred_mid'])} predicted views; 80% reach spans "
            f"{fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])}. Drag the slider or ask why anyone was skipped."
        )
        if not self.enabled: return fallback
        try:
            facts = {
                "goal": goal, "budget": fmt_inr(plan["budget"]), "spent": fmt_inr(plan["spent"]),
                "total_creators_count": n_picks,
                "objective": plan["objective"], "range": f"{fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])}",
                "avg_eng_pct": f"{plan['avg_eng_pct']:.1f}%",
                "top_picks_sample": [{"id": x["creator_id"], "niche": x["niche"], "spend": fmt_inr(x["spend_inr"]),
                                      "mid": fmt_views(x["pred_mid"]), "audit": x["audit_status"]} for x in plan["picks"][:6]],
                "top_skipped": plan["given_up"],
            }
            raw = self._call(
                f"Present this first creator plan to a colleague in 2–3 concise human sentences (no bullets). "
                f"You MUST state the exact total_creators_count ({n_picks} creators—do NOT count top_picks_sample). "
                f"Highlight why the top pick fits and the key trade-off. Copy exact ₹ strings verbatim; never invent numbers; never use scammer/fake/bot/fraud/guarantee. "
                f"Facts (prices simulated): {json.dumps(facts)}"
            )
            return self._guard_text(raw, self._allowed_inr(plan), fallback)
        except Exception:
            return fallback'''

s, n1 = re.subn(r"    def _extract_budget\(self, text: str\):.*?(?=\n    def _detect_objective)", lambda _: new_extract + "\n", s, flags=re.S)
s, n2 = re.subn(r"    def brief_note\(self, goal: str, plan: dict\) -> str:.*?(?=\n    def _rule_parse)", lambda _: new_brief + "\n", s, flags=re.S)
assert n1 == 1 and n2 == 1, f"Patch count mismatch: {n1}, {n2}"
p.write_text(s, encoding="utf-8")
print("Patched llm_copilot.py cleanly!")
