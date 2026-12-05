import json, re
from pgvector import Vector
from core.db import get_conn
from core.llm import generate, embed
from core.config import EXTRACT_MODEL

MIN_SIM = 0.60
REFUSAL = "I couldn't find this in the knowledge base."

REWRITE_PROMPT = """Rewrite the final user question as a standalone search query, resolving pronouns and references using the conversation. Return only the query text.

Conversation:
{convo}

Final question: {question}"""

ANSWER_PROMPT = """You are Echo, an organizational memory assistant.
Answer the question using ONLY the numbered evidence below. Do not use outside knowledge.
Cite evidence numbers in the answer text like [1] or [2].
If the evidence does not answer the question, set "answer" to "{refusal}" and "used" to [].

Evidence:
{evidence}

Question: {question}

Return ONLY JSON: {{"answer": "...", "used": [1, 2], "confidence": "high|medium|low"}}"""


def parse_json(raw):
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        return json.loads(raw)
    except Exception:
        return None


def search_units(workspace_id, query, k=6, exclude_project=None, min_sim=0.0):
    qv = Vector(embed(query, task="RETRIEVAL_QUERY"))
    sql = """select u.id, u.project, u.type, u.summary, u.rationale, u.event_date,
                    u.section_ref, d.filename, d.id as doc_id,
                    1 - (u.embedding <=> %s) as sim
             from knowledge_units u
             join documents d on d.id = u.document_id
             where u.workspace_id = %s and u.embedding is not null"""
    params = [qv, workspace_id]
    if exclude_project:
        sql += " and u.project <> %s"
        params.append(exclude_project)
    sql += " order by u.embedding <=> %s limit %s"
    params += [qv, k]

    with get_conn() as conn:
        cur = conn.execute(sql, params)
        cols = [c.name for c in cur.description]
        rows = [dict(zip(cols, r)) for r in cur.fetchall()]

    for r in rows:
        r["sim"] = float(r["sim"])
        r["event_date"] = str(r["event_date"]) if r["event_date"] else None
    return [r for r in rows if r["sim"] >= min_sim]


def rewrite_query(question, history):
    if not history:
        return question
    convo = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
    out = generate(REWRITE_PROMPT.format(convo=convo, question=question),
                   model=EXTRACT_MODEL, temperature=0)
    return (out or question).strip()


def answer_question(workspace_id, question, history=None):
    history = history or []
    search_query = rewrite_query(question, history)
    hits = search_units(workspace_id, search_query, k=6, min_sim=MIN_SIM)
    empty = {"answer": REFUSAL, "sources": [], "confidence": "none", "search_query": search_query}
    if not hits:
        return empty

    evidence = "\n".join(
        f"[{i}] ({h['project']}, {h['type']}, {h['event_date'] or 'undated'}) "
        f"{h['summary']} Reason: {h['rationale'] or 'n/a'}"
        for i, h in enumerate(hits, start=1)
    )
    raw = generate(ANSWER_PROMPT.format(refusal=REFUSAL, evidence=evidence, question=question),
                   json_mode=True, temperature=0.1)
    data = parse_json(raw)
    if not isinstance(data, dict):
        return empty

    used = [n for n in data.get("used", []) if isinstance(n, int) and 1 <= n <= len(hits)]
    if not used:  # nothing verifiable was cited, so refuse instead of guessing
        return empty

    sources, seen = [], set()
    for n in sorted(set(used)):
        h = hits[n - 1]
        sources.append({"n": n, "filename": h["filename"], "project": h["project"],
                        "section": h["section_ref"], "snippet": h["summary"]})
        seen.add(h["id"])

    with get_conn() as conn:
        conn.execute("update knowledge_units set retrieval_count = retrieval_count + 1 where id = any(%s)",
                     (list(seen),))

    return {"answer": data.get("answer") or REFUSAL, "sources": sources,
            "confidence": data.get("confidence", "medium"), "search_query": search_query}