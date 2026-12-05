import json, re
from pgvector import Vector
from core.db import get_conn
from core.llm import generate, embed
from core.config import EXTRACT_MODEL

MIN_SIM = 0.60
KEYWORD_RELAX = 0.08
RRF_K = 60
REFUSAL = "I couldn't find this in the knowledge base."

REWRITE_PROMPT = """Rewrite the final user question as a standalone search query, resolving pronouns and references using the conversation. Return only the query text.

Conversation:
{convo}

Final question: {question}"""

ANSWER_PROMPT = """You are Echo, an organizational memory assistant.
Answer the question using ONLY the numbered evidence below. Do not use outside knowledge.
Cite evidence numbers in the answer text like [1] or [2].
Evidence marked SUPERSEDED has been replaced by newer information: never present it as current, and mention it only to explain a change.
If the evidence does not answer the question, set "answer" to "{refusal}" and "used" to [].

Evidence:
{evidence}

Question: {question}

Return ONLY JSON: {{"answer": "...", "used": [1, 2], "confidence": "high|medium|low"}}"""

COLS = ("u.id, u.project, u.type, u.summary, u.rationale, u.event_date, u.section_ref, "
        "u.status, u.entities, d.filename, d.id as doc_id, d.access_level, d.doc_date")


def parse_json(raw):
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        return json.loads(raw)
    except Exception:
        return None


def _rows(cur):
    cols = [c.name for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def _keyword_query(text):
    words = []
    for w in re.findall(r"[A-Za-z0-9]{3,}", (text or "").lower()):
        if w not in words:
            words.append(w)
    return " | ".join(words[:8])


def search_units(workspace_id, query, k=6, exclude_project=None, min_sim=0.0, levels=None, types=None):
    """Hybrid search: vector similarity + keyword match, merged with reciprocal rank fusion."""
    qv = Vector(embed(query, task="RETRIEVAL_QUERY"))
    where = "u.workspace_id = %s and u.embedding is not null"
    params = [workspace_id]
    if exclude_project:
        where += " and u.project <> %s"
        params.append(exclude_project)
    if levels:
        where += " and d.access_level = any(%s)"
        params.append(list(levels))
    if types:
        where += " and u.type = any(%s)"
        params.append(list(types))

    with get_conn() as conn:
        vec_rows = _rows(conn.execute(
            f"""select {COLS}, 1 - (u.embedding <=> %s) as sim
                from knowledge_units u join documents d on d.id = u.document_id
                where {where} order by u.embedding <=> %s limit %s""",
            [qv] + params + [qv, k * 2]))

    kw_ids = []
    tsq = _keyword_query(query)
    if tsq:
        try:
            with get_conn() as conn:
                kw_rows = _rows(conn.execute(
                    f"""select u.id,
                               ts_rank(to_tsvector('english', u.summary || ' ' || coalesce(u.rationale,'')),
                                       to_tsquery('english', %s)) as rank
                        from knowledge_units u join documents d on d.id = u.document_id
                        where {where}
                          and to_tsvector('english', u.summary || ' ' || coalesce(u.rationale,''))
                              @@ to_tsquery('english', %s)
                        order by rank desc limit %s""",
                    [tsq] + params + [tsq, k * 2]))
            kw_ids = [r["id"] for r in kw_rows]
        except Exception:
            kw_ids = []

    by_id = {r["id"]: r for r in vec_rows}
    missing = [i for i in kw_ids if i not in by_id]
    if missing:
        with get_conn() as conn:
            extra = _rows(conn.execute(
                f"""select {COLS}, 1 - (u.embedding <=> %s) as sim
                    from knowledge_units u join documents d on d.id = u.document_id
                    where u.id = any(%s)""", (qv, missing)))
        for r in extra:
            by_id[r["id"]] = r

    score = {}
    for rank, r in enumerate(vec_rows):
        score[r["id"]] = score.get(r["id"], 0) + 1 / (RRF_K + rank + 1)
    for rank, uid in enumerate(kw_ids):
        score[uid] = score.get(uid, 0) + 1 / (RRF_K + rank + 1)

    kw_set = set(kw_ids)
    out = []
    for uid in sorted(score, key=score.get, reverse=True):
        r = by_id[uid]
        r["sim"] = float(r["sim"])
        r["event_date"] = str(r["event_date"]) if r["event_date"] else None
        r["doc_date"] = str(r["doc_date"]) if r["doc_date"] else None
        r["keyword_hit"] = uid in kw_set
        gate = min_sim - KEYWORD_RELAX if r["keyword_hit"] else min_sim
        if r["sim"] >= gate:
            out.append(r)
    return out[:k]


def rewrite_query(question, history):
    if not history:
        return question
    convo = "\n".join(f"{m['role']}: {m['content']}" for m in history[-6:])
    out = generate(REWRITE_PROMPT.format(convo=convo, question=question),
                   model=EXTRACT_MODEL, temperature=0)
    return (out or question).strip()


def answer_question(workspace_id, question, history=None, levels=None):
    history = history or []
    search_query = rewrite_query(question, history)
    hits = search_units(workspace_id, search_query, k=6, min_sim=MIN_SIM, levels=levels)
    empty = {"answer": REFUSAL, "sources": [], "confidence": "none", "search_query": search_query}
    if not hits:
        return empty

    lines = []
    for i, h in enumerate(hits, start=1):
        flag = ", SUPERSEDED" if h.get("status") == "superseded" else ""
        lines.append(f"[{i}] ({h['project']}, {h['type']}, document dated {h['doc_date'] or 'unknown'}{flag}) "
                     f"{h['summary']} Reason: {h['rationale'] or 'n/a'}")
    raw = generate(ANSWER_PROMPT.format(refusal=REFUSAL, evidence="\n".join(lines), question=question),
                   json_mode=True, temperature=0.1)
    data = parse_json(raw)
    if not isinstance(data, dict):
        return empty

    used = [n for n in data.get("used", []) if isinstance(n, int) and 1 <= n <= len(hits)]
    if not used:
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