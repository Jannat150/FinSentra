"""Investigator summary: Gemini when GEMINI_API_KEY is set, otherwise a deterministic template."""
import json
import os

import httpx

STEPS = {
    "is_new_device": "Confirm the device with the customer through a verified channel and revoke unknown sessions.",
    "is_collect_request": "Ask the customer whether they expected this collect request and who told them to approve it.",
    "payee_senders_24h": "Review the other people who paid this receiver in the last 24 hours.",
    "payee_passthrough": "Trace where the money went next and ask the receiving bank to mark a hold.",
    "payee_age_days": "Check KYC and onboarding details of the receiving account.",
    "amount_vs_usual": "Compare with the customer's past large payments and verify the purpose.",
    "txns_last_1h": "Consider a temporary velocity limit while the customer is contacted.",
    "travel_speed_kmh": "Check whether the location change is physically plausible.",
}


def template(a: dict, network: dict) -> str:
    why = "; ".join(r["text"].lower() for r in a["reasons"][:4]) or "no single strong signal"
    steps = [STEPS[r["feature"]] for r in a["reasons"] if r["feature"] in STEPS][:3]
    steps = steps or ["Contact the customer to confirm the payment."]
    senders = sum(1 for e in network["edges"] if e["target"] == a["payee"])
    return (f"{a['payer']} sent ₹{a['amount']:,.0f} to {a['payee']} and scored {a['score']}/100 ({a['band']}). "
            f"Signals: {why}. The receiver has {senders} distinct sender(s) in the linked network.\n\n"
            "Suggested next steps:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)))


def summarise(a: dict, network: dict) -> dict:
    key = os.getenv("GEMINI_API_KEY")
    if key:
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        facts = {k: a[k] for k in ("payer", "payee", "amount", "city", "channel", "score", "band", "reasons")}
        prompt = ("You assist a UPI fraud investigator. Using only these facts, write a short summary of the "
                  "pattern and three investigation steps. Do not state that fraud is proven.\n"
                  + json.dumps({"alert": facts, "links": network["edges"][:30]}))
        try:
            r = httpx.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           headers={"x-goog-api-key": key},
                           json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=20)
            r.raise_for_status()
            return {"source": f"Gemini ({model})", "text": r.json()["candidates"][0]["content"]["parts"][0]["text"]}
        except (httpx.HTTPError, KeyError, IndexError):
            pass
    return {"source": "Built-in rules (set GEMINI_API_KEY for Gemini)", "text": template(a, network)}
