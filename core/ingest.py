import hashlib, io, json, re, time, datetime
from pypdf import PdfReader
from docx import Document as DocxDocument
from psycopg.types.json import Jsonb
from pgvector import Vector

from core.db import get_conn
from core.llm import generate, embed
from core.config import EXTRACT_MODEL
from core.storage import make_path, upload_original, delete_original

STORE_ORIGINALS = True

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

PII_PATTERNS = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CARD", re.compile(r"(?<!\d)(?:\d{4}[ -]){3}\d{4}(?!\d)")),
    ("AADHAAR", re.compile(r"(?<!\d)\d{4}\s\d{4}\s\d{4}(?!\d)")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{9}(?!\d)")),
]


def redact_pii(text):
    total = 0
    for label, pat in PII_PATTERNS:
        text, n = pat.subn(f"[{label} REDACTED]", text)
        total += n
    return text, total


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
            return {"filename": filename, "status": "duplicate", "units": 0,
                    "doc_id": existing[0], "redacted": 0}
        doc_id = conn.execute(
            """insert into documents (workspace_id, project, filename, folder, file_hash, status, access_level)
               values (%s,%s,%s,%s,%s,'processing',%s) returning id""",
            (workspace_id, project, filename, folder, file_hash, access_level),
        ).fetchone()[0]

    try:
        text = read_text(filename, data)
        if not text.strip():
            raise ValueError("No readable text found in file")

        doc_date = extract_doc_date(text) or datetime.date.today()
        text, redacted = redact_pii(text)

        storage_path = None
        if STORE_ORIGINALS:
            path = make_path(workspace_id, file_hash, filename)
            if upload_original(path, data, filename):
                storage_path = path

        with get_conn() as conn:
            conn.execute("update documents set doc_date=%s, storage_path=%s where id=%s",
                         (doc_date, storage_path, doc_id))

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
        return {"filename": filename, "status": "processed", "units": len(units),
                "doc_id": doc_id, "redacted": redacted}

    except Exception as e:
        with get_conn() as conn:
            conn.execute("update documents set status='failed' where id=%s", (doc_id,))
        return {"filename": filename, "status": "failed", "units": 0, "doc_id": doc_id,
                "error": str(e), "redacted": 0}


def replace_document(workspace_id, old_doc_id, filename, data, keep_history=False):
    new_hash = hashlib.sha256(data).hexdigest()
    with get_conn() as conn:
        row = conn.execute(
            "select project, folder, access_level, storage_path, file_hash from documents "
            "where id=%s and workspace_id=%s", (old_doc_id, workspace_id)).fetchone()
    if not row:
        return {"filename": filename, "status": "failed", "units": 0, "doc_id": None,
                "error": "Original document not found", "project": None, "redacted": 0}
    project, folder, level, old_path, old_hash = row
    if new_hash == old_hash:
        return {"filename": filename, "status": "duplicate", "units": 0,
                "doc_id": old_doc_id, "project": project, "redacted": 0}

    with get_conn() as conn:
        if keep_history:
            conn.execute("update knowledge_units set status='superseded' where document_id=%s", (old_doc_id,))
            conn.execute("update documents set status='superseded' where id=%s", (old_doc_id,))
        else:
            conn.execute("delete from documents where id=%s", (old_doc_id,))
    if not keep_history and old_path:
        delete_original(old_path)

    res = ingest_document(workspace_id, project, filename, data, folder=folder, access_level=level)
    res["project"] = project
    return res