
import os
import re
import calendar
from datetime import date, datetime, timedelta

from sqlalchemy import inspect

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash
)

from flask_sqlalchemy import SQLAlchemy

from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)

from werkzeug.security import (
    generate_password_hash, check_password_hash
)


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "STUDORA_SECRET_KEY",
    "studora-dev-secret-change-before-deployment"
)
database_url = os.environ.get("DATABASE_URL", "sqlite:///studora.db")

if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://", "postgresql+psycopg://", 1
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://", "postgresql+psycopg://", 1
    )

app.config["SQLALCHEMY_DATABASE_URI"] = database_url

if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://",
        "postgresql+psycopg://",
        1
    )
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1
    )

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# =========================
# DATABASE MODELS
# =========================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


class StudySession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    duration_seconds = db.Column(db.Integer, nullable=False)
    study_date = db.Column(db.String(10), nullable=False)
    source = db.Column(db.String(100), nullable=False, default="Other")


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=False, default="General")
    topic = db.Column(db.String(150), nullable=True)
    due_date = db.Column(db.String(10), nullable=True)
    priority = db.Column(db.String(20), nullable=False, default="Medium")
    completed = db.Column(db.Boolean, default=False, nullable=False)

    link_to_syllabus = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=False, default="General")
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.String(20), nullable=False)


class Timetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    day = db.Column(db.String(20), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    topic = db.Column(db.String(150), nullable=True)
    start_time = db.Column(db.String(10), nullable=False)
    end_time = db.Column(db.String(10), nullable=False)


class CalendarEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    event_date = db.Column(db.String(10), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.String(20), nullable=False)


class SyllabusSubject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    course = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(150), nullable=False)

    units = db.relationship(
        "SyllabusUnit",
        back_populates="subject",
        cascade="all, delete-orphan",
        lazy=True
    )


class SyllabusUnit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("syllabus_subject.id"),
        nullable=False
    )
    name = db.Column(db.String(150), nullable=False)

    subject = db.relationship(
        "SyllabusSubject",
        back_populates="units"
    )

    topics = db.relationship(
        "SyllabusTopic",
        back_populates="unit",
        cascade="all, delete-orphan",
        lazy=True
    )


class SyllabusTopic(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    unit_id = db.Column(
        db.Integer,
        db.ForeignKey("syllabus_unit.id"),
        nullable=False
    )
    name = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, default=False, nullable=False)

    unit = db.relationship(
        "SyllabusUnit",
        back_populates="topics"
    )


# =========================
# LOGIN LOADER
# =========================

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# =========================
# HOME
# =========================

@app.route("/")
def home():
    return render_template("index.html")


# =========================
# REGISTER
# =========================

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3 or len(username) > 30:
            flash("Username must be 3 to 30 characters.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        existing_user = User.query.filter_by(
            username=username
        ).first()

        if existing_user:
            flash("Username already exists. Try another.")
            return redirect(url_for("register"))

        new_user = User(
            username=username,
            password=generate_password_hash(password)
        )

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)

        return redirect(url_for("dashboard"))

    return render_template("register.html")


# =========================
# LOGIN
# =========================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("dashboard"))

        flash("Incorrect username or password.")

    return render_template("login.html")


# =========================
# DASHBOARD
# =========================

@app.route("/dashboard")
@login_required
def dashboard():

    return render_template(
        "dashboard.html",
        username=current_user.username
    )


# =========================
# STUDY TRACKER
# =========================

@app.route("/study")
@login_required
def study():

    selected_date = request.args.get(
        "date", date.today().isoformat()
    )

    try:
        date.fromisoformat(selected_date)
    except (ValueError, TypeError):
        selected_date = date.today().isoformat()

    sessions = StudySession.query.filter_by(
        user_id=current_user.id,
        study_date=selected_date
    ).order_by(StudySession.id.desc()).all()

    total_seconds = sum(
        session.duration_seconds for session in sessions
    )

    return render_template(
        "study.html",
        total_seconds=total_seconds,
        sessions=sessions,
        selected_date=selected_date
    )


@app.route("/save-study-session", methods=["POST"])
@login_required
def save_study_session():

    hours = request.form.get("hours", type=int)
    minutes = request.form.get("minutes", type=int)
    study_date = request.form.get("study_date", "")
    source = request.form.get("source", "Other").strip()

    try:
        date.fromisoformat(study_date)
    except (ValueError, TypeError):
        flash("Please select a valid date.")
        return redirect(url_for("study"))

    if hours is None or minutes is None:
        flash("Please enter hours and minutes.")
        return redirect(url_for("study", date=study_date))

    if hours < 0 or hours > 24 or minutes < 0 or minutes > 59:
        flash("Please enter valid study hours and minutes.")
        return redirect(url_for("study", date=study_date))

    duration = hours * 3600 + minutes * 60

    if duration < 1 or duration > 86400:
        flash("Please enter at least one minute.")
        return redirect(url_for("study", date=study_date))

    session = StudySession(
        user_id=current_user.id,
        duration_seconds=duration,
        study_date=study_date,
        source=(source or "Other")[:100]
    )

    db.session.add(session)
    db.session.commit()

    flash("Study time added successfully!")

    return redirect(url_for("study", date=study_date))


# =========================
# DAILY + WEEKLY LEADERBOARD
# =========================

@app.route("/leaderboard")
@login_required
def leaderboard():

    today = date.today()

    # DAILY RANKING
    results = (
        db.session.query(
            User.username,
            db.func.sum(
                StudySession.duration_seconds
            ).label("total_seconds")
        )
        .join(StudySession, User.id == StudySession.user_id)
        .filter(StudySession.study_date == today.isoformat())
        .group_by(User.id, User.username)
        .order_by(
            db.func.sum(
                StudySession.duration_seconds
            ).desc()
        )
        .all()
    )

    # CURRENT WEEK: MONDAY TO SUNDAY
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    week_dates = [
        week_start + timedelta(days=i)
        for i in range(7)
    ]

    week_date_strings = [
        item.isoformat() for item in week_dates
    ]

    week_labels = [
        item.strftime("%a") for item in week_dates
    ]

    # PERSONAL DAILY STUDY DATA
    personal_sessions = StudySession.query.filter(
        StudySession.user_id == current_user.id,
        StudySession.study_date >= week_start.isoformat(),
        StudySession.study_date <= week_end.isoformat()
    ).all()

    personal_daily_seconds = {
        day: 0 for day in week_date_strings
    }

    for session in personal_sessions:
        if session.study_date in personal_daily_seconds:
            personal_daily_seconds[session.study_date] += (
                session.duration_seconds
            )

    personal_daily_hours = [
        round(personal_daily_seconds[day] / 3600, 2)
        for day in week_date_strings
    ]

    personal_week_seconds = sum(personal_daily_seconds.values())

    # ALL USERS WEEKLY COMPARISON
    weekly_totals = (
        db.session.query(
            User.id,
            User.username,
            db.func.coalesce(
                db.func.sum(StudySession.duration_seconds),
                0
            ).label("total_seconds")
        )
        .outerjoin(
            StudySession,
            (User.id == StudySession.user_id)
            & (
                StudySession.study_date >= week_start.isoformat()
            )
            & (
                StudySession.study_date <= week_end.isoformat()
            )
        )
        .group_by(User.id, User.username)
        .order_by(
            db.func.coalesce(
                db.func.sum(StudySession.duration_seconds),
                0
            ).desc()
        )
        .all()
    )

    weekly_ranking = []

    for index, item in enumerate(weekly_totals, start=1):

        seconds = int(item.total_seconds or 0)

        weekly_ranking.append({
            "rank": index,
            "username": item.username,
            "total_seconds": seconds,
            "hours": round(seconds / 3600, 2)
        })

    max_weekly_hours = max(
        [item["hours"] for item in weekly_ranking],
        default=0
    )

    # Prevent zero division in graph
    if max_weekly_hours == 0:
        max_weekly_hours = 1

    return render_template(
        "leaderboard.html",
        results=results,
        today=today.isoformat(),
        week_start=week_start.strftime("%d %b %Y"),
        week_end=week_end.strftime("%d %b %Y"),
        week_labels=week_labels,
        personal_daily_hours=personal_daily_hours,
        personal_week_seconds=personal_week_seconds,
        weekly_ranking=weekly_ranking,
        max_weekly_hours=max_weekly_hours
    )


# =========================
# MY TASKS
# =========================

@app.route("/tasks")
@login_required
def tasks():

    user_tasks = Task.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Task.completed.asc(),
        Task.id.desc()
    ).all()

    syllabus_topics = db.session.query(
        SyllabusTopic, SyllabusUnit, SyllabusSubject
    ).join(
        SyllabusUnit,
        SyllabusTopic.unit_id == SyllabusUnit.id
    ).join(
        SyllabusSubject,
        SyllabusUnit.subject_id == SyllabusSubject.id
    ).filter(
        SyllabusSubject.user_id == current_user.id
    ).all()

    return render_template(
        "tasks.html",
        tasks=user_tasks,
        syllabus_topics=syllabus_topics
    )


@app.route("/add-task", methods=["POST"])
@login_required
def add_task():

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "General").strip()
    topic = request.form.get("topic", "").strip()
    due_date = request.form.get("due_date", "")
    priority = request.form.get("priority", "Medium")

    link_to_syllabus = (
        request.form.get("link_to_syllabus") == "yes"
    )

    if not title or len(title) > 200:
        flash("Please enter a valid task title.")
        return redirect(url_for("tasks"))

    if len(subject) > 100 or len(topic) > 150:
        flash("Subject or topic is too long.")
        return redirect(url_for("tasks"))

    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            flash("Please select a valid due date.")
            return redirect(url_for("tasks"))

    if priority not in ["Low", "Medium", "High"]:
        priority = "Medium"

    new_task = Task(
        user_id=current_user.id,
        title=title,
        subject=subject or "General",
        topic=topic,
        due_date=due_date or None,
        priority=priority,
        link_to_syllabus=link_to_syllabus
    )

    db.session.add(new_task)
    db.session.commit()

    flash("Task added successfully!")

    return redirect(url_for("tasks"))


@app.route("/toggle-task/<int:task_id>", methods=["POST"])
@login_required
def toggle_task(task_id):

    task = Task.query.filter_by(
        id=task_id,
        user_id=current_user.id
    ).first_or_404()

    task.completed = not task.completed

    if task.link_to_syllabus:

        syllabus_data = db.session.query(
            SyllabusTopic, SyllabusUnit
        ).join(
            SyllabusUnit,
            SyllabusTopic.unit_id == SyllabusUnit.id
        ).join(
            SyllabusSubject,
            SyllabusUnit.subject_id == SyllabusSubject.id
        ).filter(
            SyllabusSubject.user_id == current_user.id
        ).all()

        def find_matching_topics(search_text):

            matches = []

            for syllabus_topic, syllabus_unit in syllabus_data:

                topic_name = syllabus_topic.name.lower().strip()
                unit_name = syllabus_unit.name.lower().strip()

                if topic_name and topic_name in search_text:
                    matches.append(syllabus_topic)

                elif unit_name and unit_name in search_text:
                    matches.extend([
                        item[0] for item in syllabus_data
                        if item[1].id == syllabus_unit.id
                    ])

            return matches

        task_text = " ".join([
            task.title or "",
            task.subject or "",
            task.topic or ""
        ]).lower().strip()

        matched_topics = find_matching_topics(task_text)

        for matched_topic in matched_topics:

            if task.completed:
                matched_topic.completed = True

            else:

                other_tasks = Task.query.filter(
                    Task.user_id == current_user.id,
                    Task.link_to_syllabus == True,
                    Task.completed == True,
                    Task.id != task.id
                ).all()

                still_completed = False

                for other_task in other_tasks:

                    other_text = " ".join([
                        other_task.title or "",
                        other_task.subject or "",
                        other_task.topic or ""
                    ]).lower().strip()

                    other_matches = find_matching_topics(other_text)

                    if any(
                        item.id == matched_topic.id
                        for item in other_matches
                    ):
                        still_completed = True
                        break

                if not still_completed:
                    matched_topic.completed = False

    db.session.commit()

    return redirect(url_for("tasks"))


@app.route("/delete-task/<int:task_id>", methods=["POST"])
@login_required
def delete_task(task_id):

    task = Task.query.filter_by(
        id=task_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(task)
    db.session.commit()

    flash("Task deleted successfully!")

    return redirect(url_for("tasks"))


# =========================
# NOTES
# =========================

@app.route("/notes")
@login_required
def notes():

    user_notes = Note.query.filter_by(
        user_id=current_user.id
    ).order_by(Note.id.desc()).all()

    return render_template("notes.html", notes=user_notes)


@app.route("/add-note", methods=["POST"])
@login_required
def add_note():

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "General").strip()
    content = request.form.get("content", "").strip()

    if not title or not content:
        flash("Please enter note title and content.")
        return redirect(url_for("notes"))

    if len(title) > 200 or len(subject) > 100:
        flash("Title or subject is too long.")
        return redirect(url_for("notes"))

    new_note = Note(
        user_id=current_user.id,
        title=title,
        subject=subject or "General",
        content=content,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M")
    )

    db.session.add(new_note)
    db.session.commit()

    flash("Note saved successfully!")

    return redirect(url_for("notes"))


@app.route("/delete-note/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):

    note = Note.query.filter_by(
        id=note_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(note)
    db.session.commit()

    flash("Note deleted successfully!")

    return redirect(url_for("notes"))


@app.route("/edit-note/<int:note_id>", methods=["POST"])
@login_required
def edit_note(note_id):

    note = Note.query.filter_by(
        id=note_id,
        user_id=current_user.id
    ).first_or_404()

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "General").strip()
    content = request.form.get("content", "").strip()

    if not title or not content:
        flash("Title and content are required.")
        return redirect(url_for("notes"))

    if len(title) > 200 or len(subject) > 100:
        flash("Title or subject is too long.")
        return redirect(url_for("notes"))

    note.title = title
    note.subject = subject or "General"
    note.content = content

    db.session.commit()

    flash("Note updated successfully!")

    return redirect(url_for("notes"))


# =========================
# TIMETABLE
# =========================

@app.route("/timetable")
@login_required
def timetable():

    entries = Timetable.query.filter_by(
        user_id=current_user.id
    ).all()

    days = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]

    entries = sorted(
        entries,
        key=lambda item: (
            days.index(item.day) if item.day in days else 7,
            item.start_time
        )
    )

    return render_template(
        "timetable.html",
        entries=entries,
        days=days
    )


@app.route("/add-timetable", methods=["POST"])
@login_required
def add_timetable():

    day = request.form.get("day", "")
    subject = request.form.get("subject", "").strip()
    topic = request.form.get("topic", "").strip()
    start_time = request.form.get("start_time", "")
    end_time = request.form.get("end_time", "")

    days = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]

    if day not in days or not subject:
        flash("Please enter valid timetable details.")
        return redirect(url_for("timetable"))

    try:
        start = datetime.strptime(start_time, "%H:%M")
        end = datetime.strptime(end_time, "%H:%M")
    except ValueError:
        flash("Please enter valid start and end times.")
        return redirect(url_for("timetable"))

    if end <= start:
        flash("End time must be after start time.")
        return redirect(url_for("timetable"))

    if len(subject) > 100 or len(topic) > 150:
        flash("Subject or topic is too long.")
        return redirect(url_for("timetable"))

    entry = Timetable(
        user_id=current_user.id,
        day=day,
        subject=subject,
        topic=topic,
        start_time=start_time,
        end_time=end_time
    )

    db.session.add(entry)
    db.session.commit()

    flash("Timetable entry added successfully!")

    return redirect(url_for("timetable"))


@app.route("/delete-timetable/<int:entry_id>", methods=["POST"])
@login_required
def delete_timetable(entry_id):

    entry = Timetable.query.filter_by(
        id=entry_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(entry)
    db.session.commit()

    flash("Timetable entry deleted successfully!")

    return redirect(url_for("timetable"))


# =========================
# MY CALENDAR
# =========================

@app.route("/calendar")
@login_required
def calendar_page():

    today = date.today()

    year = request.args.get("year", today.year, type=int)
    month = request.args.get("month", today.month, type=int)

    if year < 1900 or year > 2100 or month < 1 or month > 12:
        year = today.year
        month = today.month

    first_day = date(year, month, 1)
    selected_date = request.args.get(
        "selected",
        today.isoformat()
    )

    try:
        date.fromisoformat(selected_date)
    except (ValueError, TypeError):
        selected_date = today.isoformat()

    # Previous month
    if month == 1:
        prev_month = 12
        prev_year = year - 1
    else:
        prev_month = month - 1
        prev_year = year

    # Next month
    if month == 12:
        next_month = 1
        next_year = year + 1
    else:
        next_month = month + 1
        next_year = year

    weeks = calendar.Calendar(
        firstweekday=0
    ).monthdayscalendar(year, month)

    month_tasks = Task.query.filter(
        Task.user_id == current_user.id,
        Task.due_date >= first_day.isoformat(),
        Task.due_date <= date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    ).all()

    month_events = CalendarEvent.query.filter(
        CalendarEvent.user_id == current_user.id,
        CalendarEvent.event_date >= first_day.isoformat(),
        CalendarEvent.event_date <= date(year, month, calendar.monthrange(year, month)[1]).isoformat()
    ).all()

    tasks_by_day = {}
    events_by_day = {}

    for task in month_tasks:
        day_number = int(task.due_date[8:10])
        tasks_by_day.setdefault(day_number, []).append(task)

    for event in month_events:
        day_number = int(event.event_date[8:10])
        events_by_day.setdefault(day_number, []).append(event)

    selected_tasks = Task.query.filter_by(
        user_id=current_user.id,
        due_date=selected_date
    ).order_by(Task.completed.asc()).all()

    selected_events = CalendarEvent.query.filter_by(
        user_id=current_user.id,
        event_date=selected_date
    ).order_by(CalendarEvent.id.desc()).all()

    return render_template(
        "calendar.html",
        year=year,
        month=month,
        month_name=calendar.month_name[month],
        weeks=weeks,
        today=today.isoformat(),
        selected_date=selected_date,
        prev_month=prev_month,
        prev_year=prev_year,
        next_month=next_month,
        next_year=next_year,
        tasks_by_day=tasks_by_day,
        events_by_day=events_by_day,
        selected_tasks=selected_tasks,
        selected_events=selected_events
    )


@app.route("/add-calendar-event", methods=["POST"])
@login_required
def add_calendar_event():

    title = request.form.get("title", "").strip()
    event_date = request.form.get("event_date", "")
    description = request.form.get("description", "").strip()

    try:
        date.fromisoformat(event_date)
    except (ValueError, TypeError):
        flash("Please select a valid event date.")
        return redirect(url_for("calendar_page"))

    if not title or len(title) > 200:
        flash("Please enter a valid event title.")
        return redirect(url_for(
            "calendar_page",
            selected=event_date
        ))

    if len(description) > 2000:
        flash("Description is too long.")
        return redirect(url_for(
            "calendar_page",
            selected=event_date
        ))

    event = CalendarEvent(
        user_id=current_user.id,
        title=title,
        event_date=event_date,
        description=description,
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M")
    )

    db.session.add(event)
    db.session.commit()

    flash("Calendar event added successfully!")

    return redirect(url_for(
        "calendar_page",
        year=int(event_date[:4]),
        month=int(event_date[5:7]),
        selected=event_date
    ))


@app.route("/delete-calendar-event/<int:event_id>", methods=["POST"])
@login_required
def delete_calendar_event(event_id):

    event = CalendarEvent.query.filter_by(
        id=event_id,
        user_id=current_user.id
    ).first_or_404()

    event_date = event.event_date

    db.session.delete(event)
    db.session.commit()

    flash("Calendar event deleted successfully!")

    return redirect(url_for(
        "calendar_page",
        year=int(event_date[:4]),
        month=int(event_date[5:7]),
        selected=event_date
    ))


# =========================
# SYLLABUS
# =========================

@app.route("/syllabus")
@login_required
def syllabus():

    subjects = SyllabusSubject.query.filter_by(
        user_id=current_user.id
    ).order_by(SyllabusSubject.id.desc()).all()

    return render_template(
        "syllabus.html",
        subjects=subjects
    )


@app.route("/add-syllabus-subject", methods=["POST"])
@login_required
def add_syllabus_subject():

    course = request.form.get("course", "").strip()
    name = request.form.get("name", "").strip()

    if not course or not name:
        flash("Please enter course and subject name.")
        return redirect(url_for("syllabus"))

    if len(course) > 100 or len(name) > 150:
        flash("Course or subject name is too long.")
        return redirect(url_for("syllabus"))

    new_subject = SyllabusSubject(
        user_id=current_user.id,
        course=course,
        name=name
    )

    db.session.add(new_subject)
    db.session.commit()

    flash("Subject added successfully!")

    return redirect(url_for("syllabus"))


@app.route("/add-syllabus-unit", methods=["POST"])
@login_required
def add_syllabus_unit():

    subject_id = request.form.get("subject_id", type=int)
    name = request.form.get("name", "").strip()

    subject = SyllabusSubject.query.filter_by(
        id=subject_id,
        user_id=current_user.id
    ).first()

    if not subject or not name or len(name) > 150:
        flash("Please enter a valid unit name.")
        return redirect(url_for("syllabus"))

    new_unit = SyllabusUnit(
        subject_id=subject.id,
        name=name
    )

    db.session.add(new_unit)
    db.session.commit()

    flash("Unit added successfully!")

    return redirect(url_for("syllabus"))


@app.route("/add-syllabus-topic", methods=["POST"])
@login_required
def add_syllabus_topic():

    unit_id = request.form.get("unit_id", type=int)
    name = request.form.get("name", "").strip()

    unit = SyllabusUnit.query.join(
        SyllabusSubject,
        SyllabusUnit.subject_id == SyllabusSubject.id
    ).filter(
        SyllabusUnit.id == unit_id,
        SyllabusSubject.user_id == current_user.id
    ).first()

    if not unit or not name or len(name) > 200:
        flash("Please enter a valid topic name.")
        return redirect(url_for("syllabus"))

    new_topic = SyllabusTopic(
        unit_id=unit.id,
        name=name
    )

    db.session.add(new_topic)
    db.session.commit()

    flash("Topic added successfully!")

    return redirect(url_for("syllabus"))


@app.route("/add-bulk-syllabus", methods=["POST"])
@login_required
def add_bulk_syllabus():

    subject_id = request.form.get("subject_id", type=int)
    syllabus_text = request.form.get("syllabus_text", "").strip()

    subject = SyllabusSubject.query.filter_by(
        id=subject_id,
        user_id=current_user.id
    ).first()

    if not subject:
        flash("Please select a valid subject.")
        return redirect(url_for("syllabus"))

    if not syllabus_text:
        flash("Please paste your syllabus.")
        return redirect(url_for("syllabus"))

    heading_pattern = re.compile(
        r"^\s*UNIT\s*[-–:]?\s*([A-Z0-9IVXLCDM]+)\s*$",
        re.IGNORECASE | re.MULTILINE
    )

    headings = list(heading_pattern.finditer(syllabus_text))

    if not headings:
        flash("Please include headings like UNIT-I and UNIT-II.")
        return redirect(url_for("syllabus"))

    added_units = 0
    added_topics = 0

    for index, heading in enumerate(headings):

        unit_name = "UNIT-" + heading.group(1).upper()

        content_start = heading.end()

        if index + 1 < len(headings):
            content_end = headings[index + 1].start()
        else:
            content_end = len(syllabus_text)

        unit_content = syllabus_text[content_start:content_end]

        raw_topics = re.split(r"[,;\n]+", unit_content)

        cleaned_topics = []

        for raw_topic in raw_topics:

            topic_name = raw_topic.strip()

            topic_name = re.sub(
                r"^[\s•*\-]+", "", topic_name
            )

            topic_name = re.sub(
                r"^\d+[\.)]\s*", "", topic_name
            )

            topic_name = topic_name.strip(" .\t\r")

            if topic_name and len(topic_name) <= 200:
                cleaned_topics.append(topic_name)

        if not cleaned_topics:
            continue

        new_unit = SyllabusUnit(
            subject_id=subject.id,
            name=unit_name
        )

        db.session.add(new_unit)
        db.session.flush()

        for topic_name in cleaned_topics:

            db.session.add(
                SyllabusTopic(
                    unit_id=new_unit.id,
                    name=topic_name
                )
            )

            added_topics += 1

        added_units += 1

    if added_units == 0:
        db.session.rollback()
        flash("No valid units or topics found.")
        return redirect(url_for("syllabus"))

    db.session.commit()

    flash(
        f"{added_units} units and {added_topics} topics added successfully!"
    )

    return redirect(url_for("syllabus"))


@app.route("/toggle-syllabus-topic/<int:topic_id>", methods=["POST"])
@login_required
def toggle_syllabus_topic(topic_id):

    topic = SyllabusTopic.query.join(
        SyllabusUnit,
        SyllabusTopic.unit_id == SyllabusUnit.id
    ).join(
        SyllabusSubject,
        SyllabusUnit.subject_id == SyllabusSubject.id
    ).filter(
        SyllabusTopic.id == topic_id,
        SyllabusSubject.user_id == current_user.id
    ).first_or_404()

    topic.completed = not topic.completed

    db.session.commit()

    flash("Syllabus topic progress updated!")

    return redirect(url_for("syllabus"))


# =========================
# LOGOUT
# =========================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    return redirect(url_for("home"))


# =========================
# DATABASE SETUP / MIGRATION
# =========================

with app.app_context():

    db.create_all()

    inspector = inspect(db.engine)

    # STUDY SESSION SOURCE COLUMN
    columns = [
        column["name"]
        for column in inspector.get_columns("study_session")
    ]

    if "source" not in columns:

        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE study_session "
                "ADD COLUMN source VARCHAR(100) NOT NULL DEFAULT 'Other'"
            )

        print("Study Session table updated!")

    # OLD TASK COLUMN - KEEP EXISTING DATABASE COMPATIBILITY
    task_columns = [
        column["name"]
        for column in inspect(db.engine).get_columns("task")
    ]

    if "syllabus_topic_id" not in task_columns:

        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE task "
                "ADD COLUMN syllabus_topic_id INTEGER "
                "REFERENCES syllabus_topic(id)"
            )

        print("Old Task table updated!")

    # SYLLABUS LINK COLUMN
    task_columns = [
        column["name"]
        for column in inspect(db.engine).get_columns("task")
    ]

    if "link_to_syllabus" not in task_columns:

        with db.engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE task "
                "ADD COLUMN link_to_syllabus BOOLEAN "
                "NOT NULL DEFAULT 0"
            )

        print("Syllabus linking column added!")

    print("STUDORA database is ready!")


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
