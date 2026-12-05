import sys, os, json, time, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from core.db import get_conn
from core.llm import generate
from core.retrieve import search_units, answer_question, parse_json, REFUSAL
from core.radar import find_echoes
from core.config import MAIN_MODEL, EXTRACT_MODEL, EMBED_MODEL

ALL = ["all", "engineer", "manager"]
SAMPLE = os.path.join(ROOT, "sample_data")


def ws_id(part):
    with get_conn() as conn:
        row = conn.execute("select id from workspaces where name ilike %s", (f"%{part}%",)).fetchone()
    return row[0]


NOVA, GREEN = ws_id("novatech"), ws_id("greenfield")

# (workspace, question, acceptable source files, any-of expected keywords)
QA = [
    (NOVA, "Why did we switch from MongoDB to PostgreSQL?", ["Architecture_Review_Feb.txt"], ["join", "cost", "sql"]),
    (NOVA, "Who approved the migration to PostgreSQL?", ["Architecture_Review_Feb.txt"], ["karan"]),
    (NOVA, "What is the current Beacon deadline?", ["Steering_Update_Nov.txt"],
     ["2027-01-20", "january 20", "20 january", "jan 20"]),
    (NOVA, "What is the current budget of Project Beacon?", ["Steering_Update_Nov.txt"],
     ["7,00,000", "700000", "7 lakh"]),
    (NOVA, "How did Atlas fix its memory problem?", ["Q2_Technical_Report.txt"], ["stream"]),
    (NOVA, "Who found the cause of the Atlas memory growth?", ["Q2_Technical_Report.txt"], ["rahul"]),
    (NOVA, "What was the original Beacon deadline?", ["Kickoff_Notes.txt", "Status_Meeting_Oct.txt"],
     ["2026-12-10", "december 10", "10 december", "dec 10"]),
    (NOVA, "Which database does Beacon use and why?", ["Kickoff_Notes.txt"], ["postgres"]),
    (GREEN, "Why did we choose an in-house timetable scheduler?", ["Timetable_Faculty_Committee_Sep.txt"],
     ["licen", "in-house", "pilot"]),
    (GREEN, "What is the current Timetable project budget?", ["Timetable_Steering_Update_Nov.txt"],
     ["4,50,000", "450000"]),
    (GREEN, "How did the Timetable team fix room clashes?", ["Timetable_Pilot_Report_Aug.txt"], ["constraint"]),
    (GREEN, "What is the Timetable rollout deadline?",
     ["Timetable_Status_Meeting_Oct.txt", "Timetable_Steering_Update_Nov.txt"],
     ["2027-01-31", "january 31", "31 january", "jan 31"]),
]

UNANSWERABLE = [
    (NOVA, "What is on the cafeteria menu today?"),
    (NOVA, "What is the CEO's salary?"),
    (NOVA, "Who won the cricket world cup?"),
    (GREEN, "What is the Wi-Fi password for the hostel?"),
]

# (label, workspace, file, expected status, summary pattern)
MEM = [
    ("Outdated budget email flagged as conflict (NovaTech)", NOVA, "Email_Budget_Reminder.txt", "conflicting", None),
    ("Kickoff deadline (Dec 10) marked superseded", NOVA, "Kickoff_Notes.txt", "superseded", "%12-10%"),
    ("October deadline (Jan 5) marked superseded", NOVA, "Status_Meeting_Oct.txt", "superseded", "%01-05%"),
    ("Outdated budget email flagged as conflict (Greenfield)", GREEN, "Timetable_Email_Procurement_Nov.txt", "conflicting", None),
    ("Committee deadline (Dec 15) marked superseded", GREEN, "Timetable_Faculty_Committee_Sep.txt", "superseded", "%12-15%"),
    ("Committee budget (Rs 3,00,000) marked superseded", GREEN, "Timetable_Faculty_Committee_Sep.txt", "superseded", "%3,00,000%"),
]

RADAR_POS = [
    (NOVA, "live_demo/Beacon_Incident_Upload_Crashes.txt", "Beacon", "Q2_Technical_Report.txt"),
    (GREEN, "greenfield_live/ExamCell_Incident_Roster_Clashes.txt", "ExamCell", "Timetable_Pilot_Report_Aug.txt"),
]
RADAR_NEG = [
    (NOVA, "We are planning the annual sports day, including trophies, catering and the schedule of races."),
    (GREEN, "The canteen contract is up for renewal and we need to compare vendor menus."),
]


def pct(a, b):
    return f"{a}/{b} ({(100 * a / b) if b else 0:.0f}%)"


def first_rank(rows, expected):
    for i, r in enumerate(rows, start=1):
        if r["filename"] in expected:
            return i
    return None


def evidence_for(ws, filenames):
    with get_conn() as conn:
        rows = conn.execute(
            """select d.filename, u.summary, coalesce(u.rationale, '')
               from knowledge_units u join documents d on d.id = u.document_id
               where u.workspace_id = %s and d.filename = any(%s)""", (ws, list(filenames))).fetchall()
    return "\n".join(f"- ({r[0]}) {r[1]} {r[2]}" for r in rows)


def judge(answer, evidence):
    prompt = f"""You are a strict fact-checker.

EVIDENCE:
{evidence}

ANSWER:
{answer}

Is every factual claim in the ANSWER supported by the EVIDENCE? Ignore citation markers like [1].
Return ONLY JSON: {{"supported": true or false, "unsupported_claims": ["..."]}}"""
    data = parse_json(generate(prompt, json_mode=True, temperature=0))
    return bool(data.get("supported")) if isinstance(data, dict) else False


def mem_check(ws, filename, status, pattern):
    sql = ("select 1 from knowledge_units u join documents d on d.id = u.document_id "
           "where u.workspace_id=%s and d.filename=%s and u.status=%s")
    params = [ws, filename, status]
    if pattern:
        sql += " and u.summary ilike %s"
        params.append(pattern)
    with get_conn() as conn:
        return conn.execute(sql + " limit 1", params).fetchone() is not None


def files_for(ws, query, levels):
    return {r["filename"] for r in search_units(ws, query, k=10, min_sim=0.0, levels=levels)}


# ------------------------------------------------------------------ 1. question answering
print("== 1/5 Question answering ==")
details, ranks, latencies = [], [], []
kw_ok = cite_ok = faith_ok = answered = 0
for ws, question, files, kws in QA:
    d = {"question": question, "retrieved": False, "keywords": False, "cited": False, "faithful": None, "note": ""}
    try:
        rank = first_rank(search_units(ws, question, k=5, min_sim=0.0, levels=ALL), files)
        ranks.append(rank)
        d["retrieved"] = rank is not None
        t0 = time.time()
        res = answer_question(ws, question, [], levels=ALL)
        latencies.append(time.time() - t0)
        if res["answer"] != REFUSAL and res["sources"]:
            answered += 1
            d["keywords"] = any(k.lower() in res["answer"].lower() for k in kws)
            d["cited"] = any(s["filename"] in files for s in res["sources"])
            d["faithful"] = judge(res["answer"], evidence_for(ws, {s["filename"] for s in res["sources"]}))
            kw_ok += d["keywords"]
            cite_ok += d["cited"]
            faith_ok += bool(d["faithful"])
        else:
            d["note"] = "refused"
    except Exception as e:
        ranks.append(None)
        d["note"] = f"error: {str(e)[:80]}"
    print(f"  {'OK ' if d['keywords'] and d['cited'] else 'FAIL'} {question}  {d['note']}")
    details.append(d)
    time.sleep(1)

# ------------------------------------------------------------------ 2. refusals
print("== 2/5 Refusal on unanswerable questions ==")
refuse_ok = 0
for ws, question in UNANSWERABLE:
    try:
        ok = answer_question(ws, question, [], levels=ALL)["answer"].strip() == REFUSAL
    except Exception:
        ok = False
    refuse_ok += ok
    print(f"  {'OK ' if ok else 'FAIL'} {question}")
    time.sleep(1)

# ------------------------------------------------------------------ 3. memory
print("== 3/5 Memory evolution and conflict detection ==")
mem_rows = []
for label, ws, fname, status, pat in MEM:
    ok = mem_check(ws, fname, status, pat)
    mem_rows.append((label, ok))
    print(f"  {'OK ' if ok else 'FAIL'} {label}")

# ------------------------------------------------------------------ 4. radar
print("== 4/5 Echo Radar ==")
radar_hit, radar_rows = 0, []
for ws, rel, proj, expect in RADAR_POS:
    try:
        with open(os.path.join(SAMPLE, *rel.split("/")), encoding="utf-8") as f:
            found = find_echoes(ws, f.read(), exclude_project=proj)
        ok = expect in [a["filename"] for a in found]
    except Exception:
        ok = False
    radar_hit += ok
    radar_rows.append((f"Finds {expect} for {os.path.basename(rel)}", ok))
    print(f"  {'OK ' if ok else 'FAIL'} {radar_rows[-1][0]}")
    time.sleep(1)
radar_neg_ok = 0
for ws, text in RADAR_NEG:
    try:
        ok = len(find_echoes(ws, text)) == 0
    except Exception:
        ok = False
    radar_neg_ok += ok
    radar_rows.append((f"No false alarm for unrelated text: {text[:42]}...", ok))
    print(f"  {'OK ' if ok else 'FAIL'} {radar_rows[-1][0]}")
    time.sleep(1)

# ------------------------------------------------------------------ 5. access control
print("== 5/5 Role-based access ==")
ARCH, TECH = "Architecture_Review_Feb.txt", "Q2_Technical_Report.txt"
q_arch, q_tech = "MongoDB PostgreSQL database decision", "memory leak streaming file upload"
access = [
    ("Intern cannot see the manager-only architecture review", ARCH not in files_for(NOVA, q_arch, ["all"])),
    ("Intern cannot see the engineering report", TECH not in files_for(NOVA, q_tech, ["all"])),
    ("Engineer sees the engineering report", TECH in files_for(NOVA, q_tech, ["all", "engineer"])),
    ("Engineer cannot see the manager-only review", ARCH not in files_for(NOVA, q_arch, ["all", "engineer"])),
    ("Manager sees the architecture review", ARCH in files_for(NOVA, q_arch, ALL)),
]
for label, ok in access:
    print(f"  {'OK ' if ok else 'FAIL'} {label}")

# ------------------------------------------------------------------ report
n = len(QA)
r3 = sum(1 for r in ranks if r and r <= 3)
r5 = sum(1 for r in ranks if r)
mrr = sum((1 / r) for r in ranks if r) / n
mem_pass = sum(ok for _, ok in mem_rows)
acc_pass = sum(ok for _, ok in access)
avg_lat = (sum(latencies) / len(latencies)) if latencies else 0

summary = [
    ("Retrieval Recall@3", pct(r3, n)),
    ("Retrieval Recall@5", pct(r5, n)),
    ("Mean reciprocal rank (MRR)", f"{mrr:.2f}"),
    ("Questions answered (not refused)", pct(answered, n)),
    ("Answer correctness (expected facts present)", pct(kw_ok, n)),
    ("Citation accuracy (cited the right document)", pct(cite_ok, answered)),
    ("Faithfulness (LLM-as-judge, no unsupported claims)", pct(faith_ok, answered)),
    ("Correct refusal of unanswerable questions", pct(refuse_ok, len(UNANSWERABLE))),
    ("Memory evolution and conflict checks", pct(mem_pass, len(MEM))),
    ("Radar finds the forgotten solution", pct(radar_hit, len(RADAR_POS))),
    ("Radar avoids false alarms", pct(radar_neg_ok, len(RADAR_NEG))),
    ("Role-based access checks", pct(acc_pass, len(access))),
    ("Average answer latency", f"{avg_lat:.1f} s"),
]

print("\n==================== SUMMARY ====================")
for k, v in summary:
    print(f"{k:<56}{v}")

md = ["# Project Echo - Evaluation Results", "",
      f"Run on {datetime.date.today().isoformat()} · models: `{MAIN_MODEL}` (answers, radar, judge), "
      f"`{EXTRACT_MODEL}` (extraction), `{EMBED_MODEL}` (embeddings) · "
      f"{n} answerable questions, {len(UNANSWERABLE)} unanswerable, 2 workspaces", "",
      "| Metric | Result |", "|---|---|"]
md += [f"| {k} | {v} |" for k, v in summary]
md += ["", "## Per-question results", "",
       "| Question | Retrieved in top 5 | Facts correct | Right source cited | Faithful |", "|---|---|---|---|---|"]
for d in details:
    faith = "-" if d["faithful"] is None else ("yes" if d["faithful"] else "no")
    md.append(f"| {d['question']} | {'yes' if d['retrieved'] else 'no'} | {'yes' if d['keywords'] else 'no'} | "
              f"{'yes' if d['cited'] else 'no'} | {faith} |")
md += ["", "## Memory, radar and access checks", "", "| Check | Result |", "|---|---|"]
for label, ok in mem_rows + radar_rows + access:
    md.append(f"| {label} | {'pass' if ok else 'FAIL'} |")
md += ["", "_Faithfulness is judged by an LLM against the extracted knowledge of the cited documents, "
       "so it is an estimate, not a proof._"]

with open(os.path.join(ROOT, "eval_results.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(md))
with open(os.path.join(ROOT, "eval_results.json"), "w", encoding="utf-8") as f:
    json.dump({"summary": dict(summary), "questions": details}, f, indent=2)
print("\nSaved eval_results.md and eval_results.json")