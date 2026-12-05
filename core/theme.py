import json

CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
:root{--card:rgba(255,255,255,.05);--line:rgba(255,255,255,.1);--violet:#8b5cf6;--cyan:#22d3ee;--pink:#ec4899;--green:#34d399;--red:#fb7185;--amber:#fbbf24;--txt:#e8ecff;--mut:#9aa6d6}
html,body,[class*="css"],.stApp{font-family:'Inter',sans-serif}
.stApp{background:#050816;color:var(--txt)}
.stApp:before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;background:radial-gradient(520px 420px at 12% 8%,rgba(139,92,246,.34),transparent 70%),radial-gradient(560px 460px at 90% 12%,rgba(34,211,238,.22),transparent 70%),radial-gradient(640px 520px at 55% 105%,rgba(236,72,153,.20),transparent 70%);animation:drift 22s ease-in-out infinite alternate}
.stApp:after{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;background-image:linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px);background-size:46px 46px;-webkit-mask-image:radial-gradient(ellipse at 50% 0%,#000 25%,transparent 75%);mask-image:radial-gradient(ellipse at 50% 0%,#000 25%,transparent 75%)}
[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:transparent}
[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container,[data-testid="stMainBlockContainer"]{position:relative;z-index:1;padding-top:1.4rem;padding-bottom:4rem;max-width:1280px}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0c1233 0%,#070b1d 100%);border-right:1px solid var(--line)}
::-webkit-scrollbar{width:10px;height:10px}
::-webkit-scrollbar-thumb{background:rgba(139,92,246,.45);border-radius:10px}
::-webkit-scrollbar-track{background:transparent}
@keyframes drift{0%{transform:translate3d(0,0,0) scale(1)}100%{transform:translate3d(-3%,2%,0) scale(1.12)}}
@keyframes fadeUp{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes pulse{0%{transform:scale(.6);opacity:1}100%{transform:scale(2.6);opacity:0}}
@keyframes shift{to{background-position:300% 0}}
@keyframes grow{from{width:0}}
@keyframes marq{to{transform:translateX(-50%)}}
.ticker{overflow:hidden;border-radius:14px;border:1px solid var(--line);background:rgba(255,255,255,.035);padding:10px 0;margin:16px 0 8px;-webkit-mask-image:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent);mask-image:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent)}
.ticker-in{display:inline-flex;gap:38px;white-space:nowrap;padding-left:38px;animation:marq 40s linear infinite}
.ticker-in span{font-size:.82rem;font-weight:600;color:#b8c3f5}
.radar{position:relative;width:290px;height:290px;border-radius:50%;background:radial-gradient(circle,rgba(139,92,246,.20),rgba(34,211,238,.04) 60%,transparent 72%);border:1px solid rgba(139,92,246,.55);box-shadow:0 0 70px rgba(139,92,246,.35),inset 0 0 40px rgba(34,211,238,.15);overflow:hidden;flex:none}
.radar.sm{width:78px;height:78px}
.radar:before{content:"";position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(139,92,246,.35)}
.radar:after{content:"";position:absolute;top:0;bottom:0;left:50%;width:1px;background:rgba(139,92,246,.35)}
.ring{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);border-radius:50%;border:1px solid rgba(139,92,246,.4)}
.ring.r1{width:68%;height:68%}
.ring.r2{width:36%;height:36%}
.sweep{position:absolute;inset:0;border-radius:50%;background:conic-gradient(from 0deg,rgba(34,211,238,.65),rgba(34,211,238,0) 30%);animation:spin 3.2s linear infinite;z-index:2}
.blip{position:absolute;width:10px;height:10px;border-radius:50%;background:var(--cyan);box-shadow:0 0 14px var(--cyan);z-index:3}
.blip:after{content:"";position:absolute;inset:0;border-radius:50%;border:2px solid var(--cyan);animation:pulse 2.4s ease-out infinite}
.blip.b1{top:28%;left:62%}
.blip.b2{top:64%;left:30%;background:var(--pink);box-shadow:0 0 14px var(--pink)}
.blip.b2:after{border-color:var(--pink);animation-delay:.8s}
.blip.b3{top:48%;left:78%}
.radar.sm .blip{width:6px;height:6px}
.stTabs [data-baseweb="tab-list"]{gap:8px;background:rgba(255,255,255,.04);padding:6px;border-radius:16px;border:1px solid var(--line);backdrop-filter:blur(10px)}
.stTabs [data-baseweb="tab"]{height:44px;border-radius:11px;padding:0 18px;color:#aab4e6;font-weight:600;background:transparent;transition:all .2s}
.stTabs [data-baseweb="tab"]:hover{background:rgba(255,255,255,.07);color:#fff}
.stTabs [aria-selected="true"]{background:linear-gradient(135deg,#7c3aed,#2563eb)!important;color:#fff!important;box-shadow:0 6px 22px rgba(124,58,237,.5)}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none}
.sec{margin:16px 0 14px}
.sec-t{font-family:'Space Grotesk',sans-serif;font-size:1.55rem;font-weight:700;color:#fff}
.sec-t:before{content:"";display:inline-block;width:6px;height:1.1em;vertical-align:-.18em;margin-right:12px;border-radius:4px;background:linear-gradient(180deg,#8b5cf6,#22d3ee)}
.sec-s{color:var(--mut);font-size:.95rem;margin-top:3px;margin-left:18px}
.glass{border-radius:18px;border:1px solid var(--line);background:var(--card);backdrop-filter:blur(12px);padding:16px 20px;margin:10px 0;animation:fadeUp .5s ease both}
.stButton>button,.stDownloadButton>button{border-radius:12px;border:1px solid var(--line);background:rgba(255,255,255,.05);color:var(--txt);font-weight:600;transition:all .2s}
.stButton>button:hover{border-color:var(--violet);box-shadow:0 0 0 1px var(--violet),0 8px 24px rgba(139,92,246,.35);transform:translateY(-1px);color:#fff}
.stButton>button[kind="primary"],button[data-testid="stBaseButton-primary"]{background:linear-gradient(120deg,#7c3aed,#2563eb,#06b6d4,#7c3aed)!important;background-size:250% 100%!important;border:none!important;color:#fff!important;box-shadow:0 8px 26px rgba(124,58,237,.5);transition:background-position .6s,transform .2s}
.stButton>button[kind="primary"]:hover,button[data-testid="stBaseButton-primary"]:hover{background-position:100% 0!important;transform:translateY(-2px)}
.stTextInput input,.stTextArea textarea{background:rgba(255,255,255,.05)!important;border:1px solid var(--line)!important;border-radius:12px!important;color:var(--txt)!important}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:var(--violet)!important;box-shadow:0 0 0 2px rgba(139,92,246,.35)!important}
[data-baseweb="select"]>div{background:rgba(255,255,255,.05)!important;border:1px solid var(--line)!important;border-radius:12px!important}
[data-testid="stFileUploaderDropzone"]{border:2px dashed rgba(139,92,246,.6)!important;background:linear-gradient(135deg,rgba(139,92,246,.10),rgba(34,211,238,.05))!important;border-radius:18px!important;padding:28px!important;transition:all .25s}
[data-testid="stFileUploaderDropzone"]:hover{border-color:var(--cyan)!important;box-shadow:0 0 34px rgba(34,211,238,.28)}
[data-testid="stChatMessage"]{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px 18px;margin-bottom:10px;backdrop-filter:blur(10px);animation:fadeUp .4s ease both}
[data-testid="stExpander"]{border:1px solid var(--line)!important;border-radius:14px!important;background:rgba(255,255,255,.03)}
[data-testid="stChatInput"]{border-radius:16px}
.badge{display:inline-block;padding:2px 12px;border-radius:99px;font-size:.75rem;font-weight:700;margin-top:6px}
.badge.high{background:rgba(52,211,153,.15);color:var(--green);border:1px solid rgba(52,211,153,.4)}
.badge.medium{background:rgba(251,191,36,.14);color:var(--amber);border:1px solid rgba(251,191,36,.4)}
.badge.low{background:rgba(251,113,133,.14);color:var(--red);border:1px solid rgba(251,113,133,.4)}
.alert{position:relative;overflow:hidden;border-radius:20px;padding:22px 24px;margin:16px 0;background:transparent;box-shadow:0 18px 50px rgba(124,58,237,.30);animation:fadeUp .6s ease both}
.alert:before{content:"";position:absolute;inset:-60%;z-index:0;background:conic-gradient(from 0deg,transparent 0 62%,var(--g1,#22d3ee) 80%,var(--g2,#8b5cf6) 92%,transparent 100%);animation:spin 5s linear infinite}
.alert:after{content:"";position:absolute;inset:1.5px;border-radius:19px;z-index:0;background:linear-gradient(135deg,#171d52,#0a0f2e 70%)}
.alert>*{position:relative;z-index:1}
.alert.conflict{--g1:#fb7185;--g2:#fbbf24;box-shadow:0 18px 50px rgba(251,113,133,.22)}
.alert.conflict:after{background:linear-gradient(135deg,#2c1233,#0a0f2e 70%)}
.alert-top{display:flex;gap:16px;align-items:center}
.ring-conf{position:relative;width:68px;height:68px;border-radius:50%;display:grid;place-items:center;flex:none}
.ring-conf:before{content:"";position:absolute;inset:6px;background:#0b1030;border-radius:50%}
.ring-conf span{position:relative;font-weight:800;font-size:.95rem;color:#fff}
.a-tag{font-size:.74rem;font-weight:800;letter-spacing:.14em;color:var(--cyan)}
.alert.conflict .a-tag{color:var(--red)}
.a-title{font-family:'Space Grotesk',sans-serif;font-size:1.3rem;font-weight:700;color:#fff;margin:3px 0 6px}
.a-flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:.85rem;color:var(--mut)}
.chip-p{padding:3px 12px;border-radius:999px;font-weight:700;font-size:.78rem}
.chip-p.now{background:rgba(236,72,153,.18);color:#f9a8d4;border:1px solid rgba(236,72,153,.4)}
.chip-p.old{background:rgba(34,211,238,.15);color:#67e8f9;border:1px solid rgba(34,211,238,.4)}
.a-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:14px}
@media(max-width:800px){.a-grid{grid-template-columns:1fr}}
.a-h{font-size:.72rem;font-weight:800;letter-spacing:.14em;color:var(--mut);margin-bottom:4px}
.alert p{margin:0 0 6px;line-height:1.55;color:#e8ecff}
.a-ev{margin:12px 0 0;padding:10px 14px;border-radius:12px;background:rgba(0,0,0,.30);font-size:.85rem;color:#c7d0ff}
.a-ev ul{margin:4px 0 0 18px;padding:0}
.a-src{margin-top:10px;font-size:.85rem;color:var(--mut)}
.a-note{margin-top:6px;font-size:.78rem;color:var(--mut);opacity:.85}
.tl{position:relative;margin:8px 0 8px 10px;padding-left:26px}
.tl:before{content:"";position:absolute;left:6px;top:6px;bottom:6px;width:2px;background:linear-gradient(180deg,var(--violet),var(--cyan),var(--pink))}
.tl-item{position:relative;padding:12px 16px;margin:0 0 12px;border-radius:14px;background:var(--card);border:1px solid var(--line);backdrop-filter:blur(8px);animation:fadeUp .5s ease both;transition:transform .2s,border-color .2s}
.tl-item:hover{transform:translateX(4px);border-color:rgba(139,92,246,.6)}
.tl-item:before{content:"";position:absolute;left:-27px;top:18px;width:14px;height:14px;border-radius:50%;background:var(--green);box-shadow:0 0 0 4px rgba(52,211,153,.2),0 0 18px var(--green)}
.tl-item.superseded:before{background:#7b84a8;box-shadow:0 0 0 4px rgba(123,132,168,.2)}
.tl-item.conflict:before{background:var(--red);box-shadow:0 0 0 4px rgba(251,113,133,.25),0 0 18px var(--red)}
.tl-item.conflict{border-color:rgba(251,113,133,.45)}
.tl-item.superseded{opacity:.72}
.tl-item.superseded .tl-text{text-decoration:line-through;text-decoration-color:rgba(255,255,255,.35)}
.tl-date{font-weight:700;font-size:.85rem;color:#cbd5ff}
.tl-text{margin:4px 0;line-height:1.5}
.tl-src{font-size:.8rem;color:var(--mut)}
.chip{display:inline-block;border-radius:999px;padding:2px 10px;font-size:.7rem;font-weight:800;letter-spacing:.06em;margin-left:10px;background:rgba(255,255,255,.08);color:#cbd5ff;border:1px solid var(--line)}
.chip.current,.chip.processed{background:rgba(52,211,153,.15);color:var(--green);border:1px solid rgba(52,211,153,.4)}
.chip.superseded{background:rgba(123,132,168,.18);color:#aab3d8;border:1px solid rgba(123,132,168,.4)}
.chip.conflict,.chip.failed{background:rgba(251,113,133,.15);color:var(--red);border:1px solid rgba(251,113,133,.4)}
.chip.duplicate{background:rgba(251,191,36,.14);color:var(--amber);border:1px solid rgba(251,191,36,.4)}
.chip.processing{background:rgba(34,211,238,.14);color:var(--cyan);border:1px solid rgba(34,211,238,.4)}
.tbl{width:100%;border-collapse:separate;border-spacing:0 8px}
.tbl th{font-size:.72rem;letter-spacing:.12em;color:var(--mut);text-align:left;padding:0 14px;font-weight:800}
.tbl td{background:var(--card);padding:11px 14px;border-top:1px solid var(--line);border-bottom:1px solid var(--line);font-size:.92rem}
.tbl tr:hover td{background:rgba(139,92,246,.10)}
.tbl td:first-child{border-left:1px solid var(--line);border-radius:12px 0 0 12px}
.tbl td:last-child{border-right:1px solid var(--line);border-radius:0 12px 12px 0}
.tbl .chip{margin-left:0}
.pj{padding:2px 10px;border-radius:8px;background:rgba(139,92,246,.18);color:#c4b5fd;font-weight:700;font-size:.8rem}
.bar-row{display:flex;align-items:center;gap:12px;margin:10px 0}
.bar-l{width:120px;font-size:.85rem;color:#cbd5ff;text-transform:capitalize}
.bar{flex:1;height:12px;border-radius:99px;background:rgba(255,255,255,.07);overflow:hidden}
.bar-f{height:100%;border-radius:99px;background:linear-gradient(90deg,var(--violet),var(--cyan));animation:grow 1.2s ease both}
.bar-n{width:30px;text-align:right;font-weight:700}
.li{padding:10px 0;border-bottom:1px solid var(--line);font-size:.9rem;line-height:1.5}
.li small{color:var(--mut)}
.sec-s2{color:var(--mut);font-size:.9rem}
.scan{display:flex;align-items:center;gap:18px;padding:14px 20px;border-radius:18px;border:1px solid rgba(34,211,238,.4);background:rgba(34,211,238,.07);margin:10px 0}
.scan-t{font-weight:700;color:#67e8f9}
.scan-s{color:var(--mut);font-size:.88rem}
.logo{display:flex;align-items:center;gap:10px;margin-bottom:8px}
.logo-i{width:42px;height:42px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,#7c3aed,#22d3ee);font-size:1.4rem;box-shadow:0 0 24px rgba(124,58,237,.6)}
.logo-t{font-family:'Space Grotesk',sans-serif;font-size:1.4rem;font-weight:700;color:#fff;line-height:1}
.logo-s{font-size:.66rem;color:var(--mut);letter-spacing:.12em}
.side-h{font-size:.72rem;font-weight:800;letter-spacing:.14em;color:var(--mut);margin:18px 0 6px}
.side-step{font-size:.84rem;color:#cbd5ff;margin:5px 0;line-height:1.45}
.tech span{display:inline-block;margin:3px 4px 3px 0;padding:3px 10px;border-radius:99px;border:1px solid var(--line);font-size:.72rem;color:#aab4e6}
.foot{text-align:center;color:var(--mut);font-size:.8rem;margin-top:36px;opacity:.8}
"""

RADAR = ('<div class="radar"><div class="ring r1"></div><div class="ring r2"></div>'
         '<div class="sweep"></div><div class="blip b1"></div><div class="blip b2"></div>'
         '<div class="blip b3"></div></div>')
RADAR_SM = RADAR.replace('class="radar"', 'class="radar sm"')

HERO_PAGE = r"""
<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:transparent;font-family:Inter,Arial,sans-serif;color:#e8ecff;overflow:hidden}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes shift{to{background-position:300% 0}}
@keyframes pulse{0%{transform:scale(.6);opacity:1}100%{transform:scale(2.6);opacity:0}}
@keyframes blink{50%{opacity:0}}
.hero{position:relative;height:100%;border-radius:26px;overflow:hidden;box-shadow:0 24px 70px rgba(0,0,0,.5)}
.hero:before{content:"";position:absolute;inset:-70%;background:conic-gradient(from 0deg,transparent 0 60%,#22d3ee 78%,#8b5cf6 90%,#ec4899 96%,transparent 100%);animation:spin 7s linear infinite}
.hero:after{content:"";position:absolute;inset:1.5px;border-radius:25px;background:linear-gradient(135deg,#140f3d 0%,#0a1034 55%,#0b0a2c 100%)}
canvas{position:absolute;left:0;top:0;z-index:1}
.in{position:absolute;inset:0;z-index:2;display:flex;align-items:center;justify-content:space-between;gap:24px;padding:30px 44px}
.l{flex:1;min-width:0}
.eye{font-size:.76rem;font-weight:700;letter-spacing:.22em;color:#22d3ee}
h1{font-family:'Space Grotesk',sans-serif;font-size:clamp(1.8rem,3.3vw,3rem);line-height:1.08;font-weight:700;margin:10px 0 12px;color:#fff}
.g{background:linear-gradient(90deg,#8b5cf6,#22d3ee,#ec4899,#8b5cf6);background-size:300% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;animation:shift 6s linear infinite}
p{color:#a9b4e6;font-size:1rem;line-height:1.55;margin:0 0 18px;max-width:640px}
.sbox{display:flex;align-items:center;gap:10px;max-width:640px;padding:12px 16px;border-radius:14px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);font-size:.95rem;min-height:48px;backdrop-filter:blur(6px)}
.cur{display:inline-block;width:2px;height:1.1em;background:#22d3ee;animation:blink 1s steps(2) infinite}
.sres{max-width:640px;margin-top:10px;padding:10px 16px;border-radius:12px;background:rgba(34,211,238,.10);border:1px solid rgba(34,211,238,.35);color:#9eeaf7;font-size:.88rem;font-weight:600;opacity:0;transition:opacity .5s;min-height:40px}
.r{flex:none;display:flex;justify-content:center}
.radar{position:relative;width:270px;height:270px;border-radius:50%;background:radial-gradient(circle,rgba(139,92,246,.22),rgba(34,211,238,.04) 60%,transparent 72%);border:1px solid rgba(139,92,246,.55);box-shadow:0 0 70px rgba(139,92,246,.4),inset 0 0 40px rgba(34,211,238,.15);overflow:hidden}
.radar:before{content:"";position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(139,92,246,.35)}
.radar:after{content:"";position:absolute;top:0;bottom:0;left:50%;width:1px;background:rgba(139,92,246,.35)}
.ring{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);border-radius:50%;border:1px solid rgba(139,92,246,.4)}
.r1{width:68%;height:68%}.r2{width:36%;height:36%}
.sweep{position:absolute;inset:0;border-radius:50%;background:conic-gradient(from 0deg,rgba(34,211,238,.7),rgba(34,211,238,0) 30%);animation:spin 3.2s linear infinite;z-index:2}
.blip{position:absolute;width:10px;height:10px;border-radius:50%;background:#22d3ee;box-shadow:0 0 14px #22d3ee;z-index:3}
.blip:after{content:"";position:absolute;inset:0;border-radius:50%;border:2px solid #22d3ee;animation:pulse 2.4s ease-out infinite}
.b1{top:28%;left:62%}
.b2{top:64%;left:30%;background:#ec4899;box-shadow:0 0 14px #ec4899}
.b2:after{border-color:#ec4899;animation-delay:.8s}
.b3{top:48%;left:78%}
@media(max-width:820px){.r{display:none}.in{padding:24px}}
</style></head><body>
<div class="hero" id="hero">
  <canvas id="c"></canvas>
  <div class="in">
    <div class="l">
      <div class="eye">TRIVORA 2026 · PROJECT ECHO</div>
      <h1>An organization that<br>never forgets <span class="g">anything.</span></h1>
      <p>Echo turns scattered documents, meetings and decisions into a living memory, and proactively resurfaces forgotten knowledge before your team solves the same problem twice.</p>
      <div class="sbox"><span>🔎</span><span id="ty"></span><i class="cur"></i></div>
      <div class="sres" id="rs"></div>
    </div>
    <div class="r"><div class="radar"><div class="ring r1"></div><div class="ring r2"></div><div class="sweep"></div><div class="blip b1"></div><div class="blip b2"></div><div class="blip b3"></div></div></div>
  </div>
</div>
<script>
var hero=document.getElementById("hero"),cv=document.getElementById("c"),ctx=cv.getContext("2d");
var DPR=Math.min(2,window.devicePixelRatio||1),W=0,H=0,P=[],mx=-999,my=-999;
var COLS=["#8b5cf6","#22d3ee","#ec4899"];
function size(){var r=hero.getBoundingClientRect();W=r.width;H=r.height;cv.width=W*DPR;cv.height=H*DPR;cv.style.width=W+"px";cv.style.height=H+"px";ctx.setTransform(DPR,0,0,DPR,0,0);
  var n=Math.floor(Math.min(95,W/13));P=[];
  for(var i=0;i<n;i++){P.push({x:Math.random()*W,y:Math.random()*H,vx:(Math.random()-.5)*.4,vy:(Math.random()-.5)*.4,r:1.2+Math.random()*1.9,c:COLS[i%3]});}}
size();window.addEventListener("resize",size);
hero.addEventListener("mousemove",function(e){var b=hero.getBoundingClientRect();mx=e.clientX-b.left;my=e.clientY-b.top;});
hero.addEventListener("mouseleave",function(){mx=-999;my=-999;});
function draw(){
  ctx.clearRect(0,0,W,H);
  for(var i=0;i<P.length;i++){var p=P[i];p.x+=p.vx;p.y+=p.vy;
    if(p.x<0||p.x>W)p.vx*=-1;if(p.y<0||p.y>H)p.vy*=-1;
    var dx=mx-p.x,dy=my-p.y,d=Math.sqrt(dx*dx+dy*dy);
    if(d<150){p.x+=dx*0.012;p.y+=dy*0.012;ctx.strokeStyle="rgba(34,211,238,"+(1-d/150)*0.6+")";ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(mx,my);ctx.stroke();}
    for(var j=i+1;j<P.length;j++){var q=P[j],ex=p.x-q.x,ey=p.y-q.y,e=Math.sqrt(ex*ex+ey*ey);
      if(e<115){ctx.strokeStyle="rgba(139,92,246,"+(1-e/115)*0.32+")";ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke();}}
    ctx.fillStyle=p.c;ctx.shadowColor=p.c;ctx.shadowBlur=10;ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,6.283);ctx.fill();ctx.shadowBlur=0;}
  requestAnimationFrame(draw);}
draw();
var S=[
 {q:"Why did we choose PostgreSQL over MongoDB?",a:"📌 Decision recovered: Architecture review, 12 Feb, with the reasons and the approver cited"},
 {q:"Our upload service keeps running out of memory...",a:"🔔 Echo Radar: Atlas fixed this in June, 95% match, streaming fix recommended"},
 {q:"What is the current Beacon deadline?",a:"🕰️ 20 Jan 2027, and two older deadlines are preserved in the timeline"}
];
var ty=document.getElementById("ty"),rs=document.getElementById("rs"),si=0;
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
async function loop(){
  while(true){var s=S[si%S.length];rs.style.opacity=0;ty.textContent="";
    for(var k=0;k<s.q.length;k++){ty.textContent+=s.q.charAt(k);await sleep(38);}
    await sleep(350);rs.textContent=s.a;rs.style.opacity=1;await sleep(3600);
    for(var i=s.q.length;i>=0;i-=3){ty.textContent=s.q.slice(0,Math.max(i,0));await sleep(12);}
    si++;}}
loop();
</script></body></html>
"""

STATS_TEMPLATE = r"""
<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&family=Space+Grotesk:wght@600;700&display=swap');
*{box-sizing:border-box}
html,body{margin:0;background:transparent;font-family:Inter,Arial,sans-serif;overflow:hidden}
@keyframes up{to{opacity:1;transform:none}}
.g{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;padding:4px 2px}
@media(max-width:760px){.g{grid-template-columns:repeat(2,1fr)}}
.stat{position:relative;padding:16px 18px;border-radius:18px;border:1px solid rgba(255,255,255,.1);background:rgba(255,255,255,.055);overflow:hidden;opacity:0;transform:translateY(14px);animation:up .6s ease forwards;transition:transform .25s,box-shadow .25s}
.stat:hover{transform:translateY(-4px);box-shadow:0 14px 40px rgba(139,92,246,.3)}
.stat:before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:linear-gradient(90deg,var(--c),transparent)}
.stat:after{content:"";position:absolute;right:-30px;top:-30px;width:90px;height:90px;border-radius:50%;background:var(--c);opacity:.2;filter:blur(18px)}
.ic{font-size:1.3rem;position:relative}
.v{font-family:'Space Grotesk',sans-serif;font-size:2.2rem;font-weight:700;color:#fff;line-height:1.1;margin-top:4px;position:relative}
.l{color:#9aa6d6;font-size:.74rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;position:relative}
</style></head><body>
<div class="g" id="g"></div>
<script>
var cards=__CARDS__;
var root=document.getElementById("g");
cards.forEach(function(c,i){
  var d=document.createElement("div");d.className="stat";d.style.setProperty("--c",c.color);d.style.animationDelay=(i*90)+"ms";
  d.innerHTML='<div class="ic">'+c.icon+'</div><div class="v">0</div><div class="l">'+c.label+'</div>';
  root.appendChild(d);
  var el=d.querySelector(".v"),t=c.value,s=performance.now(),dur=1400;
  (function f(n){var p=Math.min(1,(n-s)/dur);el.textContent=Math.round(t*(1-Math.pow(1-p,3)));if(p<1)requestAnimationFrame(f);})(s);
});
</script></body></html>
"""

TICKER_ITEMS = ["🧠 Generative AI + RAG", "🔎 Semantic search with pgvector", "📡 Proactive Echo Radar",
                "⚖️ Conflict detection", "🕰️ Memory evolution", "🕸️ Knowledge graph",
                "📚 Every answer cites its sources", "🛡️ Refuses when evidence is weak", "🌐 Multi-workspace memory"]


def stats_page(cards):
    data = [{"icon": i, "label": l, "value": int(v), "color": c} for i, l, v, c in cards]
    return STATS_TEMPLATE.replace("__CARDS__", json.dumps(data))


def ticker_html():
    items = "".join(f"<span>{t}</span>" for t in TICKER_ITEMS)
    return f'<div class="ticker"><div class="ticker-in">{items}{items}</div></div>'