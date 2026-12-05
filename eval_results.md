# Project Echo - Evaluation Results

Run on 2026-12-05 · models: `gemini-3.8-flash` (answers, radar, judge), `gemini-3.5-flash-lite` (extraction), `gemini-embedding-2` (embeddings) · 12 answerable questions, 4 unanswerable, 2 workspaces

| Metric | Result |
|---|---|
| Retrieval Recall@3 | 8/12 (67%) |
| Retrieval Recall@5 | 8/12 (67%) |
| Mean reciprocal rank (MRR) | 0.67 |
| Questions answered (not refused) | 8/12 (67%) |
| Answer correctness (expected facts present) | 8/12 (67%) |
| Citation accuracy (cited the right document) | 8/8 (100%) |
| Faithfulness (LLM-as-judge, no unsupported claims) | 8/8 (100%) |
| Correct refusal of unanswerable questions | 4/4 (100%) |
| Memory evolution and conflict checks | 2/6 (33%) |
| Radar finds the forgotten solution | 1/2 (50%) |
| Radar avoids false alarms | 2/2 (100%) |
| Role-based access checks | 5/5 (100%) |
| Average answer latency | 19.6 s |

## Per-question results

| Question | Retrieved in top 5 | Facts correct | Right source cited | Faithful |
|---|---|---|---|---|
| Why did we switch from MongoDB to PostgreSQL? | yes | yes | yes | yes |
| Who approved the migration to PostgreSQL? | yes | yes | yes | yes |
| What is the current Beacon deadline? | yes | yes | yes | yes |
| What is the current budget of Project Beacon? | yes | yes | yes | yes |
| How did Atlas fix its memory problem? | yes | yes | yes | yes |
| Who found the cause of the Atlas memory growth? | yes | yes | yes | yes |
| What was the original Beacon deadline? | yes | yes | yes | yes |
| Which database does Beacon use and why? | yes | yes | yes | yes |
| Why did we choose an in-house timetable scheduler? | no | no | no | - |
| What is the current Timetable project budget? | no | no | no | - |
| How did the Timetable team fix room clashes? | no | no | no | - |
| What is the Timetable rollout deadline? | no | no | no | - |

## Memory, radar and access checks

| Check | Result |
|---|---|
| Outdated budget email flagged as conflict (NovaTech) | pass |
| Kickoff deadline (Dec 10) marked superseded | pass |
| October deadline (Jan 5) marked superseded | FAIL |
| Outdated budget email flagged as conflict (Greenfield) | FAIL |
| Committee deadline (Dec 15) marked superseded | FAIL |
| Committee budget (Rs 3,00,000) marked superseded | FAIL |
| Finds Q2_Technical_Report.txt for Beacon_Incident_Upload_Crashes.txt | pass |
| Finds Timetable_Pilot_Report_Aug.txt for ExamCell_Incident_Roster_Clashes.txt | FAIL |
| No false alarm for unrelated text: We are planning the annual sports day, inc... | pass |
| No false alarm for unrelated text: The canteen contract is up for renewal and... | pass |
| Intern cannot see the manager-only architecture review | pass |
| Intern cannot see the engineering report | pass |
| Engineer sees the engineering report | pass |
| Engineer cannot see the manager-only review | pass |
| Manager sees the architecture review | pass |

_Faithfulness is judged by an LLM against the extracted knowledge of the cited documents, so it is an estimate, not a proof._