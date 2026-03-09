from flask import Flask, render_template, request, redirect, session, flash, url_for
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail,Message
import uuid
import secrets
import smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta
import os

# path for the sqlite database file (same folder as this script)
DB_PATH = os.path.join(os.path.dirname(__file__), 'notes.db')

# --------------------
# App Initialization
# --------------------
app = Flask(__name__)
app.secret_key = "myverysecretkey"  # change this in production

# --------------------
# Database Connection Helper
# --------------------
def get_db_connection():
    """
    Create and return a new SQLite connection.  The database file lives
    next to this module.  We also turn on foreign key enforcement and
    use Row factory so results can be accessed like dictionaries.
    """
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    # enforce foreign keys in SQLite
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


# --- Email configuration for Gmail ---
# Use your Gmail address and App Password (not regular password)
# Generate App Password: https://myaccount.google.com/apppasswords
MAIL_SERVER = 'smtp.gmail.com'
MAIL_PORT = 587
MAIL_USERNAME = 'seshasakili@gmail.com'  # Replace with your Gmail
MAIL_PASSWORD = 'aned djby iwjj wjti'      # Replace with 16-char app password
MAIL_USE_TLS = True


def send_email(to_email, subject, html_body, text_body):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = MAIL_USERNAME
    msg['To'] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype='html')

    try:
        if MAIL_USE_TLS:
            server = smtplib.SMTP(MAIL_SERVER, MAIL_PORT)
            server.starttls()
        else:
            server = smtplib.SMTP_SSL(MAIL_SERVER, MAIL_PORT)
        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print('Email send failed:', e)
        return False
    
def send_reset_email(email):
    print("Sending reset email to:", email)    

# --------------------
# Home (redirect)
# --------------------
@app.route('/')
def home():
    # If logged in -> show notes, else -> show login
    if 'user_id' in session:
        return redirect('/viewall')
    return redirect('/login')

@app.route('/about')
def about():
    return render_template('about.html')
   

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')

        print(name, email, subject, message)

        flash("Message sent successfully!", "success")

    return render_template('contact.html')   


# --------------------
# Register Route
# --------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    # If POST -> process registration form
    if request.method == 'POST':
        first_name = request.form['first_name'].strip()
        last_name = request.form['last_name'].strip()
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']

        # Basic checks (non-empty)
        if not first_name or not last_name or not username or not email or not password:
            flash("Please fill all fields.", "danger")
            return redirect('/register')

        # Hash the password before saving
        hashed_pw = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor()

        # Check if username already exists
        cur.execute("SELECT id FROM users WHERE username = ?", (username,))
        exists = cur.fetchone()
        if exists:
            # Close connection and inform user
            cur.close()
            conn.close()
            flash("Username already taken. Choose another.", "danger")
            return redirect('/register')

        # Insert new user into users table
        cur.execute("INSERT INTO users (first_name, last_name, username, email, password) VALUES (?, ?, ?, ?, ?)",
                    (first_name, last_name, username, email, hashed_pw))
        conn.commit()
        cur.close()
        conn.close()

        flash("Registration successful! You can now log in.", "success")
        return redirect('/login')

    # If GET -> show registration form
    return render_template('register.html')

# --------------------
# Login Route
# --------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    # If POST -> authenticate
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        # Basic check
        if not username or not password:
            flash("Please enter username and password.", "danger")
            return redirect('/login')

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        # Check whether user exists and password matches
        if user and check_password_hash(user['password'], password):
            # Save user id and username in session for future access control
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash(f"Welcome, {user['username']}!", "success")
            return redirect('/viewall')
        else:
            flash("Invalid username or password.", "danger")
            return redirect('/login')

    # If GET -> show login page
    return render_template('login.html')

# --------------------
# Logout Route
# --------------------
@app.route('/logout')
def logout():
    # Clear session data
    session.clear()
    flash("You have been logged out.", "info")
    return redirect('/login')


@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form['email'].strip()

        if not email:
            flash("Please enter your email.", "danger")
            return redirect('/forgot-password')

        conn = get_db_connection()

        # 🔹 Default cursor is fine; row_factory (sqlite3.Row) gives dict-like rows
        cur = conn.cursor()
        cur.execute("SELECT id, email FROM users WHERE email = ?", (email,))
        user = cur.fetchone()
        cur.close()  # safe to close now

        if not user:
            # Always show same message to avoid revealing if email exists
            conn.close()
            flash("If the email exists, a reset link has been sent.", "info")
            return redirect('/login')

        # 🔹 Generate a secure token and expiration
        reset_token = secrets.token_urlsafe(32)
        expires_at = datetime.now() + timedelta(minutes=15)

        # 🔹 Insert the token into password_resets table
        cur2 = conn.cursor()
        cur2.execute("""
            INSERT INTO password_resets (user_id, token, expires_at)
            VALUES (?, ?, ?)
        """, (user['id'], reset_token, expires_at))
        conn.commit()
        cur2.close()
        conn.close()

        # 🔹 Build the reset link
        reset_link = url_for('reset_password', token=reset_token, _external=True)

        # 🔹 Prepare email
        subject = "Reset Your Password"
        html_body = f"""
        <p>Click the link below to reset your password:</p>
        <a href="{reset_link}">{reset_link}</a>
        <p>This link expires in 15 minutes.</p>
        """
        text_body = f"Reset your password: {reset_link}"

        # 🔹 Send the email
        if send_email(user['email'], subject, html_body, text_body):
            flash("Password reset link sent to your email.", "success")
        else:
            flash("Failed to send reset email. Please try again later.", "danger")

        return redirect('/login')

    # GET -> show forgot password form
    return render_template('forgot_password.html')


@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT * FROM password_resets
        WHERE token = ? AND expires_at > ?
    """, (token, datetime.now()))
    reset = cur.fetchone()

    if not reset:
        cur.close()
        conn.close()
        flash("Reset link is invalid or expired.", "danger")
        return redirect('/login')

    if request.method == 'POST':
        password = request.form['password']
        confirm = request.form['confirm_password']

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return redirect(request.url)

        hashed_pw = generate_password_hash(password)

        # Update password
        cur.execute(
            "UPDATE users SET password = ? WHERE id = ?",
            (hashed_pw, reset['user_id'])
        )

        # Delete token after use
        cur.execute("DELETE FROM password_resets WHERE user_id = ?", (reset['user_id'],))

        conn.commit()
        cur.close()
        conn.close()

        flash("Password updated successfully. Please log in.", "success")
        return redirect('/login')

    cur.close()
    conn.close()
    return render_template('reset_password.html')



# --------------------
# Add Note (CREATE)
# --------------------
@app.route('/addnote', methods=['GET', 'POST'])
def addnote():
    # Ensure user is logged in
    if 'user_id' not in session:
        flash("Please login first.", "warning")
        return redirect('/login')

    if request.method == 'POST':
        title = request.form['title'].strip()
        content = request.form['content'].strip()
        user_id = session['user_id']

        if not title or not content:
            flash("Title and content cannot be empty.", "danger")
            return redirect('/addnote')

        conn = get_db_connection()
        cur = conn.cursor()
        # Save note with user_id to keep notes private
        cur.execute("INSERT INTO notes (title, content, user_id) VALUES (?, ?, ?)",
                    (title, content, user_id))
        conn.commit()
        cur.close()
        conn.close()

        flash("Note added successfully.", "success")
        return redirect('/viewall')

    # GET -> show add note form
    return render_template('addnote.html')

# --------------------
# View All Notes (READ ALL for logged-in user)
# --------------------
@app.route('/viewall')
def viewall():
    # Ensure user logged in
    if 'user_id' not in session:
        flash("Please log in to view your notes.", "warning")
        return redirect('/login')

    user_id = session['user_id']
    conn = get_db_connection()
    cur = conn.cursor()
    # Fetch only notes that belong to this user
    cur.execute("SELECT id, title, content, created_at FROM notes WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    notes = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('viewnote.html', notes=notes)

# --------------------
# View Single Note (READ ONE) - restricted
# --------------------
@app.route('/viewnotes/<int:note_id>')
def viewnotes(note_id):
    if 'user_id' not in session:
        flash("Please log in to view notes.", "warning")
        return redirect('/login')

    user_id = session['user_id']
    conn = get_db_connection()
    cur = conn.cursor()
    # Select note only if it belongs to current user
    cur.execute("SELECT id, title, content, created_at FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    note = cur.fetchone()
    cur.close()
    conn.close()

    if not note:
        # Either note doesn't exist or doesn't belong to the user
        flash("You don't have access to this note.", "danger")
        return redirect('/viewall')

    return render_template('singlenote.html', note=note)

# --------------------
# Update Note (UPDATE) - restricted
# --------------------
@app.route('/updatenote/<int:note_id>', methods=['GET', 'POST'])
def updatenote(note_id):
    if 'user_id' not in session:
        flash("Please log in to edit notes.", "warning")
        return redirect('/login')

    user_id = session['user_id']
    conn = get_db_connection()
    cur = conn.cursor()

    # Check existence and ownership
    cur.execute("SELECT id, title, content FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    note = cur.fetchone()

    if not note:
        cur.close()
        conn.close()
        flash("You are not authorized to edit this note.", "danger")
        return redirect('/viewall')

    if request.method == 'POST':
        # Get updated data
        title = request.form['title'].strip()
        content = request.form['content'].strip()
        if not title or not content:
            flash("Title and content cannot be empty.", "danger")
            return redirect(url_for('updatenote', note_id=note_id))

        # Update query guarded by user_id
        cur.execute("UPDATE notes SET title = ?, content = ? WHERE id = ? AND user_id = ?",
                    (title, content, note_id, user_id))
        conn.commit()
        cur.close()
        conn.close()
        flash("Note updated successfully.", "success")
        return redirect('/viewall')

    # If GET -> render update form with existing note data
    cur.close()
    conn.close()
    return render_template('updatenote.html', note=note)

# --------------------
# Delete Note (DELETE) - restricted
# --------------------
@app.route('/deletenote/<int:note_id>', methods=['POST'])
def deletenote(note_id):
    # This route expects a POST request (safer than GET for delete)
    if 'user_id' not in session:
        flash("Please log in to delete notes.", "warning")
        return redirect('/login')

    user_id = session['user_id']
    conn = get_db_connection()
    cur = conn.cursor()
    # Delete only if the note belongs to the current user
    cur.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
    conn.commit()
    cur.close()
    conn.close()
    flash("Note deleted.", "info")
    return redirect('/viewall')


@app.route('/search')
def search():
    if 'user_id' not in session:
        return redirect('/login')

    search_text = request.args.get('q')
    user_id = session['user_id']

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT * FROM notes
        WHERE user_id = ?
        AND (title LIKE ? OR content LIKE ?)
    """, (user_id, f"%{search_text}%", f"%{search_text}%"))

    notes = cur.fetchall()
    cur.close()
    conn.close()

    if search_text and not notes:
        flash(f"No notes found matching '{search_text}'.", "info")
    elif search_text:
        flash(f"Found {len(notes)} note(s) matching '{search_text}'.", "success")

    return render_template('viewnote.html', notes=notes, search_text=search_text)




# --------------------
# Run App
# --------------------
def initialize_app():
    """Ensure database file and tables exist before starting the server."""
    # run our init script if the db file does not exist yet
    if not os.path.exists(DB_PATH):
        from init_db import create_database
        create_database()
    
    # Run migrations to add new columns if they don't exist
    migrate_database()

def migrate_database():
    """Add new columns to users table if they don't exist."""
    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        # Check if first_name column exists
        cur.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cur.fetchall()]
        
        if 'first_name' not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN first_name TEXT")
        
        if 'last_name' not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN last_name TEXT")
        
        conn.commit()
    except Exception as e:
        print(f"Migration error: {e}")
    finally:
        cur.close()
        conn.close()


# make sure the db is ready as soon as module imports are done
initialize_app()

if __name__ == '__main__':
    # debug=True for development only
    app.run(debug=True)

