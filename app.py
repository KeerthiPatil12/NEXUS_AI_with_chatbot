# app.py — complete NexusBoard application
import os
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, jsonify, send_from_directory
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user, UserMixin
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_socketio import SocketIO, join_room, leave_room, emit

# -------------------------
# Configuration
# -------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
DB_PATH = os.path.join(BASE_DIR, "nexus.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = "nexus_secret"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{DB_PATH}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

login_manager = LoginManager(app)
login_manager.login_view = "login"


# expose datetime to templates
@app.context_processor
def inject_globals():
    return dict(datetime=datetime)


# -------------------------
# Models
# -------------------------
board_collaborators = db.Table(
    "board_collaborators",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id")),
    db.Column("board_id", db.Integer, db.ForeignKey("board.id"))
)


class User(UserMixin, db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    photo = db.Column(db.String(200), default="default_avatar.png")
    date_created = db.Column(db.DateTime, default=datetime.utcnow)

    # relationship: boards created by this user
    boards = db.relationship("Board", backref="creator", lazy=True)


class Board(db.Model):
    __tablename__ = "board"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)

    # collaborators (many-to-many)
    collaborators = db.relationship("User", secondary=board_collaborators, backref="shared_boards")


class List(db.Model):
    __tablename__ = "list"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    position = db.Column(db.Integer, default=0)
    board_id = db.Column(db.Integer, db.ForeignKey("board.id"), nullable=False)
    cards = db.relationship("Card", backref="list", cascade="all, delete-orphan")


class Card(db.Model):
    __tablename__ = "card"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    position = db.Column(db.Integer, default=0)
    deadline = db.Column(db.DateTime)
    status = db.Column(db.String(20), default="pending")  # 'pending' or 'completed'
    list_id = db.Column(db.Integer, db.ForeignKey("list.id"), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    date_created = db.Column(db.DateTime, default=datetime.utcnow)


# -------------------------
# Login manager
# -------------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# -------------------------
# Static upload serving (optional)
# -------------------------
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


# -------------------------
# Auth routes
# -------------------------
@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password are required.", "warning")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already exists.", "danger")
            return redirect(url_for("register"))

        hashed = generate_password_hash(password)
        user = User(username=username, password=hashed)
        db.session.add(user)
        db.session.commit()
        flash("Registration successful. Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


# -------------------------
# Profile
# -------------------------
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        file = request.files.get("photo")
        if file and file.filename:
            filename = secure_filename(file.filename)
            dest = os.path.join(app.config["UPLOAD_FOLDER"], filename)
            file.save(dest)
            current_user.photo = filename
            db.session.commit()
            flash("Profile photo updated.", "success")
            return redirect(url_for("profile"))
        flash("No file selected.", "warning")
    return render_template("profile.html", user=current_user)


# -------------------------
# Dashboard & Boards
# -------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    # boards owned by user or where user is collaborator
    boards = Board.query.filter(
        (Board.creator_id == current_user.id) |
        (Board.collaborators.any(id=current_user.id))
    ).order_by(Board.date_created.desc()).all()
    return render_template("dashboard.html", boards=boards)


@app.route("/create_board", methods=["POST"])
@login_required
def create_board():
    name = request.form.get("board_name", "").strip()
    if not name:
        flash("Board name required.", "danger")
        return redirect(url_for("dashboard"))
    board = Board(name=name, creator_id=current_user.id)
    db.session.add(board)
    db.session.commit()
    flash("Board created.", "success")
    return redirect(url_for("dashboard"))


@app.route("/delete_board/<int:board_id>", methods=["POST"])
@login_required
def delete_board(board_id):
    board = Board.query.get_or_404(board_id)
    if board.creator_id != current_user.id:
        flash("Only creator can delete board.", "danger")
        return redirect(url_for("dashboard"))
    db.session.delete(board)
    db.session.commit()
    flash("Board deleted.", "info")
    return redirect(url_for("dashboard"))


@app.route("/update_board/<int:board_id>", methods=["POST"])
@login_required
def update_board(board_id):
    board = Board.query.get_or_404(board_id)
    if board.creator_id != current_user.id:
        flash("Only creator can update board.", "danger")
        return redirect(url_for("dashboard"))
    name = request.form.get("board_name", "").strip()
    if not name:
        flash("Board name required.", "danger")
        return redirect(url_for("dashboard"))
    board.name = name
    db.session.commit()
    flash("Board updated.", "success")
    return redirect(url_for("dashboard"))


# -------------------------
# View Board (lists + cards)
# -------------------------
@app.route("/board/<int:board_id>")
@login_required
def view_board(board_id):
    board = Board.query.get_or_404(board_id)
    # permission check: owner or collaborator
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))
    lists = List.query.filter_by(board_id=board.id).order_by(List.position).all()
    return render_template("board.html", board=board, lists=lists)


# -------------------------
# Collaborators
# -------------------------
@app.route("/add_collaborator/<int:board_id>", methods=["POST"])
@login_required
def add_collaborator(board_id):
    board = Board.query.get_or_404(board_id)
    if board.creator_id != current_user.id:
        flash("Only creator can add collaborators.", "danger")
        return redirect(url_for("view_board", board_id=board.id))

    username = request.form.get("username", "").strip()
    user = User.query.filter_by(username=username).first()
    if not user:
        flash("User not found.", "warning")
    elif user == current_user:
        flash("You cannot add yourself.", "info")
    elif user in board.collaborators:
        flash("User already a collaborator.", "info")
    else:
        board.collaborators.append(user)
        db.session.commit()
        flash(f"{username} added as collaborator.", "success")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/remove_collaborator/<int:board_id>/<int:user_id>", methods=["POST"])
@login_required
def remove_collaborator(board_id, user_id):
    board = Board.query.get_or_404(board_id)
    if board.creator_id != current_user.id:
        flash("Only creator can remove collaborators.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    user = User.query.get_or_404(user_id)
    if user in board.collaborators:
        board.collaborators.remove(user)
        db.session.commit()
        flash("Collaborator removed.", "info")
    return redirect(url_for("view_board", board_id=board.id))


# -------------------------
# Lists (CRUD)
# -------------------------
@app.route("/add_list/<int:board_id>", methods=["POST"])
@login_required
def add_list(board_id):
    board = Board.query.get_or_404(board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))

    name = request.form.get("list_name", "").strip()
    if not name:
        flash("List name required.", "warning")
        return redirect(url_for("view_board", board_id=board_id))

    pos = List.query.filter_by(board_id=board_id).count()
    lst = List(name=name, board_id=board_id, position=pos)
    db.session.add(lst)
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board_id}, room=f"board_{board_id}")
    return redirect(url_for("view_board", board_id=board_id))


@app.route("/delete_list/<int:list_id>", methods=["POST"])
@login_required
def delete_list(list_id):
    lst = List.query.get_or_404(list_id)
    board = Board.query.get(lst.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("view_board", board_id=lst.board_id))
    db.session.delete(lst)
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/update_list/<int:list_id>", methods=["POST"])
@login_required
def update_list(list_id):
    lst = List.query.get_or_404(list_id)
    board = Board.query.get(lst.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    name = request.form.get("list_name", "").strip()
    if not name:
        flash("List name required.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    lst.name = name
    db.session.commit()
    flash("List updated.", "success")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/update_card/<int:card_id>", methods=["POST"])
@login_required
def update_card(card_id):
    card = Card.query.get_or_404(card_id)
    board = Board.query.get(card.list.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    title = request.form.get("card_title", "").strip()
    desc = request.form.get("card_description", "")
    deadline_str = request.form.get("card_deadline", "")
    if not title:
        flash("Card title required.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    deadline = None
    if deadline_str:
        try:
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d")
        except ValueError:
            flash("Invalid deadline format. Use YYYY-MM-DD.", "warning")
    card.title = title
    card.description = desc
    card.deadline = deadline
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    socketio.emit("calendar_update", {"action": "update", "card_id": card.id}, room=f"board_{board.id}")
    flash("Card updated.", "success")
    return redirect(url_for("view_board", board_id=board.id))


# -------------------------
# Cards (CRUD + toggle + move)
# -------------------------
@app.route("/add_card/<int:list_id>", methods=["POST"])
@login_required
def add_card(list_id):
    lst = List.query.get_or_404(list_id)
    board = Board.query.get(lst.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard"))

    title = request.form.get("card_title", "").strip()
    desc = request.form.get("card_description", "")
    deadline_str = request.form.get("card_deadline", "")
    if not title:
        flash("Card title required.", "warning")
        return redirect(url_for("view_board", board_id=board.id))

    deadline = None
    if deadline_str:
        try:
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d")
        except ValueError:
            flash("Invalid deadline format. Use YYYY-MM-DD.", "warning")

    pos = Card.query.filter_by(list_id=list_id).count()
    card = Card(
        title=title,
        description=desc,
        list_id=list_id,
        position=pos,
        deadline=deadline,
        creator_id=current_user.id,
    )
    db.session.add(card)
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    socketio.emit("calendar_update", {"action": "add"}, room=f"board_{board.id}")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/delete_card/<int:card_id>", methods=["POST"])
@login_required
def delete_card(card_id):
    card = Card.query.get_or_404(card_id)
    board = Board.query.get(card.list.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    db.session.delete(card)
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    socketio.emit("calendar_update", {"action": "delete"}, room=f"board_{board.id}")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/toggle_card_status/<int:card_id>", methods=["POST"])
@login_required
def toggle_card_status(card_id):
    card = Card.query.get_or_404(card_id)
    board = Board.query.get(card.list.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        flash("Access denied.", "danger")
        return redirect(url_for("view_board", board_id=board.id))
    card.status = "completed" if card.status != "completed" else "pending"
    db.session.commit()
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    socketio.emit("calendar_update", {"action": "update", "card_id": card.id}, room=f"board_{board.id}")
    flash(f'Task "{card.title}" marked {card.status}.', "info")
    return redirect(url_for("view_board", board_id=board.id))


@app.route("/move_card", methods=["POST"])
@login_required
def move_card():
    data = request.get_json() or {}
    card_id = data.get("card_id")
    new_list_id = data.get("new_list_id")
    new_position = data.get("new_position", 0)

    card = Card.query.get_or_404(card_id)
    old_board_id = card.list.board_id
    new_list = List.query.get_or_404(new_list_id)
    board = Board.query.get(new_list.board_id)
    if board.creator_id != current_user.id and current_user not in board.collaborators:
        return jsonify({"success": False, "error": "access_denied"}), 403

    card.list_id = new_list_id
    card.position = new_position
    db.session.commit()
    socketio.emit("card_moved", {"card_id": card_id, "new_list_id": new_list_id}, room=f"board_{board.id}")
    socketio.emit("refresh_board", {"board_id": board.id}, room=f"board_{board.id}")
    return jsonify({"success": True})


# -------------------------
# Calendar endpoints
# -------------------------
@app.route("/calendar")
@login_required
def calendar_view():
    return render_template("calendar.html")


@app.route("/api/calendar_events")
@login_required
def api_calendar_events():
    cards = Card.query.filter(Card.deadline.isnot(None)).all()
    events = []
    for c in cards:
        # color by status: completed=green, pending=orange
        color = "#28a745" if c.status == "completed" else "#fd7e14"
        start = c.deadline.date().isoformat()
        events.append(
            {
                "id": c.id,
                "title": c.title,
                "start": start,
                "allDay": True,
                "color": color,
                "status": c.status,
                "url": url_for("view_board", board_id=c.list.board_id),
            }
        )
    return jsonify(events)


# -------------------------
# Simple local-rule Chatbot
# -------------------------
def local_rule_reply(msg: str) -> str:
    m = (msg or "").lower()
    if "hello" in m or "hi" in m:
        return "Hello! 👋 How can I help?"
    if "calendar" in m:
        return "Open the Calendar to view upcoming deadlines."
    if "board" in m:
        return "Boards group lists and cards for each project."
    if "help" in m:
        return "I can help with boards, lists, cards, and deadlines."
    return "Sorry — I don't know that yet. Try 'help'."


@app.route("/chatbot")
@login_required
def chatbot_page():
    return render_template("chatbot.html", user=current_user)


@app.route("/api/assistant", methods=["POST"])
@login_required
def api_assistant_local():
    data = request.get_json() or {}
    msg = data.get("message", "")
    return jsonify({"reply": local_rule_reply(msg)})


# -------------------------
# Socket.IO events
# -------------------------
@socketio.on("join_board")
def on_join(data):
    board_id = data.get("board_id")
    if board_id is not None:
        join_room(f"board_{board_id}")


@socketio.on("leave_board")
def on_leave(data):
    board_id = data.get("board_id")
    if board_id is not None:
        leave_room(f"board_{board_id}")


# -------------------------
# Run app (create DB if missing)
# -------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        print("✅ NexusBoard ready — DB and upload folder exist.")
    socketio.run(app, debug=True)
