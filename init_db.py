"""
K.R. Mangalam University — SPMS
Database Initialization & Seeding
Run: python init_db.py
"""

import sqlite3, os, random

DB = os.path.join(os.path.dirname(__file__), 'krmu.db')

SUBJECTS = {
    'Data Science':      ['Python Programming','Statistics & Probability','Machine Learning Basics','Data Visualization','Big Data Analytics','SQL & Databases'],
    'AI/ML':             ['Neural Networks','Deep Learning','Computer Vision','NLP Fundamentals','Reinforcement Learning','AI Ethics'],
    'UI/UX':             ['Design Principles','Figma & Prototyping','User Research','Interaction Design','Typography','Accessibility'],
    'Cyber Security':    ['Network Security','Ethical Hacking','Cryptography','Digital Forensics','Incident Response','Secure Coding'],
    'Cloud Computing':   ['AWS Fundamentals','Azure Services','DevOps & CI/CD','Containerization','Cloud Architecture','Serverless Computing'],
}

FIRST_NAMES = [
    'Aarav','Aisha','Rohan','Priya','Arjun','Meera','Vikram','Sneha','Karan','Divya',
    'Siddharth','Ananya','Rahul','Pooja','Mohit','Shreya','Aditya','Kavya','Nikhil','Nisha',
    'Ravi','Neha','Amit','Simran','Deepak','Riya','Gaurav','Tanya','Varun','Pallavi',
    'Yash','Swati','Harsh','Komal','Abhinav','Megha','Ishaan','Ritika','Tarun','Preeti',
    'Dev','Anjali','Raj','Sonam','Kunal','Mansi','Vivek','Shweta','Arun','Geeta',
]

LAST_NAMES = [
    'Sharma','Patel','Gupta','Verma','Joshi','Singh','Mehta','Agarwal','Kapoor','Malhotra',
    'Iyer','Nair','Reddy','Rao','Pillai','Khan','Ansari','Siddiqui','Shah','Chaudhary',
    'Mishra','Tiwari','Pandey','Dubey','Srivastava','Kumar','Yadav','Chauhan','Rajput','Thakur',
]

COURSES = {
    'Data Science':    'B.Tech Data Science',
    'AI/ML':           'B.Tech AI & Machine Learning',
    'UI/UX':           'BDes UI/UX Design',
    'Cyber Security':  'B.Tech Cyber Security',
    'Cloud Computing': 'B.Tech Cloud Computing',
}

def rand_dob():
    y = random.randint(2001, 2004)
    m = random.randint(1, 12)
    d = random.randint(1, 28)
    return f"{d:02d}/{m:02d}/{y}"

def rand_mobile():
    return f"9{random.randint(100000000,999999999)}"

def rand_email(name):
    domains = ['gmail.com','yahoo.com','outlook.com','hotmail.com']
    return f"{name.lower().replace(' ','.')}{random.randint(1,99)}@{random.choice(domains)}"

def weighted_marks(profile):
    """Generate marks skewed by student profile: top/avg/weak"""
    if profile == 'top':
        return round(random.uniform(80, 99), 1)
    elif profile == 'avg':
        return round(random.uniform(45, 79), 1)
    else:  # weak
        return round(random.uniform(20, 39), 1)

def init():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.executescript('''
        DROP TABLE IF EXISTS marks;
        DROP TABLE IF EXISTS students;
        DROP TABLE IF EXISTS faculty;
        DROP TABLE IF EXISTS coordinators;
        DROP TABLE IF EXISTS users;

        CREATE TABLE users (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            username     TEXT UNIQUE NOT NULL,
            password     TEXT NOT NULL,
            role         TEXT NOT NULL,
            display_name TEXT NOT NULL
        );

        CREATE TABLE coordinators (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE REFERENCES users(id),
            name    TEXT NOT NULL
        );

        CREATE TABLE faculty (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER UNIQUE REFERENCES users(id),
            name           TEXT NOT NULL,
            assigned_class TEXT NOT NULL,
            department     TEXT NOT NULL
        );

        CREATE TABLE students (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER UNIQUE REFERENCES users(id),
            name          TEXT NOT NULL,
            father_name   TEXT NOT NULL,
            father_email  TEXT NOT NULL,
            mobile_number TEXT NOT NULL,
            roll_number   TEXT UNIQUE NOT NULL,
            dob           TEXT NOT NULL,
            course        TEXT NOT NULL,
            class_name    TEXT NOT NULL
        );

        CREATE TABLE marks (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER REFERENCES students(id),
            subject    TEXT NOT NULL,
            marks      REAL NOT NULL
        );
    ''')

    # ── ADMIN USERS ──────────────────────────────────
    admin_users = [
        ('dean',      'dean@krmu',    'dean123',  'dean',        'Prof. Dr. Ramesh Agarwal'),
        ('coord01',   'coord01',      'coord123', 'coordinator', 'Dr. Sunita Verma'),
    ]
    for uname, login, pwd, role, dname in admin_users:
        c.execute('INSERT INTO users (username,password,role,display_name) VALUES (?,?,?,?)',
                  (login, pwd, role, dname))

    # coordinator record
    coord_uid = c.lastrowid
    c.execute('INSERT INTO coordinators (user_id,name) VALUES (?,?)', (coord_uid, 'Dr. Sunita Verma'))

    # ── FACULTY ──────────────────────────────────────
    faculty_info = [
        ('fac_ds',  'fac_ds',   'fac123', 'Dr. Priya Nair',       'Data Science',    'Data Science & Analytics'),
        ('fac_ai',  'fac_ai',   'fac456', 'Prof. Arjun Mehta',    'AI/ML',           'Artificial Intelligence'),
        ('fac_ux',  'fac_ux',   'fac789', 'Ms. Kavya Sharma',     'UI/UX',           'Design Studies'),
        ('fac_cs',  'fac_cs',   'fac321', 'Mr. Vikram Sinha',     'Cyber Security',  'Information Security'),
        ('fac_cc',  'fac_cc',   'fac654', 'Dr. Rohit Gupta',      'Cloud Computing', 'Cloud & DevOps'),
    ]
    fac_uids = {}
    for uname, login, pwd, dname, cls, dept in faculty_info:
        c.execute('INSERT INTO users (username,password,role,display_name) VALUES (?,?,?,?)',
                  (login, pwd, 'faculty', dname))
        uid = c.lastrowid
        c.execute('INSERT INTO faculty (user_id,name,assigned_class,department) VALUES (?,?,?,?)',
                  (uid, dname, cls, dept))
        fac_uids[cls] = uid

    # ── STUDENTS (30 per class = 150 total) ──────────
    used_names = set()
    roll_counters = {cls: 1 for cls in SUBJECTS}

    def unique_name():
        for _ in range(1000):
            fn = random.choice(FIRST_NAMES)
            ln = random.choice(LAST_NAMES)
            full = f"{fn} {ln}"
            if full not in used_names:
                used_names.add(full)
                return fn, ln, full
        return 'Student', 'X', 'Student X'

    stu_counter = 1
    for cls, subjects in SUBJECTS.items():
        prefix = cls[:2].upper().replace(' ','')
        year = '2024'
        # Profile distribution: 8 top, 14 avg, 8 weak per class
        profiles = ['top']*8 + ['avg']*14 + ['weak']*8
        random.shuffle(profiles)

        for i in range(30):
            fn, ln, full_name = unique_name()
            father_fn = random.choice(FIRST_NAMES)
            father_name = f"{father_fn} {ln}"
            dob = rand_dob()
            mobile = rand_mobile()
            father_email = rand_email(father_name)
            roll_no = f"KRMU/{prefix}/{year}/{roll_counters[cls]:03d}"
            roll_counters[cls] += 1
            course = COURSES[cls]

            # student login username = roll_no style
            login_user = f"s{stu_counter:03d}"
            c.execute('INSERT INTO users (username,password,role,display_name) VALUES (?,?,?,?)',
                      (login_user, 'stu123', 'student', full_name))
            uid = c.lastrowid

            c.execute('''INSERT INTO students
                         (user_id,name,father_name,father_email,mobile_number,roll_number,dob,course,class_name)
                         VALUES (?,?,?,?,?,?,?,?,?)''',
                      (uid, full_name, father_name, father_email, mobile, roll_no, dob, course, cls))
            stu_id = c.lastrowid

            profile = profiles[i]
            for subj in subjects:
                m = weighted_marks(profile)
                c.execute('INSERT INTO marks (student_id,subject,marks) VALUES (?,?,?)', (stu_id, subj, m))

            stu_counter += 1

    conn.commit()
    conn.close()

    print("✅ Database initialized — K.R. Mangalam University SPMS")
    print(f"   Students: 150 (30 per class × 5 classes)")
    print(f"   Marks:    900 entries (6 subjects × 150 students)")
    print()
    print("📋 LOGIN CREDENTIALS")
    print("─" * 45)
    print("  Dean        → dean@krmu    / dean123")
    print("  Coordinator → coord01      / coord123")
    print("  Faculty DS  → fac_ds       / fac123")
    print("  Faculty AI  → fac_ai       / fac456")
    print("  Faculty UX  → fac_ux       / fac789")
    print("  Faculty CS  → fac_cs       / fac321")
    print("  Faculty CC  → fac_cc       / fac654")
    print("  Students    → s001–s150    / stu123")
    print("─" * 45)

if __name__ == '__main__':
    init()
