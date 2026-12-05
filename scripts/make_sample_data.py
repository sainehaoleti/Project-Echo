import os

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_data")

FILES = {
"atlas/Q2_Technical_Report.txt": """PROJECT ATLAS - Q2 2026 TECHNICAL REPORT
Prepared by: Priya Nair (Engineering Lead)
Date: 2026-06-28

1. Summary
Atlas, the customer document portal, completed its Q2 milestones. The search module shipped on 2026-05-20 and onboarding of the first three pilot customers finished on 2026-06-15.

2. Delivery metrics
Sprint velocity averaged 42 points. Test coverage rose from 61% to 74%. Two minor releases went to production.

3. Engineering notes
In early June the document intake service began restarting several times a day on production. Memory usage on the pods climbed steadily until the container was killed by the platform. Rahul Mehta profiled the service on 2026-06-09 and found the cause: every uploaded file was read fully into memory and held by a cache that was never cleared, so large files caused unbounded heap growth. The fix, deployed on 2026-06-12, replaced the in-memory handling with streamed chunked processing (64 KB chunks written straight to object storage) and removed the cache. After the change memory stayed flat and the restarts stopped. Rahul recommends streaming for any service that handles large files.

4. Risks
Pilot customer growth may require additional database capacity in Q3.
""",

"atlas/Architecture_Review_Feb.txt": """PROJECT ATLAS - ARCHITECTURE REVIEW MEETING
Date: 2026-02-12
Attendees: Priya Nair, Rahul Mehta, Karan Shah (CTO), Ananya Rao

Agenda: Choose the primary database for Atlas.

Discussion: Atlas started on MongoDB. The reporting features planned for Q2 need joins across customers, documents and usage records. Ananya showed that the equivalent aggregation pipelines were slow and hard to maintain. PostgreSQL was proposed as an alternative. Vendor X's managed MongoDB plan was also considered, but its cost was expected to rise 40% at pilot scale.

Decision: Karan Shah approved migrating the primary database from MongoDB to PostgreSQL. Reasons: relational joins for reporting, lower cost, and the team's existing SQL skills. The migration is planned for March 2026.

Action items: Rahul to draft the migration plan by 2026-02-20.
""",

"beacon/Kickoff_Notes.txt": """PROJECT BEACON - KICKOFF NOTES
Date: 2026-09-01
Attendees: Meera Iyer (Project Manager), Arjun Das, Sana Khan, Karan Shah

Beacon is a customer feedback platform that lets support agents upload screenshots and files to tickets.

Plan: The delivery deadline is 2026-12-10. The approved budget is Rs 5,00,000. The team has four engineers. Arjun Das leads the backend and Sana Khan leads the frontend.

Decision: Beacon will use PostgreSQL, following the choice made on Atlas.

Next steps: Arjun to set up the repository and CI by 2026-09-08.
""",

"beacon/Status_Meeting_Oct.txt": """PROJECT BEACON - STATUS MEETING
Date: 2026-10-15
Attendees: Meera Iyer, Arjun Das, Sana Khan

Progress: Ticket creation and the agent dashboard are complete. File upload is in development.

Schedule update: Because the integration with the customer's helpdesk system took longer than expected, the team agreed to move the delivery deadline from 2026-12-10 to 2027-01-05.

Risks: The helpdesk API is rate limited, which may slow testing.
""",

"beacon/Steering_Update_Nov.txt": """PROJECT BEACON - STEERING COMMITTEE UPDATE
Date: 2026-11-12
Prepared by: Meera Iyer

The steering committee reviewed Beacon's progress. Additional reporting features were requested by the customer, so the delivery deadline is now 2027-01-20. The project budget has been revised to Rs 7,00,000 to cover the extra work.

Status: The agent dashboard was released to staging. The file upload feature is in testing.
""",

"beacon/Email_Budget_Reminder.txt": """From: Arjun Das
To: Beacon engineering team
Date: 2026-11-20
Subject: Tooling reminder

Team, a reminder that our budget for Project Beacon is Rs 5,00,000, so please avoid signing up for any new paid tools without approval from Meera.
""",

"live_demo/Beacon_Incident_Upload_Crashes.txt": """PROJECT BEACON - INCIDENT REPORT
Date: 2026-11-25
Reported by: Sana Khan
Severity: High

Summary: Since 2026-11-22 the Beacon upload API has crashed repeatedly in staging when agents attach large screenshots and PDFs. The service goes out of memory and is killed by the platform every few hours. Support agents lose their uploads.

Observations: Memory usage grows steadily during the day and never drops back. Crashes become more frequent with files above 20 MB. Restarting the pod gives only temporary relief.

Impact: The customer demo scheduled for 2026-12-15 is at risk.

Next step: Arjun Das to investigate the root cause.
""",
}

for rel, text in FILES.items():
    path = os.path.join(BASE, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("created", rel)