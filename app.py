import hashlib
import io
import os
import secrets
import sqlite3
import traceback
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

import ai_service
from ai_service import AINotConfiguredError, AITimeoutError
from styles import CUSTOM_CSS

try:
    from fpdf import FPDF
    FPDF_AVAILABLE = True
except ImportError:
    FPDF_AVAILABLE = False

try:
    import openpyxl  # noqa: F401 — dipakai secara internal oleh pandas ExcelWriter(engine='openpyxl')
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    from streamlit_float import float_init
    FLOAT_AVAILABLE = True
except ImportError:
    FLOAT_AVAILABLE = False

# ----------------------------------------------------
# 1. PAGE CONFIGURATION & SETUP
# ----------------------------------------------------
st.set_page_config(
    page_title="AI NutriTrack - Smart Calorie & Health Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

api_key = ai_service.API_KEY  # dibaca oleh ai_service dari Secrets / environment variable
if not api_key:
    st.error("GEMINI_API_KEY tidak ditemukan di Secrets Streamlit!")

DB_NAME = "gizi_app.db"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

WATER_QUICK_OPTIONS = [200, 300, 500]

ACTIVITY_OPTIONS = [
    'Sedentari (Jarang olahraga)',
    'Ringan (1-3 hari/minggu)',
    'Sedang (3-5 hari/minggu)',
    'Berat (6-7 hari/minggu)'
]
GOAL_OPTIONS = ['Turunkan Berat Badan', 'Jaga Berat Badan', 'Naikkan Berat Badan']


def show_ai_error(e: Exception):
    """Tampilkan pesan error AI yang informatif lewat st.error().

    Traceback LENGKAP selalu dicetak ke terminal (console tempat `streamlit run`
    dijalankan) supaya penyebab asli tetap bisa dilacak walau pesan di UI diringkas.
    """
    print("=" * 60)
    print(f"[AI ERROR] {type(e).__name__}: {e}")
    traceback.print_exc()
    print("=" * 60)

    if isinstance(e, AITimeoutError):
        st.error(f"⏱️ {e} Periksa koneksi internet lalu coba lagi.")
    elif isinstance(e, AINotConfiguredError):
        st.error("API Key belum terkonfigurasi! Isi GEMINI_API_KEY di Secrets.")
    elif isinstance(e, ValueError):
        # Termasuk pydantic ValidationError -> JSON terpotong / tidak sesuai skema
        st.error(f"Respons AI tidak bisa dibaca (kemungkinan terpotong). Coba lagi atau persingkat deskripsi. Detail: {e}")
    else:
        msg = str(e)
        low = msg.lower()
        if "timeout" in low or "timed out" in low:
            st.error("⏱️ Koneksi ke server AI melebihi batas waktu. Coba lagi sebentar.")
        elif "429" in msg or "quota" in low or "resource_exhausted" in low:
            st.error("Kuota API Gemini sedang habis/terbatas. Tunggu beberapa saat lalu coba lagi.")
        elif "404" in msg or "not found" in low:
            st.error(f"Model AI tidak ditemukan. Cek konstanta GEMINI_MODEL di ai_service.py. Detail: {msg}")
        else:
            st.error(f"Terjadi kesalahan saat menganalisis: {msg}")


# ----------------------------------------------------
# 2. CUSTOM CSS INJECTION (lihat styles.py)
# ----------------------------------------------------
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ----------------------------------------------------
# 4. PASSWORD HASHING (stdlib only — hashlib.pbkdf2_hmac + salt acak)
# ----------------------------------------------------
PBKDF2_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return f"{salt}:{pwd_hash.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, hash_hex = stored_hash.split(":")
    except (ValueError, AttributeError, TypeError):
        return False
    pwd_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), bytes.fromhex(salt), PBKDF2_ITERATIONS)
    return secrets.compare_digest(pwd_hash.hex(), hash_hex)


# ----------------------------------------------------
# 5. DATABASE INITIALIZATION
# ----------------------------------------------------
def ensure_column(cursor, table, column, col_type_with_default):
    cursor.execute(f"PRAGMA table_info({table})")
    existing_cols = [row[1] for row in cursor.fetchall()]
    if column not in existing_cols:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type_with_default}")


def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT,
                email TEXT,
                password_hash TEXT,
                name TEXT NOT NULL,
                age INTEGER,
                gender TEXT,
                height_cm REAL,
                weight_kg REAL,
                activity_level TEXT,
                goal TEXT,
                target_calories REAL,
                target_protein_g REAL,
                target_carbs_g REAL,
                target_fat_g REAL,
                custom_macro_mode INTEGER DEFAULT 0,
                target_water_ml REAL DEFAULT 2000,
                created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                food_name TEXT,
                weight_g REAL,
                calories REAL,
                protein_g REAL,
                carbs_g REAL,
                fat_g REAL,
                ai_feedback TEXT,
                image_path TEXT,
                input_method TEXT,
                logged_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS water_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount_ml REAL,
                logged_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')

        # Migrasi kolom baru untuk instalasi lama (aman dijalankan berkali-kali)
        ensure_column(cursor, "users", "username", "TEXT")
        ensure_column(cursor, "users", "email", "TEXT")
        ensure_column(cursor, "users", "password_hash", "TEXT")
        ensure_column(cursor, "users", "target_protein_g", "REAL")
        ensure_column(cursor, "users", "target_carbs_g", "REAL")
        ensure_column(cursor, "users", "target_fat_g", "REAL")
        ensure_column(cursor, "users", "custom_macro_mode", "INTEGER DEFAULT 0")
        ensure_column(cursor, "users", "target_water_ml", "REAL DEFAULT 2000")
        # SQLite tidak izinkan ekspresi sebagai default saat ALTER TABLE ADD COLUMN,
        # jadi kolom lama cukup NULL.
        ensure_column(cursor, "users", "created_at", "TIMESTAMP")

        # Kolom: rentang berat (min/max) & confidence score dari analisis CV foto
        ensure_column(cursor, "daily_logs", "weight_min_g", "REAL")
        ensure_column(cursor, "daily_logs", "weight_max_g", "REAL")
        ensure_column(cursor, "daily_logs", "confidence_score", "INTEGER")

        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users(username)")
        cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email)")

        conn.commit()

init_db()


# ----------------------------------------------------
# 6. CALCULATOR & AUTH HELPERS
# ----------------------------------------------------
def calculate_target(weight_kg, height_cm, age, gender, activity_level, goal):
    if gender == 'Laki-laki':
        bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) + 5
    else:
        bmr = (10 * weight_kg) + (6.25 * height_cm) - (5 * age) - 161

    multipliers = {
        'Sedentari (Jarang olahraga)': 1.2,
        'Ringan (1-3 hari/minggu)': 1.375,
        'Sedang (3-5 hari/minggu)': 1.55,
        'Berat (6-7 hari/minggu)': 1.725
    }
    tdee = bmr * multipliers.get(activity_level, 1.2)
    adjustments = {
        'Turunkan Berat Badan': -400,
        'Jaga Berat Badan': 0,
        'Naikkan Berat Badan': 400
    }
    return round(tdee + adjustments.get(goal, 0))


def default_macro_split(target_calories):
    """Split default 30% protein / 40% karbo / 30% lemak dari total target kalori."""
    protein_g = round((target_calories * 0.30) / 4)
    carbs_g = round((target_calories * 0.40) / 4)
    fat_g = round((target_calories * 0.30) / 9)
    return protein_g, carbs_g, fat_g


def get_user_by_id(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
    return dict(row) if row else None


def get_user_by_identifier(identifier):
    """Cari user berdasarkan username ATAU email (untuk login)."""
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ? OR email = ?", (identifier, identifier))
        row = cursor.fetchone()
    return dict(row) if row else None


def create_user(username, email, password, name, age, gender, height_cm, weight_kg, activity_level, goal):
    """Buat akun baru. Melempar sqlite3.IntegrityError jika username/email sudah dipakai."""
    target_cal = calculate_target(weight_kg, height_cm, age, gender, activity_level, goal)
    auto_p, auto_c, auto_f = default_macro_split(target_cal)
    pwd_hash = hash_password(password)

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO users (username, email, password_hash, name, age, gender, height_cm, weight_kg,
                                activity_level, goal, target_calories, target_protein_g, target_carbs_g,
                                target_fat_g, custom_macro_mode, target_water_ml)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 2000)
        ''', (username, email, pwd_hash, name, age, gender, height_cm, weight_kg, activity_level, goal,
              target_cal, auto_p, auto_c, auto_f))
        conn.commit()
        return cursor.lastrowid


# ----------------------------------------------------
# 6b. JS INJECTION HELPERS (sidebar auto-collapse)
# ----------------------------------------------------
def inject_sidebar_autocollapse():
    """Auto-collapse sidebar begitu menu navigasi atau badge profil di sidebar diklik."""
    components.html("""
        <script>
        (function() {
            const doc = window.parent.document;
            if (doc.__sidebarAutoCollapseBound) return;  // cegah listener dobel tiap rerun
            doc.__sidebarAutoCollapseBound = true;

            function collapseSidebar() {
                const wrap = doc.querySelector('[data-testid="stSidebarCollapseButton"]');
                if (!wrap) return;
                const btn = wrap.tagName === 'BUTTON' ? wrap : wrap.querySelector('button');
                if (btn) btn.click();
            }

            doc.addEventListener('click', function(e) {
                const inSidebar = e.target.closest('[data-testid="stSidebar"]');
                if (!inSidebar) return;

                const label = e.target.closest('label');
                const isRadio = label && label.closest('div[data-testid="stRadio"]');
                const isBadge = e.target.closest('.st-key-user_badge_btn');

                if (isRadio || isBadge) {
                    setTimeout(collapseSidebar, 200);
                }
            }, true);
        })();
        </script>
    """, height=0)


# ----------------------------------------------------
# 7. HEADER BANNER (selalu tampil, termasuk di halaman login)
# ----------------------------------------------------
st.markdown("""
<div class="app-header">
    <h1>NutriTrack AI</h1>
    <p>Foto makananmu, AI yang menghitung kalori dan gizinya.</p>
</div>
""", unsafe_allow_html=True)


# ----------------------------------------------------
# 8. AUTH GATE — LOGIN & REGISTRASI
# ----------------------------------------------------
if "logged_in_user_id" not in st.session_state:
    st.session_state.logged_in_user_id = None

if st.session_state.logged_in_user_id is None:
    col_a, col_b, col_c = st.columns([1, 1.4, 1])
    with col_b, st.container(key="auth_card"):
        tab_login, tab_register = st.tabs(["Login", "Daftar Akun"])

        with tab_login:
            st.markdown('<div class="auth-title">Selamat Datang Kembali</div>', unsafe_allow_html=True)
            st.markdown('<div class="auth-subtitle">Masuk untuk melanjutkan pelacakan gizi kamu.</div>', unsafe_allow_html=True)
            with st.form("login_form"):
                login_id = st.text_input("Username atau Email", autocomplete="username")
                login_pw = st.text_input("Password", type="password", autocomplete="current-password")
                login_submit = st.form_submit_button("Masuk", type="primary", use_container_width=True)

                if login_submit:
                    if not login_id.strip() or not login_pw:
                        st.error("Username/email dan password wajib diisi.")
                    else:
                        user = get_user_by_identifier(login_id.strip())
                        if user and verify_password(login_pw, user.get("password_hash")):
                            st.session_state.logged_in_user_id = user["id"]
                            st.rerun()
                        else:
                            st.error("Username/email atau password salah.")

        with tab_register:
            st.markdown('<div class="auth-title">Buat Akun Baru</div>', unsafe_allow_html=True)
            st.markdown('<div class="auth-subtitle">Isi data diri untuk menghitung target kalori otomatis.</div>', unsafe_allow_html=True)
            with st.form("register_form"):
                r_name = st.text_input("Nama Lengkap", autocomplete="name")
                rc1, rc2 = st.columns(2)
                with rc1:
                    r_username = st.text_input("Username", autocomplete="username")
                with rc2:
                    r_email = st.text_input("Email", autocomplete="email")

                rc3, rc4 = st.columns(2)
                with rc3:
                    r_password = st.text_input("Password", type="password", autocomplete="new-password")
                with rc4:
                    r_password_confirm = st.text_input("Konfirmasi Password", type="password", autocomplete="new-password")

                rc5, rc6 = st.columns(2)
                with rc5:
                    r_age = st.number_input("Usia (tahun)", 10, 100, 22)
                    r_height = st.number_input("Tinggi Badan (cm)", 100.0, 250.0, 165.0)
                    r_activity = st.selectbox("Tingkat Aktivitas", ACTIVITY_OPTIONS)
                with rc6:
                    r_gender = st.selectbox("Jenis Kelamin", ["Laki-laki", "Perempuan"])
                    r_weight = st.number_input("Berat Badan (kg)", 30.0, 200.0, 60.0)
                    r_goal = st.selectbox("Target Kesehatan", GOAL_OPTIONS)

                register_submit = st.form_submit_button("Daftar", type="primary", use_container_width=True)

                if register_submit:
                    errors = []
                    if not r_name.strip():
                        errors.append("Nama tidak boleh kosong.")
                    if not r_username.strip():
                        errors.append("Username tidak boleh kosong.")
                    if not r_email.strip() or "@" not in r_email:
                        errors.append("Email tidak valid.")
                    if len(r_password) < 6:
                        errors.append("Password minimal 6 karakter.")
                    if r_password != r_password_confirm:
                        errors.append("Konfirmasi password tidak cocok.")

                    if errors:
                        for e in errors:
                            st.error(e)
                    else:
                        try:
                            new_id = create_user(
                                r_username.strip(), r_email.strip(), r_password, r_name.strip(),
                                r_age, r_gender, r_height, r_weight, r_activity, r_goal
                            )
                            st.session_state.logged_in_user_id = new_id
                            st.success("Akun berhasil dibuat! Selamat datang di NutriTrack AI 🎉")
                            st.rerun()
                        except sqlite3.IntegrityError:
                            st.error("Username atau email sudah terdaftar. Coba yang lain.")

    st.stop()  # Hentikan render lebih lanjut — sidebar & fitur utama hanya untuk yang sudah login


# ----------------------------------------------------
# 9. AMBIL DATA USER YANG SEDANG LOGIN
# ----------------------------------------------------
active_user = get_user_by_id(st.session_state.logged_in_user_id)

if active_user is None:
    st.session_state.logged_in_user_id = None
    st.rerun()

active_user_id = active_user["id"]
default_goal = active_user["goal"] or "Jaga Berat Badan"

# Target makro & air diambil dari data tersimpan (diubah lewat halaman "Profil Saya")
_cur_target_cal = active_user["target_calories"] or 1800
auto_p, auto_c, auto_f = default_macro_split(_cur_target_cal)
if active_user["custom_macro_mode"]:
    target_protein_g = float(active_user["target_protein_g"] or auto_p)
    target_carbs_g = float(active_user["target_carbs_g"] or auto_c)
    target_fat_g = float(active_user["target_fat_g"] or auto_f)
else:
    target_protein_g, target_carbs_g, target_fat_g = auto_p, auto_c, auto_f
target_water_ml = int(active_user["target_water_ml"] or 2000)


# ----------------------------------------------------
# 10. SIDEBAR NAVIGATION
# ----------------------------------------------------
# Halaman Profil TIDAK ada di daftar menu. Ia dibuka lewat badge di atas sidebar:
# saat badge diklik, pilihan radio dikosongkan (None) sehingga menu mana pun yang
# diklik berikutnya selalu terdeteksi sebagai perubahan dan langsung pindah halaman.
if "nav_menu" not in st.session_state:
    st.session_state["nav_menu"] = "Log & Rekomendasi"


def go_to_profile():
    st.session_state["nav_menu"] = None


with st.sidebar:
    initial_letter = (active_user["name"] or "?").strip()[:1].upper()
    on_profile = st.session_state.get("nav_menu") is None

    # Styling badge-tombol profil
    st.markdown(f"""
    <style>
        .st-key-user_badge_btn button {{
            display: flex; justify-content: flex-start; align-items: center; gap: 10px;
            text-align: left; padding: 10px 12px; border-radius: 14px;
            background: {'#ecfdf5' if on_profile else '#f8fafc'};
            border: 1px solid {'#10b981' if on_profile else '#eef2f1'};
            color: #0f172a; font-weight: 700; box-shadow: none;
        }}
        .st-key-user_badge_btn button:hover {{ background: #ecfdf5; border-color: #a7f3d0; }}
        .st-key-user_badge_btn button::before {{
            content: "{initial_letter}";
            width: 40px; height: 40px; border-radius: 50%; flex-shrink: 0;
            background: linear-gradient(135deg, #10b981, #059669); color: #fff;
            display: flex; align-items: center; justify-content: center; font-weight: 800;
        }}
    </style>
    """, unsafe_allow_html=True)

    st.button(
        f"{active_user['name']} :gray[@{active_user['username'] or '-'}]",
        key="user_badge_btn",
        on_click=go_to_profile,
        use_container_width=True,
        help="Buka halaman Profil Saya",
    )

    if st.button("Logout", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    st.divider()
    st.markdown("""
    <div class="nav-heading">
        <span class="text">Menu</span>
    </div>
    """, unsafe_allow_html=True)

    inject_sidebar_autocollapse()

    menu_options = ["Log & Rekomendasi", "Input Makanan", "Hidrasi", "Analytics & Trend", "Export Data"]
    menu_raw = st.radio(
        "Pilih Halaman:",
        menu_options,
        index=None,                  # None = tidak ada yang terpilih saat di halaman Profil
        key="nav_menu",
        label_visibility="collapsed",
    )
    # Radio kosong berarti badge profil yang sedang aktif
    menu_selection = menu_raw if menu_raw else "Profil Saya"

    st.divider()
    st.caption("💬 **Ulasan & Feedback**")
    st.write("Bantu kami meningkatkan NutriTrack AI.")
    st.link_button(
        "📝 Isi Form Ulasan",
        "https://forms.gle/xGBUMggXgRc3hPwGA",
        use_container_width=True
    )

    st.divider()
    st.markdown("Pengaturan Data")
    if st.button("Reset Riwayat Saya", type="secondary", use_container_width=True):
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT image_path FROM daily_logs WHERE user_id = ? AND image_path IS NOT NULL", (active_user_id,))
            image_paths = [r[0] for r in cursor.fetchall()]
            cursor.execute("DELETE FROM daily_logs WHERE user_id = ?", (active_user_id,))
            cursor.execute("DELETE FROM water_logs WHERE user_id = ?", (active_user_id,))
            conn.commit()

        for p in image_paths:
            if p and os.path.exists(p):
                os.remove(p)

        st.toast("Riwayat log & hidrasi kamu berhasil dibersihkan!", icon="🧹")
        st.rerun()
    st.caption("Hanya menghapus riwayat makanan & air kamu. Akun & profil tetap tersimpan.")


# ----------------------------------------------------
# 11. MAIN CONTENT ROUTING
# ----------------------------------------------------

# ====================================================
# PAGE 1: HALAMAN UTAMA (LOG HARIAN & REKOMENDASI)
# ====================================================
if "Log & Rekomendasi" in menu_selection:
    today_str = datetime.now().strftime('%Y-%m-%d')
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT SUM(calories), SUM(protein_g), SUM(carbs_g), SUM(fat_g) FROM daily_logs WHERE user_id = ? AND DATE(logged_at) = ?",
            (active_user_id, today_str)
        )
        totals = cursor.fetchone()

        cursor.execute("""
            SELECT target_calories, target_protein_g, target_carbs_g, target_fat_g, custom_macro_mode
            FROM users WHERE id = ?
        """, (active_user_id,))
        user_target_row = cursor.fetchone()

        cursor.execute(
            "SELECT id, food_name, weight_g, calories, protein_g, carbs_g, fat_g, ai_feedback, input_method, logged_at, image_path, weight_min_g, weight_max_g, confidence_score "
            "FROM daily_logs WHERE user_id = ? AND DATE(logged_at) = ? ORDER BY id DESC",
            (active_user_id, today_str)
        )
        logs = cursor.fetchall()

    total_cals = totals[0] if totals and totals[0] else 0.0
    total_protein = totals[1] if totals and totals[1] else 0.0
    total_carbs = totals[2] if totals and totals[2] else 0.0
    total_fat = totals[3] if totals and totals[3] else 0.0

    target = user_target_row[0] if user_target_row and user_target_row[0] else 2000.0
    macro_target_protein = user_target_row[1] if user_target_row and user_target_row[1] else target_protein_g
    macro_target_carbs = user_target_row[2] if user_target_row and user_target_row[2] else target_carbs_g
    macro_target_fat = user_target_row[3] if user_target_row and user_target_row[3] else target_fat_g
    is_custom_macro = bool(user_target_row[4]) if user_target_row and user_target_row[4] is not None else False

    sisa = target - total_cals

    st.markdown('<div class="section-label">Ringkasan</div>', unsafe_allow_html=True)
    st.markdown("### Kalori Hari Ini")

    pct = min((total_cals / target) * 100, 100) if target > 0 else 0
    ring_cls = "over" if sisa < 0 else ""
    st.markdown(f"""
    <div class="hero-card">
        <div class="ring {ring_cls}" style="--p:{pct:.1f}">
            <div class="ring-inner">
                <div class="ring-num">{total_cals:.0f}</div>
                <div class="ring-unit">dari {target:.0f} kcal</div>
            </div>
        </div>
        <div class="hero-stats">
            <div><div class="hs-label">Sisa kuota</div><div class="hs-value">{sisa:.0f} kcal</div></div>
            <div><div class="hs-label">Pencapaian</div><div class="hs-value">{pct:.0f}%</div></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="section-label">Detail</div>', unsafe_allow_html=True)
    label_makro = "#### Rincian Makronutrisi" + (" (vs Target Kustom)" if is_custom_macro else "")
    st.markdown(label_makro)

    m1, m2, m3 = st.columns(3)
    with m1:
        p_pct = min((total_protein / macro_target_protein) * 100, 100) if macro_target_protein > 0 else 0
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon icon-protein">🍗</div>
            <div class="metric-label">Protein</div>
            <div class="metric-value">{total_protein:.1f} <span class="metric-sub">/ {macro_target_protein:.0f} g</span></div>
            <div class="progress-wrap small"><div class="progress-fill protein" style="width:{p_pct}%;"></div></div>
        </div>
        """, unsafe_allow_html=True)
    with m2:
        c_pct = min((total_carbs / macro_target_carbs) * 100, 100) if macro_target_carbs > 0 else 0
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon icon-carbs">🍞</div>
            <div class="metric-label">Karbohidrat</div>
            <div class="metric-value">{total_carbs:.1f} <span class="metric-sub">/ {macro_target_carbs:.0f} g</span></div>
            <div class="progress-wrap small"><div class="progress-fill carbs" style="width:{c_pct}%;"></div></div>
        </div>
        """, unsafe_allow_html=True)
    with m3:
        f_pct = min((total_fat / macro_target_fat) * 100, 100) if macro_target_fat > 0 else 0
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon icon-fat">🥑</div>
            <div class="metric-label">Lemak</div>
            <div class="metric-value">{total_fat:.1f} <span class="metric-sub">/ {macro_target_fat:.0f} g</span></div>
            <div class="progress-wrap small"><div class="progress-fill fat" style="width:{f_pct}%;"></div></div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.divider()

    # SECTION REKOMENDASI AI
    st.markdown('<div class="section-label">Insight</div>', unsafe_allow_html=True)
    st.markdown("### Rekomendasi & Evaluasi")
    if total_cals == 0:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">🍽️</div>
            Belum ada makanan yang dicatat hari ini.<br>
            Buka menu <b>Input Makanan</b> di sidebar untuk memulai!
        </div>
        """, unsafe_allow_html=True)
    else:
        if sisa < 0:
            st.markdown(f"""
            <div class="advice-banner advice-warning">
                ⚠️ <div><b>Perhatian:</b> Anda melebihi target harian sebesar {abs(sisa):.0f} kcal.
                Pertimbangkan untuk memilih makanan rendah kalori untuk sisa hari ini.</div>
            </div>
            """, unsafe_allow_html=True)
        elif sisa < 300:
            st.markdown("""
            <div class="advice-banner advice-success">
                ✅ <div><b>Bagus!</b> Asupan kalori Anda sudah mendekati target harian secara ideal.</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="advice-banner advice-info">
                💡 <div><b>Info:</b> Anda masih memiliki sisa kuota kalori sebesar {sisa:.0f} kcal.</div>
            </div>
            """, unsafe_allow_html=True)

    # ---------- AI RECIPE SUGGESTIONS ----------
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("#### 🍲 Rekomendasi Resep")
    if sisa <= 0:
        st.caption("Sisa kuota kalori sudah habis/negatif — rekomendasi resep tersedia setelah ada sisa kuota.")
    else:
        sisa_protein = max(macro_target_protein - total_protein, 0)
        sisa_carbs = max(macro_target_carbs - total_carbs, 0)
        sisa_fat = max(macro_target_fat - total_fat, 0)

        if st.button("✨ Cari Ide Menu Sehat", type="primary"):
            if not ai_service.is_configured():
                st.error("API Key belum terkonfigurasi!")
            else:
                try:
                    with st.spinner("Menyusun ide menu berdasarkan sisa kuota kalori & makro Anda... (bisa sampai ~30 detik)"):
                        st.session_state["recipe_suggestions"] = ai_service.suggest_recipes(
                            sisa, sisa_protein, sisa_carbs, sisa_fat, default_goal
                        )
                except Exception as e:
                    show_ai_error(e)

        if "recipe_suggestions" in st.session_state:
            for recipe in st.session_state["recipe_suggestions"]:
                st.markdown(f"""
                <div class="recipe-card">
                    <div class="recipe-title">🍽️ {recipe.name}</div>
                    <div class="recipe-macros">
                        <span class="macro-cal">{recipe.estimated_calories:.0f} kcal</span>
                        <span class="macro-p">P {recipe.protein_g:.0f}g</span>
                        <span class="macro-c">K {recipe.carbs_g:.0f}g</span>
                        <span class="macro-f">L {recipe.fat_g:.0f}g</span>
                    </div>
                    <div class="recipe-reason">{recipe.reason}</div>
                </div>
                """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-label">Riwayat</div>', unsafe_allow_html=True)
    st.markdown("### Log Makanan Hari Ini")

    if logs:
        for log in logs:
            (log_id, food_name, weight_g, calories, protein_g, carbs_g, fat_g, ai_eval, method, logged_at,
             img_path, weight_min_g, weight_max_g, confidence_score) = log

            with st.expander(f"🍽️ {food_name} — {calories:.0f} kcal ({logged_at[-8:-3]})"):
                col_a, col_b = st.columns([3, 1])

                with col_a:
                    method_labels = {
                        "ai_photo": "📸 AI Photo",
                        "ai_text": "⌨️ AI Text",
                        "manual": "✍️ Manual"
                    }
                    method_label = method_labels.get(method, method)
                    st.write(f"**Porsi:** {weight_g} gram &nbsp;·&nbsp; **Input:** {method_label}")
                    if weight_min_g is not None and weight_max_g is not None:
                        label_rentang = "Computer Vision" if method == "ai_photo" else "estimasi dari teks"
                        st.caption(
                            f"📏 Estimasi rentang berat ({label_rentang}): {weight_min_g:.0f}–{weight_max_g:.0f} g"
                            + (f" · 🎯 Keyakinan AI: {confidence_score:.0f}%" if confidence_score is not None else "")
                        )
                    st.write(f"**Nutrisi:** Protein {protein_g}g · Karbo {carbs_g}g · Lemak {fat_g}g")
                    st.info(f"**AI Feedback:** {ai_eval if ai_eval else 'Tidak ada catatan.'}")
                    if img_path and os.path.exists(img_path):
                        st.image(img_path, width=160)

                with col_b:
                    if st.button("Hapus Log", key=f"del_{log_id}", type="secondary"):
                        with sqlite3.connect(DB_NAME) as conn:
                            cursor = conn.cursor()
                            cursor.execute("DELETE FROM daily_logs WHERE id = ? AND user_id = ?", (log_id, active_user_id))
                            conn.commit()

                        if img_path and os.path.exists(img_path):
                            os.remove(img_path)

                        st.toast(f"'{food_name}' telah dihapus.")
                        st.rerun()
    else:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">📋</div>
            Belum ada riwayat konsumsi yang dicatat hari ini.
        </div>
        """, unsafe_allow_html=True)


# ====================================================
# PAGE 2: INPUT MAKANAN
# ====================================================
elif "Input Makanan" in menu_selection:
    # Notifikasi hasil input SEBELUMNYA (jika ada) — ditaruh paling atas halaman
    # supaya selalu terlihat, tidak mungkin tertutup elemen lain / kescroll ke bawah.
    _flash = st.session_state.pop("food_flash", None)
    if _flash:
        st.success(_flash)

    st.markdown('<div class="section-label">Logging</div>', unsafe_allow_html=True)
    st.markdown("### Catat Makanan Kamu")
    input_type = st.radio(
        "Pilih Metode Logging:",
        ["Ambil Foto", "Ketik Singkat", "Isi Manual"],
        horizontal=True
    )

    st.markdown("<br>", unsafe_allow_html=True)

    # ---------------- FOTO ----------------
    if input_type == "Ambil Foto":
        uploaded_file = st.file_uploader("Unggah foto hidangan kamu di sini", type=["jpg", "jpeg", "png"])

        if uploaded_file:
            col_img, col_info = st.columns([1, 2])
            image = Image.open(uploaded_file)

            with col_img:
                st.image(image, caption="Foto yang Diunggah", use_container_width=True)

            with col_info:
                st.info("Pindai untuk menghitung estimasi kalori dan makronutrisi secara otomatis (deteksi komponen, kalibrasi ukuran, & rentang keyakinan).")
                if st.button("Input Foto", type="primary", use_container_width=True):
                    if not ai_service.is_configured():
                        st.error("API Key belum terkonfigurasi!")
                    else:
                        try:
                            with st.spinner("Menganalisis komponen makanan, kalibrasi ukuran & kandungan nutrisi... (bisa sampai ~45 detik)"):
                                parsed_data = ai_service.analyze_food_image(
                                    uploaded_file.getvalue(),
                                    uploaded_file.type or "image/jpeg",
                                    default_goal,
                                )

                                now_str = datetime.now().strftime('%Y%m%d_%H%M%S')
                                file_path = os.path.join(UPLOAD_DIR, f"{now_str}_{uploaded_file.name}")
                                image.save(file_path)

                                current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                                with sqlite3.connect(DB_NAME) as conn:
                                    conn.execute('''
                                        INSERT INTO daily_logs (user_id, food_name, weight_g, calories, protein_g, carbs_g, fat_g, ai_feedback, image_path, input_method, logged_at, weight_min_g, weight_max_g, confidence_score)
                                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ai_photo', ?, ?, ?, ?)
                                    ''', (
                                        active_user_id,
                                        parsed_data.food_name,
                                        parsed_data.estimated_weight_g,
                                        parsed_data.calories,
                                        parsed_data.protein_g,
                                        parsed_data.carbs_g,
                                        parsed_data.fat_g,
                                        parsed_data.ai_feedback,
                                        file_path,
                                        current_time,
                                        parsed_data.estimated_weight_min_g,
                                        parsed_data.estimated_weight_max_g,
                                        parsed_data.confidence_score,
                                    ))
                                    conn.commit()

                            st.session_state["food_flash"] = (
                                f"🍽️ **{parsed_data.food_name}** berhasil ditambahkan — {parsed_data.calories:.0f} kcal "
                                f"(~{parsed_data.estimated_weight_g:.0f}g, rentang {parsed_data.estimated_weight_min_g:.0f}-"
                                f"{parsed_data.estimated_weight_max_g:.0f}g, keyakinan {parsed_data.confidence_score}%)"
                            )
                            st.toast(f"🍽️ {parsed_data.food_name} · {parsed_data.calories:.0f} kcal ditambahkan!", icon="✅")
                            st.rerun()
                        except Exception as e:
                            show_ai_error(e)

    # ---------------- TEKS (TEXT AI) ----------------
    elif input_type == "Ketik Singkat":
        st.info("Ketik apa yang kamu makan secara bebas, contoh: *\"Makan soto ayam 1 porsi sama nasi putih setengah\"*. AI akan mengestimasi kalori dan makronutrisinya.")

        # Form: mengetik TIDAK memicu rerun; analisis hanya jalan saat tombol submit ditekan
        with st.form(key="text_ai_form", clear_on_submit=False):
            text_input = st.text_area(
                "Deskripsikan makanan kamu:",
                placeholder="Contoh: Nasi goreng seporsi + telur ceplok + es teh manis",
                height=100,
                max_chars=500,
            )
            text_submitted = st.form_submit_button("Input Teks", type="primary", use_container_width=True)

        if text_submitted:
            if not ai_service.is_configured():
                st.error("API Key belum terkonfigurasi!")
            elif not text_input.strip():
                st.warning("Tolong isi deskripsi makanan terlebih dahulu.")
            else:
                try:
                    with st.spinner("Menganalisis nutrisi makananmu... (bisa sampai ~30 detik)"):
                        data = ai_service.analyze_food_text(text_input.strip(), default_goal)

                        # Rentang berat & confidence dihitung lokal (estimasi teks = kurang pasti)
                        w = data.estimated_weight_g
                        w_min, w_max, conf = round(w * 0.85), round(w * 1.15), 60
                        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                        with sqlite3.connect(DB_NAME) as conn:
                            conn.execute('''
                                INSERT INTO daily_logs (user_id, food_name, weight_g, calories, protein_g, carbs_g, fat_g,
                                                        ai_feedback, image_path, input_method, logged_at,
                                                        weight_min_g, weight_max_g, confidence_score)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 'ai_text', ?, ?, ?, ?)
                            ''', (active_user_id, data.food_name, w, data.calories, data.protein_g,
                                  data.carbs_g, data.fat_g, data.ai_feedback, current_time,
                                  w_min, w_max, conf))
                            conn.commit()

                    st.session_state["food_flash"] = (
                        f"🍽️ **{data.food_name}** berhasil ditambahkan — {data.calories:.0f} kcal "
                        f"(P {data.protein_g:.0f}g · K {data.carbs_g:.0f}g · L {data.fat_g:.0f}g)"
                    )
                    st.toast(f"🍽️ {data.food_name} · {data.calories:.0f} kcal ditambahkan!", icon="✅")
                    st.rerun()
                except Exception as e:
                    show_ai_error(e)

    # ---------------- MANUAL ----------------
    else:
        with st.form("manual_form", clear_on_submit=True):
            st.markdown("##### Form Input Detail Makanan")
            c1, c2 = st.columns(2)
            with c1:
                food_name = st.text_input("Nama Makanan", placeholder="Contoh: Ayam Bakar Dada")
                weight_g = st.number_input("Estimasi Berat (gram)", 10, 1000, 150)
                cals = st.number_input("Kalori Total (kcal)", 0, 3000, 250)
            with c2:
                protein = st.number_input("Protein (gram)", 0.0, 300.0, 25.0)
                carbs = st.number_input("Karbohidrat (gram)", 0.0, 500.0, 10.0)
                fat = st.number_input("Lemak (gram)", 0.0, 300.0, 8.0)

            feedback = st.text_input("Catatan Pribadi", "Input manual pengguna.")

            submit = st.form_submit_button("Tambahkan ke Log", type="primary", use_container_width=True)
            if submit:
                if not food_name.strip():
                    st.warning("Nama makanan tidak boleh kosong.")
                else:
                    try:
                        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        with sqlite3.connect(DB_NAME) as conn:
                            cursor = conn.cursor()
                            cursor.execute('''
                                INSERT INTO daily_logs (user_id, food_name, weight_g, calories, protein_g, carbs_g, fat_g, ai_feedback, input_method, logged_at)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'manual', ?)
                            ''', (active_user_id, food_name.strip(), weight_g, cals, protein, carbs, fat, feedback, current_time))
                            conn.commit()

                        st.session_state["food_flash"] = f"🍽️ **{food_name.strip()}** berhasil ditambahkan — {cals:.0f} kcal"
                        st.toast(f"🍽️ {food_name.strip()} · {cals:.0f} kcal ditambahkan!", icon="✅")
                        st.rerun()
                    except Exception as e:
                        print("=" * 60)
                        print(f"[MANUAL INSERT ERROR] {type(e).__name__}: {e}")
                        traceback.print_exc()
                        print("=" * 60)
                        st.error(f"Gagal menyimpan ke database: {e}")


# ====================================================
# PAGE 3: HIDRASI (WATER TRACKER)
# ====================================================
elif "Hidrasi" in menu_selection:
    today_str = datetime.now().strftime('%Y-%m-%d')

    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT SUM(amount_ml) FROM water_logs WHERE user_id = ? AND DATE(logged_at) = ?",
            (active_user_id, today_str)
        )
        water_total_row = cursor.fetchone()
        cursor.execute(
            "SELECT id, amount_ml, logged_at FROM water_logs WHERE user_id = ? AND DATE(logged_at) = ? ORDER BY id DESC",
            (active_user_id, today_str)
        )
        water_logs = cursor.fetchall()

    total_water = water_total_row[0] if water_total_row and water_total_row[0] else 0.0
    sisa_water = max(target_water_ml - total_water, 0)
    water_pct = min((total_water / target_water_ml) * 100, 100) if target_water_ml > 0 else 0

    st.markdown('<div class="section-label">Hidrasi</div>', unsafe_allow_html=True)
    st.markdown("### Pencatat Asupan Air Harian")

    w1, w2, w3 = st.columns(3)
    with w1:
        st.markdown(f"""
        <div class="metric-card metric-hero-water">
            <div class="metric-icon icon-water">💧</div>
            <div class="metric-label">Total Minum Hari Ini</div>
            <div class="metric-value">{total_water:.0f} <span class="metric-sub">/ {target_water_ml:.0f} ml</span></div>
        </div>
        """, unsafe_allow_html=True)
    with w2:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon icon-water">🥤</div>
            <div class="metric-label">Sisa Target</div>
            <div class="metric-value">{sisa_water:.0f} <span class="metric-sub">ml</span></div>
        </div>
        """, unsafe_allow_html=True)
    with w3:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon icon-target">🎯</div>
            <div class="metric-label">Pencapaian</div>
            <div class="metric-value">{water_pct:.0f}%</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown(f"""
    <div class="progress-wrap">
        <div class="progress-fill water" style="width: {water_pct}%;"></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("#### Tambah Cepat")
    quick_cols = st.columns(len(WATER_QUICK_OPTIONS) + 1)
    for i, amount in enumerate(WATER_QUICK_OPTIONS):
        with quick_cols[i]:
            if st.button(f"+{amount} ml", key=f"water_quick_{amount}", use_container_width=True):
                current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with sqlite3.connect(DB_NAME) as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO water_logs (user_id, amount_ml, logged_at) VALUES (?, ?, ?)",
                        (active_user_id, amount, current_time)
                    )
                    conn.commit()
                st.toast(f"+{amount} ml air ditambahkan!", icon="💧")
                st.rerun()

    with quick_cols[-1]:
        with st.popover("Jumlah Lain", use_container_width=True):
            custom_amount = st.number_input("Jumlah (ml)", 10, 2000, 150, step=10, key="custom_water_amount")
            if st.button("Tambahkan", key="add_custom_water", type="primary", use_container_width=True):
                current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                with sqlite3.connect(DB_NAME) as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "INSERT INTO water_logs (user_id, amount_ml, logged_at) VALUES (?, ?, ?)",
                        (active_user_id, custom_amount, current_time)
                    )
                    conn.commit()
                st.toast(f"+{custom_amount:.0f} ml air ditambahkan!", icon="💧")
                st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("#### Riwayat Minum Hari Ini")
    if water_logs:
        for w_id, amount_ml, logged_at in water_logs:
            wc1, wc2 = st.columns([4, 1])
            with wc1:
                st.markdown(f"💧 **{amount_ml:.0f} ml** &nbsp;·&nbsp; {logged_at[-8:-3]}")
            with wc2:
                if st.button("Hapus", key=f"del_water_{w_id}"):
                    with sqlite3.connect(DB_NAME) as conn:
                        cursor = conn.cursor()
                        cursor.execute("DELETE FROM water_logs WHERE id = ? AND user_id = ?", (w_id, active_user_id))
                        conn.commit()
                    st.rerun()
    else:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">💧</div>
            Belum ada catatan minum air hari ini. Yuk mulai minum!
        </div>
        """, unsafe_allow_html=True)


# ====================================================
# PAGE 4: ANALYTICS & TREND
# ====================================================
elif "Analytics & Trend" in menu_selection:
    st.markdown('<div class="section-label">Analitik</div>', unsafe_allow_html=True)
    st.markdown("### Trend Asupan Kalori (7 Hari Terakhir)")

    hari_map = {0: 'Sen', 1: 'Sel', 2: 'Rab', 3: 'Kam', 4: 'Jum', 5: 'Sab', 6: 'Min'}

    with sqlite3.connect(DB_NAME) as conn:
        query = """
            SELECT DATE(logged_at) as log_date, SUM(calories) as total_calories
            FROM daily_logs
            WHERE user_id = ? AND DATE(logged_at) >= DATE('now', '-7 days', 'localtime')
            GROUP BY DATE(logged_at)
            ORDER BY log_date ASC
        """
        df = pd.read_sql_query(query, conn, params=(active_user_id,))

        cursor = conn.cursor()
        cursor.execute("SELECT target_calories FROM users WHERE id = ?", (active_user_id,))
        user_target = cursor.fetchone()

    target_val = user_target[0] if user_target and user_target[0] else 2000.0

    if not df.empty:
        df['log_date'] = pd.to_datetime(df['log_date'])

        df['hari'] = df['log_date'].dt.dayofweek.map(hari_map)
        df['day_label'] = df['hari'] + ' ' + df['log_date'].dt.strftime('%d %b')
        df['status'] = df['total_calories'].apply(lambda c: 'Sesuai Target' if c <= target_val else 'Melebihi Target')
        df['rolling_avg'] = df['total_calories'].rolling(window=3, min_periods=1).mean()

        bar_width = 42

        bars = alt.Chart(df).mark_bar(
            cornerRadiusTopLeft=10,
            cornerRadiusTopRight=10,
            size=bar_width
        ).encode(
            x=alt.X('day_label:N', title=None, sort=list(df['day_label']),
                    axis=alt.Axis(labelAngle=0, labelColor='#64748b', labelFontWeight=600)),
            y=alt.Y('total_calories:Q', title='Kalori (kcal)',
                    axis=alt.Axis(gridColor='#eef2f1', labelColor='#94a3b8')),
            color=alt.Color('status:N',
                             scale=alt.Scale(domain=['Sesuai Target', 'Melebihi Target'],
                                              range=['#34d399', '#f87171']),
                             legend=None),
            tooltip=[
                alt.Tooltip('day_label:N', title='Tanggal'),
                alt.Tooltip('total_calories:Q', title='Kalori', format='.0f'),
                alt.Tooltip('status:N', title='Status')
            ]
        )

        value_labels = alt.Chart(df).mark_text(
            dy=-10, fontWeight=700, fontSize=12, color='#0f172a'
        ).encode(
            x=alt.X('day_label:N', sort=list(df['day_label'])),
            y=alt.Y('total_calories:Q'),
            text=alt.Text('total_calories:Q', format='.0f')
        )

        trend_line = alt.Chart(df).mark_line(
            color='#059669', strokeWidth=2.5, point=alt.OverlayMarkDef(color='#059669', size=45, filled=True)
        ).encode(
            x=alt.X('day_label:N', sort=list(df['day_label'])),
            y=alt.Y('rolling_avg:Q'),
            tooltip=[alt.Tooltip('rolling_avg:Q', title='Rata-rata 3 Hari', format='.0f')]
        )

        target_df = pd.DataFrame({'Target': [target_val]})
        rule = alt.Chart(target_df).mark_rule(
            color='#ef4444', strokeDash=[6, 4], strokeWidth=2
        ).encode(y='Target:Q')

        target_label = alt.Chart(target_df).mark_text(
            align='left', dx=6, dy=-8, color='#ef4444', fontWeight=700, fontSize=11
        ).encode(
            y='Target:Q',
            x=alt.value(0),
            text=alt.value(f'Target {target_val:.0f} kcal')
        )

        chart = (bars + value_labels + trend_line + rule + target_label).properties(
            height=380
        ).configure_view(
            strokeWidth=0
        ).configure_axis(
            domain=False
        )

        with st.container(key="chart_card_kcal"):
            st.altair_chart(chart, use_container_width=True)
            st.markdown("""
            <div style="display:flex; gap:1.5rem; margin-top:0.6rem; font-size:0.85rem; color:#64748b; flex-wrap:wrap;">
                <span>🟢 <b style="color:#0f172a;">Hijau</b> — sesuai target</span>
                <span>🔴 <b style="color:#0f172a;">Merah</b> — melebihi target</span>
                <span>📈 <b style="color:#0f172a;">Garis Hijau Tua</b> — rata-rata bergerak 3 hari</span>
                <span>┄ <b style="color:#0f172a;">Garis Putus-putus Merah</b> — target harian</span>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        col_s1, col_s2, col_s3 = st.columns(3)
        with col_s1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-icon icon-left">📊</div>
                <div class="metric-label">Rata-rata Harian</div>
                <div class="metric-value">{df['total_calories'].mean():.0f} <span class="metric-sub">kcal</span></div>
            </div>
            """, unsafe_allow_html=True)
        with col_s2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-icon icon-target">📈</div>
                <div class="metric-label">Konsumsi Puncak</div>
                <div class="metric-value">{df['total_calories'].max():.0f} <span class="metric-sub">kcal</span></div>
            </div>
            """, unsafe_allow_html=True)
        with col_s3:
            hari_sesuai = int((df['total_calories'] <= target_val).sum())
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-icon icon-cal">✅</div>
                <div class="metric-label">Hari Sesuai Target</div>
                <div class="metric-value">{hari_sesuai} <span class="metric-sub">/ {len(df)} hari</span></div>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">📉</div>
            Data belum cukup untuk menampilkan grafik tren 7 hari terakhir.
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### Trend Hidrasi (7 Hari Terakhir)")
    with sqlite3.connect(DB_NAME) as conn:
        water_query = """
            SELECT DATE(logged_at) as log_date, SUM(amount_ml) as total_ml
            FROM water_logs
            WHERE user_id = ? AND DATE(logged_at) >= DATE('now', '-7 days', 'localtime')
            GROUP BY DATE(logged_at)
            ORDER BY log_date ASC
        """
        df_water = pd.read_sql_query(water_query, conn, params=(active_user_id,))

    if not df_water.empty:
        df_water['log_date'] = pd.to_datetime(df_water['log_date'])
        df_water['hari'] = df_water['log_date'].dt.dayofweek.map(hari_map)
        df_water['day_label'] = df_water['hari'] + ' ' + df_water['log_date'].dt.strftime('%d %b')

        water_bars = alt.Chart(df_water).mark_bar(
            cornerRadiusTopLeft=10, cornerRadiusTopRight=10, size=42, color='#22d3ee'
        ).encode(
            x=alt.X('day_label:N', title=None, sort=list(df_water['day_label']),
                    axis=alt.Axis(labelAngle=0, labelColor='#64748b', labelFontWeight=600)),
            y=alt.Y('total_ml:Q', title='Air (ml)', axis=alt.Axis(gridColor='#eef2f1', labelColor='#94a3b8')),
            tooltip=[alt.Tooltip('day_label:N', title='Tanggal'), alt.Tooltip('total_ml:Q', title='Total ml', format='.0f')]
        )
        water_target_df = pd.DataFrame({'Target': [target_water_ml]})
        water_rule = alt.Chart(water_target_df).mark_rule(color='#0891b2', strokeDash=[6, 4], strokeWidth=2).encode(y='Target:Q')

        water_chart = (water_bars + water_rule).properties(height=280).configure_view(strokeWidth=0).configure_axis(domain=False)

        with st.container(key="chart_card_water"):
            st.altair_chart(water_chart, use_container_width=True)
    else:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">💧</div>
            Belum ada data hidrasi untuk 7 hari terakhir.
        </div>
        """, unsafe_allow_html=True)


# ====================================================
# PAGE 5: EXPORT DATA
# ====================================================
elif "Export Data" in menu_selection:
    st.markdown('<div class="section-label">Export</div>', unsafe_allow_html=True)
    st.markdown("### 📤 Export Riwayat Konsumsi Makanan")
    st.caption("Unduh catatan makanan untuk dibagikan ke ahli gizi, personal trainer, atau dokter.")

    period_option = st.selectbox("Pilih Periode", ["7 Hari Terakhir", "30 Hari Terakhir", "Semua Data"])

    if period_option == "7 Hari Terakhir":
        date_clause = "AND DATE(logged_at) >= DATE('now', '-7 days', 'localtime')"
    elif period_option == "30 Hari Terakhir":
        date_clause = "AND DATE(logged_at) >= DATE('now', '-30 days', 'localtime')"
    else:
        date_clause = ""

    with sqlite3.connect(DB_NAME) as conn:
        export_query = f"""
            SELECT
                DATE(logged_at) as Tanggal,
                TIME(logged_at) as Waktu,
                food_name as "Nama Makanan",
                weight_g as "Berat (g)",
                calories as "Kalori (kcal)",
                protein_g as "Protein (g)",
                carbs_g as "Karbohidrat (g)",
                fat_g as "Lemak (g)",
                input_method as "Metode Input",
                ai_feedback as "Catatan AI"
            FROM daily_logs
            WHERE user_id = ? {date_clause}
            ORDER BY logged_at DESC
        """
        export_df = pd.read_sql_query(export_query, conn, params=(active_user_id,))

    if export_df.empty:
        st.markdown("""
        <div class="empty-state">
            <div class="emoji">📭</div>
            Tidak ada data pada periode yang dipilih.
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"**{len(export_df)} baris data** ditemukan untuk periode **{period_option}**.")
        st.dataframe(export_df, use_container_width=True, hide_index=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("#### Unduh Sebagai")
        dl1, dl2, dl3 = st.columns(3)

        with dl1:
            csv_data = export_df.to_csv(index=False).encode('utf-8')
            st.download_button(
                "⬇️ Download CSV",
                data=csv_data,
                file_name=f"nutritrack_log_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )

        with dl2:
            if OPENPYXL_AVAILABLE:
                excel_buffer = io.BytesIO()
                with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                    export_df.to_excel(writer, index=False, sheet_name='Log Makanan')
                st.download_button(
                    "⬇️ Download Excel",
                    data=excel_buffer.getvalue(),
                    file_name=f"nutritrack_log_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
            else:
                st.warning("Library `openpyxl` belum terpasang. Tambahkan `openpyxl` ke requirements.txt untuk mengaktifkan export Excel.")

        with dl3:
            if FPDF_AVAILABLE:
                pdf = FPDF(orientation='L', unit='mm', format='A4')
                pdf.add_page()
                pdf.set_font("Helvetica", "B", 14)
                pdf.cell(0, 10, "NutriTrack AI - Riwayat Konsumsi Makanan", ln=True)
                pdf.set_font("Helvetica", "", 9)
                pdf.cell(0, 6, f"Pengguna: {active_user['name']} | Periode: {period_option} | Dibuat: {datetime.now().strftime('%d %B %Y %H:%M')}", ln=True)
                pdf.ln(3)

                col_widths = [22, 18, 45, 18, 20, 18, 22, 18, 22, 60]
                headers = list(export_df.columns)
                pdf.set_font("Helvetica", "B", 8)
                for h, w in zip(headers, col_widths):
                    pdf.cell(w, 7, str(h)[:20], border=1)
                pdf.ln()

                pdf.set_font("Helvetica", "", 7.5)
                for _, row in export_df.iterrows():
                    for val, w in zip(row.tolist(), col_widths):
                        text = "" if pd.isna(val) else str(val)
                        # Helvetica bawaan hanya mendukung Latin-1; ganti karakter lain agar tidak error
                        text = text[:35].encode("latin-1", "replace").decode("latin-1")
                        pdf.cell(w, 6, text, border=1)
                    pdf.ln()

                pdf_bytes = bytes(pdf.output(dest='S'))
                st.download_button(
                    "⬇️ Download PDF",
                    data=pdf_bytes,
                    file_name=f"nutritrack_log_{datetime.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
            else:
                st.warning("Library `fpdf2` belum terpasang. Jalankan `pip install fpdf2` untuk mengaktifkan export PDF.")


# ====================================================
# PAGE 6: PROFIL SAYA (EDIT DATA DIRI) — dibuka lewat klik badge profil di sidebar
# ====================================================
elif "Profil Saya" in menu_selection:
    _pflash = st.session_state.pop("profile_flash", None)
    if _pflash:
        st.success(_pflash)

    st.markdown('<div class="section-label">Akun</div>', unsafe_allow_html=True)
    st.markdown("### Profil Saya")
    st.caption("Ubah data dirimu kapan saja. Target kalori dihitung ulang otomatis saat data tubuh atau tujuanmu berubah.")

    # ---------- DATA DIRI ----------
    with st.container(key="profile_card_info"):
        st.markdown("#### Data diri")
        with st.form("profile_form"):
            p_name = st.text_input("Nama lengkap", active_user["name"] or "")
            pc1, pc2 = st.columns(2)
            with pc1:
                p_username = st.text_input("Username", active_user["username"] or "")
            with pc2:
                p_email = st.text_input("Email", active_user["email"] or "")

            pc3, pc4 = st.columns(2)
            with pc3:
                p_age = st.number_input("Usia (tahun)", 10, 100, int(active_user["age"] or 22))
                p_height = st.number_input("Tinggi badan (cm)", 100.0, 250.0, float(active_user["height_cm"] or 170.0))
                p_activity = st.selectbox(
                    "Tingkat aktivitas", ACTIVITY_OPTIONS,
                    index=ACTIVITY_OPTIONS.index(active_user["activity_level"]) if active_user["activity_level"] in ACTIVITY_OPTIONS else 0
                )
            with pc4:
                p_gender = st.selectbox("Jenis kelamin", ["Laki-laki", "Perempuan"], index=0 if active_user["gender"] == "Laki-laki" else 1)
                p_weight = st.number_input("Berat badan (kg)", 30.0, 200.0, float(active_user["weight_kg"] or 65.0))
                p_goal = st.selectbox(
                    "Target kesehatan", GOAL_OPTIONS,
                    index=GOAL_OPTIONS.index(active_user["goal"]) if active_user["goal"] in GOAL_OPTIONS else 0
                )

            p_save = st.form_submit_button("Simpan perubahan", type="primary", use_container_width=True)

            if p_save:
                p_errors = []
                if not p_name.strip():
                    p_errors.append("Nama tidak boleh kosong.")
                if not p_username.strip():
                    p_errors.append("Username tidak boleh kosong.")
                if not p_email.strip() or "@" not in p_email:
                    p_errors.append("Email tidak valid.")

                if p_errors:
                    for msg in p_errors:
                        st.error(msg)
                else:
                    new_target = calculate_target(p_weight, p_height, p_age, p_gender, p_activity, p_goal)
                    if active_user["custom_macro_mode"]:
                        new_p, new_c, new_f = target_protein_g, target_carbs_g, target_fat_g
                    else:
                        new_p, new_c, new_f = default_macro_split(new_target)
                    try:
                        with sqlite3.connect(DB_NAME) as conn:
                            conn.execute('''
                                UPDATE users SET
                                    name = ?, username = ?, email = ?, age = ?, gender = ?,
                                    height_cm = ?, weight_kg = ?, activity_level = ?, goal = ?,
                                    target_calories = ?, target_protein_g = ?, target_carbs_g = ?, target_fat_g = ?
                                WHERE id = ?
                            ''', (p_name.strip(), p_username.strip(), p_email.strip(), p_age, p_gender,
                                  p_height, p_weight, p_activity, p_goal,
                                  new_target, new_p, new_c, new_f, active_user_id))
                            conn.commit()
                        st.session_state["profile_flash"] = f"Profil diperbarui. Target kalori kamu sekarang {new_target:.0f} kcal/hari."
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Username atau email sudah dipakai akun lain. Coba yang lain.")

    # ---------- TARGET HARIAN ----------
    with st.container(key="profile_card_target"):
        st.markdown("#### Target harian")
        st.caption(f"Target kalori saat ini: **{_cur_target_cal:.0f} kcal/hari**, dihitung otomatis dari data dirimu.")
        t_custom = st.checkbox(
            "Gunakan target makro kustom (Keto / Bulking / Low Carb, dll)",
            value=bool(active_user["custom_macro_mode"])
        )
        if t_custom:
            t_p = st.number_input("Target protein (g)", 0.0, 400.0, float(active_user["target_protein_g"] or auto_p))
            t_c = st.number_input("Target karbohidrat (g)", 0.0, 600.0, float(active_user["target_carbs_g"] or auto_c))
            t_f = st.number_input("Target lemak (g)", 0.0, 300.0, float(active_user["target_fat_g"] or auto_f))
        else:
            t_p, t_c, t_f = auto_p, auto_c, auto_f
            st.caption(f"Otomatis dari target kalori: protein {auto_p} g, karbo {auto_c} g, lemak {auto_f} g.")
        t_water = st.number_input("Target air harian (ml)", 500, 5000, int(active_user["target_water_ml"] or 2000), step=100)

        if st.button("Simpan target", type="primary", key="profile_save_targets", use_container_width=True):
            with sqlite3.connect(DB_NAME) as conn:
                conn.execute(
                    "UPDATE users SET custom_macro_mode = ?, target_protein_g = ?, target_carbs_g = ?, target_fat_g = ?, target_water_ml = ? WHERE id = ?",
                    (1 if t_custom else 0, t_p, t_c, t_f, t_water, active_user_id)
                )
                conn.commit()
            st.session_state["profile_flash"] = "Target harian diperbarui."
            st.rerun()

    # ---------- GANTI PASSWORD ----------
    with st.container(key="profile_card_password"):
        st.markdown("#### Ganti password")
        with st.form("password_form", clear_on_submit=True):
            old_pw = st.text_input("Password saat ini", type="password", autocomplete="current-password")
            new_pw = st.text_input("Password baru", type="password", autocomplete="new-password")
            new_pw2 = st.text_input("Konfirmasi password baru", type="password", autocomplete="new-password")
            pw_save = st.form_submit_button("Ganti password", use_container_width=True)

            if pw_save:
                if not verify_password(old_pw, active_user.get("password_hash")):
                    st.error("Password saat ini salah.")
                elif len(new_pw) < 6:
                    st.error("Password baru minimal 6 karakter.")
                elif new_pw != new_pw2:
                    st.error("Konfirmasi password tidak cocok.")
                else:
                    with sqlite3.connect(DB_NAME) as conn:
                        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_pw), active_user_id))
                        conn.commit()
                    st.session_state["profile_flash"] = "Password berhasil diganti."
                    st.rerun()


# ====================================================
# 12. VIRTUAL ASSISTANT (FLOATING CHAT — MUNCUL DI SEMUA HALAMAN)
# ====================================================
def get_va_context():
    """Ringkasan data gizi & hidrasi hari ini (user yang login) untuk konteks asisten AI."""
    today_str = datetime.now().strftime('%Y-%m-%d')
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT SUM(calories), SUM(protein_g), SUM(carbs_g), SUM(fat_g) FROM daily_logs WHERE user_id = ? AND DATE(logged_at) = ?",
            (active_user_id, today_str)
        )
        totals = cursor.fetchone()
        cursor.execute(
            "SELECT target_calories, target_protein_g, target_carbs_g, target_fat_g FROM users WHERE id = ?",
            (active_user_id,)
        )
        targets_row = cursor.fetchone()
        cursor.execute(
            "SELECT SUM(amount_ml) FROM water_logs WHERE user_id = ? AND DATE(logged_at) = ?",
            (active_user_id, today_str)
        )
        water_row = cursor.fetchone()
        cursor.execute(
            "SELECT food_name, calories FROM daily_logs WHERE user_id = ? AND DATE(logged_at) = ? ORDER BY id DESC LIMIT 5",
            (active_user_id, today_str)
        )
        recent_foods = cursor.fetchall()

    cal_total = totals[0] if totals and totals[0] else 0.0
    p_total = totals[1] if totals and totals[1] else 0.0
    c_total = totals[2] if totals and totals[2] else 0.0
    f_total = totals[3] if totals and totals[3] else 0.0
    cal_target = targets_row[0] if targets_row and targets_row[0] else 2000.0
    p_target = targets_row[1] if targets_row and targets_row[1] else target_protein_g
    c_target = targets_row[2] if targets_row and targets_row[2] else target_carbs_g
    f_target = targets_row[3] if targets_row and targets_row[3] else target_fat_g
    water_total = water_row[0] if water_row and water_row[0] else 0.0

    food_list = ", ".join([f"{f[0]} ({f[1]:.0f} kcal)" for f in recent_foods]) if recent_foods else "belum ada makanan dicatat hari ini"

    return f"""
    Nama pengguna: {active_user['name']}
    Data gizi & hidrasi pengguna HARI INI (gunakan ini untuk menjawab pertanyaan personal, jangan tampilkan mentah-mentah kecuali diminta):
    - Kalori: {cal_total:.0f} dari target {cal_target:.0f} kcal (sisa {cal_target - cal_total:.0f} kcal)
    - Protein: {p_total:.1f}g dari target {p_target:.0f}g
    - Karbohidrat: {c_total:.1f}g dari target {c_target:.0f}g
    - Lemak: {f_total:.1f}g dari target {f_target:.0f}g
    - Air minum: {water_total:.0f}ml dari target {target_water_ml:.0f}ml
    - Makanan terakhir dicatat: {food_list}
    - Target kesehatan pengguna: {default_goal}
    """.strip()


def handle_va_send():
    user_msg = st.session_state.get("va_input_box", "").strip()
    if not user_msg:
        return

    st.session_state.va_messages.append({"role": "user", "content": user_msg})

    if not ai_service.is_configured():
        st.session_state.va_messages.append({"role": "assistant", "content": "API Key belum terkonfigurasi, jadi saya belum bisa menjawab. Cek Secrets aplikasi ya."})
        st.session_state.va_input_box = ""
        return

    context = get_va_context()
    full_prompt = f"""
    Kamu adalah "Nutri", asisten AI ramah di aplikasi NutriTrack AI. Tugasmu menjawab pertanyaan
    seputar gizi/makanan secara umum, DAN memberi saran personal berdasarkan data pengguna berikut
    jika relevan dengan pertanyaannya. Jawab singkat (maks 4 kalimat), jelas, dan hangat dalam Bahasa Indonesia.

    {context}

    Pertanyaan pengguna: {user_msg}
    """

    try:
        answer, interaction_id = ai_service.chat_reply(
            full_prompt, st.session_state.get("va_last_interaction_id")
        )
        st.session_state.va_last_interaction_id = interaction_id
    except AITimeoutError:
        answer = "Maaf, asisten belum merespons dalam batas waktu. Coba kirim ulang pertanyaanmu ya."
    except Exception as e:
        answer = f"Maaf, terjadi kesalahan saat memproses: {e}"

    st.session_state.va_messages.append({"role": "assistant", "content": answer})
    st.session_state.va_input_box = ""


if "va_open" not in st.session_state:
    st.session_state.va_open = False
if "va_messages" not in st.session_state:
    st.session_state.va_messages = [
        {"role": "assistant", "content": f"Halo {active_user['name']}! 👋 Saya Nutri, asisten gizi kamu. Tanya apa saja soal makanan, atau soal sisa kuota kalori & makro kamu hari ini."}
    ]
if "va_last_interaction_id" not in st.session_state:
    st.session_state.va_last_interaction_id = None

if FLOAT_AVAILABLE:
    float_init()

    # Tombol bulat mengambang untuk toggle buka/tutup chat
    toggle_col = st.container(key="va_toggle_btn")
    with toggle_col:
        toggle_icon = "✖️" if st.session_state.va_open else "🤖"
        if st.button(toggle_icon, key="va_toggle_button"):
            st.session_state.va_open = not st.session_state.va_open
    toggle_col.float("position: fixed; bottom: 24px; right: 24px; z-index: 999995; width: 58px;")

    # Panel chat mengambang (hanya dirender saat dibuka)
    if st.session_state.va_open:
        panel_col = st.container(key="va_panel")
        with panel_col:
            st.markdown('<div class="va-header">🤖 Nutri — Asisten Gizi AI</div>', unsafe_allow_html=True)
            st.markdown('<div class="va-body-wrap">', unsafe_allow_html=True)
            with st.container(height=300):
                for msg in st.session_state.va_messages:
                    with st.chat_message(msg["role"]):
                        st.write(msg["content"])
            st.text_input(
                "Tanya sesuatu",
                key="va_input_box",
                placeholder="Tanya soal gizi atau data kamu...",
                label_visibility="collapsed",
                on_change=handle_va_send,
            )
            st.markdown('</div>', unsafe_allow_html=True)
            st.markdown('<div class="va-hint">Tekan Enter untuk mengirim</div>', unsafe_allow_html=True)
        panel_col.float(
            "position: fixed; bottom: 92px; right: 24px; z-index: 999994; "
            "width: 340px; max-width: 90vw;"
        )
else:
    st.sidebar.warning("💬 Fitur Asisten AI mengambang butuh library `streamlit-float`. Jalankan `pip install streamlit-float` lalu restart aplikasi.")
