import sqlite3

# Connect to (or create) the SQLite database file
conn = sqlite3.connect('timetable.db')
cursor = conn.cursor()

# Create teachers table
cursor.execute('''
CREATE TABLE IF NOT EXISTS teachers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
)
''')

# Create subjects table
cursor.execute('''
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    teacher_id INTEGER,
    FOREIGN KEY (teacher_id) REFERENCES teachers(id)
)
''')

# Create timetable table
cursor.execute('''
CREATE TABLE IF NOT EXISTS timetable (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER,
    day TEXT,
    time TEXT,
    FOREIGN KEY (subject_id) REFERENCES subjects(id)
)
''')

# Commit changes and close connection
conn.commit()
conn.close()

print("Tables created successfully!")
