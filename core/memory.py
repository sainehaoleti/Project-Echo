from core.db import get_conn
from core.llm import generate
from core.retrieve import parse_json

NEIGHBOR_MIN_SIM = 0.72
VALID = ("supersedes", "contradicts", "extends", "duplicate")

REL_PROMPT = """You maintain an organization's memory. Compare ONE focus fact with OTHER recorded facts about the same project. Each fact shows the date of the document it came from.

FOCUS FACT (document dated {fdate}, file {ffile}):
{focus}

OTHER FACTS:
{others}

For each other fact, choose exactly one relation:
- "supersedes": both facts give a value for the same thing (deadline, budget, decision, owner...) and the value changed deliberately, so the later-dated document replaces the earlier one.
- "contradicts": both give incompatible values for the same thing, but it is NOT a clear deliberate update (for example a later document repeats an outdated value).
- "extends": adds detail on the same topic without replacing it.
- "duplicate": says the same thing.
- "unrelated": a different topic.
Use only the text above. Do not guess.

Return ONLY JSON: {{"relations": [{{"id": <other fact id>, "relation": "...", "explanation": "one sentence"}}]}}"""


def _rows(cur):
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def analyze_document(workspace_id, doc_id):
    """Compare a document's facts with other facts of the same project."""
    log = []
    with get_conn() as conn:
        units = _rows(conn.execute(
            """select u.id, u.project, u.summary, d.filename, d.doc_date
               from knowledge_units u join documents d on d.id = u.document_id
               where u.document_id = %s and u.embedding is not null""", (doc_id,)))

    for u in units:
        with get_conn() as conn:
            others = _rows(conn.execute(
                """select o.id, o.summary, d.filename, d.doc_date,
                          1 - (o.embedding <=> f.embedding) as sim
                   from knowledge_units f
                   join knowledge_units o on o.workspace_id = f.workspace_id
                        and o.project = f.project
                        and o.document_id <> f.document_id
                        and o.embedding is not null
                   join documents d on d.id = o.document_id
                   where f.id = %s
                   order by o.embedding <=> f.embedding
                   limit 4""", (u["id"],)))
        others = [o for o in others if float(o["sim"]) >= NEIGHBOR_MIN_SIM]
        if not others:
            continue

        by_id = {o["id"]: o for o in others}
        listing = "\n".join(
            f"id={o['id']} | document dated {o['doc_date'] or 'unknown'} | "
            f"file {o['filename']} | {o['summary']}" for o in others)
        raw = generate(REL_PROMPT.format(fdate=u["doc_date"] or "unknown", ffile=u["filename"],
                                         focus=u["summary"], others=listing),
                       json_mode=True, temperature=0)
        data = parse_json(raw)
        if not isinstance(data, dict):
            continue

        for r in data.get("relations", []):
            rel = r.get("relation")
            try:
                o = by_id.get(int(r.get("id")))
            except Exception:
                continue
            if not o or rel not in VALID:
                continue

            fd, od = u["doc_date"], o["doc_date"]
            focus_newer = (fd is None) or (od is None) or (fd >= od)
            newer_id, older_id = (u["id"], o["id"]) if focus_newer else (o["id"], u["id"])

            with get_conn() as conn:
                seen = conn.execute(
                    """select 1 from relations
                       where (unit_a=%s and unit_b=%s) or (unit_a=%s and unit_b=%s)""",
                    (newer_id, older_id, older_id, newer_id)).fetchone()
                if seen:
                    continue
                conn.execute(
                    "insert into relations (unit_a, unit_b, relation, explanation) values (%s,%s,%s,%s)",
                    (newer_id, older_id, rel, r.get("explanation", "")))
                if rel == "supersedes":
                    conn.execute("update knowledge_units set status='superseded' where id=%s", (older_id,))
                elif rel == "contradicts":
                    conn.execute(
                        "update knowledge_units set status='conflicting' where id = any(%s) and status='active'",
                        ([newer_id, older_id],))
            log.append(f"{rel}: {u['filename']} vs {o['filename']} - {r.get('explanation', '')}")
    return log


def get_timeline(workspace_id, project):
    with get_conn() as conn:
        events = _rows(conn.execute(
            """select u.id, u.type, u.summary, u.status, d.filename, d.doc_date
               from knowledge_units u join documents d on d.id = u.document_id
               where u.workspace_id = %s and u.project = %s
                     and u.type in ('decision', 'update', 'event')
               order by d.doc_date nulls last, u.id""", (workspace_id, project)))
        conflicts = _rows(conn.execute(
            """select r.explanation,
                      ua.summary as summary_a, d_a.filename as file_a, d_a.doc_date as date_a,
                      ub.summary as summary_b, d_b.filename as file_b, d_b.doc_date as date_b
               from relations r
               join knowledge_units ua on ua.id = r.unit_a
               join documents d_a on d_a.id = ua.document_id
               join knowledge_units ub on ub.id = r.unit_b
               join documents d_b on d_b.id = ub.document_id
               where r.relation = 'contradicts' and ua.workspace_id = %s and ua.project = %s""",
            (workspace_id, project)))
    return {"events": events, "conflicts": conflicts}