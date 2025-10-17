from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Event, Team, Announcement, Notification
from datetime import datetime
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.secret_key = "replace_this_with_a_real_secret"  # Change for production

# Database setup
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'scheduler.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

# ----------------- Initialize DB & Default Admin -----------------
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        admin = User(
            username="admin",
            email="admin@gmail.com",
            password=generate_password_hash("admin"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()

# ----------------- Helper Functions -----------------
def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return User.query.get(uid)

# ----------------- Public Pages -----------------
@app.route("/")
def index():
    return render_template("index.html")

# ----------------- Authentication -----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))
        if User.query.filter((User.username==username)|(User.email==email)).first():
            flash("Username or email already exists.", "danger")
            return redirect(url_for("register"))
        new = User(username=username, email=email, password=generate_password_hash(password), role="user")
        db.session.add(new)
        db.session.commit()
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            session["username"] = user.username
            flash(f"Welcome, {user.username}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("index"))

# ----------------- Dashboard -----------------
@app.route("/dashboard")
@login_required
def dashboard():
    events = Event.query.order_by(Event.date.desc()).limit(6).all()
    teams = Team.query.order_by(Team.date.desc()).limit(6).all()
    announcements = Announcement.query.order_by(Announcement.date.desc()).limit(5).all()
    notifications = Notification.query.order_by(Notification.date.desc()).limit(5).all()
    return render_template(
        "dashboard.html",
        user=current_user(),
        events=events,
        teams=teams,
        announcements=announcements,
        notifications=notifications
    )

# ----------------- EVENTS CRUD -----------------
@app.route("/events")
@login_required
def events_page():
    events = Event.query.order_by(Event.date.desc()).all()
    return render_template("events.html", events=events)

@app.route("/events/add", methods=["POST"])
@login_required
def events_add():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    date_str = request.form.get("date", "").strip()
    if not title:
        flash("Title required.", "danger")
        return redirect(url_for("events_page"))
    try:
        date = datetime.fromisoformat(date_str) if date_str else datetime.utcnow()
    except Exception:
        date = datetime.utcnow()
    e = Event(title=title, description=description, date=date, owner_id=session["user_id"])
    db.session.add(e)
    db.session.commit()
    flash("Event added.", "success")
    return redirect(url_for("events_page"))

@app.route("/events/edit/<int:eid>", methods=["GET", "POST"])
@login_required
def events_edit(eid):
    e = Event.query.get_or_404(eid)
    if request.method == "POST":
        e.title = request.form.get("title", e.title)
        e.description = request.form.get("description", e.description)
        date_str = request.form.get("date", "")
        try:
            e.date = datetime.fromisoformat(date_str) if date_str else e.date
        except Exception:
            pass
        db.session.commit()
        flash("Event updated.", "success")
        return redirect(url_for("events_page"))
    return render_template("event_edit.html", event=e)

@app.route("/events/delete/<int:eid>")
@login_required
def events_delete(eid):
    Event.query.filter_by(id=eid).delete()
    db.session.commit()
    flash("Event deleted.", "info")
    return redirect(url_for("events_page"))

# ----------------- TEAMS CRUD -----------------
@app.route("/teams")
@login_required
def teams_page():
    teams = Team.query.order_by(Team.date.desc()).all()
    return render_template("teams.html", teams=teams)

@app.route("/teams/add", methods=["POST"])
@login_required
def teams_add():
    name = request.form.get("name", "").strip()
    members = request.form.get("members", "").strip()
    if not name:
        flash("Team name required.", "danger")
        return redirect(url_for("teams_page"))
    t = Team(name=name, members=members, created_by=session.get("username"))
    db.session.add(t)
    db.session.commit()
    flash("Team created.", "success")
    return redirect(url_for("teams_page"))

@app.route("/teams/delete/<int:tid>")
@login_required
def teams_delete(tid):
    Team.query.filter_by(id=tid).delete()
    db.session.commit()
    flash("Team deleted.", "info")
    return redirect(url_for("teams_page"))

# ----------------- ANNOUNCEMENTS CRUD -----------------
@app.route("/announcements")
@login_required
def announcements_page():
    anns = Announcement.query.order_by(Announcement.date.desc()).all()
    return render_template("announcements.html", announcements=anns)

@app.route("/announcements/add", methods=["POST"])
@login_required
def announcements_add():
    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()
    if not title or not message:
        flash("Title and message required.", "danger")
        return redirect(url_for("announcements_page"))
    a = Announcement(title=title, message=message, posted_by=session.get("username"))
    db.session.add(a)
    db.session.commit()
    flash("Announcement posted.", "success")
    return redirect(url_for("announcements_page"))

@app.route("/announcements/delete/<int:aid>")
@login_required
def announcements_delete(aid):
    Announcement.query.filter_by(id=aid).delete()
    db.session.commit()
    flash("Announcement deleted.", "info")
    return redirect(url_for("announcements_page"))

# ----------------- NOTIFICATIONS CRUD -----------------
@app.route("/notifications")
@login_required
def notifications_page():
    notes = Notification.query.order_by(Notification.date.desc()).all()
    return render_template("notifications.html", notifications=notes)

@app.route("/notifications/add", methods=["POST"])
@login_required
def notifications_add():
    msg = request.form.get("message", "").strip()
    if not msg:
        flash("Message required.", "danger")
        return redirect(url_for("notifications_page"))
    n = Notification(message=msg, sent_by=session.get("username"))
    db.session.add(n)
    db.session.commit()
    flash("Notification created.", "success")
    return redirect(url_for("notifications_page"))

@app.route("/notifications/delete/<int:nid>")
@login_required
def notifications_delete(nid):
    Notification.query.filter_by(id=nid).delete()
    db.session.commit()
    flash("Notification removed.", "info")
    return redirect(url_for("notifications_page"))

# ----------------- PROFILE -----------------
@app.route("/profile")
@login_required
def profile_page():
    user = current_user()
    return render_template("profile.html", user=user)

# ----------------- Run -----------------
if __name__ == "__main__":
    app.run(debug=True)
