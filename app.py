"""
Turk Tili Kursi — Online o'quv platforma
=========================================
Flask + SQLite. Admin paneli, ro'yxatdan o'tish, video darslar,
modullar, imtihonlar, tahrirlanadigan matnlar.

Ishga tushirish:
    pip install -r requirements.txt
    python app.py
Brauzerda:  http://127.0.0.1:5000
Admin:      http://127.0.0.1:5000/admin
"""

import os
import json
import re
import sqlite3
from functools import wraps
from datetime import datetime

from flask import (Flask, g, request, session, redirect, url_for,
                   render_template, jsonify, abort, flash)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# ----------------------------------------------------------------------------
# Sozlamalar
# ----------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "kurs.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_VIDEO = {"mp4", "webm", "mov", "mkv"}
ALLOWED_IMAGE = {"png", "jpg", "jpeg", "gif", "webp"}

# !!! Productionda buni o'zgartiring (environment variable) !!!
SECRET_KEY = os.environ.get("SECRET_KEY", "ozgartiring-bu-maxfiy-kalitni-2026")

# Admin login (talab qilingan)
ADMIN_LOGIN = "941434499"
ADMIN_PASSWORD = "Abdulloh1222"

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    MAX_CONTENT_LENGTH=500 * 1024 * 1024,   # 500MB video uchun
    UPLOAD_FOLDER=UPLOAD_DIR,
)
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ----------------------------------------------------------------------------
# Ma'lumotlar bazasi
# ----------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        login TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        subtitle TEXT,
        description TEXT,
        kind TEXT NOT NULL DEFAULT 'paid',   -- 'free' yoki 'paid'
        color TEXT DEFAULT '#5b3a8a',
        image TEXT,
        points_total INTEGER DEFAULT 250,
        sort_order INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS modules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        course_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS lessons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        video_url TEXT,          -- yuklangan fayl yoki youtube/embed link
        cover_image TEXT,        -- qo'lda yuklangan muqova rasmi (ixtiyoriy)
        is_free INTEGER DEFAULT 0,
        has_exam INTEGER DEFAULT 0,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY(module_id) REFERENCES modules(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS exams (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lesson_id INTEGER NOT NULL UNIQUE,
        questions TEXT,          -- JSON: [{q, options[], answer}]
        FOREIGN KEY(lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
    );

    -- Foydalanuvchiga to'liq (pullik) kursga ruxsat berish
    CREATE TABLE IF NOT EXISTS enrollments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        course_id INTEGER NOT NULL,
        granted_at TEXT,
        UNIQUE(user_id, course_id),
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(course_id) REFERENCES courses(id) ON DELETE CASCADE
    );

    -- Sayt bo'ylab tahrirlanadigan matnlar (key -> value)
    CREATE TABLE IF NOT EXISTS texts (
        key TEXT PRIMARY KEY,
        value TEXT
    );

    -- Dars ko'rilganlik (progress)
    CREATE TABLE IF NOT EXISTS progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        lesson_id INTEGER NOT NULL,
        done INTEGER DEFAULT 1,
        UNIQUE(user_id, lesson_id)
    );
    """)
    db.commit()

    # Migratsiya: eski bazalarda "cover_image" ustuni bo'lmasligi mumkin —
    # bo'lsa qo'shamiz (mavjud ma'lumotlar yo'qolmaydi)
    try:
        cols = [r["name"] for r in db.execute("PRAGMA table_info(lessons)").fetchall()]
        if "cover_image" not in cols:
            db.execute("ALTER TABLE lessons ADD COLUMN cover_image TEXT")
            db.commit()
    except sqlite3.OperationalError:
        pass

    # Migratsiya: kurs kartasi gradienti uchun ikkinchi rang ustuni
    try:
        ccols = [r["name"] for r in db.execute("PRAGMA table_info(courses)").fetchall()]
        if "color2" not in ccols:
            db.execute("ALTER TABLE courses ADD COLUMN color2 TEXT")
            db.commit()
    except sqlite3.OperationalError:
        pass

    # Standart tahrirlanadigan matnlar
    defaults = {
        "site_name": "Turk Tili Kursi",
        "brand_tag": "Online platforma",
        "hero_badge": "Jonli onlayn turk tili kursi",
        "hero_title_main": "Turk tilini noldan ",
        "hero_title_accent": "erkin gapirishgacha",
        "hero_subtitle": "Bosqichma-bosqich modullar, jonli darslar va har dars yakunida "
                         "imtihon bilan turk tilini o'rganing. Birinchi darslar — mutlaqo bepul.",
        "hero_cta_primary": "Bepul boshlash",
        "hero_cta_secondary": "Bepul darsni ko'rish",
        "stat_students_value": "1200+",
        "stat_students_label": "O'quvchilar",
        "stat_lessons_value": "45+",
        "stat_lessons_label": "Video darslar",
        "stat_rating_value": "4.9",
        "stat_rating_label": "O'rtacha baho",
        "free_section_eyebrow": "Bepul darslar",
        "free_section_title": "Birinchi qadamlarni biz bilan tashlang",
        "free_section_subtitle": "Ro'yxatdan o'tib, biz tanlagan bepul darslarni to'liq tomosha qiling.",
        "paid_section_eyebrow": "Kurslar",
        "paid_section_title": "To'liq kurs dasturi",
        "paid_section_subtitle": "Modullar va darslar admin panelida istalgancha qo'shiladi va tahrirlanadi.",
        "auth_modal_title": "Bepul darsni ko'rish uchun",
        "auth_modal_subtitle": "Ro'yxatdan o'ting yoki kiring — bepul darslar darrov ochiladi.",
        "register_tab_label": "Ro'yxatdan o'tish",
        "login_tab_label": "Kirish",
        "footer_text": "© 2026 Turk Tili Kursi — barcha huquqlar himoyalangan.",
        "support_phone": "+998 94 143 44 99",
        "support_telegram": "montajor_1",
        "support_instagram": "",
        "support_youtube": "",
        "support_website": "",
        "support_email": "",
        "support_manager_name": "Menejer",
        "curator_title": "Kurator bilan suhbatlashish",
        "curator_subtitle": "Istalgan savolni bering • Amaliyotni tekshirish",
        "login_title": "Xush kelibsiz",
        "login_subtitle": "Davom etish uchun hisobingizga kiring",
        "register_title": "Ro'yxatdan o'tish",
        "register_subtitle": "Bepul darslarni ko'rish uchun ro'yxatdan o'ting",
    }
    for k, v in defaults.items():
        db.execute("INSERT OR IGNORE INTO texts(key, value) VALUES(?,?)", (k, v))
    db.commit()

    # Agar kurslar bo'sh bo'lsa — namuna ma'lumot
    cnt = db.execute("SELECT COUNT(*) c FROM courses").fetchone()["c"]
    if cnt == 0:
        seed_demo(db)
    db.commit()
    db.close()


def seed_demo(db):
    """Namuna: bepul blok + turk tili kursi (modullar/darslar)."""
    db.execute(
        "INSERT INTO courses(title, subtitle, description, kind, color, color2, points_total, sort_order)"
        " VALUES(?,?,?,?,?,?,?,?)",
        ("Bepul darsimiz", "Turk tili", "Boshlovchilar uchun bepul kirish darslari.",
         "free", "#7C5CBF", "#4B2E83", 0, 0))
    free_id = db.execute("SELECT last_insert_rowid() id").fetchone()["id"]

    db.execute(
        "INSERT INTO courses(title, subtitle, description, kind, color, color2, points_total, sort_order)"
        " VALUES(?,?,?,?,?,?,?,?)",
        ("Turk tili kursi", "A1 dan C1 gacha",
         "Bu kursda turk tilini grammatika, suhbat va talaffuz orqali "
         "noldan to'liq o'rganasiz. Har bir modul amaliyot bilan mustahkamlanadi.",
         "paid", "#E84B5F", "#A8182B", 250, 1))
    paid_id = db.execute("SELECT last_insert_rowid() id").fetchone()["id"]

    # Bepul kurs moduli
    db.execute("INSERT INTO modules(course_id, title, sort_order) VALUES(?,?,?)",
               (free_id, "Kirish — bepul darslar", 0))
    fm = db.execute("SELECT last_insert_rowid() id").fetchone()["id"]
    db.execute(
        "INSERT INTO lessons(module_id, title, description, video_url, is_free, sort_order)"
        " VALUES(?,?,?,?,?,?)",
        (fm, "1-dars: Turk alifbosi va talaffuz",
         "Turk alifbosi, harflar va to'g'ri talaffuz bilan tanishamiz.",
         "https://www.youtube.com/embed/dQw4w9WgXcQ", 1, 0))
    db.execute(
        "INSERT INTO lessons(module_id, title, description, video_url, is_free, sort_order)"
        " VALUES(?,?,?,?,?,?)",
        (fm, "2-dars: Salomlashish va tanishuv",
         "Kundalik salomlashish iboralari va o'zini tanishtirish.",
         "https://www.youtube.com/embed/dQw4w9WgXcQ", 1, 1))

    # Pullik kurs modullari
    paid_modules = [
        ("Start — shu yerdan boshlang", [
            ("Kursga kirish", "Kurs tuzilishi va maqsadlar.", 1),
            ("Kerakli vositalar", "O'rganish uchun foydali ilovalar.", 0),
        ]),
        ("Grammatika asoslari", [
            ("Otlar va ko'plik", "Turk tilida ot va ko'plik qo'shimchalari.", 0),
            ("Egalik qo'shimchalari", "Iyelik ekleri tushuntirish.", 0),
        ]),
        ("Suhbat amaliyoti", [
            ("Do'konda", "Xarid qilishda suhbat.", 0),
            ("Restoranda", "Ovqat buyurtma qilish.", 0),
        ]),
    ]
    for mi, (mtitle, lessons) in enumerate(paid_modules):
        db.execute("INSERT INTO modules(course_id, title, sort_order) VALUES(?,?,?)",
                   (paid_id, mtitle, mi))
        mid = db.execute("SELECT last_insert_rowid() id").fetchone()["id"]
        for li, (lt, ld, free) in enumerate(lessons):
            db.execute(
                "INSERT INTO lessons(module_id, title, description, video_url, is_free, sort_order)"
                " VALUES(?,?,?,?,?,?)",
                (mid, lt, ld, "https://www.youtube.com/embed/dQw4w9WgXcQ", free, li))


# ----------------------------------------------------------------------------
# Yordamchi funksiyalar
# ----------------------------------------------------------------------------
def t(key, default=""):
    """Tahrirlanadigan matnni olish."""
    row = get_db().execute("SELECT value FROM texts WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


@app.context_processor
def inject_globals():
    db = get_db()
    rows = db.execute("SELECT key, value FROM texts").fetchall()
    texts = {r["key"]: r["value"] for r in rows}
    return dict(
        T=texts,
        current_user=current_user(),
        is_admin=session.get("is_admin", False),
        now=datetime.now(),
    )


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


def login_required(f):
    @wraps(f)
    def wrap(*a, **k):
        if not session.get("user_id"):
            return redirect(url_for("login", next=request.path))
        return f(*a, **k)
    return wrap


def admin_required(f):
    @wraps(f)
    def wrap(*a, **k):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return f(*a, **k)
    return wrap


def user_has_course_access(user_id, course):
    """Pullik kursga to'liq ruxsat bormi?"""
    if course["kind"] == "free":
        return True
    if not user_id:
        return False
    row = get_db().execute(
        "SELECT 1 FROM enrollments WHERE user_id=? AND course_id=?",
        (user_id, course["id"])).fetchone()
    return row is not None


def allowed(filename, allowed_set):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_set


def youtube_thumb_url(video_url):
    """Agar video_url YouTube havolasi bo'lsa, shu videoning muqova rasmi
    (thumbnail) havolasini qaytaradi. Aks holda None."""
    if not video_url:
        return None
    m = re.search(r"(?:embed/|v=|youtu\.be/)([\w-]{11})", video_url)
    if m:
        return f"https://img.youtube.com/vi/{m.group(1)}/hqdefault.jpg"
    return None


def lesson_cover(lesson):
    """Darsning ko'rsatiladigan muqova rasmini aniqlaydi:
    1) admin qo'lda yuklagan rasm bo'lsa — shu
    2) bo'lmasa, YouTube linkidan avtomatik olingan thumbnail
    3) hech narsa topilmasa — None (CSS fallback gradienti ko'rinadi)"""
    cover = lesson["cover_image"] if "cover_image" in lesson.keys() else None
    if cover:
        return url_for("static", filename=cover)
    return youtube_thumb_url(lesson["video_url"])


app.jinja_env.globals["youtube_thumb"] = youtube_thumb_url
app.jinja_env.globals["lesson_cover"] = lesson_cover


def course_stats(course_id):
    db = get_db()
    mods = db.execute("SELECT COUNT(*) c FROM modules WHERE course_id=?",
                      (course_id,)).fetchone()["c"]
    les = db.execute(
        "SELECT COUNT(*) c FROM lessons l JOIN modules m ON l.module_id=m.id "
        "WHERE m.course_id=?", (course_id,)).fetchone()["c"]
    return {"modules": mods, "lessons": les}


# ----------------------------------------------------------------------------
# Ommaviy sahifalar
# ----------------------------------------------------------------------------
@app.route("/")
def catalog():
    db = get_db()
    user = current_user()

    # Barcha kurslar (bepul bo'lim ham, pullik kurslar ham) — bitta ro'yxat,
    # bepul bo'lim birinchi bo'lib chiqadi
    courses = db.execute(
        "SELECT * FROM courses ORDER BY (kind='paid'), sort_order").fetchall()
    stats = {c["id"]: course_stats(c["id"]) for c in courses}

    # Foydalanuvchi tizimga kirgan bo'lsa — har bir kurs uchun haqiqiy progress
    progress = {}
    if user:
        for c in courses:
            total = stats[c["id"]]["lessons"]
            if total == 0:
                continue
            done = db.execute(
                "SELECT COUNT(*) cnt FROM progress p "
                "JOIN lessons l ON p.lesson_id = l.id "
                "JOIN modules m ON l.module_id = m.id "
                "WHERE p.user_id=? AND m.course_id=? AND p.done=1",
                (user["id"], c["id"])).fetchone()["cnt"]
            if done > 0:
                progress[c["id"]] = {"done": done, "total": total,
                                     "pct": round(done * 100 / total)}

    # Hero tugmasi uchun: bepul bo'limning birinchi darsiga link
    free_course = next((c for c in courses if c["kind"] == "free"), None)
    first_free_lesson_url = None
    first_free_lesson_thumb = None
    if free_course:
        first_lesson = db.execute(
            "SELECT l.* FROM lessons l JOIN modules m ON l.module_id = m.id "
            "WHERE m.course_id=? ORDER BY m.sort_order, l.sort_order LIMIT 1",
            (free_course["id"],)).fetchone()
        if first_lesson:
            first_free_lesson_url = url_for("course", course_id=free_course["id"],
                                            lesson=first_lesson["id"])
            first_free_lesson_thumb = lesson_cover(first_lesson)
    elif courses:
        first_free_lesson_url = url_for("course", course_id=courses[0]["id"])

    return render_template("catalog.html",
                           courses=courses,
                           stats=stats,
                           progress=progress,
                           first_free_lesson_url=first_free_lesson_url,
                           first_free_lesson_thumb=first_free_lesson_thumb)


@app.route("/course/<int:course_id>")
def course(course_id):
    db = get_db()
    c = db.execute("SELECT * FROM courses WHERE id=?", (course_id,)).fetchone()
    if not c:
        abort(404)

    user = current_user()
    has_access = user_has_course_access(user["id"] if user else None, c)

    # Modullar va darslar
    modules = db.execute(
        "SELECT * FROM modules WHERE course_id=? ORDER BY sort_order", (course_id,)).fetchall()
    mod_data = []
    total_lessons = 0
    for m in modules:
        lessons = db.execute(
            "SELECT * FROM lessons WHERE module_id=? ORDER BY sort_order", (m["id"],)).fetchall()
        total_lessons += len(lessons)
        mod_data.append({"module": m, "lessons": lessons})

    # Birinchi ko'rsa bo'ladigan darsni tanlash
    lesson_id = request.args.get("lesson", type=int)
    active_lesson = None
    if lesson_id:
        active_lesson = db.execute(
            "SELECT l.* FROM lessons l JOIN modules m ON l.module_id = m.id "
            "WHERE l.id=? AND m.course_id=?", (lesson_id, course_id)).fetchone()
    if not active_lesson:
        for md in mod_data:
            for ls in md["lessons"]:
                if has_access or ls["is_free"]:
                    active_lesson = ls
                    break
            if active_lesson:
                break

    # Progress
    done_ids = set()
    if user:
        rows = db.execute("SELECT lesson_id FROM progress WHERE user_id=? AND done=1",
                          (user["id"],)).fetchall()
        done_ids = {r["lesson_id"] for r in rows}

    return render_template("course.html",
                           c=c, mod_data=mod_data,
                           active_lesson=active_lesson,
                           has_access=has_access,
                           total_lessons=total_lessons,
                           done_ids=done_ids)


@app.route("/lesson/<int:lesson_id>/mark", methods=["POST"])
@login_required
def mark_done(lesson_id):
    db = get_db()
    db.execute("INSERT OR IGNORE INTO progress(user_id, lesson_id, done) VALUES(?,?,1)",
               (session["user_id"], lesson_id))
    db.commit()
    return jsonify(ok=True)


@app.route("/lesson/<int:lesson_id>/exam")
@login_required
def lesson_exam(lesson_id):
    db = get_db()
    lesson = db.execute("SELECT * FROM lessons WHERE id=?", (lesson_id,)).fetchone()
    if not lesson:
        abort(404)
    ex = db.execute("SELECT * FROM exams WHERE lesson_id=?", (lesson_id,)).fetchone()
    questions = json.loads(ex["questions"]) if ex and ex["questions"] else []
    return render_template("exam.html", lesson=lesson, questions=questions)


# ----------------------------------------------------------------------------
# Autentifikatsiya
# ----------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        login = request.form.get("login", "").strip()
        pw = request.form.get("password", "")
        nxt = request.form.get("next") or request.args.get("next")
        if not login or not pw:
            flash("Login va parolni kiriting.", "error")
            return redirect(url_for("register", next=nxt))
        db = get_db()
        exists = db.execute("SELECT 1 FROM users WHERE login=?", (login,)).fetchone()
        if exists:
            flash("Bu login band. Boshqasini tanlang yoki kiring.", "error")
            return redirect(url_for("register", next=nxt))
        db.execute(
            "INSERT INTO users(name, login, password_hash, created_at) VALUES(?,?,?,?)",
            (name, login, generate_password_hash(pw, method="pbkdf2:sha256"), datetime.now().isoformat()))
        db.commit()
        uid = db.execute("SELECT id FROM users WHERE login=?", (login,)).fetchone()["id"]
        session["user_id"] = uid
        return redirect(nxt or url_for("catalog"))
    return render_template("register.html", msg=request.args.get("msg"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login = request.form.get("login", "").strip()
        pw = request.form.get("password", "")
        nxt = request.form.get("next") or request.args.get("next")
        db = get_db()
        u = db.execute("SELECT * FROM users WHERE login=?", (login,)).fetchone()
        if u and check_password_hash(u["password_hash"], pw):
            session["user_id"] = u["id"]
            return redirect(nxt or url_for("catalog"))
        flash("Login yoki parol noto'g'ri.", "error")
        return redirect(url_for("login", next=nxt))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("catalog"))


# ----------------------------------------------------------------------------
# ADMIN PANEL
# ----------------------------------------------------------------------------
@app.route("/admin", methods=["GET"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/login.html")


@app.route("/admin/login", methods=["POST"])
def admin_login_post():
    login = request.form.get("login", "").strip()
    pw = request.form.get("password", "")
    if login == ADMIN_LOGIN and pw == ADMIN_PASSWORD:
        session["is_admin"] = True
        return redirect(url_for("admin_dashboard"))
    flash("Admin login yoki parol noto'g'ri.", "error")
    return redirect(url_for("admin_login"))


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    db = get_db()
    courses = db.execute("SELECT * FROM courses ORDER BY kind, sort_order").fetchall()
    stats = {c["id"]: course_stats(c["id"]) for c in courses}
    users_count = db.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    free_lessons = db.execute("SELECT COUNT(*) c FROM lessons WHERE is_free=1").fetchone()["c"]
    return render_template("admin/dashboard.html",
                           courses=courses, stats=stats,
                           users_count=users_count, free_lessons=free_lessons)


# ---- Kurslar ----
@app.route("/admin/course/save", methods=["POST"])
@admin_required
def admin_course_save():
    db = get_db()
    cid = request.form.get("id", type=int)
    data = (request.form.get("title", "").strip(),
            request.form.get("subtitle", "").strip(),
            request.form.get("description", "").strip(),
            request.form.get("kind", "paid"),
            request.form.get("color", "#5b3a8a"),
            request.form.get("color2", "").strip() or None,
            request.form.get("points_total", type=int) or 0,
            request.form.get("sort_order", type=int) or 0)
    image = None
    if "image" in request.files:
        f = request.files["image"]
        if f and f.filename and allowed(f.filename, ALLOWED_IMAGE):
            fn = secure_filename(f"course_{datetime.now().timestamp()}_{f.filename}")
            f.save(os.path.join(UPLOAD_DIR, fn))
            image = f"uploads/{fn}"

    if cid:
        db.execute(
            "UPDATE courses SET title=?, subtitle=?, description=?, kind=?, color=?, color2=?, "
            "points_total=?, sort_order=? WHERE id=?", (*data, cid))
        if image:
            db.execute("UPDATE courses SET image=? WHERE id=?", (image, cid))
    else:
        db.execute(
            "INSERT INTO courses(title, subtitle, description, kind, color, color2, points_total, "
            "sort_order, image) VALUES(?,?,?,?,?,?,?,?,?)", (*data, image))
    db.commit()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/course/<int:cid>/delete", methods=["POST"])
@admin_required
def admin_course_delete(cid):
    db = get_db()
    db.execute("DELETE FROM courses WHERE id=?", (cid,))
    db.commit()
    return redirect(url_for("admin_dashboard"))


# ---- Modullar va darslar (bitta kursni boshqarish) ----
@app.route("/admin/course/<int:cid>")
@admin_required
def admin_course(cid):
    db = get_db()
    c = db.execute("SELECT * FROM courses WHERE id=?", (cid,)).fetchone()
    if not c:
        abort(404)
    modules = db.execute(
        "SELECT * FROM modules WHERE course_id=? ORDER BY sort_order", (cid,)).fetchall()
    mod_data = []
    for m in modules:
        lessons = db.execute(
            "SELECT l.*, (SELECT 1 FROM exams e WHERE e.lesson_id=l.id) AS has_exam_row "
            "FROM lessons l WHERE l.module_id=? ORDER BY l.sort_order", (m["id"],)).fetchall()
        mod_data.append({"module": m, "lessons": lessons})
    return render_template("admin/course.html", c=c, mod_data=mod_data)


@app.route("/admin/module/save", methods=["POST"])
@admin_required
def admin_module_save():
    db = get_db()
    mid = request.form.get("id", type=int)
    cid = request.form.get("course_id", type=int)
    title = request.form.get("title", "").strip()
    order = request.form.get("sort_order", type=int) or 0
    if mid:
        db.execute("UPDATE modules SET title=?, sort_order=? WHERE id=?", (title, order, mid))
    else:
        db.execute("INSERT INTO modules(course_id, title, sort_order) VALUES(?,?,?)",
                   (cid, title, order))
    db.commit()
    return redirect(url_for("admin_course", cid=cid))


@app.route("/admin/module/<int:mid>/delete", methods=["POST"])
@admin_required
def admin_module_delete(mid):
    db = get_db()
    cid = db.execute("SELECT course_id FROM modules WHERE id=?", (mid,)).fetchone()["course_id"]
    db.execute("DELETE FROM modules WHERE id=?", (mid,))
    db.commit()
    return redirect(url_for("admin_course", cid=cid))


@app.route("/admin/lesson/save", methods=["POST"])
@admin_required
def admin_lesson_save():
    db = get_db()
    lid = request.form.get("id", type=int)
    mid = request.form.get("module_id", type=int)
    cid = request.form.get("course_id", type=int)
    title = request.form.get("title", "").strip()
    desc = request.form.get("description", "").strip()
    video_link = request.form.get("video_url", "").strip()
    is_free = 1 if request.form.get("is_free") else 0
    order = request.form.get("sort_order", type=int) or 0

    # Video fayl yuklash (link bo'lmasa)
    video_url = video_link
    if "video_file" in request.files:
        f = request.files["video_file"]
        if f and f.filename and allowed(f.filename, ALLOWED_VIDEO):
            fn = secure_filename(f"video_{datetime.now().timestamp()}_{f.filename}")
            f.save(os.path.join(UPLOAD_DIR, fn))
            video_url = f"uploads/{fn}"

    # Muqova rasmi yuklash (ixtiyoriy)
    cover_image = None
    if "cover_image_file" in request.files:
        f = request.files["cover_image_file"]
        if f and f.filename and allowed(f.filename, ALLOWED_IMAGE):
            fn = secure_filename(f"cover_{datetime.now().timestamp()}_{f.filename}")
            f.save(os.path.join(UPLOAD_DIR, fn))
            cover_image = f"uploads/{fn}"

    if lid:
        db.execute(
            "UPDATE lessons SET title=?, description=?, is_free=?, sort_order=? WHERE id=?",
            (title, desc, is_free, order, lid))
        if video_url:
            db.execute("UPDATE lessons SET video_url=? WHERE id=?", (video_url, lid))
        if cover_image:
            db.execute("UPDATE lessons SET cover_image=? WHERE id=?", (cover_image, lid))
    else:
        db.execute(
            "INSERT INTO lessons(module_id, title, description, video_url, is_free, "
            "sort_order, cover_image) VALUES(?,?,?,?,?,?,?)",
            (mid, title, desc, video_url, is_free, order, cover_image))
    db.commit()
    return redirect(url_for("admin_course", cid=cid))


@app.route("/admin/lesson/<int:lid>/delete", methods=["POST"])
@admin_required
def admin_lesson_delete(lid):
    db = get_db()
    cid = request.form.get("course_id", type=int)
    db.execute("DELETE FROM lessons WHERE id=?", (lid,))
    db.commit()
    return redirect(url_for("admin_course", cid=cid))


# ---- Imtihon ----
@app.route("/admin/lesson/<int:lid>/exam", methods=["GET", "POST"])
@admin_required
def admin_exam(lid):
    db = get_db()
    lesson = db.execute("SELECT * FROM lessons WHERE id=?", (lid,)).fetchone()
    if not lesson:
        abort(404)
    if request.method == "POST":
        raw = request.form.get("questions_json", "").strip()
        if raw:
            try:
                json.loads(raw)  # tekshirish
            except Exception:
                flash("Imtihon JSON formati noto'g'ri.", "error")
                return redirect(url_for("admin_exam", lid=lid))
            db.execute(
                "INSERT INTO exams(lesson_id, questions) VALUES(?,?) "
                "ON CONFLICT(lesson_id) DO UPDATE SET questions=excluded.questions",
                (lid, raw))
            db.execute("UPDATE lessons SET has_exam=1 WHERE id=?", (lid,))
        else:
            db.execute("DELETE FROM exams WHERE lesson_id=?", (lid,))
            db.execute("UPDATE lessons SET has_exam=0 WHERE id=?", (lid,))
        db.commit()
        cid = db.execute(
            "SELECT m.course_id cid FROM modules m JOIN lessons l ON l.module_id=m.id "
            "WHERE l.id=?", (lid,)).fetchone()["cid"]
        return redirect(url_for("admin_course", cid=cid))
    ex = db.execute("SELECT * FROM exams WHERE lesson_id=?", (lid,)).fetchone()
    questions_json = ex["questions"] if ex else ""
    return render_template("admin/exam.html", lesson=lesson, questions_json=questions_json)


# ---- Foydalanuvchilar ----
@app.route("/admin/users")
@admin_required
def admin_users():
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    courses = db.execute("SELECT * FROM courses WHERE kind='paid'").fetchall()
    enr = db.execute("SELECT user_id, course_id FROM enrollments").fetchall()
    enroll_map = {}
    for e in enr:
        enroll_map.setdefault(e["user_id"], set()).add(e["course_id"])
    return render_template("admin/users.html", users=users, courses=courses,
                           enroll_map=enroll_map)


@app.route("/admin/user/save", methods=["POST"])
@admin_required
def admin_user_save():
    """Admin yangi foydalanuvchi qo'shadi / parolni yangilaydi."""
    db = get_db()
    uid = request.form.get("id", type=int)
    name = request.form.get("name", "").strip()
    login = request.form.get("login", "").strip()
    pw = request.form.get("password", "")

    # Boshqa foydalanuvchida shu login bor-yo'qligini tekshiramiz
    # (uid bo'lsa — o'zidan tashqari boshqalarda tekshiramiz)
    dup = db.execute(
        "SELECT 1 FROM users WHERE login=? AND id IS NOT ?",
        (login, uid or -1)).fetchone()
    if dup:
        flash("Bu login boshqa foydalanuvchida band — boshqa raqam kiriting.", "error")
        return redirect(url_for("admin_users"))

    if uid:
        if pw:
            db.execute("UPDATE users SET name=?, login=?, password_hash=? WHERE id=?",
                       (name, login, generate_password_hash(pw, method="pbkdf2:sha256"), uid))
        else:
            db.execute("UPDATE users SET name=?, login=? WHERE id=?", (name, login, uid))
    else:
        db.execute("INSERT INTO users(name, login, password_hash, created_at) VALUES(?,?,?,?)",
                   (name, login, generate_password_hash(pw or "12345678", method="pbkdf2:sha256"),
                    datetime.now().isoformat()))
    db.commit()
    return redirect(url_for("admin_users"))


@app.route("/admin/user/<int:uid>/delete", methods=["POST"])
@admin_required
def admin_user_delete(uid):
    db = get_db()
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.commit()
    return redirect(url_for("admin_users"))


@app.route("/admin/enroll", methods=["POST"])
@admin_required
def admin_enroll():
    """Foydalanuvchiga pullik kursga ruxsat berish / olib tashlash."""
    db = get_db()
    uid = request.form.get("user_id", type=int)
    cid = request.form.get("course_id", type=int)
    action = request.form.get("action")
    if action == "grant":
        db.execute("INSERT OR IGNORE INTO enrollments(user_id, course_id, granted_at) "
                   "VALUES(?,?,?)", (uid, cid, datetime.now().isoformat()))
    else:
        db.execute("DELETE FROM enrollments WHERE user_id=? AND course_id=?", (uid, cid))
    db.commit()
    return redirect(url_for("admin_users"))


# ---- Matnlarni tahrirlash ----
@app.route("/admin/texts", methods=["GET", "POST"])
@admin_required
def admin_texts():
    db = get_db()
    if request.method == "POST":
        for key in request.form:
            db.execute("INSERT INTO texts(key, value) VALUES(?,?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                       (key, request.form[key]))
        db.commit()
        flash("Matnlar saqlandi.", "ok")
        return redirect(url_for("admin_texts"))
    rows = db.execute("SELECT * FROM texts WHERE key != 'site_logo' ORDER BY key").fetchall()
    logo = db.execute("SELECT value FROM texts WHERE key='site_logo'").fetchone()
    return render_template("admin/texts.html", texts=rows, logo=logo["value"] if logo else None)


@app.route("/admin/text/add", methods=["POST"])
@admin_required
def admin_text_add():
    db = get_db()
    key = request.form.get("key", "").strip()
    value = request.form.get("value", "").strip()
    if key:
        db.execute("INSERT OR IGNORE INTO texts(key, value) VALUES(?,?)", (key, value))
        db.commit()
    return redirect(url_for("admin_texts"))


@app.route("/admin/logo/upload", methods=["POST"])
@admin_required
def admin_logo_upload():
    """Admin sayt logotipini (rasm) yuklaydi — header va admin panel uchun."""
    db = get_db()
    if "logo" in request.files:
        f = request.files["logo"]
        if f and f.filename and allowed(f.filename, ALLOWED_IMAGE):
            fn = secure_filename(f"logo_{datetime.now().timestamp()}_{f.filename}")
            f.save(os.path.join(UPLOAD_DIR, fn))
            logo_path = f"uploads/{fn}"
            db.execute("INSERT INTO texts(key, value) VALUES('site_logo', ?) "
                       "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (logo_path,))
            db.commit()
            flash("Logotip yangilandi.", "ok")
        else:
            flash("Faqat rasm fayl (png, jpg, jpeg, gif, webp) yuklash mumkin.", "error")
    return redirect(url_for("admin_texts"))


@app.route("/admin/logo/remove", methods=["POST"])
@admin_required
def admin_logo_remove():
    """Logotipni o'chiradi — sayt yana harf-belgiga qaytadi."""
    db = get_db()
    db.execute("DELETE FROM texts WHERE key='site_logo'")
    db.commit()
    flash("Logotip o'chirildi — standart belgiga qaytdi.", "ok")
    return redirect(url_for("admin_texts"))


# ----------------------------------------------------------------------------
# Bazani tayyorlash — bu doim ishlaydi: "python app.py" bilan ham,
# "gunicorn app:app" bilan ham (Render shu orqali ishga tushiradi)
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
