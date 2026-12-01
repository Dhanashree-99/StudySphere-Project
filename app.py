
import os
import json
import random
import sqlite3
import urllib.error
import urllib.request
from datetime import date

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    send_from_directory
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

load_dotenv()

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "study_sphere.db")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

ALLOWED_EXTENSIONS = {
    "pdf", "doc", "docx", "ppt", "pptx",
    "txt", "png", "jpg", "jpeg"
}

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "study-sphere-development-secret-change-before-deployment"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_DIR
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

os.makedirs(UPLOAD_DIR, exist_ok=True)


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

def init_db():

    with db() as con:

        con.executescript("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                bio TEXT DEFAULT '',
                points INTEGER DEFAULT 0,
                streak INTEGER DEFAULT 0,
                last_study TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT DEFAULT '',
                owner_id INTEGER
            );

            CREATE TABLE IF NOT EXISTS memberships (
                student_id INTEGER,
                group_id INTEGER,
                PRIMARY KEY(student_id, group_id)
            );

            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                subject TEXT NOT NULL,
                filename TEXT NOT NULL,
                uploader_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER,
                title TEXT NOT NULL,
                target_date TEXT NOT NULL,
                completed INTEGER DEFAULT 0
            );
        """)


def upgrade_db():
    """Add new profile columns to an existing database."""

    with db() as con:
        existing = {row["name"] for row in con.execute("PRAGMA table_info(students)")}

        for column in ("course", "college", "linkedin", "github"):
            if column not in existing:
                con.execute(f"ALTER TABLE students ADD COLUMN {column} TEXT DEFAULT ''")


init_db()
upgrade_db()


# --------------------------------------------------
# SITE-WIDE FOOTER DETAILS (editable from .env)
# --------------------------------------------------

@app.context_processor
def site_details():

    env = os.environ.get

    return {
        "site": {
            "email": env("CONTACT_EMAIL", "support@studysphere.example"),
            "phone": env("CONTACT_PHONE", "+91 00000 00000"),
            "address": env("CONTACT_ADDRESS", "Nashik, Maharashtra, India"),
            "hours": env("SUPPORT_HOURS", "Mon–Sat, 9:00 AM – 6:00 PM IST"),
            "socials": [
                ("Instagram", env("SOCIAL_INSTAGRAM", "https://www.instagram.com/"), "IG"),
                ("LinkedIn", env("SOCIAL_LINKEDIN", "https://www.linkedin.com/"), "in"),
                ("X", env("SOCIAL_X", "https://x.com/"), "X"),
                ("YouTube", env("SOCIAL_YOUTUBE", "https://www.youtube.com/"), "▶"),
                ("GitHub", env("SOCIAL_GITHUB", "https://github.com/"), "GH"),
            ],
                        "team": [
                {
                    "name": "Tejal Jadhav",
                    "role": "Team Lead · Student & Group Management",
                    "linkedin": "https://www.linkedin.com/in/your-name",
                    "github": "https://github.com/your-name",
                },
                {
                    "name": "Dhanashree More",
                    "role": "Study Material Sharing",
                    "linkedin": "https://www.linkedin.com/in/friend-2",
                    "github": "https://github.com/friend-2",
                },
                {
                    "name": "Nikita Patil",
                    "role": "Study Planner & Progress",
                    "linkedin": "https://www.linkedin.com/in/friend-3",
                    "github": "https://github.com/friend-3",
                },
                {
                    "name": "Sneha Tajane",
                    "role": "AI Study Helper & Rewards",
                    "linkedin": "https://www.linkedin.com/in/friend-4",
                    "github": "https://github.com/friend-4",
                },
            ],
        }
    }


# --------------------------------------------------
# LOGIN CHECK
# --------------------------------------------------

def login_required():

    if "user_id" not in session:
        flash("Please log in to continue.")
        return False

    return True


# --------------------------------------------------
# HOME PAGE AND DASHBOARD
# --------------------------------------------------

@app.route("/")
def index():

    if "user_id" not in session:
        return render_template("index.html")

    with db() as con:

        user = con.execute(
            "SELECT * FROM students WHERE id = ?",
            (session["user_id"],)
        ).fetchone()

        if user is None:
            session.clear()
            return redirect(url_for("login"))

        groups = con.execute("""
            SELECT g.*
            FROM groups g
            JOIN memberships m ON g.id = m.group_id
            WHERE m.student_id = ?
            ORDER BY g.name
        """, (user["id"],)).fetchall()

        tasks = con.execute("""
            SELECT *
            FROM tasks
            WHERE student_id = ?
            ORDER BY target_date, id
        """, (user["id"],)).fetchall()

        materials = con.execute("""
            SELECT *
            FROM materials
            ORDER BY created_at DESC
            LIMIT 5
        """).fetchall()

    return render_template(
        "dashboard.html",
        user=user,
        groups=groups,
        tasks=tasks,
        materials=materials
    )


# --------------------------------------------------
# STUDENT REGISTRATION
# --------------------------------------------------

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please complete all fields.")
            return redirect(url_for("signup"))

        if len(password) < 6:
            flash("Password must contain at least 6 characters.")
            return redirect(url_for("signup"))

        try:

            with db() as con:

                con.execute("""
                    INSERT INTO students (name, email, password)
                    VALUES (?, ?, ?)
                """, (
                    name,
                    email,
                    generate_password_hash(password)
                ))

            flash("Account created successfully. Please log in.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            flash("That email is already registered.")

    return render_template("form.html", mode="signup")


# --------------------------------------------------
# STUDENT LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with db() as con:

            user = con.execute("""
                SELECT *
                FROM students
                WHERE email = ?
            """, (email,)).fetchone()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]

            flash("Welcome back!")
            return redirect(url_for("index"))

        flash("Invalid email or password.")

    return render_template("form.html", mode="login")


# --------------------------------------------------
# LOGOUT
# --------------------------------------------------

@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.")

    return redirect(url_for("index"))


# --------------------------------------------------
# STUDENT PROFILE
# --------------------------------------------------

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            bio = request.form.get("bio", "").strip()[:500]
            course = request.form.get("course", "").strip()[:100]
            college = request.form.get("college", "").strip()[:100]
            linkedin = request.form.get("linkedin", "").strip()[:200]
            github = request.form.get("github", "").strip()[:200]

            # Only allow normal web links in the profile
            for link in (linkedin, github):
                if link and not link.lower().startswith(("http://", "https://")):
                    flash("Social links must start with http:// or https://")
                    return redirect(url_for("profile"))

            if not name:
                flash("Name cannot be empty.")
            else:

                con.execute("""
                    UPDATE students
                    SET name = ?, bio = ?, course = ?, college = ?,
                        linkedin = ?, github = ?
                    WHERE id = ?
                """, (
                    name, bio, course, college, linkedin, github,
                    session["user_id"]
                ))

                flash("Profile updated successfully.")

        user = con.execute("""
            SELECT *
            FROM students
            WHERE id = ?
        """, (session["user_id"],)).fetchone()

        stats = {
            "groups": con.execute(
                "SELECT COUNT(*) FROM memberships WHERE student_id = ?",
                (session["user_id"],)
            ).fetchone()[0],
            "tasks": con.execute(
                "SELECT COUNT(*) FROM tasks WHERE student_id = ?",
                (session["user_id"],)
            ).fetchone()[0],
            "done": con.execute(
                "SELECT COUNT(*) FROM tasks WHERE student_id = ? AND completed = 1",
                (session["user_id"],)
            ).fetchone()[0],
            "uploads": con.execute(
                "SELECT COUNT(*) FROM materials WHERE uploader_id = ?",
                (session["user_id"],)
            ).fetchone()[0],
            "rank": con.execute(
                "SELECT COUNT(*) + 1 FROM students WHERE points > ?",
                (user["points"],)
            ).fetchone()[0],
        }

    return render_template("profile.html", user=user, stats=stats)


# --------------------------------------------------
# STUDY GROUPS
# --------------------------------------------------

@app.route("/groups", methods=["GET", "POST"])
def groups():

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            subject = request.form.get("subject", "").strip()
            description = request.form.get("description", "").strip()

            if name and subject:

                cur = con.execute("""
                    INSERT INTO groups
                    (name, subject, description, owner_id)
                    VALUES (?, ?, ?, ?)
                """, (
                    name,
                    subject,
                    description,
                    session["user_id"]
                ))

                con.execute("""
                    INSERT INTO memberships (student_id, group_id)
                    VALUES (?, ?)
                """, (
                    session["user_id"],
                    cur.lastrowid
                ))

                flash("Study group created successfully.")

            else:
                flash("Please enter the group name and subject.")

            return redirect(url_for("groups"))

        all_groups = con.execute("""
            SELECT g.*,
            (
                SELECT COUNT(*)
                FROM memberships m
                WHERE m.group_id = g.id
            ) AS members
            FROM groups g
            ORDER BY g.name
        """).fetchall()

        joined = {
            row["group_id"]
            for row in con.execute("""
                SELECT group_id
                FROM memberships
                WHERE student_id = ?
            """, (session["user_id"],)).fetchall()
        }

    return render_template(
        "groups.html",
        groups=all_groups,
        joined=joined
    )


# --------------------------------------------------
# JOIN STUDY GROUP
# --------------------------------------------------

@app.route("/groups/join/<int:group_id>", methods=["POST"])
def join_group(group_id):

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        group = con.execute(
            "SELECT id FROM groups WHERE id = ?",
            (group_id,)
        ).fetchone()

        if group:

            con.execute("""
                INSERT OR IGNORE INTO memberships
                (student_id, group_id)
                VALUES (?, ?)
            """, (
                session["user_id"],
                group_id
            ))

            flash("You joined the study group.")

        else:
            flash("Study group not found.")

    return redirect(url_for("groups"))


# --------------------------------------------------
# STUDY MATERIALS
# --------------------------------------------------

@app.route("/materials", methods=["GET", "POST"])
def materials():

    if not login_required():
        return redirect(url_for("login"))

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        uploaded_file = request.files.get("file")

        if not title or not subject:
            flash("Please enter the title and subject.")

        elif not uploaded_file or not uploaded_file.filename:
            flash("Please choose a file.")

        elif "." not in uploaded_file.filename:
            flash("Invalid file.")

        else:

            extension = uploaded_file.filename.rsplit(".", 1)[1].lower()

            if extension not in ALLOWED_EXTENSIONS:
                flash("Unsupported file type.")

            else:

                original_name = secure_filename(
                    uploaded_file.filename
                )

                stored_name = (
                    f"{session['user_id']}_"
                    f"{random.randrange(100000, 999999)}_"
                    f"{original_name}"
                )

                uploaded_file.save(
                    os.path.join(UPLOAD_DIR, stored_name)
                )

                with db() as con:

                    con.execute("""
                        INSERT INTO materials
                        (title, subject, filename, uploader_id)
                        VALUES (?, ?, ?, ?)
                    """, (
                        title,
                        subject,
                        stored_name,
                        session["user_id"]
                    ))

                flash("Study material uploaded successfully.")

        return redirect(url_for("materials"))

    subject = request.args.get("subject", "").strip()

    with db() as con:

        rows = con.execute("""
            SELECT *
            FROM materials
            WHERE subject LIKE ?
            ORDER BY created_at DESC
        """, (f"%{subject}%",)).fetchall()

    return render_template(
        "materials.html",
        materials=rows,
        subject=subject
    )


# --------------------------------------------------
# DOWNLOAD STUDY MATERIAL
# --------------------------------------------------

@app.route("/download/<path:filename>")
def download(filename):

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        material = con.execute("""
            SELECT id
            FROM materials
            WHERE filename = ?
        """, (filename,)).fetchone()

    if not material:
        return "File not found", 404

    return send_from_directory(
        UPLOAD_DIR,
        filename,
        as_attachment=True
    )


# --------------------------------------------------
# STUDY PLANNER
# --------------------------------------------------

@app.route("/planner", methods=["GET", "POST"])
def planner():

    if not login_required():
        return redirect(url_for("login"))

    today = date.today().isoformat()

    with db() as con:

        # Add a new study task
        if request.method == "POST":

            title = request.form.get("title", "").strip()
            target_date = request.form.get("target_date") or today

            if title:

                con.execute("""
                    INSERT INTO tasks
                    (student_id, title, target_date)
                    VALUES (?, ?, ?)
                """, (
                    session["user_id"],
                    title,
                    target_date
                ))

                flash("Study target added successfully.")

            else:
                flash("Please enter a study task.")

            return redirect(url_for("planner"))

        # Get the student's tasks
        tasks = con.execute("""
            SELECT *
            FROM tasks
            WHERE student_id = ?
            ORDER BY target_date, id
        """, (session["user_id"],)).fetchall()

        # Calculate total tasks
        total = len(tasks)

        # Calculate completed tasks
        completed = sum(
            1 for task in tasks if task["completed"]
        )

        # Calculate percentage progress
        progress = (
            round((completed * 100) / total)
            if total > 0 else 0
        )

        user = con.execute("""
            SELECT *
            FROM students
            WHERE id = ?
        """, (session["user_id"],)).fetchone()

    return render_template(
        "planner.html",
        tasks=tasks,
        today=today,
        total=total,
        completed=completed,
        progress=progress,
        user=user
    )


# --------------------------------------------------
# COMPLETE / UNCOMPLETE STUDY TASK
# --------------------------------------------------

@app.route("/planner/toggle/<int:task_id>", methods=["POST"])
def toggle_task(task_id):

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        task = con.execute("""
            SELECT *
            FROM tasks
            WHERE id = ? AND student_id = ?
        """, (
            task_id,
            session["user_id"]
        )).fetchone()

        if task:

            new_value = 0 if task["completed"] else 1

            con.execute("""
                UPDATE tasks
                SET completed = ?
                WHERE id = ? AND student_id = ?
            """, (
                new_value,
                task_id,
                session["user_id"]
            ))

            if new_value == 1:

                con.execute("""
                    UPDATE students
                    SET points = points + 10
                    WHERE id = ?
                """, (session["user_id"],))

                flash("Task completed! You earned 10 points.")

            else:

                con.execute("""
                    UPDATE students
                    SET points = MAX(0, points - 10)
                    WHERE id = ?
                """, (session["user_id"],))

                flash("Task marked as incomplete.")

        else:
            flash("Task not found.")

    return redirect(url_for("planner"))


# --------------------------------------------------
# AI STUDY HELPER
# --------------------------------------------------


# --------------------------------------------------
# GEMINI API CONFIGURATION
# --------------------------------------------------

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

GEMINI_MODELS = [
    os.environ.get("GEMINI_MODEL", "").strip(),
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]

GEMINI_MODELS = [m for m in GEMINI_MODELS if m]


_client = None


def ai_provider():
    """Return 'gemini', 'openai' or None, depending on which key is set."""

    if os.environ.get("GEMINI_API_KEY", "").strip():
        return "gemini"

    if os.environ.get("OPENAI_API_KEY", "").strip():
        return "openai"

    return None


def ask_gemini(system_prompt, user_prompt, want_json=False):
    """Call Google Gemini over plain HTTPS (no extra package needed)."""

    api_key = os.environ["GEMINI_API_KEY"].strip()

    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 1.0},
    }

    if want_json:
        body["generationConfig"]["responseMimeType"] = "application/json"

    last_error = None

    for model in dict.fromkeys(GEMINI_MODELS):

        request_obj = urllib.request.Request(
            GEMINI_URL.format(model=model),
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request_obj, timeout=40) as reply:
                data = json.loads(reply.read().decode("utf-8"))

            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()

            if text:
                return text

            last_error = RuntimeError("Gemini returned an empty reply")

        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "ignore")[:300]
            last_error = RuntimeError(f"Gemini {model} HTTP {error.code}: {detail}")

            # Bad key or quota: trying other models will not help.
            if error.code in (400, 401, 403, 429) and "model" not in detail.lower():
                break

        except Exception as error:
            last_error = error

    raise last_error or RuntimeError("Gemini request failed")


def ask_openai(system_prompt, user_prompt, want_json=False):
    """Optional fallback if only an OpenAI key is set."""

    global _client

    from openai import OpenAI

    if _client is None:
        _client = OpenAI(api_key=os.environ["OPENAI_API_KEY"].strip(), timeout=40)

    options = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip(),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    if want_json:
        options["response_format"] = {"type": "json_object"}

    response = _client.chat.completions.create(**options)

    return (response.choices[0].message.content or "").strip()


def ask_ai(system_prompt, user_prompt, want_json=False):
    """Send a prompt to whichever AI provider is configured."""

    provider = ai_provider()

    if provider == "gemini":
        return ask_gemini(system_prompt, user_prompt, want_json)

    if provider == "openai":
        return ask_openai(system_prompt, user_prompt, want_json)

    raise RuntimeError("No AI API key configured")


def clean_quiz(raw):
    """Validate the quiz JSON from the model. Returns a list of dicts."""

    raw = raw.strip()

    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw[4:] if raw.lower().startswith("json") else raw

    data = json.loads(raw)

    items = data.get("questions", []) if isinstance(data, dict) else data

    quiz = []

    for item in items:

        question = str(item.get("question", "")).strip()
        options = [str(o).strip() for o in item.get("options", [])]

        try:
            answer = int(item.get("answer"))
        except (TypeError, ValueError):
            continue

        if question and len(options) >= 2 and 0 <= answer < len(options):

            # Shuffle the options so the right answer is in a random slot.
            correct_text = options[answer]
            random.shuffle(options)

            quiz.append({
                "question": question,
                "options": options,
                "answer": options.index(correct_text),
                "explanation": str(item.get("explanation", "")).strip(),
            })

    if not quiz:
        raise ValueError("No usable questions returned")

    random.shuffle(quiz)

    return quiz[:15]


def fallback_quiz(topic):
    """Offline quiz used when the AI service is unavailable."""

    return [
        {
            "question": f"What is a good first step when studying {topic}?",
            "options": ["Set a clear goal", "Avoid taking breaks", "Skip the basics"],
            "answer": 0,
            "explanation": "A clear goal tells you what to focus on.",
        },
        {
            "question": "Which technique helps you remember information?",
            "options": ["Passive rereading only", "Active recall", "Studying while distracted"],
            "answer": 1,
            "explanation": "Testing yourself strengthens memory more than rereading.",
        },
        {
            "question": "What should you do after a practice quiz?",
            "options": ["Ignore mistakes", "Review incorrect answers", "Stop learning"],
            "answer": 1,
            "explanation": "Mistakes show exactly where to improve.",
        },
    ]


STUDY_SYSTEM_PROMPT = (
    "You are Study Sphere AI, a friendly study coach for students. "
    "Give clear, accurate, student-friendly explanations in short "
    "paragraphs or numbered steps, with a simple example when useful. "
    "Finish with one practical study suggestion. Keep it under 250 words."
)

QUIZ_SUBJECTS = [
    "Mathematics", "Physics", "Chemistry", "Biology",
    "Computer Science", "Python Programming", "Web Development",
    "Data Structures & Algorithms", "Databases & SQL",
    "Networking & Cybersecurity", "Artificial Intelligence & ML",
    "Economics", "Accounting & Finance", "History", "English & Literature",
]

QUIZ_LEVELS = ["Easy", "Medium", "Hard"]

QUIZ_SYSTEM_PROMPT = (
    "You write multiple-choice quizzes for students. Reply with JSON only, "
    "in this exact shape: "
    '{"questions":[{"question":"...","options":["A","B","C","D"],'
    '"answer":0,"explanation":"..."}]}. '
    "Every question needs exactly 4 options with exactly one correct option. "
    '"answer" is the zero-based index of the correct option. '
    "Questions must be factually correct, distinct from each other, and cover "
    "different sub-topics. Keep explanations to one sentence."
)


@app.route("/helper", methods=["GET", "POST"])
def helper():

    if not login_required():
        return redirect(url_for("login"))

    answer = None
    quiz = None
    topic = ""
    subject = ""
    level = "Medium"
    count = 5
    question = ""
    notice = None

    if request.method == "POST":

        action = request.form.get("action")

        if action == "quiz":

            subject = request.form.get("subject", "").strip()
            topic = request.form.get("topic", "").strip()[:200]
            level = request.form.get("level", "Medium")
            level = level if level in QUIZ_LEVELS else "Medium"

            try:
                count = max(3, min(10, int(request.form.get("count", 5))))
            except ValueError:
                count = 5

            # "Surprise me" or nothing chosen -> pick a random subject
            if subject == "random" or (not subject and not topic):
                subject = random.choice(QUIZ_SUBJECTS)

            label = f"{subject}: {topic}" if subject and topic else (topic or subject)

            # A random angle + seed makes every quiz different.
            angle = random.choice([
                "core definitions", "real-world applications",
                "common mistakes", "problem solving", "key concepts",
                "history and background", "tricky details",
            ])

            prompt = (
                f"Create {count} {level.lower()}-level multiple-choice "
                f"questions on: {label}. "
                f"Emphasise {angle}. Random seed: {random.randrange(10**6)}. "
                "Do not repeat the most obvious textbook questions."
            )

            try:
                raw = ask_ai(QUIZ_SYSTEM_PROMPT, prompt, want_json=True)
                quiz = clean_quiz(raw)[:count]

            except Exception as error:
                app.logger.warning("Quiz generation failed: %s", error)
                quiz = fallback_quiz(label)
                notice = (
                    "Live AI is unavailable right now, so here is a "
                    "general study quiz instead."
                )

            topic = label

        else:

            question = request.form.get("question", "").strip()[:2000]

            if not question:
                flash("Please type a question first.")
            else:
                try:
                    answer = ask_ai(STUDY_SYSTEM_PROMPT, question)

                except Exception as error:
                    app.logger.warning("AI answer failed: %s", error)
                    answer = (
                        "Live AI is unavailable right now. Study tip: break "
                        "the question into smaller parts, identify the key "
                        "concept, check your class notes, and test yourself "
                        "with an example."
                    )

    return render_template(
        "helper.html",
        answer=answer,
        quiz=quiz,
        topic=topic,
        subject=subject,
        level=level,
        count=count,
        question=question,
        notice=notice,
        subjects=QUIZ_SUBJECTS,
        levels=QUIZ_LEVELS,
        ai_ready=ai_provider() is not None
    )


# --------------------------------------------------
# REWARDS AND LEADERBOARD
# --------------------------------------------------

@app.route("/leaderboard")
def leaderboard():

    if not login_required():
        return redirect(url_for("login"))

    with db() as con:

        users = con.execute("""
            SELECT name, points, streak
            FROM students
            ORDER BY points DESC
            LIMIT 20
        """).fetchall()

        me = con.execute("""
            SELECT *
            FROM students
            WHERE id = ?
        """, (session["user_id"],)).fetchone()

    return render_template(
        "leaderboard.html",
        users=users,
        me=me
    )


# --------------------------------------------------
# FILE SIZE ERROR
# --------------------------------------------------

@app.errorhandler(413)
def file_too_large(error):

    flash("File is too large. Maximum upload size is 16 MB.")

    return redirect(url_for("materials"))


# --------------------------------------------------
# START FLASK APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
