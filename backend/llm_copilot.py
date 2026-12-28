import os, re, json
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
BANNED_WORDS = ("scammer", "scam", "fraud", "fake", "bot ")

def _load_keys() -> list[str]:
    raw = os.getenv("GEMINI_API_KEYS", "")
    single = os.getenv("GEMINI_API_KEY", "")
    candidates = [k.strip() for k in (raw + "," + single).split(",") if k.strip()]
    seen, out = set(), []
    for k in candidates:
        if k == "your_google_ai_studio_key_here" or k in seen:
            continue
        seen.add(k); out.append(k)
    return out

def _mask(k: str) -> str:
    return f"{k[:6]}...{k[-4:]}" if len(k) > 10 else "***"

def fmt_inr(n) -> str:
    s = str(int(round(abs(float(n)))))
    if len(s) > 3:
        last3, rest = s[-3:], s[:-3]
        groups = []
        while rest:
            groups.append(rest[-2:]); rest = rest[:-2]
        s = ",".join(reversed(groups)) + "," + last3
    return ("-₹" if float(n) < 0 else "₹") + s

def fmt_views(n) -> str:
    n = float(n)
    return f"{n/1e6:.2f}M" if n >= 1e6 else (f"{n/1e3:.0f}K" if n >= 1e3 else f"{round(n)}")

class GeminiCopilot:
    def __init__(self):
        self.clients: list[tuple[str, object]] = []
        self.active_idx = 0
        self.active_model = None
        self._brand_cache = {}
        keys = _load_keys()
        print("\n" + "=" * 56)
        if not keys:
            print("[CHECK] GEMINI_API_KEYS : MISSING (set in .env / Render env)")
            print("=" * 56 + "\n")
            return
        try:
            from google import genai
            from google.genai import types
            http_opts = types.HttpOptions(timeout=12_000)
            for k in keys:
                self.clients.append((_mask(k), genai.Client(api_key=k, http_options=http_opts)))
            print(f"[CHECK] Keys loaded     : {len(self.clients)} ({', '.join(m for m, _ in self.clients)})")
            resp = self._call("Reply with the single word OK.")
            print(f"[CHECK] Active          : key #{self.active_idx + 1} ({self.clients[self.active_idx][0]}) | {self.active_model}")
            print(f"[CHECK] Live Ping       : OK ({resp[:20]})")
        except Exception as e:
            print(f"[CHECK] Live Ping       : FAILED ({e})")
        print("=" * 56 + "\n")

    @property
    def enabled(self): return len(self.clients) > 0

    def _call(self, prompt: str) -> str:
        if not self.clients:
            raise RuntimeError("No Gemini API keys configured.")
        n = len(self.clients)
        last_err = None
        for offset in range(n):
            idx = (self.active_idx + offset) % n
            label, client = self.clients[idx]
            for m in MODELS:
                try:
                    r = client.models.generate_content(model=m, contents=prompt)
                    self.active_idx = idx
                    self.active_model = m
                    return (r.text or "").strip()
                except Exception as e:
                    last_err = e
                    print(f"[GeminiCopilot] key #{idx + 1} ({label}) / {m} failed: {e}")
        raise last_err

    def _parse_json(self, raw: str) -> dict:
        return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip()))

    def _guard_text(self, text: str, allowed_rupees: set, fallback: str) -> str:
        low = text.lower()
        if any(w in low for w in BANNED_WORDS):
            return fallback
        for m in re.findall(r"₹\s*([\d,]+)", text):
            if int(m.replace(",", "")) not in allowed_rupees:
                return fallback
        return text

    def _allowed_inr(self, plan: dict, prev: dict = None) -> set:
        s = {int(plan["budget"]), int(plan["spent"])}
        if plan.get("trace", {}).get("cap_inr"): s.add(int(plan["trace"]["cap_inr"]))
        for p in plan.get("picks", []):
            s.add(int(p["spend_inr"])); s.add(int(p["price_inr"]))
        if prev:
            s.add(int(prev.get("budget", 0))); s.add(int(prev.get("spent", 0)))
        return s

    # ---- BULLETPROOF: order matters — crores → lakhs → k → plain ₹ ----
    def _extract_budget(self, text: str):
        cleaned = re.sub(r"\b(?:under|below|around|priced at)\s*₹?\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|lacs?|crores?|cr)?\b", " ", text, flags=re.I)
        cleaned = re.sub(r"(?<!\w)-\s*₹?\s*[\d,]+(?:\.\d+)?\s*(?:k|lakhs?|lacs?|crores?|cr)?", " ", cleaned, flags=re.I)
        m_cr = re.search(r"₹?\s*(\d+(?:\.\d+)?)\s*(?:crores?|cr)\b", cleaned, re.I)
        if m_cr: return int(float(m_cr.group(1)) * 10_000_000)
        m_l = re.search(r"(?:₹?\s*(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?)|₹\s*(\d+(?:\.\d+)?)\s*l)\b", cleaned, re.I)
        if m_l: return int(float(m_l.group(1) or m_l.group(2)) * 100_000)
        m_k = re.search(r"₹\s*(\d+(?:\.\d+)?)\s*k\b", cleaned, re.I)
        if m_k: return int(float(m_k.group(1)) * 1_000)
        m_r = re.search(r"₹\s*([\d,]+)", cleaned)
        if m_r:
            val = int(m_r.group(1).replace(",", ""))
            if val >= 1000: return val
        m_bare = re.search(r"\b(\d{5,8})\b", cleaned)
        if m_bare: return int(m_bare.group(1))
        return None

    def _detect_objective(self, user_turns: list) -> str:
        for turn in reversed(user_turns):
            has_views = bool(re.search(r"\b(views?|reach|awareness|eyeballs?|impressions?)\b", turn, re.I))
            has_eng   = bool(re.search(r"\b(engag\w*|likes?|saves?|comments?)\b", turn, re.I))
            if has_views and not has_eng: return "views"
            if has_eng and not has_views: return "engagement"
            if has_views and has_eng:
                return "views" if re.search(r"(max|focus|priorit|more|prefer)\w*\s+(on\s+)?(views?|reach)", turn, re.I) else "engagement"
        return "views"

    def _fmt_history(self, history: list) -> str:
        if not history: return "(start of conversation)"
        return "\n".join(f"{'Manager' if m['role']=='user' else 'Strategist'}: {m['text'][:240]}" for m in history[-6:])

    def intake_check(self, messages: list):
        user_turns = [m["text"].strip() for m in messages if m["role"] == "user" and m.get("text")]
        user_text = " ".join(user_turns)
        last_user = user_turns[-1] if user_turns else ""
        convo = "\n".join(f"{m['role'].upper()}: {m['text']}" for m in messages)

        if len(user_turns) <= 2 and re.fullmatch(r"(hi+|hey+|hello+|yo+|sup|good\s*(morning|afternoon|evening)|namaste|how are you\??|what can you do\??|help)[!.? ]*", last_user.lower()):
            reply = "Hey! What are you launching, and roughly what budget (in ₹) are you working with?"
            if self.enabled:
                try:
                    reply = self._call(
                        f"You are Spend It Right, a sharp creator-marketing colleague. "
                        f"The manager said: {last_user!r}. Reply in 1–2 warm, concise sentences asking what product/campaign they're launching and their rough budget in ₹. No bullets, no options, no USD."
                    )
                except Exception:
                    pass
            return {"ready": False, "question": reply, "quick_options": [],
                    "goal": last_user, "budget": 1_000_000, "objective": "views", "exclude_flagged": False}

        budget_guess = self._extract_budget(user_text)
        obj_guess = self._detect_objective(user_turns)
        excl_guess = bool(re.search(r"no flag|drop flag|safer|clean only|without flag|avoid flag|skip flag", user_text, re.I))
        force_plan = bool(re.search(r"just (plan|build|show|go)|go ahead|plan it", last_user, re.I))

        if budget_guess or force_plan or len(user_turns) >= 3:
            clean_goal = " ".join(u for u in user_turns if not re.fullmatch(r"(hi+|hey+|hello+|yo+)[!.? ]*", u.lower()))
            return {"ready": True, "question": None, "quick_options": [],
                    "goal": clean_goal or last_user, "budget": budget_guess or 1_000_000,
                    "objective": obj_guess, "exclude_flagged": excl_guess}

        question = "Nice—what budget (in ₹) are you working with, and should I prioritize broad reach or stronger engagement?"
        if self.enabled:
            try:
                question = self._call(
                    f"You are Spend It Right, a calm colleague. Conversation:\n{convo}\n\n"
                    f"Ask ONE natural follow-up (1–2 sentences) for their approximate budget in ₹ and whether reach or engagement matters more. No bullets, no USD, no preset options."
                )
            except Exception as e:
                print(f"[intake_check fallback] {e}")
        return {"ready": False, "question": question, "quick_options": [],
                "goal": last_user, "budget": 1_000_000, "objective": obj_guess, "exclude_flagged": excl_guess}

    def brief_note(self, goal: str, plan: dict) -> str:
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
            return fallback

    def infer_brand_profile(self, goal: str):
        key = re.sub(r"\s+", " ", goal.lower().strip())[:240]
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
                f"Map this Indian creator marketing brief to dataset categories and topic keywords.\n"
                f"Brief: {goal!r}\nAllowed categories: {json.dumps(cats)}\n"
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

    def _rule_parse(self, text: str, cur_budget: int, cur_obj: str, cur_excl: bool):
        b = self._extract_budget(text) or cur_budget
        obj = self._detect_objective([text]) if re.search(r"\b(views?|reach|awareness|engag\w*|likes?|saves?|comments?)\b", text, re.I) else cur_obj
        excl = True if re.search(r"drop flag|remove flag|exclude flag|safer|no review|clean only", text, re.I) else (False if re.search(r"allow flag|include flag|keep flag|allow cap", text, re.I) else cur_excl)
        cids = ["Creator_" + m.group(0).split("_")[1] for m in re.finditer(r"Creator_\d{4}", text, re.I)]
        ask_why = bool(cids and re.search(r"why not|compare|what about|skip", text, re.I))
        verb_pat = re.compile(r"\b(unpin|unlock|restore|re-add|remove|drop|exclude|ban|pin|keep|lock|include|add|test)\b", re.I)
        pin_ids, unpin_ids, excl_ids, restore_ids = [], [], [], []
        if not ask_why:
            for m in re.finditer(r"Creator_\d{4}", text, re.I):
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
                "exclude_ids": excl_ids, "pin_ids": pin_ids, "unpin_ids": unpin_ids, "restore_ids": restore_ids}

    def parse_revision(self, text: str, cur_budget: int, cur_obj: str, cur_excl: bool):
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
            return base

    def reply_chat(self, user_msg: str, plan: dict, history: list = None) -> str:
        fallback = (f"Currently allocating {fmt_inr(plan['spent'])} of {fmt_inr(plan['budget'])} across {len(plan['picks'])} creators "
                    f"({fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])} expected 80% reach, {plan['avg_eng_pct']:.1f}% avg like rate). "
                    "Review flags indicate statistical variance worth checking—no outcome is promised.")
        if not self.enabled: return fallback
        try:
            facts = {
                "budget": fmt_inr(plan["budget"]), "spent": fmt_inr(plan["spent"]), "objective": plan["objective"],
                "range": f"{fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])}", "avg_eng_pct": f"{plan['avg_eng_pct']:.1f}%",
                "picks": [{"id": p["creator_id"], "niche": p["niche"], "spend": fmt_inr(p["spend_inr"]), "mid": fmt_views(p["pred_mid"]), "audit": p["audit_status"]} for p in plan["picks"]],
                "given_up": plan.get("given_up"),
            }
            raw = self._call(
                f"You are Spend It Right, a calm creator strategist.\nRecent:\n{self._fmt_history(history or [])}\n\n"
                f"Manager asks: {user_msg!r}\nReply naturally in 2–3 short sentences. Copy exact ₹ strings verbatim; never invent numbers; never use scammer/scam/fraud/fake/bot/guarantee. "
                f"Facts (prices simulated): {json.dumps(facts)}"
            )
            return self._guard_text(raw, self._allowed_inr(plan), fallback)
        except Exception:
            return fallback

    def write_reply(self, user_msg: str, plan: dict, prev: dict = None, history: list = None) -> str:
        old_ids = {p["creator_id"] for p in (prev or {}).get("picks", [])}
        new_ids = {p["creator_id"] for p in plan["picks"]}
        dropped, added = sorted(old_ids - new_ids), sorted(new_ids - old_ids)
        fallback = (
            f"Adjusted to {fmt_inr(plan['budget'])} ({fmt_inr(plan['spent'])} across {len(plan['picks'])} creators). "
            + (f"Dropped {', '.join(dropped[:3])}. " if dropped else "")
            + (f"Added {', '.join(added[:3])}. " if added else "")
            + f"Expected 80% reach: {fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])} ({plan['avg_eng_pct']:.1f}% avg like rate)."
        )
        if not self.enabled: return fallback
        try:
            facts = {
                "prev_budget": fmt_inr(prev["budget"]) if prev else None, "new_budget": fmt_inr(plan["budget"]),
                "new_spent": fmt_inr(plan["spent"]), "prev_mid": fmt_views(prev["total_mid"]) if prev else None,
                "new_mid": fmt_views(plan["total_mid"]), "new_range": f"{fmt_views(plan['total_low'])}–{fmt_views(plan['total_high'])}",
                "prev_eng": f"{prev['avg_eng_pct']:.1f}%" if prev else None, "new_eng": f"{plan['avg_eng_pct']:.1f}%",
                "dropped": dropped[:4], "added": added[:4], "objective": plan["objective"],
            }
            raw = self._call(
                f"You are Spend It Right, a sharp strategist. Recent:\n{self._fmt_history(history or [])}\n\n"
                f"Manager did: {user_msg!r}\nExplain the strategic trade-off in 2 natural sentences (no robotic status logs). Copy exact ₹ strings verbatim; never invent numbers; never use scammer/scam/fraud/fake/bot/guarantee. "
                f"Facts (prices simulated): {json.dumps(facts)}"
            )
            return self._guard_text(raw, self._allowed_inr(plan, prev), fallback)
        except Exception:
            return fallback