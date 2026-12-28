from pathlib import Path
import re

p = Path("llm_copilot.py")
s = p.read_text(encoding="utf-8").replace("\r\n", "\n")

if "self._brand_cache" not in s:
    s = s.replace("self.active_model = None", "self.active_model = None\n        self._brand_cache = {}")

brand_fn = '''    def infer_brand_profile(self, goal: str):
        key = re.sub(r"\\s+", " ", goal.lower().strip())[:240]
        if key in self._brand_cache:
            return self._brand_cache[key]
        if not self.enabled or not key:
            return None
        cats = [
            "Howto & Style", "People & Blogs", "Comedy", "Entertainment", "Science & Technology",
            "Education", "Sports", "Music", "Film & Animation", "Gaming", "Travel & Events",
            "Autos & Vehicles", "Pets & Animals", "News & Politics"
        ]
        try:
            prompt = (
                f"Map this Indian creator marketing brief to dataset categories and topic keywords.\\n"
                f"Brief: {goal!r}\\nAllowed categories: {json.dumps(cats)}\\n"
                f"Return STRICT JSON ONLY with keys: "
                f"preferred_categories (2-4 items from allowed), avoid_categories (3-6 off-topic items from allowed), "
                f"positive_keywords (10-14 lowercase single words likely in matching video titles), "
                f"negative_keywords (6-10 lowercase single words clearly off-topic)."
            )
            d = self._parse_json(self._call(prompt))
            allowed = {c.lower(): c.lower() for c in cats}
            prof = {
                "preferred_categories": [c.lower() for c in (d.get("preferred_categories") or []) if c.lower() in allowed],
                "avoid_categories": [c.lower() for c in (d.get("avoid_categories") or []) if c.lower() in allowed],
                "positive_keywords": [w.lower().strip() for w in (d.get("positive_keywords") or []) if isinstance(w, str) and len(w.strip()) > 2][:16],
                "negative_keywords": [w.lower().strip() for w in (d.get("negative_keywords") or []) if isinstance(w, str) and len(w.strip()) > 2][:12],
            }
            if prof["preferred_categories"] or prof["positive_keywords"]:
                self._brand_cache[key] = prof
                return prof
        except Exception as e:
            print(f"[infer_brand_profile fallback] {e}")
        return None
'''

new_rule = '''    def _rule_parse(self, text: str, cur_budget: int, cur_obj: str, cur_excl: bool):
        b = self._extract_budget(text) or cur_budget
        obj = self._detect_objective([text]) if re.search(r"\\b(views?|reach|awareness|engag\\w*|likes?|saves?|comments?)\\b", text, re.I) else cur_obj
        excl = True if re.search(r"drop flag|remove flag|exclude flag|safer|no review|clean only", text, re.I) else (False if re.search(r"allow flag|include flag|keep flag|allow cap", text, re.I) else cur_excl)
        cids = [m.group(0).replace("creator_", "Creator_") for m in re.finditer(r"Creator_\\d{4}", text, re.I)]
        ask_why = bool(cids and re.search(r"why not|compare|what about|skip", text, re.I))
        pin_ids   = cids if (cids and re.search(r"\\b(pin|keep|lock|include|add|test)\\b", text, re.I) and not ask_why) else []
        unpin_ids = cids if (cids and re.search(r"\\b(unpin|unlock)\\b", text, re.I)) else []
        excl_ids  = cids if (cids and re.search(r"\\b(remove|drop|exclude|ban)\\b", text, re.I)) else []
        restore_ids = cids if (cids and re.search(r"\\b(restore|re-add)\\b", text, re.I)) else []
        changed = (b != cur_budget) or (obj != cur_obj) or (excl != cur_excl) or bool(pin_ids or unpin_ids or excl_ids or restore_ids)
        return {"action": "why_not" if ask_why else ("revise" if changed else "chat"),
                "budget": b, "objective": obj, "exclude_flagged": excl,
                "why_not": cids[0] if ask_why else None,
                "exclude_ids": excl_ids, "pin_ids": pin_ids, "unpin_ids": unpin_ids, "restore_ids": restore_ids}'''

new_parse = '''    def parse_revision(self, text: str, cur_budget: int, cur_obj: str, cur_excl: bool):
        base = self._rule_parse(text, cur_budget, cur_obj, cur_excl)
        if base["action"] == "why_not" or base["pin_ids"] or base["unpin_ids"] or base["exclude_ids"] or base["restore_ids"]:
            return base
        if not self.enabled: return base
        try:
            prompt = (
                f"Classify message and extract edits as strict JSON ONLY. "
                f"Current: budget={cur_budget}, objective='{cur_obj}', exclude_flagged={cur_excl}. Message: {text!r}. "
                f"Keys: action ('chat'|'revise'|'why_not'), budget (int INR), objective ('views'|'engagement'), "
                f"exclude_flagged (bool), why_not (Creator_XXXX or null), exclude_ids ([Creator_XXXX]), pin_ids ([Creator_XXXX])."
            )
            p = self._parse_json(self._call(prompt))
            return {
                "action": p["action"] if p.get("action") in ("chat", "revise", "why_not") else base["action"],
                "budget": int(p.get("budget") or base["budget"]),
                "objective": p["objective"] if p.get("objective") in ("views", "engagement") else base["objective"],
                "exclude_flagged": bool(p.get("exclude_flagged", base["exclude_flagged"])),
                "why_not": p.get("why_not") or base["why_not"],
                "exclude_ids": p.get("exclude_ids") or base["exclude_ids"],
                "pin_ids": p.get("pin_ids") or base["pin_ids"],
                "unpin_ids": base["unpin_ids"], "restore_ids": base["restore_ids"],
            }
        except Exception:
            return base'''

if "def infer_brand_profile" not in s:
    s = s.replace("    def _rule_parse(", brand_fn + "\n    def _rule_parse(")
s, n1 = re.subn(r"    def _rule_parse\(self, text: str,.*?(?=\n    def parse_revision)", lambda _: new_rule + "\n", s, flags=re.S)
s, n2 = re.subn(r"    def parse_revision\(self, text: str,.*?(?=\n    def reply_chat)", lambda _: new_parse + "\n", s, flags=re.S)
assert n1 == 1 and n2 == 1, f"Mismatch: {n1}, {n2}"
p.write_text(s, encoding="utf-8")
print("llm_copilot.py upgraded (#1 + #2)!")
