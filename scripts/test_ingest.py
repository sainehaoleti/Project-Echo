import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from pgvector import Vector
from core.ingest import ingest_document
from core.llm import embed
from core.db import get_conn

WORKSPACE_ID = 1  # NovaTech Software
SAMPLE = os.path.join(ROOT, "sample_data")

for project in ["atlas", "beacon"]:
    folder = os.path.join(SAMPLE, project)
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), "rb") as f:
            result = ingest_document(WORKSPACE_ID, project.capitalize(), name, f.read(), folder=project)
        print(result)

print("\n--- Radar preview: searching for a current problem ---")
query = "Our upload service keeps crashing because it runs out of memory with large files"
q = Vector(embed(query, task="RETRIEVAL_QUERY"))
with get_conn() as conn:
    rows = conn.execute(
        """select project, type, summary, 1 - (embedding <=> %s) as similarity
           from knowledge_units where workspace_id = %s
           order by embedding <=> %s limit 3""",
        (q, WORKSPACE_ID, q),
    ).fetchall()
for project, type_, summary, sim in rows:
    print(f"[{project}] ({type_}) sim={sim:.2f}\n   {summary}\n")