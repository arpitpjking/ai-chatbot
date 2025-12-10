from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField
from wtforms.validators import DataRequired, Length, EqualTo, Email
from dotenv import load_dotenv
import os
import json
import openai
from datetime import datetime

# Load custom offline responses
with open("responses.json", "r") as f:
    custom_responses = json.load(f)

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "devkey")
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("DATABASE_URL", "sqlite:///chatapp.db")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

openai.api_key = os.getenv("OPENAI_API_KEY")


# --- MODELS ---
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    sender = db.Column(db.String(10), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# --- FORMS ---
class RegisterForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=150)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField("Confirm Password", validators=[DataRequired(), EqualTo("password")])
    submit = SubmitField("Sign Up")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=150)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Remember me")
    submit = SubmitField("Log In")


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --- ROUTES ---
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/chat")
@login_required
def chat():
    return render_template("chat.html")


@app.route("/history")
@login_required
def history():
    msgs = ChatMessage.query.filter_by(user_id=current_user.id).order_by(ChatMessage.timestamp.asc()).all()
    return render_template("history.html", messages=msgs)


@app.route("/admin")
@login_required
def admin():
    if not current_user.is_admin:
        flash("Access denied.", "danger")
        return redirect(url_for("home"))
    users = User.query.order_by(User.id.desc()).all()
    messages = ChatMessage.query.order_by(ChatMessage.timestamp.desc()).limit(200).all()
    return render_template("admin.html", users=users, messages=messages)


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash("Email already registered.", "warning")
            return redirect(url_for("register"))
        user = User(email=form.email.data.lower())
        user.set_password(form.password.data)
        if User.query.count() == 0:
            user.is_admin = True
        db.session.add(user)
        db.session.commit()
        flash("Registered. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash("Logged in successfully.", "success")
            return redirect(url_for("chat"))
        flash("Invalid credentials.", "danger")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for("home"))


# --- API CHAT (OpenAI) ---
@app.route("/api/send", methods=["POST"])
@login_required
def api_send():
    data = request.json or {}
    text = data.get("message", "").strip()

    # Save User message
    um = ChatMessage(user_id=current_user.id, sender="user", message=text)
    db.session.add(um)
    db.session.commit()

    # Try OpenAI
    try:
        resp = openai.ChatCompletion.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": text}]
        )
        bot_text = resp.choices[0].message["content"]
    except:
        bot_text = "Sorry, couldn't get a reply right now."

    # Save Bot message
    bm = ChatMessage(user_id=current_user.id, sender="bot", message=bot_text)
    db.session.add(bm)
    db.session.commit()

    return jsonify({"ok": True, "reply": bot_text})


# --- API: Chat History ---
@app.route("/api/history_data")
@login_required
def api_history_data():
    msgs = ChatMessage.query.filter_by(user_id=current_user.id).order_by(ChatMessage.timestamp.asc()).all()
    out = [{"sender": m.sender, "message": m.message, "timestamp": m.timestamp.isoformat()} for m in msgs]
    return jsonify({"ok": True, "messages": out})


# --- OFFLINE CUSTOM RESPONSE ROUTE ---
@app.route("/get", methods=["POST"])
def get_bot_response():
    data = request.get_json()
    user_msg = data.get("message", "").lower()

    # Check custom responses
    for key in custom_responses:
        if key in user_msg:
            return jsonify({"response": custom_responses[key]})

    return jsonify({"response": "Sorry, I don't know that yet, but I'm learning!"})


# --- MAIN EXECUTION ---
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
