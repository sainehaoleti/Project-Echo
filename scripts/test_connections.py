import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.llm import generate, embed
from core.db import get_conn
from core.config import EMBED_DIM

print("1. Testing Gemini text...")
print("   ", generate("Reply with exactly: Echo is alive"))

print("2. Testing embeddings...")
v = embed("memory leak in file upload service")
print("    dimension:", len(v), "(expected", EMBED_DIM, ")")

print("3. Testing database...")
with get_conn() as conn:
    rows = conn.execute("select id, name from workspaces").fetchall()
    print("    workspaces:", rows)

print("All connections OK")