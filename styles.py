"""
styles.py — CSS NutriTrack AI.

Acuan: Apple design (respons instan, feedback saat ditekan, gerak halus tanpa
overshoot, material translusen, tipografi optik, reduced-motion/transparency/contrast).
Nama class dipertahankan sama dengan app.py lama, jadi tidak ada markup yang perlu diubah.
"""

CUSTOM_CSS = """
<style>
:root {
    /* Warna: satu aksen (hijau), sisanya netral */
    --bg: #f5f5f7;
    --surface: #ffffff;
    --ink: #1d1d1f;
    --ink-2: #515154;
    --ink-3: #86868b;
    --line: rgba(0, 0, 0, 0.08);
    --accent: #1b8a5a;
    --accent-soft: #e6f4ec;
    --accent-ink: #0f5c3a;
    --protein: #2f6fdb;
    --carbs: #c77d0a;
    --fat: #d64545;
    --water: #1a8fb0;
    --danger: #c0392b;

    /* Gerak: kurva halus tanpa overshoot (setara damping 1.0) */
    --ease: cubic-bezier(0.32, 0.72, 0, 1);
    --t-press: 100ms;
    --t-move: 320ms;

    /* Material translusen */
    --glass: rgba(255, 255, 255, 0.72);
    --glass-blur: saturate(180%) blur(20px);

    /* Radius sesuai hierarki: besar untuk permukaan besar, kecil untuk kontrol */
    --r-lg: 22px;
    --r-md: 16px;
    --r-sm: 12px;
}

html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, Roboto, sans-serif;
    background-color: var(--bg);
    color: var(--ink);
    -webkit-font-smoothing: antialiased;
}
[data-testid="stAppViewContainer"], .stApp { background: var(--bg); }

/* Tipografi: tracking mengecil seiring ukuran membesar, leading mengetat */
h1, h2, h3, h4 { color: var(--ink); font-weight: 700; }
h1 { letter-spacing: -0.03em; line-height: 1.05; }
h2 { letter-spacing: -0.025em; line-height: 1.1; }
h3 { letter-spacing: -0.02em; line-height: 1.15; font-size: 1.5rem; }
h4 { letter-spacing: -0.01em; line-height: 1.25; }
p, li, label { line-height: 1.5; }

footer { visibility: hidden; }
#MainMenu { visibility: hidden; }

/* Fokus keyboard terlihat jelas */
:focus-visible { outline: 3px solid rgba(27, 138, 90, 0.45); outline-offset: 2px; border-radius: 8px; }

/* ---------- HEADER: material translusen, konten bergulir di bawahnya ---------- */
header[data-testid="stHeader"] {
    background: var(--glass) !important;
    -webkit-backdrop-filter: var(--glass-blur);
    backdrop-filter: var(--glass-blur);
    border-bottom: 1px solid var(--line);
    z-index: 99999 !important;
}

/* ---------- SIDEBAR ---------- */
[data-testid="stSidebar"] {
    background: var(--glass);
    -webkit-backdrop-filter: var(--glass-blur);
    backdrop-filter: var(--glass-blur);
    border-right: 1px solid var(--line);
}
[data-testid="stSidebar"] h3 { font-weight: 700; letter-spacing: -0.01em; }

.nav-heading { display: flex; align-items: center; gap: 8px; margin-bottom: 0.6rem; }
.nav-heading .text { font-weight: 700; font-size: 1.05rem; color: var(--ink); letter-spacing: -0.01em; }

/* Menu navigasi: daftar halus, item aktif jelas, respons saat ditekan */
div[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] {
    display: flex; flex-direction: column; gap: 4px;
}
div[data-testid="stSidebar"] div[data-testid="stRadio"] label {
    background: transparent;
    border: 0;
    border-radius: var(--r-sm);
    padding: 10px 14px;
    margin: 0 !important;
    width: 100%;
    cursor: pointer;
    font-weight: 600;
    color: var(--ink-2);
    transition: background var(--t-press) ease-out, transform var(--t-press) ease-out, color var(--t-press) ease-out;
}
div[data-testid="stSidebar"] div[data-testid="stRadio"] label > div:first-child { display: none; }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:hover { background: rgba(0, 0, 0, 0.05); }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:active { transform: scale(0.97); }
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) {
    background: var(--accent-soft);
    color: var(--accent-ink);
}
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) p,
div[data-testid="stSidebar"] div[data-testid="stRadio"] label:has(input:checked) div {
    color: var(--accent-ink) !important;
}

/* ---------- HERO: tenang, satu fokus ---------- */
.app-header {
    padding: 0.4rem 0 1.6rem 0;
    margin-bottom: 1.2rem;
}
.app-header h1 {
    color: var(--ink) !important;
    font-weight: 700;
    font-size: clamp(2rem, 4.5vw, 3rem);
    margin: 0;
}
.app-header p {
    color: var(--ink-2);
    font-size: 1.05rem;
    margin: 0.5rem 0 0 0;
    max-width: 560px;
}

/* ---------- LABEL SECTION: sentence case, tenang ---------- */
.section-label {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--ink-3);
    margin-bottom: 0.15rem;
}

/* ---------- KARTU METRIK: permukaan putih, bayangan halus ---------- */
.metric-card {
    background: var(--surface);
    padding: 1.3rem 1.4rem;
    border-radius: var(--r-lg);
    border: 1px solid var(--line);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
    height: 100%;
}
.metric-icon {
    width: 36px; height: 36px;
    border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    font-size: 1.05rem;
    margin-bottom: 0.7rem;
}
.metric-label { font-size: 0.85rem; font-weight: 600; color: var(--ink-3); }
.metric-value {
    font-size: 2rem; font-weight: 700; color: var(--ink);
    margin-top: 0.15rem; letter-spacing: -0.03em; line-height: 1.1;
    font-variant-numeric: tabular-nums;
}
.metric-sub { font-size: 0.95rem; color: var(--ink-3); font-weight: 600; letter-spacing: 0; }

.icon-cal     { background: var(--accent-soft); color: var(--accent); }
.icon-left    { background: #e8effc; color: var(--protein); }
.icon-target  { background: #fbf0dc; color: var(--carbs); }
.icon-protein { background: #e8effc; color: var(--protein); }
.icon-carbs   { background: #fbf0dc; color: var(--carbs); }
.icon-fat     { background: #fbe7e7; color: var(--fat); }
.icon-water   { background: #e2f3f8; color: var(--water); }
.icon-export  { background: #eeeaf8; color: #6b4fc0; }
.icon-recipe  { background: #fbe8f1; color: #c0447f; }

/* Satu elemen unggulan: kartu kalori utama lebih menonjol */
.metric-hero { background: var(--accent-soft); border-color: rgba(27, 138, 90, 0.18); }
.metric-hero .metric-value { color: var(--accent-ink); }
.metric-hero-water { background: #e2f3f8; border-color: rgba(26, 143, 176, 0.18); }

/* ---------- PROGRESS BAR ---------- */
.progress-wrap {
    background: rgba(0, 0, 0, 0.07);
    border-radius: 999px; height: 12px; width: 100%;
    overflow: hidden; margin: 0.7rem 0 1.6rem 0;
}
.progress-fill {
    height: 100%; border-radius: 999px;
    background: var(--accent);
    transition: width var(--t-move) var(--ease);
}
.progress-fill.over    { background: var(--danger); }
.progress-fill.water   { background: var(--water); }
.progress-fill.protein { background: var(--protein); }
.progress-fill.carbs   { background: var(--carbs); }
.progress-fill.fat     { background: var(--fat); }
.progress-wrap.small { height: 8px; margin: 0.6rem 0 0.1rem 0; }

div[data-testid="stProgress"] { display: none; }

/* ---------- BANNER SARAN ---------- */
.advice-banner {
    border-radius: var(--r-md);
    padding: 1rem 1.2rem;
    font-size: 0.95rem;
    display: flex; align-items: flex-start; gap: 10px;
    border: 1px solid transparent;
}
.advice-warning { background: #fdeeed; color: #8c2a20; border-color: #f6cfcb; }
.advice-success { background: var(--accent-soft); color: var(--accent-ink); border-color: #c3e4d1; }
.advice-info    { background: #eaf0fb; color: #1f3f7a; border-color: #cddcf5; }

/* ---------- KEADAAN KOSONG: ajakan bertindak ---------- */
.empty-state {
    text-align: center;
    padding: 2.4rem 1.5rem;
    background: var(--surface);
    border: 1px dashed rgba(0, 0, 0, 0.18);
    border-radius: var(--r-lg);
    color: var(--ink-2);
}
.empty-state .emoji { font-size: 2rem; margin-bottom: 0.5rem; }
.empty-state b { color: var(--accent-ink); }

/* ---------- KARTU RESEP ---------- */
.recipe-card {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--r-md);
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.8rem;
}
.recipe-title { font-weight: 700; font-size: 1.05rem; color: var(--ink); margin-bottom: 0.2rem; letter-spacing: -0.01em; }
.recipe-macros { display: flex; gap: 8px; flex-wrap: wrap; font-size: 0.82rem; font-weight: 600; margin: 0.5rem 0; }
.recipe-macros span { padding: 3px 10px; border-radius: 999px; }
.macro-cal { background: var(--accent-soft); color: var(--accent-ink); }
.macro-p   { background: #e8effc; color: var(--protein); }
.macro-c   { background: #fbf0dc; color: var(--carbs); }
.macro-f   { background: #fbe7e7; color: var(--fat); }
.recipe-reason { font-size: 0.92rem; color: var(--ink-2); }

/* ---------- TOMBOL: respons di tekan, bukan saat dilepas ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, .stLinkButton > a {
    border-radius: var(--r-sm);
    font-weight: 600;
    transition: transform var(--t-press) ease-out, background var(--t-press) ease-out, box-shadow var(--t-move) var(--ease);
}
.stButton > button:active, .stDownloadButton > button:active,
.stFormSubmitButton > button:active, .stLinkButton > a:active {
    transform: scale(0.97);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {
    background: var(--accent);
    border: none;
    color: #fff;
    box-shadow: none;
}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {
    background: #167a4f;
}

/* Input: sudut konsisten, fokus jelas */
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-baseweb="textarea"] {
    border-radius: var(--r-sm) !important;
}

/* ---------- EXPANDER LOG ---------- */
div[data-testid="stExpander"] {
    border-radius: var(--r-md) !important;
    border: 1px solid var(--line) !important;
    background: var(--surface);
    overflow: hidden;
}

/* ---------- LOGIN / DAFTAR ---------- */
.auth-card {
    background: var(--surface);
    border-radius: var(--r-lg);
    border: 1px solid var(--line);
    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.06);
    padding: 2rem 2.2rem;
    margin-top: 0.5rem;
}
.auth-title { font-weight: 700; font-size: 1.4rem; color: var(--ink); letter-spacing: -0.02em; margin-bottom: 0.2rem; }
.auth-subtitle { font-size: 0.92rem; color: var(--ink-2); margin-bottom: 1.1rem; }

/* ---------- BADGE USER ---------- */
.user-badge {
    display: flex; align-items: center; gap: 10px;
    padding: 10px 12px;
    background: var(--surface);
    border-radius: var(--r-md);
    border: 1px solid var(--line);
    margin-bottom: 10px;
}
.user-avatar {
    width: 38px; height: 38px; border-radius: 50%;
    background: var(--accent); color: #fff;
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; flex-shrink: 0;
}
.user-name { font-weight: 600; font-size: 0.92rem; color: var(--ink); line-height: 1.2; }
.user-username { font-size: 0.8rem; color: var(--ink-3); }

/* ---------- ASISTEN NUTRI (CHAT MENGAMBANG) ---------- */
.st-key-va_toggle_btn button {
    width: 56px !important; height: 56px !important;
    border-radius: 50% !important;
    background: var(--accent) !important;
    border: none !important;
    box-shadow: 0 6px 20px rgba(27, 138, 90, 0.35) !important;
    font-size: 1.4rem !important;
    color: #fff !important;
    padding: 0 !important;
    transition: transform var(--t-press) ease-out !important;
}
.st-key-va_toggle_btn button:active { transform: scale(0.94) !important; }

.st-key-va_panel {
    background: var(--glass);
    -webkit-backdrop-filter: var(--glass-blur);
    backdrop-filter: var(--glass-blur);
    border-radius: var(--r-lg);
    border: 1px solid var(--line);
    box-shadow: 0 24px 60px -12px rgba(0, 0, 0, 0.28);
    overflow: hidden;
    transform-origin: bottom right;   /* muncul dari tombol pemicunya */
    animation: va-in var(--t-move) var(--ease);
}
@keyframes va-in {
    from { opacity: 0; transform: scale(0.92); }
    to   { opacity: 1; transform: scale(1); }
}
.va-header {
    color: var(--ink);
    font-weight: 700; font-size: 0.95rem;
    padding: 14px 18px;
    display: flex; align-items: center; gap: 8px;
    border-bottom: 1px solid var(--line);
}
.va-body-wrap { padding: 10px 14px 4px 14px; }
.va-hint { font-size: 0.78rem; color: var(--ink-3); padding: 0 14px 10px 14px; }
.st-key-va_input_box input { border-radius: 999px !important; }

/* Toast tidak boleh tertutup tombol chat */
div[data-testid="stToast"], div[data-testid="stToast"] *, [data-testid="stToastContainer"] {
    z-index: 2147483647 !important;
}

/* ---------- RESPONSIF ---------- */
@media (max-width: 640px) {
    .metric-value { font-size: 1.6rem; }
    .auth-card { padding: 1.4rem 1.2rem; }
    .st-key-va_panel { max-width: 94vw; }
}

/* ---------- AKSESIBILITAS ---------- */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition-duration: 0.01ms !important; }
    .stButton > button:active, .stDownloadButton > button:active,
    .stFormSubmitButton > button:active,
    div[data-testid="stSidebar"] div[data-testid="stRadio"] label:active { transform: none; }
}
@media (prefers-reduced-transparency: reduce) {
    :root { --glass: #ffffff; --glass-blur: none; }
}
@media (prefers-contrast: more) {
    :root { --line: rgba(0, 0, 0, 0.45); --ink-3: #4a4a4f; }
}
</style>
"""
