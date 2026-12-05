from core.db import get_conn
from core.llm import generate
from core.retrieve import search_units, parse_json

CAND_MIN_SIM = 0.65
CONF_MIN = 0.6
FOCUS_TYPES = ("issue", "event", "update", "decision")

RADAR_PROMPT = """You are Echo Radar, which finds forgotten organizational knowledge that could help with a current situation.

CURRENT SITUATION:
{problem}

HISTORICAL CANDIDATES:
{cands}

For each candidate decide whether it is genuinely useful for the current situation: the same kind of problem, similar symptoms or root cause, or a solution or decision that applies. Similar wording alone is NOT enough.
Rules: use ONLY facts stated in the candidates and the situation. Do not invent details. Present matches as potentially useful, not guaranteed fixes.

Return ONLY JSON:
{{"matches": [{{"id": <candidate id>, "relevant": true or false, "why": "one or two sentences on why it is relevant", "recommended_action": "one sentence", "confidence": 0.0 to 1.0}}]}}"""


def find_echoes(workspace_id, problem_text, exclude_project=None, trigger_doc=None,
                save=False, levels=None, types=None):
    cands = search_units(workspace_id, problem_text, k=8, exclude_project=exclude_project,
                         min_sim=CAND_MIN_SIM, levels=levels, types=types)
    if not cands:
        return []

    by_id = {c["id"]: c for c in cands}
    lines = "\n".join(
        f"id={c['id']} | {c['project']} | {c['type']} | {c['event_date'] or c['doc_date'] or 'undated'} | "
        f"source: {c['filename']} | {c['summary']} Reason: {c['rationale'] or 'n/a'}"
        for c in cands)
    data = parse_json(generate(RADAR_PROMPT.format(problem=problem_text, cands=lines),
                               json_mode=True, temperature=0.1))
    if not isinstance(data, dict):
        return []

    groups = {}
    for m in data.get("matches", []):
        try:
            cid, conf = int(m.get("id")), float(m.get("confidence", 0))
        except Exception:
            continue
        if cid not in by_id or not m.get("relevant") or conf < CONF_MIN:
            continue
        c = by_id[cid]
        g = groups.setdefault(c["doc_id"], {
            "doc_id": c["doc_id"], "filename": c["filename"], "project": c["project"],
            "date": c["event_date"] or c["doc_date"], "confidence": 0.0, "why": "",
            "recommended_action": "", "evidence": [], "unit_id": cid,
            "access_level": c["access_level"]})
        g["evidence"].append(c["summary"])
        if conf > g["confidence"]:
            g.update(confidence=conf, why=m.get("why", ""),
                     recommended_action=m.get("recommended_action", ""), unit_id=cid)

    alerts = sorted(groups.values(), key=lambda a: a["confidence"], reverse=True)

    if save and trigger_doc:
        with get_conn() as conn:
            conn.execute("delete from radar_alerts where trigger_doc = %s", (trigger_doc,))
            for a in alerts:
                conn.execute(
                    """insert into radar_alerts
                       (workspace_id, trigger_doc, matched_unit, explanation, recommended_action, confidence)
                       values (%s,%s,%s,%s,%s,%s)""",
                    (workspace_id, trigger_doc, a["unit_id"], a["why"],
                     a["recommended_action"], a["confidence"]))
    return alerts


def radar_for_document(workspace_id, doc_id):
    """Automatic Radar: runs after a document is ingested (searches all access levels, display is filtered by role)."""
    with get_conn() as conn:
        doc = conn.execute("select project from documents where id=%s", (doc_id,)).fetchone()
        rows = conn.execute(
            "select type, summary from knowledge_units where document_id=%s", (doc_id,)).fetchall()
    if not doc or not rows:
        return []
    focus = [r for r in rows if r[0] in FOCUS_TYPES] or rows
    problem = "\n".join(f"- {r[1]}" for r in focus[:6])
    return find_echoes(workspace_id, problem, exclude_project=doc[0],
                       trigger_doc=doc_id, save=True)