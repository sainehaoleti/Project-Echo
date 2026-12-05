import os, io, re, html, math, zipfile, datetime
from collections import defaultdict, Counter
import streamlit as st
import streamlit.components.v1 as components

from core.db import get_conn
from core.ingest import ingest_document, replace_document
from core.memory import analyze_document, get_timeline, get_relations, get_decisions, get_recurring
from core.radar import radar_for_document, find_echoes
from core.retrieve import answer_question
from core.storage import signed_url, delete_original
from core.theme import CSS, HERO_PAGE, RADAR_SM, stats_page, ticker_html

st.set_page_config(page_title="Project Echo · Organizational Memory", page_icon="🧠",
                   layout="wide", initial_sidebar_state="expanded")

EXTRA_CSS = r"""
.role-chip{display:inline-flex;align-items:center;gap:8px;margin:6px 0 12px;padding:6px 14px;border-radius:999px;border:1px solid rgba(139,92,246,.5);background:rgba(139,92,246,.14);font-size:.82rem;color:#d8ccff}
.chip.acc-all{background:rgba(52,211,153,.12);color:#34d399;border:1px solid rgba(52,211,153,.35)}
.chip.acc-engineer{background:rgba(34,211,238,.12);color:#22d3ee;border:1px solid rgba(34,211,238,.35)}
.chip.acc-manager{background:rgba(236,72,153,.14);color:#f9a8d4;border:1px solid rgba(236,72,153,.4)}
.dec{border-radius:16px;border:1px solid var(--line);background:var(--card);padding:14px 18px;margin:10px 0;border-left:4px solid var(--violet);animation:fadeUp .5s ease both}
.dec.superseded{opacity:.7;border-left-color:#7b84a8}
.dec-top{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.dec-t{font-weight:600;font-size:1.02rem;margin:8px 0 6px;line-height:1.45}
.dec-why{background:rgba(0,0,0,.25);border-radius:10px;padding:8px 12px;font-size:.9rem;color:#c7d0ff;margin:6px 0}
.dec-people{margin-top:8px}
.rec{border-radius:18px;border:1px solid rgba(251,191,36,.4);background:linear-gradient(135deg,rgba(251,191,36,.10),rgba(139,92,246,.06));padding:16px 20px;margin:12px 0;animation:fadeUp .5s ease both}
.rec-h{font-size:.74rem;font-weight:800;letter-spacing:.14em;color:#fbbf24;margin-bottom:6px}
.rec-i{padding:8px 0;border-bottom:1px solid var(--line);font-size:.9rem;line-height:1.5}
.rel{border-radius:14px;border:1px solid var(--line);background:var(--card);padding:12px 16px;margin:8px 0}
.rel-m{font-size:.85rem;color:var(--mut);margin-top:4px}
"""
st.markdown("<style>" + CSS + EXTRA_CSS + "</style>", unsafe_allow_html=True)

ALLOWED = (".pdf", ".docx", ".txt", ".md")
ROLES = {"Intern": ["all"], "Engineer": ["all", "engineer"], "Manager": ["all", "engineer", "manager"]}
ROLE_HELP = {"Intern": "Sees shared documents only.",
             "Engineer": "Sees shared and engineering documents.",
             "Manager": "Sees everything and can manage documents."}
LEVEL_OPTIONS = {"Everyone": "all", "Engineers & managers": "engineer", "Managers only": "manager"}
LEVEL_LABEL = {"all": "EVERYONE", "engineer": "ENGINEERS+", "manager": "MANAGERS"}
PROJECT_NAMES = {"atlas": "Atlas", "beacon": "Beacon", "timetable": "Timetable", "exams": "ExamCell"}
SAMPLE_ACCESS = {"Q2_Technical_Report.txt": "engineer", "Architecture_Review_Feb.txt": "manager"}


# ------------------------------------------------------------------ helpers
def H(s):
    return re.sub(r">\s+<", "><", " ".join(s.split()))


def md(s):
    st.markdown(H(s), unsafe_allow_html=True)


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


def sec(title, sub=""):
    md(f'<div class="sec"><div class="sec-t">{esc(title)}</div><div class="sec-s">{esc(sub)}</div></div>')


def chip(cls, label):
    return f'<span class="chip {cls}">{esc(label)}</span>'


def list_projects(ws, lv):
    rows = q("select distinct project from documents where workspace_id=%s and project is not null "
             "and access_level = any(%s) order by project", (ws, lv))
    return [r["project"] for r in rows]


def get_docs(ws, lv):
    return q("""select d.id, d.filename, d.project, d.folder, d.status, d.doc_date, d.access_level,
                       d.storage_path, count(u.id) as units
                from documents d left join knowledge_units u on u.document_id = d.id
                where d.workspace_id = %s and d.access_level = any(%s)
                group by d.id order by d.doc_date nulls last, d.id""", (ws, lv))


def get_stats(ws, lv):
    return q("""select
        (select count(*) from documents where workspace_id=%s and access_level = any(%s)) as docs,
        (select count(*) from knowledge_units u join documents d on d.id=u.document_id
           where u.workspace_id=%s and d.access_level = any(%s)) as units,
        (select count(*) from radar_alerts r join documents t on t.id=r.trigger_doc
           join knowledge_units m on m.id=r.matched_unit join documents d on d.id=m.document_id
           where r.workspace_id=%s and t.access_level = any(%s) and d.access_level = any(%s)) as echoes,
        (select count(*) from knowledge_units u join documents d on d.id=u.document_id
           where u.workspace_id=%s and u.status='conflicting' and d.access_level = any(%s)) as conflicts,
        (select count(*) from knowledge_units u join documents d on d.id=u.document_id
           where u.workspace_id=%s and u.retrieval_count=0 and d.access_level = any(%s)) as dormant""",
             (ws, lv, ws, lv, ws, lv, lv, ws, lv, ws, lv))[0]


def expand_uploads(files, project_input, level):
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
                        items.append((proj, base, z.read(info), folder, level))
            except zipfile.BadZipFile:
                st.warning(f"{name} is not a valid ZIP file.")
        elif name.lower().endswith(ALLOWED):
            items.append((project_input or "General", name, data, None, level))
    return items


def sample_items(ws_name):
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_data")
    if "greenfield" in ws_name.lower():
        base, folders = os.path.join(root, "greenfield"), ["timetable", "exams"]
    else:
        base, folders = root, ["atlas", "beacon"]
    items = []
    for folder in folders:
        path = os.path.join(base, folder)
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                with open(os.path.join(path, name), "rb") as f:
                    items.append((PROJECT_NAMES.get(folder, folder.title()), name, f.read(), folder,
                                  SAMPLE_ACCESS.get(name, "all")))
    return items


def clean_expl(text):
    return re.sub(r"\b[Ff]act \d+\b", "A later document", text or "")


def render_alert(a, trigger=None, now_project=None):
    conf = max(0, min(100, int(round(float(a["confidence"]) * 100))))
    ev = "".join(f"<li>{esc(e)}</li>" for e in a.get("evidence", [])[:3])
    now_label = (f"{now_project} · now" if now_project else (trigger or "Current work"))
    md(f"""<div class="alert">
      <div class="alert-top">
        <div class="ring-conf" style="background:conic-gradient(#22d3ee {conf}%,rgba(255,255,255,.12) 0)"><span>{conf}%</span></div>
        <div>
          <div class="a-tag">🔔 FORGOTTEN KNOWLEDGE DISCOVERED</div>
          <div class="a-title">A similar situation was already handled in {esc(a["project"])}</div>
          <div class="a-flow"><span class="chip-p now">{esc(now_label)}</span> ⟵ <span class="chip-p old">{esc(a["project"])} · {esc(a["date"] or "undated")}</span></div>
        </div>
      </div>
      <div class="a-grid">
        <div><div class="a-h">WHY THIS IS RELEVANT</div><p>{esc(a["why"])}</p></div>
        <div><div class="a-h">RECOMMENDED ACTION</div><p>{esc(a["recommended_action"])}</p></div>
      </div>
      <div class="a-ev"><div class="a-h">EVIDENCE FROM MEMORY</div><ul>{ev}</ul></div>
      <div class="a-src">📄 Source: <b>{esc(a["filename"])}</b></div>
      <div class="a-note">Potential solution, not a guaranteed fix. Review the source before acting.</div>
    </div>""")


def render_message(role, content, sources=None, confidence=None):
    with st.chat_message(role, avatar="🧠" if role == "assistant" else None):
        st.markdown(content)
        if role == "assistant" and confidence and confidence != "none":
            cls = confidence if confidence in ("high", "medium", "low") else "medium"
            md(f'<span class="badge {cls}">● Confidence: {esc(confidence)}</span>')
        if sources:
            with st.expander(f"📚 Sources ({len(sources)})"):
                for s in sources:
                    st.markdown(f"**[{s['n']}] {s['filename']}** · {s['project']} · {s['section']}")
                    st.caption(s["snippet"])


def render_docs_table(docs):
    rows = "".join(
        f'<tr><td>📄 {esc(d["filename"])}{" 📎" if d["storage_path"] else ""}</td>'
        f'<td><span class="pj">{esc(d["project"] or "-")}</span></td>'
        f'<td>{esc(d["doc_date"] or "-")}</td>'
        f'<td>{chip("acc-" + str(d["access_level"]), LEVEL_LABEL.get(d["access_level"], "EVERYONE"))}</td>'
        f'<td>{chip(d["status"], str(d["status"]).upper())}</td><td>{d["units"]}</td></tr>' for d in docs)
    md('<table class="tbl"><thead><tr><th>FILE</th><th>PROJECT</th><th>DOCUMENT DATE</th><th>ACCESS</th>'
       f'<th>STATUS</th><th>UNITS</th></tr></thead><tbody>{rows}</tbody></table>')


def bars(rows):
    if not rows:
        return '<div class="sec-s2">No data yet.</div>'
    mx = max(r["n"] for r in rows) or 1
    return "".join(
        f'<div class="bar-row"><div class="bar-l">{esc(r["k"])}</div><div class="bar">'
        f'<div class="bar-f" style="width:{r["n"] * 100 // mx}%"></div></div><div class="bar-n">{r["n"]}</div></div>'
        for r in rows)


def scan_banner(text, sub):
    return H(f'<div class="scan">{RADAR_SM}<div><div class="scan-t">{text}</div><div class="scan-s">{sub}</div></div></div>')


def process_items(ws_id, items, lv):
    if not items:
        st.warning("No supported files found (PDF, DOCX, TXT, MD).")
        return
    scan = st.empty()
    scan.markdown(scan_banner("Echo is reading your documents...",
                              "Extracting knowledge, tracking changes and scanning for echoes from the past."),
                  unsafe_allow_html=True)
    log, new_alerts = [], []
    bar = st.progress(0.0)
    with st.status("Processing files...", expanded=True) as status:
        for i, (proj, name, data, folder, level) in enumerate(items, start=1):
            res = ingest_document(ws_id, proj, name, data, folder=folder, access_level=level)
            line = f"**{name}** ({proj}) → {res['status']}"
            if res["status"] == "processed":
                line += f", {res['units']} knowledge units"
                if res.get("redacted"):
                    line += f", 🛡️ {res['redacted']} sensitive item(s) redacted"
                try:
                    analyze_document(ws_id, res["doc_id"])
                    for a in radar_for_document(ws_id, res["doc_id"]):
                        if a.get("access_level", "all") in lv:
                            new_alerts.append((name, proj, a))
                except Exception as e:
                    line += f" (analysis skipped: {e})"
            elif res["status"] == "failed":
                line += f": {res.get('error')}"
            log.append(line)
            st.write(line)
            bar.progress(i / len(items))
        status.update(label="Done", state="complete", expanded=False)
    scan.empty()
    st.session_state["last_run"] = {"log": log, "alerts": new_alerts}
    st.rerun()


def process_replace(ws_id, old_id, f, keep, lv):
    scan = st.empty()
    scan.markdown(scan_banner("Echo is updating this document...", "Re-reading the new version and re-checking for changes."),
                  unsafe_allow_html=True)
    res = replace_document(ws_id, old_id, f.name, f.getvalue(), keep_history=keep)
    line = f"**{f.name}** → {res['status']}"
    alerts = []
    if res["status"] == "processed":
        line += f", {res['units']} knowledge units"
        try:
            analyze_document(ws_id, res["doc_id"])
            for a in radar_for_document(ws_id, res["doc_id"]):
                if a.get("access_level", "all") in lv:
                    alerts.append((f.name, res.get("project"), a))
        except Exception as e:
            line += f" (analysis skipped: {e})"
    elif res["status"] == "duplicate":
        line += " (identical to the stored version, nothing changed)"
    elif res["status"] == "failed":
        line += f": {res.get('error')}"
    scan.empty()
    st.session_state["last_run"] = {"log": [line], "alerts": alerts}
    st.rerun()


def build_graph(ws, lv):
    rows = q("""select u.project, u.entities from knowledge_units u join documents d on d.id=u.document_id
                where u.workspace_id=%s and u.project is not null and d.access_level = any(%s)""", (ws, lv))
    projects = sorted({r["project"] for r in rows})
    if not projects:
        return None, []
    proj_units = Counter(r["project"] for r in rows)
    pnames = {p.lower() for p in projects} | {("project " + p).lower() for p in projects}
    ent_p, ent_n, disp = defaultdict(set), Counter(), {}
    for r in rows:
        ents = r["entities"] if isinstance(r["entities"], list) else []
        for e in ents:
            if not isinstance(e, str):
                continue
            name = " ".join(e.split())
            key = name.lower()
            if not name or key in pnames or len(name) > 40:
                continue
            ent_p[key].add(r["project"])
            ent_n[key] += 1
            disp.setdefault(key, name)
    ranked = sorted(ent_p, key=lambda k: (-len(ent_p[k]), -ent_n[k]))[:28]

    W, HT, cx, cy = 900, 560, 450, 280
    n = len(projects)
    ppos = {}
    for i, p in enumerate(projects):
        if n == 1:
            ppos[p] = (cx, cy)
        else:
            a = math.pi + 2 * math.pi * i / n
            ppos[p] = (cx + 270 * math.cos(a), cy + 150 * math.sin(a))

    shared = [k for k in ranked if len(ent_p[k]) > 1]
    excl = defaultdict(list)
    for k in ranked:
        if len(ent_p[k]) == 1:
            excl[next(iter(ent_p[k]))].append(k)
    epos = {}
    for si, k in enumerate(shared):
        pts = [ppos[p] for p in ent_p[k]]
        mx = sum(x for x, _ in pts) / len(pts)
        my = sum(y for _, y in pts) / len(pts)
        off = (si - (len(shared) - 1) / 2) * 34
        epos[k] = (mx + (16 if si % 2 else -16), min(max(my + off, 40), HT - 40))
    for p, ks in excl.items():
        px, py = ppos[p]
        out = math.atan2(py - cy, px - cx) if n > 1 else 0
        m = len(ks)
        for j, k in enumerate(ks):
            ang = 2 * math.pi * j / m if n == 1 else out + (-1.5 + 3.0 * (j / max(m - 1, 1)))
            rad = 110 if j % 2 == 0 else 150
            epos[k] = (min(max(px + rad * math.cos(ang), 30), W - 30),
                       min(max(py + rad * math.sin(ang), 30), HT - 30))

    parts = []
    for k, (x, y) in epos.items():
        col = "#fbbf24" if len(ent_p[k]) > 1 else "#22d3ee"
        for p in ent_p[k]:
            px, py = ppos[p]
            parts.append(f'<line class="e" x1="{px:.0f}" y1="{py:.0f}" x2="{x:.0f}" y2="{y:.0f}" '
                         f'stroke="{col}" stroke-opacity=".5" stroke-width="1.4"/>')
    for k, (x, y) in epos.items():
        is_shared = len(ent_p[k]) > 1
        r = 8 + min(ent_n[k], 5) * 1.4 + (3 if is_shared else 0)
        col = "#fbbf24" if is_shared else "#22d3ee"
        if is_shared:
            parts.append(f'<circle class="pulse" cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="none" stroke="#fbbf24" stroke-width="2"/>')
        parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="{col}" filter="url(#glow)">'
                     f'<title>{esc(disp[k])} · {len(ent_p[k])} project(s) · {ent_n[k]} mentions</title></circle>')
        label = disp[k] if len(disp[k]) <= 24 else disp[k][:22] + "…"
        parts.append(f'<text x="{x:.0f}" y="{y - r - 6:.0f}" text-anchor="middle" font-size="11.5" fill="#dbe3ff">{esc(label)}</text>')
    for p, (x, y) in ppos.items():
        parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="46" fill="url(#pg)" filter="url(#glow)"/>')
        parts.append(f'<text x="{x:.0f}" y="{y + 4:.0f}" text-anchor="middle" font-size="14" font-weight="700" fill="#fff">{esc(p[:12])}</text>')
        parts.append(f'<text x="{x:.0f}" y="{y + 22:.0f}" text-anchor="middle" font-size="10.5" fill="#e9d5ff">{proj_units[p]} units</text>')
    legend = ('<circle cx="30" cy="528" r="7" fill="#8b5cf6"/><text x="44" y="532" font-size="11.5" fill="#9aa6d6">Project</text>'
              '<circle cx="120" cy="528" r="6" fill="#22d3ee"/><text x="133" y="532" font-size="11.5" fill="#9aa6d6">Person / system</text>'
              '<circle cx="258" cy="528" r="6" fill="#fbbf24"/><text x="271" y="532" font-size="11.5" fill="#9aa6d6">Connects multiple projects</text>')
    defs = ('<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4" result="b"/>'
            '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            '<radialGradient id="pg" cx="35%" cy="30%"><stop offset="0%" stop-color="#a78bfa"/><stop offset="100%" stop-color="#6d28d9"/></radialGradient></defs>')
    svg = f'<svg viewBox="0 0 {W} {HT}" width="100%" xmlns="http://www.w3.org/2000/svg">' + defs + "".join(parts) + legend + "</svg>"
    gcss = ("body{margin:0;background:transparent;font-family:Inter,Arial,sans-serif}"
            ".wrap{background:radial-gradient(circle at 50% 50%,rgba(139,92,246,.14),rgba(8,13,34,0) 70%),#080d22;"
            "border:1px solid rgba(139,92,246,.3);border-radius:18px;padding:6px}"
            ".e{stroke-dasharray:4 6;animation:flow 2s linear infinite}@keyframes flow{to{stroke-dashoffset:-20}}"
            ".pulse{transform-box:fill-box;transform-origin:center;animation:pl 2.4s ease-out infinite}"
            "@keyframes pl{0%{transform:scale(.8);opacity:.9}100%{transform:scale(2.4);opacity:0}}")
    page = f"<html><head><style>{gcss}</style></head><body><div class='wrap'>{svg}</div></body></html>"
    return page, [disp[k] for k in shared]


# ------------------------------------------------------------------ sidebar
workspaces = q("select id, name from workspaces order by id")
with st.sidebar:
    md('<div class="logo"><div class="logo-i">🧠</div><div><div class="logo-t">Echo</div>'
       '<div class="logo-s">ORGANIZATIONAL MEMORY</div></div></div>')
    ws_name = st.selectbox("Workspace", [w["name"] for w in workspaces])
    ws_id = next(w["id"] for w in workspaces if w["name"] == ws_name)
    st.caption("Each workspace has its own documents, projects and memory.")
    role = st.selectbox("Your role", list(ROLES), index=2)
    levels = ROLES[role]
    st.caption(f"👤 {ROLE_HELP[role]}")
    md('<div class="side-h">HOW ECHO THINKS</div>'
       '<div class="side-step">① Ingest documents, transcripts and notes</div>'
       '<div class="side-step">② Gemini extracts decisions, issues and solutions</div>'
       '<div class="side-step">③ Embeddings connect ideas across projects</div>'
       '<div class="side-step">④ Changes and conflicts are tracked over time</div>'
       '<div class="side-step">⑤ Radar resurfaces forgotten knowledge</div>'
       '<div class="side-h">RESPONSIBLE AI</div>'
       '<div class="side-step">Answers use only documents your role can see, cite their sources and refuse when evidence is weak. Sensitive data is redacted on ingest.</div>'
       '<div class="side-h">STACK</div>'
       '<div class="tech"><span>Gemini</span><span>pgvector</span><span>Supabase</span><span>Streamlit</span><span>Python</span></div>')

# ------------------------------------------------------------------ hero + stats
components.html(HERO_PAGE, height=440)

stats = get_stats(ws_id, levels)
cards = [("📄", "Documents", stats["docs"], "#8b5cf6"), ("🧩", "Knowledge units", stats["units"], "#22d3ee"),
         ("📡", "Echoes found", stats["echoes"], "#ec4899"), ("⚠️", "Conflicts", stats["conflicts"], "#fb7185"),
         ("💤", "Dormant knowledge", stats["dormant"], "#fbbf24")]
components.html(stats_page(cards), height=150)
md(ticker_html())
md(f'<div class="role-chip">👤 Viewing as <b>{esc(role)}</b> · workspace <b>{esc(ws_name)}</b></div>')

tab_vault, tab_ask, tab_radar, tab_time, tab_dec, tab_graph, tab_ins = st.tabs(
    ["🗄️ Memory Vault", "💬 Ask Echo", "📡 Echo Radar", "🕰️ Timeline", "⚖️ Decisions", "🕸️ Knowledge Graph", "📊 Insights"])

# ------------------------------------------------------------------ Memory Vault
with tab_vault:
    sec("Memory Vault", "Drop PDFs, Word files, text or a whole ZIP of folders. Echo reads, understands, connects and remembers.")
    c1, c2 = st.columns([2, 1])
    project_input = c1.text_input("Project name (leave empty for ZIPs: folder names are used)", placeholder="e.g. Beacon")
    level_label = c2.selectbox("Who can see these files?", list(LEVEL_OPTIONS))
    up_level = LEVEL_OPTIONS[level_label]
    files = st.file_uploader("Drop files here", type=["pdf", "docx", "txt", "md", "zip"], accept_multiple_files=True)
    b1, b2, _ = st.columns([1, 1.4, 3])
    go = b1.button("🚀 Process files", type="primary", disabled=not files)
    demo = b2.button("✨ Load sample dataset")
    if go:
        process_items(ws_id, expand_uploads(files, project_input.strip(), up_level), levels)
    if demo:
        process_items(ws_id, sample_items(ws_name), levels)

    with st.expander("✍️ Paste text instead (meeting notes, emails, transcripts)"):
        t1, t2, t3 = st.columns([2, 1, 1])
        p_title = t1.text_input("Title", placeholder="e.g. Design review notes", key="p_title")
        p_proj = t2.text_input("Project", placeholder="e.g. Beacon", key="p_proj")
        p_date = t3.date_input("Document date", value=datetime.date.today(), key="p_date")
        p_body = st.text_area("Paste text", height=170, key="p_body",
                              placeholder="Paste meeting notes, an email thread or a transcript...")
        if st.button("💾 Save to memory", key="p_save", disabled=not p_body.strip()):
            text = p_body.strip()
            if not re.search(r"(?im)^date:", text):
                text = f"Date: {p_date.isoformat()}\n\n{text}"
            base = re.sub(r"[^A-Za-z0-9]+", "_", p_title.strip()).strip("_") or \
                "Pasted_note_" + datetime.datetime.now().strftime("%H%M%S")
            process_items(ws_id, [(p_proj.strip() or "General", base + ".txt", text.encode("utf-8"), None, up_level)], levels)

    lr = st.session_state.get("last_run")
    if lr:
        if lr["alerts"] and not lr.get("toasted"):
            st.toast("Forgotten knowledge discovered!", icon="🔔")
            lr["toasted"] = True
        done = sum(1 for l in lr["log"] if "→ processed" in l)
        md(f'<div class="glass">✅ <b>Echo finished {len(lr["log"])} file(s)</b> · {done} newly processed · '
           f'{len(lr["alerts"])} echo(es) from the past discovered</div>')
        for name, proj, a in lr["alerts"]:
            render_alert(a, trigger=name, now_project=proj)
        with st.expander("Processing log"):
            for l in lr["log"]:
                st.markdown(l)
        if st.button("Dismiss summary"):
            del st.session_state["last_run"]
            st.rerun()

    sec("Stored documents", "Every file keeps its date, project, access level and extracted knowledge. 📎 means the original is stored.")
    docs = get_docs(ws_id, levels)
    if docs:
        render_docs_table(docs)
        if role == "Manager":
            with st.expander("🛠️ Manage a document (update · access level · original · delete)"):
                pick = st.selectbox("Document", [f'{d["id"]} · {d["filename"]}' for d in docs], key="mg_pick")
                doc_id = int(pick.split(" · ")[0])
                doc = next(d for d in docs if d["id"] == doc_id)
                m1, m2 = st.columns(2)
                with m1:
                    st.markdown("**Update with a new version**")
                    newf = st.file_uploader("Upload the new version", type=["pdf", "docx", "txt", "md"], key="upd_file")
                    keep = st.checkbox("Keep the old version as history (its facts are marked superseded)", value=True, key="upd_keep")
                    if st.button("Replace document", disabled=not newf, key="upd_btn"):
                        process_replace(ws_id, doc_id, newf, keep, levels)
                with m2:
                    st.markdown("**Access level**")
                    vals = list(LEVEL_OPTIONS.values())
                    idx = vals.index(doc["access_level"]) if doc["access_level"] in vals else 0
                    new_lbl = st.selectbox("Who can see it", list(LEVEL_OPTIONS), index=idx, key=f"lvl_{doc_id}")
                    if st.button("Save access level", key="lvl_btn"):
                        run("update documents set access_level=%s where id=%s", (LEVEL_OPTIONS[new_lbl], doc_id))
                        st.rerun()
                    st.markdown("**Original file**")
                    if st.button("Get link to the original", key="orig_btn"):
                        url = signed_url(doc["storage_path"]) if doc["storage_path"] else None
                        if url:
                            st.markdown(f"[⬇️ Open original file]({url})")
                        else:
                            st.info("The original was not stored for this document.")
                st.divider()
                sure = st.checkbox("Yes, delete this document permanently", key=f"sure_{doc_id}")
                if st.button("Delete document", disabled=not sure, key="del_btn"):
                    if doc["storage_path"]:
                        delete_original(doc["storage_path"])
                    run("delete from documents where id=%s", (doc_id,))
                    st.rerun()
        else:
            st.caption("🔒 Only managers can update, re-label or delete documents.")
    else:
        md('<div class="glass">No documents visible yet. Upload files, or click <b>Load sample dataset</b>.</div>')

# ------------------------------------------------------------------ Ask Echo
with tab_ask:
    sec("Ask Echo", "Ask in natural language. Answers use only documents your role can see, and cite their sources.")
    if "greenfield" in ws_name.lower():
        SUGGEST = ["Why did we choose an in-house timetable scheduler?",
                   "What is the current Timetable budget?",
                   "How did the Timetable team fix room clashes?",
                   "What is the Timetable rollout deadline?"]
    else:
        SUGGEST = ["Why did we switch from MongoDB to PostgreSQL?",
                   "What is the current Beacon deadline?",
                   "How did Atlas fix its memory problem?",
                   "What is the Beacon budget?"]
    cols = st.columns(len(SUGGEST))
    for i, (c, s) in enumerate(zip(cols, SUGGEST)):
        c.button(s, key=f"sg{i}", on_click=lambda s=s: st.session_state.update(pending_q=s))

    chat = st.session_state.setdefault("chat", {}).setdefault((ws_id, role), [])
    if not chat:
        md('<div class="glass">💡 Try a suggested question above, then ask a follow-up such as <b>"Who approved it?"</b>. '
           'Switch your role in the sidebar to see Echo hide documents you are not allowed to see.</div>')
    for m in chat:
        render_message(m["role"], m["content"], m.get("sources"), m.get("confidence"))

    typed = st.chat_input("Ask Echo about decisions, projects, problems or history...")
    pending = st.session_state.pop("pending_q", None)
    prompt = pending or typed
    if prompt:
        history = [{"role": m["role"], "content": m["content"]} for m in chat]
        render_message("user", prompt)
        with st.spinner("Echo is searching the organization's memory..."):
            res = answer_question(ws_id, prompt, history, levels=levels)
        render_message("assistant", res["answer"], res["sources"], res["confidence"])
        chat.append({"role": "user", "content": prompt})
        chat.append({"role": "assistant", "content": res["answer"],
                     "sources": res["sources"], "confidence": res["confidence"]})
    if chat and st.button("Clear conversation"):
        st.session_state["chat"][(ws_id, role)] = []
        st.rerun()

# ------------------------------------------------------------------ Echo Radar
with tab_radar:
    sec("Echo Radar", "Echo doesn't wait for questions. It connects what is happening now with knowledge the organization has forgotten.")
    md('<div class="a-h">🔎 CONTEXT RADAR</div>')
    problem = st.text_area("Describe a current problem or project update", height=110,
                           placeholder="e.g. Our upload service keeps crashing because it runs out of memory with large files")
    projects = list_projects(ws_id, levels)
    own = st.selectbox("Your current project (Echo searches OTHER projects)", ["Any project"] + projects)
    if st.button("📡 Run Echo Radar", type="primary"):
        if not problem.strip():
            st.warning("Describe a problem first.")
        else:
            ph = st.empty()
            ph.markdown(scan_banner("Scanning organizational memory...",
                                    f'Comparing against {stats["units"]} knowledge units and verifying each match with Gemini.'),
                        unsafe_allow_html=True)
            found = find_echoes(ws_id, problem.strip(), exclude_project=None if own == "Any project" else own,
                                levels=levels)
            ph.empty()
            if not found:
                md('<div class="glass">No relevant echoes found in the memory you have access to.</div>')
            for a in found:
                render_alert(a, now_project=None if own == "Any project" else own)

    st.divider()
    md('<div class="a-h">🔔 AUTOMATIC RADAR ALERTS</div>')
    st.caption("Radar runs automatically whenever a new document is uploaded, and also resurfaces forgotten decisions.")
    all_docs = get_docs(ws_id, levels)
    if all_docs:
        r1, r2 = st.columns([3, 1])
        pick_doc = r1.selectbox("Re-run Radar on a stored document", [f'{d["id"]} · {d["filename"]}' for d in all_docs])
        r2.write("")
        r2.write("")
        if r2.button("Run"):
            with st.spinner("Radar is scanning..."):
                radar_for_document(ws_id, int(pick_doc.split(" · ")[0]))
            st.rerun()
    saved = q("""select r.explanation, r.recommended_action, r.confidence,
                        t.filename as trigger_file, t.project as trigger_project,
                        d.filename as match_file, d.project as match_project, d.doc_date, u.summary
                 from radar_alerts r
                 join documents t on t.id = r.trigger_doc
                 join knowledge_units u on u.id = r.matched_unit
                 join documents d on d.id = u.document_id
                 where r.workspace_id = %s and t.access_level = any(%s) and d.access_level = any(%s)
                 order by r.created_at desc""", (ws_id, levels, levels))
    if not saved:
        md('<div class="glass">No automatic alerts yet. Upload a document describing a problem that another project already solved.</div>')
    for r in saved:
        render_alert({"confidence": float(r["confidence"] or 0), "project": r["match_project"],
                      "date": r["doc_date"], "why": r["explanation"],
                      "recommended_action": r["recommended_action"], "filename": r["match_file"],
                      "evidence": [r["summary"]]}, trigger=r["trigger_file"], now_project=r["trigger_project"])

# ------------------------------------------------------------------ Timeline
with tab_time:
    sec("Memory Timeline", "How decisions, deadlines and budgets changed over time. Old facts are preserved and marked as superseded.")
    projects = list_projects(ws_id, levels)
    if not projects:
        md('<div class="glass">Upload documents to build a timeline.</div>')
    else:
        proj = st.selectbox("Project", projects, key="tl_project")
        t = get_timeline(ws_id, proj, levels)
        labels = {"active": ("current", "CURRENT"), "superseded": ("superseded", "SUPERSEDED"),
                  "conflicting": ("conflict", "CONFLICT")}
        if t["events"]:
            items = ""
            for e in t["events"]:
                cls, label = labels.get(e["status"], ("current", str(e["status"]).upper()))
                items += (f'<div class="tl-item {cls}"><div class="tl-date">{esc(e["doc_date"] or "undated")}'
                          f'<span class="chip {cls}">{label}</span></div><div class="tl-text">{esc(e["summary"])}</div>'
                          f'<div class="tl-src">📄 {esc(e["filename"])}</div></div>')
            md(f'<div class="tl">{items}</div>')
        else:
            md('<div class="glass">No timeline events for this project yet.</div>')
        for c in t["conflicts"]:
            md(f'<div class="alert conflict"><div class="a-tag">⚠️ CONFLICT DETECTED</div>'
               f'<div class="a-title">Documents disagree</div>'
               f'<p><b>{esc(c["file_a"])}</b> ({esc(c["date_a"])}): {esc(c["summary_a"])}</p>'
               f'<p><b>{esc(c["file_b"])}</b> ({esc(c["date_b"])}): {esc(c["summary_b"])}</p>'
               f'<div class="a-ev"><div class="a-h">WHY ECHO FLAGGED IT</div>{esc(clean_expl(c["explanation"]))}</div></div>')
        rels = get_relations(ws_id, proj, levels)
        if rels:
            md('<div class="a-h" style="margin-top:18px">🔗 HOW KNOWLEDGE CONNECTS</div>')
            kind = {"supersedes": "superseded", "extends": "processing", "duplicate": "duplicate"}
            for r in rels:
                md(f'<div class="rel">{chip(kind.get(r["relation"], "current"), r["relation"].upper())}'
                   f'<b>{esc(r["file_new"])}</b> ({esc(r["date_new"] or "-")}) → <b>{esc(r["file_old"])}</b> ({esc(r["date_old"] or "-")})'
                   f'<div class="rel-m">{esc(clean_expl(r["explanation"]))}</div></div>')

# ------------------------------------------------------------------ Decisions
with tab_dec:
    sec("Decision Intelligence", "What was decided, why, by whom and where it is documented. Echo remembers the reasoning, not just the outcome.")
    dprojects = ["All projects"] + list_projects(ws_id, levels)
    fp = st.selectbox("Project", dprojects, key="dec_proj")
    decs = get_decisions(ws_id, None if fp == "All projects" else fp, levels)
    if not decs:
        md('<div class="glass">No decisions recorded yet. Upload meeting notes or architecture reviews.</div>')
    for d in decs:
        cls = "superseded" if d["status"] == "superseded" else ""
        people = "".join(f'<span class="pj" style="margin-right:6px">{esc(e)}</span>'
                         for e in (d["entities"] if isinstance(d["entities"], list) else [])[:6] if isinstance(e, str))
        md(f'<div class="dec {cls}"><div class="dec-top"><span class="pj">{esc(d["project"])}</span>'
           f'<span class="tl-date">{esc(d["doc_date"] or "undated")}</span>'
           f'{chip("superseded" if cls else "current", "SUPERSEDED" if cls else "CURRENT")}</div>'
           f'<div class="dec-t">{esc(d["summary"])}</div>'
           f'<div class="dec-why"><b>Why:</b> {esc(d["rationale"] or "The reasoning was not stated in the document.")}</div>'
           f'<div class="dec-people">{people}</div><div class="tl-src" style="margin-top:6px">📄 {esc(d["filename"])}</div></div>')

    st.divider()
    md('<div class="a-h">🧭 PLANNING A DECISION? CHECK WHAT THE ORGANIZATION ALREADY DECIDED</div>')
    plan = st.text_area("Describe the decision being discussed", height=90, key="plan_txt",
                        placeholder="e.g. We are thinking of switching our reporting database to MongoDB")
    if st.button("🔎 Check decision history", type="primary", key="plan_btn"):
        if not plan.strip():
            st.warning("Describe the decision first.")
        else:
            with st.spinner("Searching past decisions..."):
                past = find_echoes(ws_id, plan.strip(), levels=levels, types=("decision",))
            if not past:
                md('<div class="glass">No related past decisions found.</div>')
            for a in past:
                render_alert(a)

    md('<div class="a-h" style="margin-top:18px">💡 WHY WAS IT DECIDED?</div>')
    why = st.text_input("Ask about the reasoning behind a decision", placeholder="e.g. the database choice", key="why_txt")
    if st.button("Explain the reasoning", key="why_btn", disabled=not why.strip()):
        with st.spinner("Echo is recovering the reasoning..."):
            res = answer_question(ws_id, f"What was decided about {why.strip()}, and what was the reasoning behind it?",
                                  [], levels=levels)
        render_message("assistant", res["answer"], res["sources"], res["confidence"])

# ------------------------------------------------------------------ Knowledge Graph
with tab_graph:
    sec("Knowledge Graph", "People, systems and projects, connected by what the documents say. Amber nodes carry knowledge across projects.")
    try:
        page, shared_names = build_graph(ws_id, levels)
    except Exception as e:
        page, shared_names = False, []
        st.warning(f"Could not build the graph: {e}")
    if page:
        try:
            components.html(page, height=590)
        except Exception as e:
            st.warning(f"Graph display failed: {e}")
        if shared_names:
            md('<div class="glass"><div class="a-h">KNOWLEDGE THAT CONNECTS PROJECTS</div>'
               + "".join(f'<span class="pj" style="margin-right:8px">{esc(n)}</span>' for n in shared_names[:12])
               + '</div>')
    elif page is None:
        md('<div class="glass">Upload documents to build the knowledge graph.</div>')

# ------------------------------------------------------------------ Insights
with tab_ins:
    sec("Knowledge Insights", "How the organization's memory is structured, used and kept healthy.")

    md('<div class="a-h">🔁 RECURRING ORGANIZATIONAL PROBLEMS</div>')
    rec = get_recurring(ws_id, levels)
    if not rec:
        md('<div class="glass">No recurring problems detected yet. Echo flags issues that show up in two or more separate documents.</div>')
    for g in rec:
        body = "".join(
            f'<div class="rec-i"><span class="pj">{esc(i["project"])}</span> '
            f'<span class="tl-date">{esc(i["date"] or "undated")}</span> · {esc(i["summary"])}'
            f'<br><span class="tl-src">📄 {esc(i["filename"])}</span></div>' for i in g["items"])
        md(f'<div class="rec"><div class="rec-h">🔁 RECURRING PROBLEM · {len(g["items"])} occurrences across '
           f'{len(g["projects"])} project(s) · {int(g["sim"] * 100)}% similar</div>{body}</div>')

    types = q("""select coalesce(u.type,'other') as k, count(*) as n from knowledge_units u
                 join documents d on d.id=u.document_id where u.workspace_id=%s and d.access_level = any(%s)
                 group by 1 order by 2 desc""", (ws_id, levels))
    projs = q("""select u.project as k, count(*) as n from knowledge_units u
                 join documents d on d.id=u.document_id where u.workspace_id=%s and d.access_level = any(%s)
                 group by 1 order by 2 desc""", (ws_id, levels))
    health = q("""select case u.status when 'active' then 'current' when 'conflicting' then 'conflict' else u.status end as k,
                         count(*) as n from knowledge_units u join documents d on d.id=u.document_id
                  where u.workspace_id=%s and d.access_level = any(%s) group by 1 order by 2 desc""", (ws_id, levels))
    top = q("""select u.summary, u.project, u.retrieval_count, d.filename from knowledge_units u
               join documents d on d.id=u.document_id
               where u.workspace_id=%s and u.retrieval_count>0 and d.access_level = any(%s)
               order by u.retrieval_count desc limit 5""", (ws_id, levels))
    dormant = q("""select u.summary, u.project, u.type, d.filename from knowledge_units u
                   join documents d on d.id=u.document_id
                   where u.workspace_id=%s and u.retrieval_count=0 and d.access_level = any(%s)
                   order by case u.type when 'solution' then 0 when 'decision' then 1 when 'issue' then 2 else 3 end, u.id
                   limit 6""", (ws_id, levels))
    i1, i2, i3 = st.columns(3)
    with i1:
        md('<div class="glass"><div class="a-h">KNOWLEDGE BY TYPE</div>' + bars(types) + "</div>")
    with i2:
        md('<div class="glass"><div class="a-h">KNOWLEDGE BY PROJECT</div>' + bars(projs) + "</div>")
    with i3:
        md('<div class="glass"><div class="a-h">MEMORY HEALTH</div>' + bars(health) + "</div>")
    j1, j2 = st.columns(2)
    with j1:
        body = "".join(f'<div class="li">{esc(r["summary"])}<br><small>{esc(r["project"])} · {esc(r["filename"])} · '
                       f'used {r["retrieval_count"]}×</small></div>' for r in top) or \
            '<div class="sec-s2">Ask Echo a few questions to see usage here.</div>'
        md('<div class="glass"><div class="a-h">🔥 MOST USED KNOWLEDGE</div>' + body + "</div>")
    with j2:
        body = "".join(f'<div class="li">{chip("processing", str(r["type"]).upper())}{esc(r["summary"])}'
                       f'<br><small>{esc(r["project"])} · {esc(r["filename"])}</small></div>'
                       for r in dormant) or '<div class="sec-s2">Nothing dormant.</div>'
        md('<div class="glass"><div class="a-h">💤 VALUABLE KNOWLEDGE NOBODY HAS USED YET</div>' + body + "</div>")

md('<div class="foot">Built for TRIVORA 2026 · Project Echo · Every answer is grounded in your documents and cites its sources.</div>')