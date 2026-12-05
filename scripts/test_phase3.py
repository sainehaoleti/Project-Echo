import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from core.ingest import ingest_document
from core.radar import radar_for_document, find_echoes
from core.retrieve import answer_question

WORKSPACE_ID = 1

def show_answer(res):
    print("ANSWER:", res["answer"])
    print("CONFIDENCE:", res["confidence"])
    for s in res["sources"]:
        print(f"   [{s['n']}] {s['filename']} ({s['section']}) - {s['snippet']}")
    print()

# ---------- 1. Automatic Radar on a newly uploaded document ----------
path = os.path.join(ROOT, "sample_data", "live_demo", "Beacon_Incident_Upload_Crashes.txt")
with open(path, "rb") as f:
    res = ingest_document(WORKSPACE_ID, "Beacon", os.path.basename(path), f.read(), folder="live_demo")
print("INGEST:", res, "\n")
if res["status"] == "failed":
    sys.exit("Ingestion failed, fix this first.")

print("=== ECHO RADAR (automatic) ===")
alerts = radar_for_document(WORKSPACE_ID, res["doc_id"])
if not alerts:
    print("No echoes found.")
for a in alerts:
    print(f"FORGOTTEN KNOWLEDGE DISCOVERED  (confidence {a['confidence']:.0%})")
    print(f"  Source : {a['filename']}  [{a['project']}, {a['date']}]")
    print(f"  Why    : {a['why']}")
    print(f"  Action : {a['recommended_action']}")
    for e in a["evidence"]:
        print(f"  - {e}")
    print()

# ---------- 2. Context Radar (user types a current problem) ----------
print("=== ECHO RADAR (context) ===")
echoes = find_echoes(WORKSPACE_ID, "Our upload service keeps crashing because it runs out of memory with large files",
                     exclude_project="Beacon")
print(f"{len(echoes)} echo(es) found; top: {echoes[0]['filename'] if echoes else 'none'}\n")

# ---------- 3. Ask Echo with follow-up and a refusal ----------
print("=== ASK ECHO ===")
history = []
q1 = "Why did we switch from MongoDB to PostgreSQL?"
print("Q:", q1)
r1 = answer_question(WORKSPACE_ID, q1, history)
show_answer(r1)

history += [{"role": "user", "content": q1}, {"role": "assistant", "content": r1["answer"]}]
q2 = "Who approved it?"
print("Q (follow-up):", q2)
show_answer(answer_question(WORKSPACE_ID, q2, history))

q3 = "What is on the cafeteria menu today?"
print("Q (unrelated):", q3)
show_answer(answer_question(WORKSPACE_ID, q3, []))