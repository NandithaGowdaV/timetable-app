from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from collections import defaultdict
import random

app = Flask(__name__)
app.secret_key = 'nanduu_is_savage_secret_key'

DB_PATH = 'timetable.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.before_first_request
def setup_db():
    conn = get_db_connection()
    # USERS table
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin', 'teacher', 'student'))
    )''')
    # TEACHERS table
    conn.execute('''CREATE TABLE IF NOT EXISTS teachers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        name TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')
    # SUBJECTS table
    conn.execute('''CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        teacher_id INTEGER,
        FOREIGN KEY(teacher_id) REFERENCES teachers(id)
    )''')
    # PREFERRED SLOTS table
    conn.execute('''CREATE TABLE IF NOT EXISTS preferred_slots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher_id INTEGER,
        day TEXT,
        time_slot TEXT,
        UNIQUE(teacher_id, day, time_slot),
        FOREIGN KEY(teacher_id) REFERENCES teachers(id)
    )''')
    # TIMETABLE table
    conn.execute('''CREATE TABLE IF NOT EXISTS timetable (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        day TEXT,
        time_slot TEXT,
        subject_id INTEGER,
        UNIQUE(day, time_slot),
        FOREIGN KEY(subject_id) REFERENCES subjects(id)
    )''')
    # CLASSES_PER_WEEK table
    conn.execute('''CREATE TABLE IF NOT EXISTS classes_per_week (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_id INTEGER UNIQUE,
        classes INTEGER,
        FOREIGN KEY(subject_id) REFERENCES subjects(id)
    )''')
    conn.commit()

    # Seed default admin if not exists
    admin_exists = conn.execute("SELECT * FROM users WHERE role = 'admin'").fetchone()
    if not admin_exists:
        conn.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin', 'admin')")
        conn.commit()

    conn.close()

@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND password = ?', (username, password)).fetchone()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']

            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user['role'] == 'teacher':
                return redirect(url_for('teacher_dashboard'))
            elif user['role'] == 'student':
                return redirect(url_for('student_dashboard'))
        else:
            flash('Wrong username or password, try again!', 'danger')
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out, king!', 'success')
    return redirect(url_for('login'))

# --- ADMIN DASHBOARD ---

@app.route('/admin', methods=['GET', 'POST'])
def admin_dashboard():
    if 'role' not in session or session['role'] != 'admin':
        flash('Only admin allowed here, sorry!', 'danger')
        return redirect(url_for('login'))

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9-10', '10-11', '11-12', '1-2', '2-3']

    conn = get_db_connection()
    subjects = conn.execute('SELECT s.id, s.name, t.name AS teacher_name FROM subjects s LEFT JOIN teachers t ON s.teacher_id = t.id').fetchall()
    cpw_rows = conn.execute('SELECT * FROM classes_per_week').fetchall()
    classes_per_week = {row['subject_id']: row['classes'] for row in cpw_rows}

    # Admin POST handling
    if request.method == 'POST':
        form_type = request.form.get('form_type')

        # Update classes per week for subjects
        if form_type == 'update_classes':
            for subject in subjects:
                classes = request.form.get(f'classes_{subject["id"]}', '0')
                try:
                    classes_int = max(0, int(classes))
                except:
                    classes_int = 0
                exists = conn.execute('SELECT * FROM classes_per_week WHERE subject_id = ?', (subject['id'],)).fetchone()
                if exists:
                    conn.execute('UPDATE classes_per_week SET classes = ? WHERE subject_id = ?', (classes_int, subject['id']))
                else:
                    conn.execute('INSERT INTO classes_per_week (subject_id, classes) VALUES (?, ?)', (subject['id'], classes_int))
            conn.commit()
            flash('Classes per week updated!', 'success')

        # Generate automated timetable based on classes per week and preferred slots
        elif form_type == 'generate_timetable':
            # Clear old timetable
            conn.execute('DELETE FROM timetable')
            conn.commit()

            cpw_rows = conn.execute('SELECT * FROM classes_per_week').fetchall()
            classes_needed = {row['subject_id']: row['classes'] for row in cpw_rows if row['classes'] > 0}

            preferred_rows = conn.execute('''
                SELECT ps.teacher_id, ps.day, ps.time_slot, s.id AS subject_id
                FROM preferred_slots ps
                JOIN subjects s ON s.teacher_id = ps.teacher_id
            ''').fetchall()

            assigned_slots = set()
            # Assign preferred slots first
            for pref in preferred_rows:
                sid = pref['subject_id']
                if classes_needed.get(sid, 0) <= 0:
                    continue
                slot = (pref['day'], pref['time_slot'])
                if slot in assigned_slots:
                    continue
                conn.execute('INSERT INTO timetable (day, time_slot, subject_id) VALUES (?, ?, ?)', (pref['day'], pref['time_slot'], sid))
                assigned_slots.add(slot)
                classes_needed[sid] -= 1

            # Fill remaining slots randomly
            all_slots = [(d, t) for d in days for t in times]
            random.shuffle(all_slots)
            for day, time_slot in all_slots:
                if (day, time_slot) in assigned_slots:
                    continue
                subs_left = [sub for sub, cnt in classes_needed.items() if cnt > 0]
                if not subs_left:
                    break
                chosen_sub = random.choice(subs_left)
                conn.execute('INSERT INTO timetable (day, time_slot, subject_id) VALUES (?, ?, ?)', (day, time_slot, chosen_sub))
                assigned_slots.add((day, time_slot))
                classes_needed[chosen_sub] -= 1
            conn.commit()
            flash('Automated timetable generated successfully!', 'success')

        # Manually add or update timetable slot
        elif form_type == 'manual_add':
            subject_id = request.form.get('subject_id')
            day = request.form.get('day')
            time_slot = request.form.get('time_slot')
            # Check if slot exists, update or insert
            existing = conn.execute('SELECT * FROM timetable WHERE day = ? AND time_slot = ?', (day, time_slot)).fetchone()
            if existing:
                conn.execute('UPDATE timetable SET subject_id = ? WHERE id = ?', (subject_id, existing['id']))
            else:
                conn.execute('INSERT INTO timetable (day, time_slot, subject_id) VALUES (?, ?, ?)', (day, time_slot, subject_id))
            conn.commit()
            flash('Manual timetable slot updated!', 'success')

        return redirect(url_for('admin_dashboard'))

    # Load timetable for display
    timetable_rows = conn.execute('''
        SELECT tt.day, tt.time_slot, s.name AS subject_name, t.name AS teacher_name
        FROM timetable tt
        LEFT JOIN subjects s ON tt.subject_id = s.id
        LEFT JOIN teachers t ON s.teacher_id = t.id
    ''').fetchall()

    timetable = {}
    for row in timetable_rows:
        timetable[(row['day'], row['time_slot'])] = {
            'subject': row['subject_name'] or '-',
            'teacher': row['teacher_name'] or '-'
        }

    conn.close()

    return render_template('admin_dashboard.html',
                           days=days, times=times,
                           subjects=subjects, classes_per_week=classes_per_week,
                           timetable=timetable)


# --- TEACHER DASHBOARD ---

@app.route('/teacher', methods=['GET', 'POST'])
def teacher_dashboard():
    if 'role' not in session or session['role'] != 'teacher':
        flash('Only teachers allowed here!', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    user_id = session['user_id']
    teacher = conn.execute('SELECT * FROM teachers WHERE user_id = ?', (user_id,)).fetchone()
    if not teacher:
        flash('Teacher profile missing!', 'danger')
        conn.close()
        return redirect(url_for('login'))

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9-10', '10-11', '11-12', '1-2', '2-3']

    if request.method == 'POST':
        form_type = request.form.get('form_type')

        if form_type == 'add_preference':
            day = request.form.get('day')
            time_slot = request.form.get('time_slot')
            # Check if slot already taken by ANY teacher
            exists = conn.execute('SELECT * FROM preferred_slots WHERE day = ? AND time_slot = ?', (day, time_slot)).fetchone()
            if exists:
                flash('Dude, slot already taken by another teacher! Pick another.', 'danger')
            else:
                try:
                    conn.execute('INSERT INTO preferred_slots (teacher_id, day, time_slot) VALUES (?, ?, ?)', (teacher['id'], day, time_slot))
                    conn.commit()
                    flash('Preferred slot saved! Flex mode ON.', 'success')
                except Exception as e:
                    flash('Error saving preference, maybe already taken?', 'danger')

            return redirect(url_for('teacher_dashboard'))

    # Get teacher preferences
    prefs = conn.execute('SELECT day, time_slot FROM preferred_slots WHERE teacher_id = ?', (teacher['id'],)).fetchall()
    preference_map = {(p['day'], p['time_slot']): True for p in prefs}

    # Get timetable to show
    timetable_rows = conn.execute('''
        SELECT tt.day, tt.time_slot, s.name AS subject_name
        FROM timetable tt
        LEFT JOIN subjects s ON tt.subject_id = s.id
        LEFT JOIN teachers t ON s.teacher_id = t.id
        WHERE t.id = ?
    ''', (teacher['id'],)).fetchall()

    timetable = defaultdict(lambda: '-')
    for row in timetable_rows:
        timetable[(row['day'], row['time_slot'])] = row['subject_name'] or '-'

    conn.close()

    return render_template('teacher_dashboard.html', days=days, times=times, preference_map=preference_map, timetable=timetable)


# --- TEACHER TIMETABLE VIEW ---

@app.route('/teacher_timetable')
def teacher_timetable():
    if 'role' not in session or session['role'] != 'teacher':
        flash('Only teachers allowed here!', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    user_id = session['user_id']
    teacher = conn.execute('SELECT * FROM teachers WHERE user_id = ?', (user_id,)).fetchone()
    if not teacher:
        flash('Teacher profile missing!', 'danger')
        conn.close()
        return redirect(url_for('login'))

    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9-10', '10-11', '11-12', '1-2', '2-3']

    timetable_rows = conn.execute('''
        SELECT tt.day, tt.time_slot, s.name AS subject_name, t.name AS teacher_name
        FROM timetable tt
        LEFT JOIN subjects s ON tt.subject_id = s.id
        LEFT JOIN teachers t ON s.teacher_id = t.id
        WHERE t.id = ?
    ''', (teacher['id'],)).fetchall()

    timetable = {}
    for row in timetable_rows:
        timetable[(row['day'], row['time_slot'])] = {
            'subject': row['subject_name'] or '-',
            'teacher': row['teacher_name'] or '-'
        }

    conn.close()
    return render_template('teacher_timetable.html', days=days, times=times, timetable=timetable)

# --- STUDENT DASHBOARD ---

@app.route('/student')
def student_dashboard():
    if 'role' not in session or session['role'] != 'student':
        flash('Only students allowed here!', 'danger')
        return redirect(url_for('login'))

    conn = get_db_connection()
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    times = ['9-10', '10-11', '11-12', '1-2', '2-3']

    timetable_rows = conn.execute('''
        SELECT tt.day, tt.time_slot, s.name AS subject_name, t.name AS teacher_name
        FROM timetable tt
        LEFT JOIN subjects s ON tt.subject_id = s.id
        LEFT JOIN teachers t ON s.teacher_id = t.id
    ''').fetchall()

    timetable = {}
    for row in timetable_rows:
        timetable[(row['day'], row['time_slot'])] = {
            'subject': row['subject_name'] or '-',
            'teacher': row['teacher_name'] or '-'
        }

    conn.close()

    return render_template('student_dashboard.html', days=days, times=times, timetable=timetable)

if __name__ == '__main__':
    app.run(debug=True)
