from pathlib import Path
import re

p = Path("llm_copilot.py")
s = p.read_text(encoding="utf-8").replace("\r\n", "\n")

new_rule = '''    def _rule_parse(self, text: str, cur_budget: int, cur_obj: str, cur_excl: bool):
        b = self._extract_budget(text) or cur_budget
        obj = self._detect_objective([text]) if re.search(r"\\b(views?|reach|awareness|engag\\w*|likes?|saves?|comments?)\\b", text, re.I) else cur_obj
        excl = True if re.search(r"drop flag|remove flag|exclude flag|safer|no review|clean only", text, re.I) else (False if re.search(r"allow flag|include flag|keep flag|allow cap", text, re.I) else cur_excl)
        cids = ["Creator_" + m.group(0).split("_")[1] for m in re.finditer(r"Creator_\\d{4}", text, re.I)]
        ask_why = bool(cids and re.search(r"why not|compare|what about|skip", text, re.I))
        verb_pat = re.compile(r"\\b(unpin|unlock|restore|re-add|remove|drop|exclude|ban|pin|keep|lock|include|add|test)\\b", re.I)
        pin_ids, unpin_ids, excl_ids, restore_ids = [], [], [], []
        if not ask_why:
            for m in re.finditer(r"Creator_\\d{4}", text, re.I):
                cid = "Creator_" + m.group(0).split("_")[1]
                verbs = verb_pat.findall(text[:m.start()].lower())
                v = verbs[-1] if verbs else ""
                if v in ("unpin", "unlock"): unpin_ids.append(cid)
                elif v in ("restore", "re-add"): restore_ids.append(cid)
                elif v in ("remove", "drop", "exclude", "ban"): excl_ids.append(cid)
                elif v in ("pin", "keep", "lock", "include", "add", "test"): pin_ids.append(cid)
        changed = (b != cur_budget) or (obj != cur_obj) or (excl != cur_excl) or bool(pin_ids or unpin_ids or excl_ids or restore_ids)
        return {"action": "why_not" if ask_why else ("revise" if changed else "chat"),
                "budget": b, "objective": obj, "exclude_flagged": excl,
                "why_not": cids[0] if ask_why else None,
                "exclude_ids": excl_ids, "pin_ids": pin_ids, "unpin_ids": unpin_ids, "restore_ids": restore_ids}'''

s, n = re.subn(r"    def _rule_parse\(self, text: str,.*?(?=\n    def parse_revision)", lambda _: new_rule + "\n", s, flags=re.S)
assert n == 1
p.write_text(s, encoding="utf-8")
