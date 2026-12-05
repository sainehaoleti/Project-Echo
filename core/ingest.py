import hashlib, io, json, re, time, datetime
from pypdf import PdfReader
from docx import Document as DocxDocument
from psycopg.types.json import Jsonb
from pgvector import Vector

from core.db import get_conn
from core.llm import generate, embed
from core.config import EXTRACT_MODEL

EXTRACT_PROMPT = """You extract organizational knowledge from a document excerpt.
Return ONLY a JSON array. Each item is one knowledge unit with these keys:
- "type": one of "decision", "event", "issue", "solution", "update"
- "summary": 1-3 self-contained sentences. Always name the project and people; never rely on pronouns.
- "rationale": the reasoning, cause or reason if stated, otherwise ""
- "entities": list of people, projects, systems and vendors mentioned
- "event_date": YYYY-MM-DD if a specific date is stated, otherwise null
Rules: use ONLY facts stated in the excerpt. Do not invent anything. Skip filler. Create a separate unit for every deadline, budget, cost, date commitment, owner assignment and decision, even when several appear in one paragraph. If nothing useful, return [].

Project: {project}
File: {filename}
Excerpt:
\"\"\"
{chunk}
\"\"\"
"""

def read_text(filename, data):
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if name.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)
    return data.decode("utf-8", errors="ignore")

def chunk_text(text, max_chars=5000):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for p in paras:
        if len(current) + len(p) + 2 <= max_chars:
            current = f"{current}\n\n{p}" if current else p
        else:
            if current:
                chunks.append(current)
            current = p
    if current:
        chunks.append(current)
    return chunks

def parse_json_list(raw):
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        data = json.loads(raw)
    except Exception:
        return []
    return data if isinstance(data, list) else []

def parse_date(value):
    try:
        return datetime.date.fromisoformat(str(value))
    except Exception:
        return None

def extract_doc_date(text):
    m = re.search(r"Date:\s*(\d{4}-\d{2}-\d{2})", text[:1500])
    return parse_date(m.group(1)) if m else None

def extract_units(chunk, project, filename):
    prompt = EXTRACT_PROMPT.format(project=project, filename=filename, chunk=chunk)
    raw = generate(prompt, model=EXTRACT_MODEL, json_mode=True, temperature=0.1)
    units = []
    for u in parse_json_list(raw):
        if isinstance(u, dict) and u.get("summary"):
            units.append(u)
    return units

def ingest_document(workspace_id, project, filename, data, folder=None, access_level="all"):
    file_hash = hashlib.sha256(data).hexdigest()

    with get_conn() as conn:
        existing = conn.execute(
            "select id from documents where workspace_id=%s and file_hash=%s",
            (workspace_id, file_hash),
        ).fetchone()
        if existing:
            return {"filename": filename, "status": "duplicate", "units": 0, "doc_id": existing[0]}
        doc_id = conn.execute(
            """insert into documents (workspace_id, project, filename, folder, file_hash, status, access_level)
               values (%s,%s,%s,%s,%s,'processing',%s) returning id""",
            (workspace_id, project, filename, folder, file_hash, access_level),
        ).fetchone()[0]

    try:
        text = read_text(filename, data)
        if not text.strip():
            raise ValueError("No readable text found in file")

        with get_conn() as conn:
            conn.execute("update documents set doc_date=%s where id=%s",
                         (extract_doc_date(text) or datetime.date.today(), doc_id))

        units = []
        for i, chunk in enumerate(chunk_text(text), start=1):
            for u in extract_units(chunk, project, filename):
                u["section_ref"] = f"section {i}"
                units.append(u)

        with get_conn() as conn:
            for u in units:
                rationale = u.get("rationale") or ""
                vec = embed(f"{u.get('type','')}: {u['summary']} {rationale}")
                conn.execute(
                    """insert into knowledge_units
                       (document_id, workspace_id, project, type, summary, rationale,
                        entities, event_date, section_ref, embedding)
                       values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (doc_id, workspace_id, project, u.get("type"), u["summary"], rationale,
                     Jsonb(u.get("entities") or []), parse_date(u.get("event_date")),
                     u.get("section_ref"), Vector(vec)),
                )
                time.sleep(0.2)
            conn.execute("update documents set status='processed' where id=%s", (doc_id,))
        return {"filename": filename, "status": "processed", "units": len(units), "doc_id": doc_id}

    except Exception as e:
        with get_conn() as conn:
            conn.execute("update documents set status='failed' where id=%s", (doc_id,))
        return {"filename": filename, "status": "failed", "units": 0, "doc_id": doc_id, "error": str(e)}