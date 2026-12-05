import os, io, re, html, zipfile
import streamlit as st

from core.db import get_conn
from core.ingest import ingest_document
from core.memory import analyze_document, get_timeline
from core.radar import radar_for_document, find_echoes
from core.retrieve import answer_question

st.set_page_config(page_title="Project Echo", page_icon="🧠", layout="wide")

st.markdown("""<style>
.echo-card{border-radius:12px;padding:14px 18px;margin:10px 0;border:1px solid rgba(128,128,128,.25);background:rgba(128,128,128,.07)}
.echo-card.radar{border-left:6px solid #7c5cff}
.echo-card.conflict{border-left:6px solid #e5484d}
.echo-tag{font-size:.78rem;font-weight:700;letter-spacing:.06em;color:#7c5cff}
.echo-card.conflict .echo-tag{color:#e5484d}
.echo-title{font-size:1.05rem;font-weight:600;margin:4px 0 8px}
.echo-src{opacity:.8;font-size:.9rem}
.echo-note{opacity:.65;font-size:.8rem;margin-top:6px}
.tl-item{border-left:3px solid rgba(128,128,128,.35);padding:4px 0 14px 16px;margin-left:8px;position:relative}
.tl-item:before{content:"";position:absolute;left:-8px;top:8px;width:13px;height:13px;border-radius:50%;background:#7c5cff}
.tl-item.superseded:before{background:#8b8b8b}
.tl-item.conflict:before{background:#e5484d}
.tl-item.current:before{background:#30a46c}
.tl-date{font-weight:700;font-size:.85rem;opacity:.85}
.chip{display:inline-block;border-radius:999px;padding:1px 10px;font-size:.72rem;font-weight:700;margin-left:8px}
.chip.current{background:rgba(48,164,108,.18);color:#30a46c}
.chip.superseded{background:rgba(139,139,139,.2)}
.chip.conflict{background:rgba(229,72,77,.18);color:#e5484d}
.tl-item.superseded .tl-text{text-decoration:line-through;opacity:.6}
.tl-src{opacity:.7;font-size:.82rem}
</style>""", unsafe_allow_html=True)

ALLOWED = (".pdf", ".docx", ".txt", ".md")


# ---------------------------------------------------------------- helpers
def esc(x):
    return html.escape(" ".join(str(x).split()))


def q(sql, params=()):
    with get_conn() as conn:
        cur = conn.execute(sql, params)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def run(sql, params=()):
    with get_conn() as conn:
        conn.execute(sql, params)


def list_projects(ws):
    rows = q("select distinct project from documents where workspace_id=%s and project is not null order by project", (ws,))
    return [r["project"] for r in rows]


def get_docs(ws):
    return q("""select d.id, d.filename, d.project, d.folder, d.status, d.doc_date, count(u.id) as units
                from documents d left join knowledge_units u on u.document_id = d.id
                where d.workspace_id = %s
                group by d.id order by d.doc_date nulls last, d.id""", (ws,))


def get_stats(ws):
    return q("""select
        (select count(*) from documents where workspace_id=%s) as docs,
        (select count(*) from knowledge_units where workspace_id=%s) as units,
        (select count(*) from radar_alerts where workspace_id=%s) as echoes,
        (select count(*) from knowledge_units where workspace_id=%s and status='conflicting') as conflicts,
        (select count(*) from knowledge_units where workspace_id=%s and retrieval_count=0) as dormant""",
             (ws, ws, ws, ws, ws))[0]


def expand_uploads(files, project_input):
    items = []
    for f in files:
        name, data = f.name, f.getvalue()
        if name.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for info in z.infolist():
                        if info.is_dir() or info.filename.startswith("__MACOSX"):
                            continue
                        parts = info.filename.split("/")
                        base = parts[-1]
                        if base.startswith(".") or not base.lower().endswith(ALLOWED):
                            continue
                        proj = project_input or (parts[-2].title() if len(parts) > 1 else "General")
                        folder = "/".join(parts[:-1]) or None
                        items.append((proj, base, z.read(info), folder))
            except zipfile.BadZipFile:
                st.warning(f"{name} is not a valid ZIP file.")
        elif name.lower().endswith(ALLOWED):
            items.append((project_input or "General", name, data, None))
    return items


def sample_items():
    items = []
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_data")
    for folder in ("atlas", "beacon"):
        path = os.path.join(base, folder)
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                with open(os.path.join(path, name), "rb") as f:
                    items.append((folder.title(), name, f.read(), folder))
    return items


def render_alert(a, trigger=None):
    conf = int(round(float(a["confidence"]) * 100))
    evidence = "".join(f"<li>{esc(e)}</li>" for e in a.get("evidence", [])[:3])
    trig = f'<div class="echo-src">Triggered by: {esc(trigger)}</div>' if trigger else ""
    st.markdown(
        '<div class="echo-card radar">'
        f'<div class="echo-tag">🔔 FORGOTTEN KNOWLEDGE DISCOVERED · {conf}% match</div>'
        f'<div class="echo-title">Similar situation found in {esc(a["project"])} ({esc(a["date"] or "undated")})</div>'
        f'{trig}'
        f'<p><b>Why this is relevant:</b> {esc(a["why"])}</p>'
        f'<p><b>Recommended action:</b> {esc(a["recommended_action"])}</p>'
        f'<p class="echo-src">📄 Source: {esc(a["filename"])}</p>'
        f'<ul>{evidence}</ul>'
        '<div class="echo-note">Potential solution, not a guaranteed fix. Review the source before acting.</div>'
        '</div>', unsafe_allow_html=True)


def render_message(role, content, sources=None, confidence=None):
    with st.chat_message(role):
        st.markdown(content)
        if role == "assistant" and confidence and confidence != "none":
            st.caption(f"Confidence: {confidence}")
        if sources:
            with st.expander(f"📚 Sources ({len(sources)})"):
                for s in sources:
                    st.markdown(f"**[{s['n']}] {s['filename']}** · {s['project']} · {s['section']}")
                    st.caption(s["snippet"])


def process_items(ws_id, items):
    if not items:
        st.warning("No supported files found (PDF, DOCX, TXT, MD).")
        return
    new_alerts = []
    bar = st.progress(0.0)
    with st.status("Echo is reading your documents...", expanded=True) as status:
        for i, (proj, name, data, folder) in enumerate(items, start=1):
            res = ingest_document(ws_id, proj, name, data, folder=folder)
            line = f"**{name}** ({proj}) → {res['status']}"
            if res["status"] == "processed":
                line += f", {res['units']} knowledge units"
                try:
                    analyze_document(ws_id, res["doc_id"])
                    for a in radar_for_document(ws_id, res["doc_id"]):
                        new_alerts.append((name, a))
                except Exception as e:
                    line += f" (analysis skipped: {e})"
            elif res["status"] == "failed":
                line += f": {res.get('error')}"
            st.write(line)
            bar.progress(i / len(items))
        status.update(label="Done", state="complete", expanded=False)
    if new_alerts:
        st.success(f"Echo Radar found {len(new_alerts)} echo(es) from the past.")
        for name, a in new_alerts:
            render_alert(a, trigger=name)
    st.caption("Counters at the top refresh on your next click.")


def clean_expl(text):
    return re.sub(r"\b[Ff]act \d+\b", "A later document", text or "")


# ---------------------------------------------------------------- sidebar
workspaces = q("select id, name from workspaces order by id")
with st.sidebar:
    st.markdown("## 🧠 Echo")
    ws_name = st.selectbox("Workspace", [w["name"] for w in workspaces])
    ws_id = next(w["id"] for w in workspaces if w["name"] == ws_name)
    st.caption("Each workspace has its own documents, projects and memory.")
    st.divider()
    st.caption("Gemini · Supabase pgvector · Streamlit")

# ---------------------------------------------------------------- header
st.title("🧠 Project Echo")
st.caption("An intelligent organizational memory that connects yesterday's knowledge with today's challenges.")

stats = get_stats(ws_id)
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Documents", stats["docs"])
m2.metric("Knowledge units", stats["units"])
m3.metric("Echoes found", stats["echoes"])
m4.metric("Conflicts", stats["conflicts"])
m5.metric("Dormant knowledge", stats["dormant"])

tab_vault, tab_ask, tab_radar, tab_time = st.tabs(
    ["🗄️ Memory Vault", "💬 Ask Echo", "📡 Echo Radar", "🕰️ Memory Timeline"])

# ---------------------------------------------------------------- Memory Vault
with tab_vault:
    st.subheader("Memory Vault")
    st.caption("Upload PDF, DOCX or TXT files, or a ZIP of folders. Echo extracts knowledge units, tracks changes and looks for echoes.")
    project_input = st.text_input("Project name (leave empty for ZIPs: folder names are used)", placeholder="e.g. Beacon")
    files = st.file_uploader("Drop files here", type=["pdf", "docx", "txt", "md", "zip"], accept_multiple_files=True)
    b1, b2, _ = st.columns([1, 1.5, 3])
    go = b1.button("Process files", type="primary", disabled=not files)
    demo = b2.button("Load sample dataset")
    if go:
        process_items(ws_id, expand_uploads(files, project_input.strip()))
    if demo:
        process_items(ws_id, sample_items())

    st.markdown("#### Stored documents")
    docs = get_docs(ws_id)
    if docs:
        st.dataframe([{"File": d["filename"], "Project": d["project"], "Folder": d["folder"] or "",
                       "Status": d["status"], "Document date": d["doc_date"],
                       "Knowledge units": d["units"]} for d in docs], hide_index=True)
        with st.expander("Delete a document"):
            pick = st.selectbox("Document", [f'{d["id"]} · {d["filename"]}' for d in docs])
            sure = st.checkbox("Yes, delete it permanently")
            if st.button("Delete document", disabled=not sure):
                run("delete from documents where id=%s", (int(pick.split(" · ")[0]),))
                st.rerun()
    else:
        st.info("No documents yet. Upload files or click 'Load sample dataset'.")

# ---------------------------------------------------------------- Ask Echo
with tab_ask:
    st.subheader("Ask Echo")
    st.caption("Ask in natural language. Answers use only your documents and cite their sources. Try: "
               "'Why did we switch from MongoDB to PostgreSQL?' then 'Who approved it?'")
    chat = st.session_state.setdefault("chat", {}).setdefault(ws_id, [])
    for m in chat:
        render_message(m["role"], m["content"], m.get("sources"), m.get("confidence"))

    prompt = st.chat_input("Ask Echo about decisions, projects, problems or history...")
    if prompt:
        history = [{"role": m["role"], "content": m["content"]} for m in chat]
        render_message("user", prompt)
        with st.spinner("Echo is searching the organization's memory..."):
            res = answer_question(ws_id, prompt, history)
        render_message("assistant", res["answer"], res["sources"], res["confidence"])
        chat.append({"role": "user", "content": prompt})
        chat.append({"role": "assistant", "content": res["answer"],
                     "sources": res["sources"], "confidence": res["confidence"]})

# ---------------------------------------------------------------- Echo Radar
with tab_radar:
    st.subheader("Echo Radar")
    st.caption("Echo doesn't wait for questions. It connects what's happening now with knowledge the organization may have forgotten.")

    st.markdown("#### 🔎 Context Radar")
    problem = st.text_area("Describe a current problem or project update", height=110,
                           placeholder="e.g. Our upload service keeps crashing because it runs out of memory with large files")
    projects = list_projects(ws_id)
    own = st.selectbox("Your current project (Echo searches OTHER projects)", ["Any project"] + projects)
    if st.button("Run Echo Radar", type="primary"):
        if not problem.strip():
            st.warning("Describe a problem first.")
        else:
            with st.spinner("Searching historical knowledge and verifying matches..."):
                found = find_echoes(ws_id, problem.strip(), exclude_project=None if own == "Any project" else own)
            if not found:
                st.info("No relevant echoes found in the organization's memory.")
            for a in found:
                render_alert(a)

    st.divider()
    st.markdown("#### 🔔 Automatic Radar alerts")
    st.caption("Radar runs automatically whenever a new document is uploaded.")
    all_docs = get_docs(ws_id)
    if all_docs:
        r1, r2 = st.columns([3, 1])
        pick_doc = r1.selectbox("Re-run Radar on a stored document", [f'{d["id"]} · {d["filename"]}' for d in all_docs])
        r2.write("")
        r2.write("")
        if r2.button("Run"):
            with st.spinner("Radar is scanning..."):
                radar_for_document(ws_id, int(pick_doc.split(" · ")[0]))
    saved = q("""select r.explanation, r.recommended_action, r.confidence,
                        t.filename as trigger_file, d.filename as match_file, d.project as match_project,
                        d.doc_date, u.summary
                 from radar_alerts r
                 join documents t on t.id = r.trigger_doc
                 join knowledge_units u on u.id = r.matched_unit
                 join documents d on d.id = u.document_id
                 where r.workspace_id = %s order by r.created_at desc""", (ws_id,))
    if not saved:
        st.info("No automatic alerts yet. Upload a document describing a problem that another project already solved.")
    for r in saved:
        render_alert({"confidence": float(r["confidence"] or 0), "project": r["match_project"],
                      "date": r["doc_date"], "why": r["explanation"],
                      "recommended_action": r["recommended_action"], "filename": r["match_file"],
                      "evidence": [r["summary"]]}, trigger=r["trigger_file"])

# ---------------------------------------------------------------- Memory Timeline
with tab_time:
    st.subheader("Memory Timeline")
    st.caption("How decisions, deadlines and budgets changed over time. Old facts are preserved, marked as superseded.")
    projects = list_projects(ws_id)
    if not projects:
        st.info("Upload documents to build a timeline.")
    else:
        proj = st.selectbox("Project", projects, key="tl_project")
        t = get_timeline(ws_id, proj)
        labels = {"active": ("current", "CURRENT"), "superseded": ("superseded", "SUPERSEDED"),
                  "conflicting": ("conflict", "CONFLICT")}
        for e in t["events"]:
            cls, label = labels.get(e["status"], ("current", e["status"].upper()))
            st.markdown(
                f'<div class="tl-item {cls}">'
                f'<div class="tl-date">{esc(e["doc_date"] or "undated")}<span class="chip {cls}">{label}</span></div>'
                f'<div class="tl-text">{esc(e["summary"])}</div>'
                f'<div class="tl-src">📄 {esc(e["filename"])}</div>'
                '</div>', unsafe_allow_html=True)
        if not t["events"]:
            st.info("No timeline events for this project yet.")
        for c in t["conflicts"]:
            st.markdown(
                '<div class="echo-card conflict">'
                '<div class="echo-tag">⚠️ CONFLICT DETECTED</div>'
                f'<p><b>{esc(c["file_a"])}</b> ({esc(c["date_a"])}): {esc(c["summary_a"])}</p>'
                f'<p><b>{esc(c["file_b"])}</b> ({esc(c["date_b"])}): {esc(c["summary_b"])}</p>'
                f'<p><b>Why:</b> {esc(clean_expl(c["explanation"]))}</p>'
                '</div>', unsafe_allow_html=True)