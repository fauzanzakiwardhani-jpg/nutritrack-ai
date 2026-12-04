"""
styles.py v2 — NutriTrack AI (lebih hidup, tetap berpegang pada prinsip Apple design:
respons instan saat ditekan, gerak halus tanpa overshoot, material translusen,
reduced-motion/transparency/contrast). Class lama dipertahankan; ditambah
.hero-card / .ring untuk kartu kalori utama.
"""

CUSTOM_CSS = """
<style>
@property --p { syntax: '<number>'; inherits: false; initial-value: 0; }

:root {
    --bg: #eef3f0;
    --surface: #ffffff;
    --ink: #14211b;
    --ink-2: #4b5a52;
    --ink-3: #7d8c84;
    --line: rgba(20, 33, 27, 0.08);
    --accent: #16a06b;
    --accent-2: #0e7a68;
    --accent-deep: #0b3d33;
    --accent-soft: #e2f6ec;
    --protein: #3b6fe0;
    --carbs: #e08a0b;
    --fat: #e2504a;
    --water: #129ec4;
    --danger: #d9453b;
    --ease: cubic-bezier(0.32, 0.72, 0, 1);
    --t-press: 100ms;
    --t-move: 360ms;
    --glass: rgba(255, 255, 255, 0.72);
    --glass-blur: saturate(180%) blur(20px);
    --r-xl: 28px; --r-lg: 22px; --r-md: 16px; --r-sm: 12px;
    --shadow: 0 1px 2px rgba(20,33,27,.04), 0 8px 24px -12px rgba(20,33,27,.12);
}

html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", system-ui, Roboto, sans-serif;
    color: var(--ink);
    -webkit-font-smoothing: antialiased;
}
.stApp, [data-testid="stAppViewContainer"] {
    background:
        radial-gradient(60rem 28rem at 100% -10%, rgba(22,160,107,.13), transparent 60%),
        radial-gradient(44rem 24rem at -10% 0%, rgba(18,158,196,.10), transparent 60%),
        var(--bg);
}
h1,h2,h3,h4 { color: var(--ink); font-weight: 750; }
h1 { letter-spacing: -0.035em; line-height: 1.03; }
h3 { letter-spacing: -0.025em; line-height: 1.12; font-size: 1.55rem; }
h4 { letter-spacing: -0.012em; }
p, li, label { line-height: 1.5; }
footer, #MainMenu { visibility: hidden; }
:focus-visible { outline: 3px solid rgba(22,160,107,.45); outline-offset: 2px; border-radius: 8px; }

header[data-testid="stHeader"] {
    background: var(--glass) !important;
    -webkit-backdrop-filter: var(--glass-blur); backdrop-filter: var(--glass-blur);
    border-bottom: 1px solid var(--line);
    z-index: 99999 !important;
}

/* ---------- SIDEBAR ---------- */
[data-testid="stSidebar"] {
    background: var(--glass);
    -webkit-backdrop-filter: var(--glass-blur); backdrop-filter: var(--glass-blur);
    border-right: 1px solid var(--line);
}
.nav-heading { display:flex; align-items:center; gap:8px; margin-bottom:.6rem; }
.nav-heading .text { font-weight:750; font-size:1.05rem; letter-spacing:-0.01em; }
div[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] { display:flex; flex-direction:column; gap:4px; }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label {
    background: transparent; border: 0; border-radius: var(--r-sm);
    padding: 11px 14px; margin: 0 !important; width: 100%; cursor: pointer;
    font-weight: 600; color: var(--ink-2);
    transition: background var(--t-press) ease-out, transform var(--t-press) ease-out, color var(--t-press) ease-out;
}
div[data-testid="stSidebar"] div[data-testid="stRadio"] label > div:first-child { display: none; }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:hover { background: rgba(20,33,27,.05); }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:active { transform: scale(.97); }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) {
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
    box-shadow: 0 6px 16px -6px rgba(14,122,104,.55);
}
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) p,
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) div { color: #fff !important; }

/* ---------- HERO HEADER (satu momen animasi saat halaman dimuat) ---------- */
.app-header { padding: .2rem 0 1.4rem 0; margin-bottom: 1rem; animation: rise .6s var(--ease) both; }
.app-header h1 { color: var(--ink) !important; font-size: clamp(2.1rem, 4.8vw, 3.2rem); margin: 0; }
.app-header p { color: var(--ink-2); font-size: 1.08rem; margin: .5rem 0 0 0; max-width: 560px; }
@keyframes rise { from { opacity:0; transform: translateY(10px); } to { opacity:1; transform:none; } }

.section-label { font-size:.85rem; font-weight:650; color: var(--accent-2); margin-bottom:.1rem; }

/* ---------- HERO KALORI: cincin progres ---------- */
.hero-card {
    display: flex; align-items: center; gap: 2rem; flex-wrap: wrap;
    padding: 1.8rem 2rem; margin-bottom: 1rem;
    border-radius: var(--r-xl); color: #fff;
    background:
        radial-gradient(30rem 16rem at 90% -20%, rgba(255,255,255,.18), transparent 60%),
        linear-gradient(135deg, var(--accent-deep) 0%, var(--accent-2) 55%, var(--accent) 100%);
    box-shadow: 0 24px 48px -20px rgba(11,61,51,.55);
}
.ring {
    --ring: #7cf2c1;
    width: 168px; height: 168px; border-radius: 50%; flex-shrink: 0;
    display: grid; place-items: center;
    background: conic-gradient(var(--ring) calc(var(--p) * 1%), rgba(255,255,255,.18) 0);
    animation: ring-in 1s var(--ease) both;
}
.ring.over { --ring: #ff8a80; }
@keyframes ring-in { from { --p: 0; } }
.ring-inner {
    width: 134px; height: 134px; border-radius: 50%;
    background: var(--accent-deep);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
}
.ring-num { font-size: 2.3rem; font-weight: 750; letter-spacing: -0.04em; line-height: 1; font-variant-numeric: tabular-nums; }
.ring-unit { font-size: .8rem; color: rgba(255,255,255,.72); margin-top: .3rem; }
.hero-stats { display: flex; gap: 2.2rem; flex-wrap: wrap; }
.hs-label { font-size: .85rem; color: rgba(255,255,255,.72); font-weight: 600; }
.hs-value { font-size: 1.9rem; font-weight: 750; letter-spacing: -0.03em; font-variant-numeric: tabular-nums; }

/* ---------- KARTU METRIK ---------- */
.metric-card {
    background: var(--surface); padding: 1.3rem 1.4rem;
    border-radius: var(--r-lg); border: 1px solid var(--line);
    box-shadow: var(--shadow); height: 100%;
}
.metric-icon {
    width: 40px; height: 40px; border-radius: 13px;
    display:flex; align-items:center; justify-content:center;
    font-size: 1.15rem; margin-bottom: .75rem;
}
.metric-label { font-size:.85rem; font-weight:650; color: var(--ink-3); }
.metric-value { font-size:2rem; font-weight:750; letter-spacing:-0.035em; line-height:1.1; margin-top:.15rem; font-variant-numeric: tabular-nums; }
.metric-sub { font-size:.95rem; color: var(--ink-3); font-weight:600; letter-spacing:0; }

.icon-cal{background:var(--accent-soft);color:var(--accent)} .icon-left{background:#e6edfc;color:var(--protein)}
.icon-target{background:#fdeed6;color:var(--carbs)} .icon-protein{background:#e6edfc;color:var(--protein)}
.icon-carbs{background:#fdeed6;color:var(--carbs)} .icon-fat{background:#fde6e5;color:var(--fat)}
.icon-water{background:#dff3fa;color:var(--water)} .icon-export{background:#eeeaf8;color:#6b4fc0}
.icon-recipe{background:#fbe8f1;color:#c0447f}

.metric-hero { background: linear-gradient(160deg, var(--accent-soft), #fff 70%); border-color: rgba(22,160,107,.2); }
.metric-hero-water { background: linear-gradient(160deg, #dff3fa, #fff 70%); border-color: rgba(18,158,196,.22); }

/* ---------- PROGRESS ---------- */
.progress-wrap { background: rgba(20,33,27,.08); border-radius:999px; height:12px; width:100%; overflow:hidden; margin:.7rem 0 1.6rem 0; }
.progress-fill { height:100%; border-radius:999px; background: linear-gradient(90deg, var(--accent), #44cf97); transition: width var(--t-move) var(--ease); }
.progress-fill.over { background: linear-gradient(90deg, var(--danger), #f2807a); }
.progress-fill.water { background: linear-gradient(90deg, var(--water), #5fd0ee); }
.progress-fill.protein { background: linear-gradient(90deg, var(--protein), #7ea3f2); }
.progress-fill.carbs { background: linear-gradient(90deg, var(--carbs), #f5bb55); }
.progress-fill.fat { background: linear-gradient(90deg, var(--fat), #f59089); }
.progress-wrap.small { height:8px; margin:.6rem 0 .1rem 0; }
div[data-testid="stProgress"] { display: none; }

/* ---------- BANNER ---------- */
.advice-banner { border-radius: var(--r-md); padding: 1rem 1.2rem; font-size:.95rem; display:flex; align-items:flex-start; gap:10px; border:1px solid transparent; }
.advice-warning { background:#fdeeed; color:#8c2a20; border-color:#f6cfcb; }
.advice-success { background: var(--accent-soft); color: var(--accent-deep); border-color:#bfe6d2; }
.advice-info { background:#e9f0fc; color:#1f3f7a; border-color:#cddcf5; }

.empty-state { text-align:center; padding:2.4rem 1.5rem; background: rgba(255,255,255,.7); border:1.5px dashed rgba(20,33,27,.18); border-radius: var(--r-lg); color: var(--ink-2); }
.empty-state .emoji { font-size:2.2rem; margin-bottom:.5rem; }
.empty-state b { color: var(--accent-2); }

/* ---------- RESEP ---------- */
.recipe-card { background: var(--surface); border:1px solid var(--line); border-radius: var(--r-lg); padding:1.1rem 1.3rem; margin-bottom:.8rem; box-shadow: var(--shadow); }
.recipe-title { font-weight:750; font-size:1.08rem; letter-spacing:-0.01em; margin-bottom:.2rem; }
.recipe-macros { display:flex; gap:8px; flex-wrap:wrap; font-size:.82rem; font-weight:650; margin:.5rem 0; }
.recipe-macros span { padding:4px 11px; border-radius:999px; }
.macro-cal{background:var(--accent-soft);color:var(--accent-deep)} .macro-p{background:#e6edfc;color:var(--protein)}
.macro-c{background:#fdeed6;color:#a96400} .macro-f{background:#fde6e5;color:#b93832}
.recipe-reason { font-size:.92rem; color: var(--ink-2); }

/* ---------- TOMBOL ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, .stLinkButton > a {
    border-radius: var(--r-sm); font-weight: 650;
    transition: transform var(--t-press) ease-out, background var(--t-press) ease-out, box-shadow var(--t-move) var(--ease);
}
.stButton > button:active, .stDownloadButton > button:active, .stFormSubmitButton > button:active, .stLinkButton > a:active { transform: scale(.97); }
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    background: linear-gradient(135deg, var(--accent), var(--accent-2)); border:none; color:#fff;
    box-shadow: 0 8px 18px -8px rgba(14,122,104,.6);
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover { box-shadow: 0 10px 22px -8px rgba(14,122,104,.7); }

div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] { border-radius: var(--r-sm) !important; }
div[data-testid="stExpander"] { border-radius: var(--r-md) !important; border:1px solid var(--line) !important; background: var(--surface); box-shadow: var(--shadow); overflow:hidden; }
[data-testid="stFileUploader"] section { border-radius: var(--r-lg); border: 1.5px dashed rgba(22,160,107,.45); background: rgba(255,255,255,.7); }

/* ---------- AUTH ---------- */
.auth-card { background: var(--surface); border-radius: var(--r-xl); border:1px solid var(--line); box-shadow: 0 24px 60px -24px rgba(20,33,27,.25); padding:2rem 2.2rem; margin-top:.5rem; animation: rise .6s var(--ease) both; }
.auth-title { font-weight:750; font-size:1.45rem; letter-spacing:-0.025em; margin-bottom:.2rem; }
.auth-subtitle { font-size:.92rem; color: var(--ink-2); margin-bottom:1.1rem; }

.user-badge { display:flex; align-items:center; gap:10px; padding:10px 12px; background: var(--surface); border-radius: var(--r-md); border:1px solid var(--line); margin-bottom:10px; box-shadow: var(--shadow); }
.user-avatar { width:40px; height:40px; border-radius:50%; background: linear-gradient(135deg, var(--accent), var(--accent-2)); color:#fff; display:flex; align-items:center; justify-content:center; font-weight:750; flex-shrink:0; }
.user-name { font-weight:650; font-size:.92rem; line-height:1.2; }
.user-username { font-size:.8rem; color: var(--ink-3); }

/* ---------- ASISTEN NUTRI ---------- */
.st-key-va_toggle_btn button {
    width:58px !important; height:58px !important; border-radius:50% !important;
    background: linear-gradient(135deg, var(--accent), var(--accent-2)) !important; border:none !important;
    box-shadow: 0 10px 24px -6px rgba(14,122,104,.55) !important;
    font-size:1.5rem !important; color:#fff !important; padding:0 !important;
    transition: transform var(--t-press) ease-out !important;
}
.st-key-va_toggle_btn button:active { transform: scale(.94) !important; }
.st-key-va_panel {
    background: var(--glass); -webkit-backdrop-filter: var(--glass-blur); backdrop-filter: var(--glass-blur);
    border-radius: var(--r-xl); border:1px solid var(--line);
    box-shadow: 0 28px 64px -16px rgba(20,33,27,.35); overflow:hidden;
    transform-origin: bottom right; animation: va-in var(--t-move) var(--ease);
}
@keyframes va-in { from { opacity:0; transform: scale(.92); } to { opacity:1; transform: scale(1); } }
.va-header { background: linear-gradient(135deg, var(--accent-2), var(--accent)); color:#fff; font-weight:750; font-size:.95rem; padding:14px 18px; display:flex; align-items:center; gap:8px; }
.va-body-wrap { padding:10px 14px 4px 14px; }
.va-hint { font-size:.78rem; color: var(--ink-3); padding:0 14px 10px 14px; }
.st-key-va_input_box input { border-radius:999px !important; }
div[data-testid="stToast"], div[data-testid="stToast"] *, [data-testid="stToastContainer"] { z-index: 2147483647 !important; }

/* ---------- CONTAINER BERKUNCI (menggantikan <div> pembungkus yang tidak bekerja di Streamlit) ---------- */
.st-key-auth_card {
    background: var(--surface); border-radius: var(--r-xl); border: 1px solid var(--line);
    box-shadow: 0 24px 60px -24px rgba(20,33,27,.25); padding: 2rem 2.2rem; margin-top: .5rem;
    animation: rise .6s var(--ease) both;
}
[class*="st-key-chart_card"], [class*="st-key-profile_card"] {
    background: var(--surface); border-radius: var(--r-lg); border: 1px solid var(--line);
    box-shadow: var(--shadow); padding: 1.5rem; margin-bottom: 1rem;
}

/* ---------- RESPONSIF ---------- */
@media (max-width: 640px) {
    .hero-card { padding:1.4rem; gap:1.2rem; justify-content:center; text-align:center; }
    .ring { width:150px; height:150px; } .ring-inner { width:120px; height:120px; }
    .hero-stats { justify-content:center; gap:1.6rem; }
    .metric-value { font-size:1.6rem; } .auth-card, .st-key-auth_card { padding:1.4rem 1.2rem; }
    .st-key-va_panel { max-width:94vw; }
}

/* ---------- AKSESIBILITAS ---------- */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition-duration: .01ms !important; }
}
@media (prefers-reduced-transparency: reduce) { :root { --glass:#fff; --glass-blur:none; } }
@media (prefers-contrast: more) { :root { --line: rgba(0,0,0,.45); --ink-3:#3e4a44; } }
</style>
"""
