# Quiz.py
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# ----- App Initialization -----
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quizmaker.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ----- Models -----
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    quizzes = db.relationship('Quiz', backref='creator', lazy=True)
    attempts = db.relationship('QuizAttempt', backref='user', lazy=True)

class Quiz(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_published = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    questions = db.relationship('Question', backref='quiz', lazy=True, cascade="all, delete-orphan")

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    order = db.Column(db.Integer, nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    choices = db.relationship('Choice', backref='question', lazy=True, cascade="all, delete-orphan")

class Choice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(200), nullable=False)
    is_correct = db.Column(db.Boolean, default=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)

class QuizAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    score = db.Column(db.Integer)
    total = db.Column(db.Integer)
    taken_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)

class QuizAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey('quiz_attempt.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    choice_id = db.Column(db.Integer, db.ForeignKey('choice.id'), nullable=False)

    attempt = db.relationship('QuizAttempt', backref=db.backref('answers', lazy=True))


from functools import wraps

# Admin decorator
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated

# ----- Login Manager -----
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----- Routes -----
@app.route('/')
def index():
    quizzes = Quiz.query.filter_by(is_published=True).all()
    return render_template('index.html', quizzes=quizzes)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'], method='pbkdf2:sha256', salt_length=16)
        is_admin = request.form.get('is_admin') == 'on'
        user = User(username=username, email=email, password=password, is_admin=is_admin)
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return "Username already exists"
        db.session.add(user)
        db.session.commit()
        flash("Account created! Please login.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            flash("Logged in successfully!", "success")
            return redirect(url_for('index'))
        flash("Invalid credentials.", "danger")
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out.", "info")
    return redirect(url_for('index'))

@app.route("/dashboard")
@login_required
def dashboard():
    # Assuming you have a Quiz model and SQLAlchemy session
    quizzes = Quiz.query.filter_by(user_id=current_user.id).all()
    return render_template("dashboard.html", quizzes=quizzes)

@app.route("/admin")
@login_required
def admin_dashboard():
    quizzes = Quiz.query.all()
    return render_template("admin_dashboard.html", quizzes=quizzes)

@app.route("/manage_users")
@admin_required
def manage_users():
    users = User.query.all()
    return render_template("manage_users.html", users=users)

# Promote a user to admin
@app.route("/admin/users/<int:user_id>/promote", methods=["POST"])
@login_required
@admin_required
def promote_user(user_id):
    user = User.query.get_or_404(user_id)
    if not user.is_admin:
        user.is_admin = True
        db.session.commit()
        flash(f"{user.username} has been promoted to admin.", "success")
    return redirect(url_for("manage_users"))


# Demote a user from admin
@app.route("/admin/users/<int:user_id>/demote", methods=["POST"])
@login_required
@admin_required
def demote_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.is_admin:
        user.is_admin = False
        db.session.commit()
        flash(f"{user.username} has been demoted.", "warning")
    return redirect(url_for("manage_users"))


# Delete a user
@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot delete yourself!", "danger")
    else:
        db.session.delete(user)
        db.session.commit()
        flash(f"{user.username} has been deleted.", "danger")
    return redirect(url_for("manage_users"))


# ----- Quiz CRUD ----- 


# Create a new quiz
@app.route("/quiz/create", methods=["GET", "POST"])
@login_required
def create_quiz():

    if request.method == "POST":

        title = request.form.get("title")
        description = request.form.get("description")

        # safety check
        if not title:
            flash("Title is required.", "danger")
            return redirect(url_for("create_quiz"))

        quiz = Quiz(
            title=title,
            description=description,
            user_id=current_user.id
        )

        db.session.add(quiz)
        db.session.commit()

        flash("Quiz created!", "success")
        return redirect(url_for("dashboard"))

    return render_template("quiz_new.html", quiz=None)

# Edit a quiz
@app.route("/quiz/<int:quiz_id>/edit", methods=["GET", "POST"])
@login_required
def edit_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.creator != current_user and not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        quiz.title = request.form["title"]
        quiz.description = request.form["description"]
        db.session.commit()
        flash("Quiz updated!", "success")
        return redirect(url_for("dashboard"))
    return render_template("quiz_edit.html", quiz=quiz)

# Delete a quiz
@app.route("/quiz/<int:quiz_id>/delete", methods=["POST"])
@login_required
def delete_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.creator != current_user and not current_user.is_admin:
        abort(403)
    db.session.delete(quiz)
    db.session.commit()
    flash("Quiz deleted.", "info")
    return redirect(url_for("dashboard"))

# Publish/Unpublish quiz
@app.route("/quiz/<int:quiz_id>/publish", methods=["POST"])
@login_required
def toggle_publish(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.creator != current_user and not current_user.is_admin:
        abort(403)
    quiz.is_published = not quiz.is_published
    db.session.commit()
    flash("Quiz publication status changed.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/duplicate_quiz/<int:quiz_id>")
@admin_required
def duplicate_quiz(quiz_id):
    old_quiz = Quiz.query.get_or_404(quiz_id)

    new_quiz = Quiz(
        title=old_quiz.title + " Copy",
        is_published=False
    )

    db.session.add(new_quiz)
    db.session.commit()

    return redirect(url_for("admin_dashboard"))

# ----- Question CRUD -----

# List questions
@app.route("/quiz/<int:quiz_id>/questions")
@login_required
def quiz_questions(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.creator != current_user and not current_user.is_admin:
        abort(403)
    return render_template("quiz_questions.html", quiz=quiz)

# Add a question
@app.route("/quiz/<int:quiz_id>/question/new", methods=["GET", "POST"])
@login_required
def add_question(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    if quiz.creator != current_user and not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        text = request.form["text"]
        correct_index = int(request.form["correct_choice"]) - 1
        question = Question(text=text, order=len(quiz.questions)+1, quiz_id=quiz.id)
        db.session.add(question)
        db.session.flush()  # To get question.id before adding choices
        # Add choices
        for i in range(1, 5):
            is_correct = (i-1 == correct_index)
            choice_text = request.form[f"choice_{i}"]
            choice = Choice(text=choice_text, is_correct=is_correct, question_id=question.id)
            db.session.add(choice)
        db.session.commit()
        flash("Question added!", "success")
        return redirect(url_for("quiz_questions", quiz_id=quiz.id))
    return render_template("quiz_form.html", question=None, quiz=quiz)

@app.route("/question/<int:question_id>/delete", methods=["POST"])
@login_required
def delete_question(question_id):
    question = Question.query.get_or_404(question_id)

    # Optional permission check
    if question.quiz.creator != current_user and not current_user.is_admin:
        abort(403)

    db.session.delete(question)
    db.session.commit()

    flash("Question deleted!", "success")

    return redirect(url_for("quiz_questions", quiz_id=question.quiz_id))

# ----- Take Quiz & Result -----

@app.route("/quiz/<int:quiz_id>/take", methods=["GET", "POST"])
@login_required
def take_quiz(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)

    if request.method == "POST":
        score = 0
        attempt = QuizAttempt(
            score=0,  # temp, we’ll update after saving answers
            total=len(quiz.questions),
            user_id=current_user.id,
            quiz_id=quiz.id
        )
        db.session.add(attempt)
        db.session.flush()  # get attempt.id before adding answers

        for question in quiz.questions:
            selected_id = request.form.get(f"question_{question.id}")
            if selected_id:
                selected_id = int(selected_id)
                choice = Choice.query.get(selected_id)
                if choice and choice.is_correct:
                    score += 1

                # Save the user's answer
                answer = QuizAnswer(
                    attempt_id=attempt.id,
                    question_id=question.id,
                    choice_id=selected_id
                )
                db.session.add(answer)

        attempt.score = score  # update final score
        db.session.commit()
        return redirect(url_for("quiz_result", quiz_id=quiz.id, attempt_id=attempt.id))

    return render_template("take_quiz.html", quiz=quiz)

@app.route("/quiz/<int:quiz_id>/result/<int:attempt_id>")
@login_required
def quiz_result(quiz_id, attempt_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    attempt = QuizAttempt.query.get_or_404(attempt_id)

    # Fetch each question with the user's selected choice
    results = []
    for question in quiz.questions:
        user_answer = next((a.choice_id for a in attempt.answers if a.question_id == question.id), None)
        results.append((question, user_answer))

    return render_template("quiz_results.html", quiz=quiz, attempt=attempt, results=results)


# ----- Leaderboard -----

@app.route("/quiz/<int:quiz_id>/leaderboard")
@login_required
def leaderboard(quiz_id):
    quiz = Quiz.query.get_or_404(quiz_id)
    top_attempts = QuizAttempt.query.filter_by(quiz_id=quiz.id).order_by(QuizAttempt.score.desc()).limit(10).all()
    return render_template("leaderboard.html", quiz=quiz, attempts=top_attempts)


# ----- Run App -----
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5009)