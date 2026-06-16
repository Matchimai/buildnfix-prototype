"""
AI automation layer for BuildNFix.

Two features are wired in:
1. generate_quotation_draft(scope_text) -> list of line items
   Used by the AI "Draft with AI" button on the New Quotation page.
2. generate_completion_report(job, items_summary) -> str
   Used by the AI "Draft report" button on the Job Completion page.

Both call OpenRouter (https://openrouter.ai) when OPENROUTER_API_KEY is set,
so the same code works with many underlying models. If no key is configured
(or the request fails - e.g. no internet in a sandboxed demo), each function
falls back to a deterministic rule-based generator so the workflow always
keeps working end-to-end.
"""
import json
import re
import requests
from flask import current_app

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Simple keyword -> typical line items knowledge base, used for the offline
# fallback so the "AI" feature still produces sensible, on-brand output
# without a live model call.
KEYWORD_RULES = [
    (r"paint|painting", [
        ("material", "Emulsion paint (premium, washable) - per litre", 1.0, 35.0),
        ("material", "Surface filler & sandpaper", 1.0, 60.0),
        ("labour", "Painting labour (per sq.m, incl. prep)", 1.0, 18.0),
    ]),
    (r"ac\b|air ?condition|chiller|hvac", [
        ("material", "AC service kit (filters, gas top-up consumables)", 1.0, 250.0),
        ("labour", "AC technician labour (per unit, service & gas check)", 1.0, 180.0),
        ("outsourcing", "Specialist refrigerant handling (if required)", 1.0, 150.0),
    ]),
    (r"plumb|leak|pipe|water", [
        ("material", "PVC/CPVC piping & fittings", 1.0, 220.0),
        ("labour", "Plumbing labour (per visit)", 1.0, 200.0),
    ]),
    (r"electric|wiring|db board|socket", [
        ("material", "Electrical cable & accessories", 1.0, 300.0),
        ("labour", "Electrician labour (per visit)", 1.0, 220.0),
        ("outsourcing", "DEWA approval / certified electrician sign-off", 1.0, 350.0),
    ]),
    (r"renovat|fit[- ]?out|construction|civil", [
        ("material", "General construction materials (allowance)", 1.0, 5000.0),
        ("labour", "Site labour crew (per day, est.)", 5.0, 250.0),
        ("outsourcing", "Specialist subcontractor allowance", 1.0, 2000.0),
    ]),
    (r"clean|deep clean|housekeep", [
        ("material", "Cleaning consumables & chemicals", 1.0, 150.0),
        ("labour", "Cleaning crew labour (per visit)", 2.0, 120.0),
    ]),
]

DEFAULT_RULE = [
    ("material", "Materials allowance (to confirm after site visit)", 1.0, 500.0),
    ("labour", "Technician labour (per visit)", 1.0, 250.0),
    ("outsourcing", "Specialist subcontractor (if required)", 1.0, 0.0),
]


def _fallback_quotation_items(scope_text):
    text = scope_text.lower()
    for pattern, items in KEYWORD_RULES:
        if re.search(pattern, text):
            return [
                {"category": c, "description": d, "qty": q, "unit_price": p}
                for c, d, q, p in items
            ]
    return [
        {"category": c, "description": d, "qty": q, "unit_price": p}
        for c, d, q, p in DEFAULT_RULE
    ]


def _call_openrouter(prompt, system=None, max_tokens=600):
    api_key = current_app.config.get("OPENROUTER_API_KEY")
    if not api_key:
        return None
    try:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = requests.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": current_app.config.get("AI_MODEL", "anthropic/claude-3-haiku"),
                "messages": messages,
                "max_tokens": max_tokens,
            },
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]
    except Exception as exc:  # network / auth / parsing issues all fall back gracefully
        current_app.logger.warning(f"OpenRouter call failed, using fallback: {exc}")
        return None


def generate_quotation_draft(scope_text):
    """Returns (items, used_live_ai: bool)."""
    system = (
        "You are an estimator for a Dubai facilities-management and contracting "
        "company. Given a job scope description, draft a short, realistic list of "
        "quotation line items split across material, labour and outsourcing. "
        "Respond ONLY with valid JSON: a list of objects with keys "
        "category (material|labour|outsourcing), description, qty, unit_price "
        "(numbers, AED). No prose, no markdown fences."
    )
    raw = _call_openrouter(f"Job scope: {scope_text}", system=system, max_tokens=500)
    if raw:
        try:
            cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            items = json.loads(cleaned)
            normalized = []
            for it in items:
                normalized.append({
                    "category": it.get("category", "material") if it.get("category") in ITEM_CATEGORIES_SAFE else "material",
                    "description": str(it.get("description", "Item"))[:256],
                    "qty": float(it.get("qty", 1) or 1),
                    "unit_price": float(it.get("unit_price", 0) or 0),
                })
            if normalized:
                return normalized, True
        except Exception as exc:
            current_app.logger.warning(f"Could not parse AI quotation JSON, using fallback: {exc}")
    return _fallback_quotation_items(scope_text), False


ITEM_CATEGORIES_SAFE = ("material", "labour", "outsourcing")


def generate_completion_report(job, scope_text, items_summary):
    system = (
        "You write short, professional job-completion reports for a Dubai "
        "facilities-management company, addressed to the client. Plain text, "
        "3 short paragraphs max: work performed, current status / quality "
        "confirmation, and next steps or warranty note. No markdown."
    )
    prompt = (
        f"Original job scope: {scope_text}\n"
        f"Work order items: {items_summary}\n"
        f"Completion percentage recorded: {job.percent_complete}%\n"
        "Write the completion report now."
    )
    raw = _call_openrouter(prompt, system=system, max_tokens=400)
    if raw:
        return raw.strip(), True

    return (
        f"This report confirms completion of the work order covering: {scope_text}. "
        f"Our team recorded {job.percent_complete}% completion against the agreed scope, "
        f"with materials and labour executed as per the approved quotation ({items_summary}).\n\n"
        "All work was carried out by our supervised technician team in line with "
        "BuildNFix Group's quality procedures, and the site has been inspected and "
        "verified by the assigned supervisor prior to handover.\n\n"
        "Please find the digital sign-off attached. Standard workmanship warranty "
        "terms apply from the completion date above; contact our coordination team "
        "for any follow-up service."
    ), False
