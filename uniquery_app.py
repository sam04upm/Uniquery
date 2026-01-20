# Import cryptography before pymysql to ensure it's available for MySQL authentication
import cryptography
import pymysql
pymysql.install_as_MySQLdb()

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import re
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-in-production'

# MySQL Configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'NewPassword123'
app.config['MYSQL_DB'] = 'uniquery'

mysql = MySQL(app)

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Validate university email
def is_university_email(email):
    # Accept emails ending with @upm.edu.my or @*.upm.edu.my (e.g., @student.upm.edu.my)
    pattern = r'^[a-zA-Z0-9._%+-]+@([a-zA-Z0-9-]+\.)?upm\.edu\.my$'
    return re.match(pattern, email) is not None

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('feed'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        fullname = request.form.get('fullname')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        # Validation
        if not all([fullname, email, password, confirm_password]):
            flash('All fields are required!', 'danger')
            return redirect(url_for('register'))
        
        if not is_university_email(email):
            flash('Please use a valid UPM university email (@upm.edu.my)', 'danger')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register'))
        
        # Check if email already exists
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email = %s", (email,))
        existing_user = cur.fetchone()
        
        if existing_user:
            flash('Email already registered!', 'danger')
            cur.close()
            return redirect(url_for('register'))
        
        # Hash password and insert user
        hashed_password = generate_password_hash(password)
        cur.execute("INSERT INTO users (email, passwordHash, fullName, reputationPoints) VALUES (%s, %s, %s, %s)",
                   (email, hashed_password, fullname, 0))
        mysql.connection.commit()
        cur.close()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        cur = mysql.connection.cursor()
        cur.execute("SELECT userID, email, passwordHash, fullName, reputationPoints FROM users WHERE email = %s", (email,))
        user = cur.fetchone()
        cur.close()
        
        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            session['email'] = user[1]
            session['fullname'] = user[3]
            session['reputation'] = user[4]
            flash(f'Welcome back, {user[3]}!', 'success')
            return redirect(url_for('feed'))
        else:
            flash('Wrong Credentials! Please try again.', 'danger')
            return redirect(url_for('login'))
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/feed')
@login_required
def feed():
    category = request.args.get('category', 'all')
    search_query = request.args.get('search', '')
    
    cur = mysql.connection.cursor()
    
    # Build query based on filters
    if search_query:
        sql = """
            SELECT q.questionID, q.title, q.bodyContent, q.categoryTag, q.timestamp, 
                   u.fullName, u.reputationPoints,
                   (SELECT COUNT(*) FROM answers WHERE questionID = q.questionID) as answer_count
            FROM questions q
            JOIN users u ON q.userID = u.userID
            WHERE q.title LIKE %s OR q.bodyContent LIKE %s
            ORDER BY q.timestamp DESC
        """
        search_param = f'%{search_query}%'
        cur.execute(sql, (search_param, search_param))
    elif category != 'all':
        sql = """
            SELECT q.questionID, q.title, q.bodyContent, q.categoryTag, q.timestamp, 
                   u.fullName, u.reputationPoints,
                   (SELECT COUNT(*) FROM answers WHERE questionID = q.questionID) as answer_count
            FROM questions q
            JOIN users u ON q.userID = u.userID
            WHERE q.categoryTag = %s
            ORDER BY q.timestamp DESC
        """
        cur.execute(sql, (category,))
    else:
        sql = """
            SELECT q.questionID, q.title, q.bodyContent, q.categoryTag, q.timestamp, 
                   u.fullName, u.reputationPoints,
                   (SELECT COUNT(*) FROM answers WHERE questionID = q.questionID) as answer_count
            FROM questions q
            JOIN users u ON q.userID = u.userID
            ORDER BY q.timestamp DESC
        """
        cur.execute(sql)
    
    questions = cur.fetchall()
    cur.close()
    
    return render_template('feed.html', questions=questions, category=category, search_query=search_query)

@app.route('/question/<int:question_id>')
@login_required
def question_detail(question_id):
    cur = mysql.connection.cursor()
    
    # Get question details
    cur.execute("""
        SELECT q.questionID, q.title, q.bodyContent, q.categoryTag, q.timestamp, 
               u.userID, u.fullName, u.reputationPoints
        FROM questions q
        JOIN users u ON q.userID = u.userID
        WHERE q.questionID = %s
    """, (question_id,))
    question = cur.fetchone()
    
    if not question:
        flash('Question not found!', 'danger')
        return redirect(url_for('feed'))
    
    # Get answers with vote counts
    cur.execute("""
        SELECT a.answerID, a.bodyContent, a.timestamp, 
               u.userID, u.fullName, u.reputationPoints,
               COALESCE(SUM(CASE WHEN v.voteValue = 1 THEN 1 ELSE 0 END), 0) as upvotes,
               COALESCE(SUM(CASE WHEN v.voteValue = -1 THEN 1 ELSE 0 END), 0) as downvotes,
               COALESCE(SUM(v.voteValue), 0) as total_votes
        FROM answers a
        JOIN users u ON a.userID = u.userID
        LEFT JOIN votes v ON a.answerID = v.answerID
        WHERE a.questionID = %s
        GROUP BY a.answerID
        ORDER BY total_votes DESC, a.timestamp ASC
    """, (question_id,))
    answers = cur.fetchall()
    
    cur.close()
    
    return render_template('question_detail.html', question=question, answers=answers)

@app.route('/ask', methods=['GET', 'POST'])
@login_required
def ask_question():
    if request.method == 'POST':
        title = request.form.get('title')
        body = request.form.get('body')
        category = request.form.get('category')
        
        if not all([title, body, category]):
            flash('All fields are required!', 'danger')
            return redirect(url_for('ask_question'))
        
        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO questions (userID, title, bodyContent, categoryTag, timestamp)
            VALUES (%s, %s, %s, %s, %s)
        """, (session['user_id'], title, body, category, datetime.now()))
        mysql.connection.commit()
        question_id = cur.lastrowid
        cur.close()
        
        flash('Question posted successfully!', 'success')
        return redirect(url_for('question_detail', question_id=question_id))
    
    return render_template('ask_question.html')

@app.route('/answer/<int:question_id>', methods=['POST'])
@login_required
def post_answer(question_id):
    body = request.form.get('answer_body')
    
    if not body:
        flash('Answer cannot be empty!', 'danger')
        return redirect(url_for('question_detail', question_id=question_id))
    
    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO answers (questionID, userID, bodyContent, timestamp)
        VALUES (%s, %s, %s, %s)
    """, (question_id, session['user_id'], body, datetime.now()))
    mysql.connection.commit()
    cur.close()
    
    flash('Answer posted successfully!', 'success')
    return redirect(url_for('question_detail', question_id=question_id))

@app.route('/vote/<int:answer_id>', methods=['POST'])
@login_required
def vote(answer_id):
    vote_value = int(request.form.get('vote_value'))
    
    if vote_value not in [-1, 1]:
        return jsonify({'error': 'Invalid vote value'}), 400
    
    cur = mysql.connection.cursor()
    
    # Check if user already voted
    cur.execute("SELECT voteID, voteValue FROM votes WHERE userID = %s AND answerID = %s", 
                (session['user_id'], answer_id))
    existing_vote = cur.fetchone()
    
    if existing_vote:
        if existing_vote[1] == vote_value:
            # Remove vote if clicking same button
            cur.execute("DELETE FROM votes WHERE voteID = %s", (existing_vote[0],))
        else:
            # Update vote if clicking opposite button
            cur.execute("UPDATE votes SET voteValue = %s WHERE voteID = %s", 
                       (vote_value, existing_vote[0]))
    else:
        # Insert new vote
        cur.execute("INSERT INTO votes (userID, answerID, voteValue) VALUES (%s, %s, %s)",
                   (session['user_id'], answer_id, vote_value))
    
    # Update reputation points for answer author
    cur.execute("""
        UPDATE users SET reputationPoints = reputationPoints + %s
        WHERE userID = (SELECT userID FROM answers WHERE answerID = %s)
    """, (vote_value, answer_id))
    
    mysql.connection.commit()
    cur.close()
    
    flash('Vote recorded!', 'success')
    return redirect(request.referrer)

@app.route('/profile/<int:user_id>')
@login_required
def profile(user_id):
    cur = mysql.connection.cursor()
    
    # Get user info
    cur.execute("SELECT userID, fullName, email, reputationPoints FROM users WHERE userID = %s", (user_id,))
    user = cur.fetchone()
    
    if not user:
        flash('User not found!', 'danger')
        return redirect(url_for('feed'))
    
    # Get user's questions
    cur.execute("""
        SELECT questionID, title, categoryTag, timestamp,
               (SELECT COUNT(*) FROM answers WHERE questionID = q.questionID) as answer_count
        FROM questions q
        WHERE userID = %s
        ORDER BY timestamp DESC
    """, (user_id,))
    questions = cur.fetchall()
    
    # Get user's answers
    cur.execute("""
        SELECT a.answerID, a.bodyContent, a.timestamp, q.questionID, q.title
        FROM answers a
        JOIN questions q ON a.questionID = q.questionID
        WHERE a.userID = %s
        ORDER BY a.timestamp DESC
    """, (user_id,))
    answers = cur.fetchall()
    
    cur.close()
    
    return render_template('profile.html', user=user, questions=questions, answers=answers)

if __name__ == '__main__':
    app.run(debug=True)