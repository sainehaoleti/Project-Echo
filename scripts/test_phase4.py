import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from core.ingest import ingest_document
from core.memory import analyze_document, get_timeline
from core.radar import radar_for_document

WORKSPACE_ID = 1
SAMPLE = os.path.join(ROOT, "sample_data")
LABEL = {"active": "CURRENT", "superseded": "SUPERSEDED", "conflicting": "CONFLICT"}


def ingest_folder(project, folder):
    last = None
    for name in sorted(os.listdir(os.path.join(SAMPLE, folder))):
        with open(os.path.join(SAMPLE, folder, name), "rb") as f:
            res = ingest_document(WORKSPACE_ID, project, name, f.read(), folder=folder)
        print(f"{name} -> {res['status']} ({res['units']} units)")
        if res["status"] == "failed":
            print("   ERROR:", res.get("error"))
        if res["status"] == "processed":
            for line in analyze_document(WORKSPACE_ID, res["doc_id"]):
                print("   memory:", line)
            last = res
    return last


def show_timeline(project):
    t = get_timeline(WORKSPACE_ID, project)
    print(f"\n=== MEMORY TIMELINE: {project} ===")
    for e in t["events"]:
        print(f"{e['doc_date']}  [{LABEL.get(e['status'], e['status'])}]  {e['summary']}")
        print(f"            source: {e['filename']}")
    for c in t["conflicts"]:
        print("\nCONFLICT DETECTED")
        print(f"  {c['file_a']} ({c['date_a']}): {c['summary_a']}")
        print(f"  {c['file_b']} ({c['date_b']}): {c['summary_b']}")
        print(f"  Why: {c['explanation']}")


ingest_folder("Atlas", "atlas")
ingest_folder("Beacon", "beacon")
live = ingest_folder("Beacon", "live_demo")

show_timeline("Beacon")
show_timeline("Atlas")

if live:
    print("\n=== ECHO RADAR on the live demo document ===")
    for a in radar_for_document(WORKSPACE_ID, live["doc_id"]):
        print(f"{a['filename']} ({a['confidence']:.0%}): {a['why']}")