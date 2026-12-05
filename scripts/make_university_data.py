import os

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_data")

FILES = {
"greenfield/timetable/Timetable_Pilot_Report_Aug.txt": """ACADEMIC TIMETABLE SYSTEM - PILOT REPORT
Prepared by: Dr. Lakshmi Narayan (IT Cell Coordinator)
Date: 2026-08-20

1. Summary
The Timetable project piloted automated timetable generation for the Department of Computer Science for the July semester. Faculty feedback was positive.

2. Problem found during the pilot
In the first two weeks the schedule produced repeated clashes: the same lab was booked for two batches at the same hour and some faculty members were assigned to overlapping periods. Dr. Lakshmi Narayan traced the cause to the manual merging of department spreadsheets, which carried no information about room capacity or faculty availability, so conflicts only surfaced after the timetable was published.

3. Fix
On 2026-08-14 the team replaced spreadsheet merging with a constraint-based scheduler that treats rooms, batches and faculty availability as hard constraints, plus a nightly validation job that flags double bookings before publication. Clashes fell from 38 in week one to 2 by week four.

4. Recommendation
Any process that allocates shared rooms or people should use constraint checking and automated validation rather than manual spreadsheet merging.
""",

"greenfield/timetable/Timetable_Faculty_Committee_Sep.txt": """TIMETABLE PROJECT - FACULTY COMMITTEE MEETING
Date: 2026-09-10
Attendees: Prof. Meenakshi Rao (Dean Academics), Dr. Lakshmi Narayan, Suresh Kumar (Registrar), Divya Menon (Finance Officer)

Agenda: Decide whether to extend the automated timetable system to all departments.

Discussion: The pilot cut clashes sharply. Suresh Kumar raised the cost of licensing a commercial scheduler. Dr. Lakshmi Narayan proposed building on the existing open-source constraint solver instead, which avoids licence fees and lets the IT Cell maintain it.

Decision: Prof. Meenakshi Rao approved rolling out the in-house constraint-based scheduler to all departments, rather than buying a commercial product. Reasons: no licence fee, proven in the pilot, and maintainable by the IT Cell.

Plan: The delivery deadline for the university-wide rollout is 2026-12-15. The approved budget is Rs 3,00,000.
""",

"greenfield/timetable/Timetable_Status_Meeting_Oct.txt": """TIMETABLE PROJECT - STATUS MEETING
Date: 2026-10-14
Attendees: Dr. Lakshmi Narayan, Suresh Kumar, Divya Menon

Progress: Six of nine departments are onboarded.

Schedule update: Because several departments sent incomplete faculty availability data, the team agreed to move the rollout deadline from 2026-12-15 to 2027-01-31.
""",

"greenfield/timetable/Timetable_Steering_Update_Nov.txt": """TIMETABLE PROJECT - STEERING UPDATE
Date: 2026-11-09
Prepared by: Dr. Lakshmi Narayan

The additional data cleaning and training sessions for departments require extra effort, so the project budget has been revised from Rs 3,00,000 to Rs 4,50,000. The rollout deadline remains 2027-01-31. Prof. Meenakshi Rao approved the revised budget.
""",

"greenfield/timetable/Timetable_Email_Procurement_Nov.txt": """From: Divya Menon
To: Timetable project team
Date: 2026-11-18
Subject: Purchase approvals

Reminder: the Timetable project budget is Rs 3,00,000, so please route any new purchase requests through me before ordering.
""",

"greenfield/exams/ExamCell_Kickoff_Oct.txt": """EXAM CELL PROJECT - KICKOFF NOTES
Date: 2026-10-20
Attendees: Rahul Verma (Controller of Examinations), Prof. Meenakshi Rao, Anita Joseph (Exam Cell Coordinator)

The Exam Cell project will prepare the December semester examination schedule and invigilation roster for all departments.

Plan: The exam schedule must be published by 2026-11-30. The budget is Rs 80,000.

Decision: For this semester the exam schedule and invigilation roster will be prepared in shared spreadsheets, since the team is small and the exams are three weeks away. Rahul Verma will own the roster.
""",

"greenfield_live/ExamCell_Incident_Roster_Clashes.txt": """EXAM CELL PROJECT - INCIDENT REPORT
Date: 2026-11-26
Reported by: Anita Joseph
Severity: High

Summary: The draft December examination schedule contains repeated clashes. The same examination hall is allocated to two papers in the same session, and several invigilators are assigned to overlapping sessions. The roster is assembled by hand from department spreadsheets that do not record hall capacity or staff availability, so the clashes are only noticed after the draft is circulated.

Impact: Publication of the schedule on 2026-11-30 is at risk.

Next step: Rahul Verma to investigate how to prevent double bookings.
""",
}

for rel, text in FILES.items():
    path = os.path.join(BASE, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("created", rel)