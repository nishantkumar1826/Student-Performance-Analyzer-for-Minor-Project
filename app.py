"""K.R. Mangalam University
Student Performance Management System — Flask Backend
"""

from flask import (Flask, render_template, request, redirect,
                   url_for, session, jsonify, flash)
import sqlite3, os
from functools import wraps

app = Flask(__name__)
app.secret_key = 'krmu_spms_secret_2024'
DB = os.path.join(os.path.dirname(__file__), 'krmu.db')

# ─────────────────────────────────────────
# DB HELPERS
# ─────────────────────────────────────────

def get_db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def qdb(sql, args=(), one=False):
    c = get_db()
    r = c.execute(sql, args).fetchall()
    c.close()
    return (r[0] if r else None) if one else r

def edb(sql, args=()):
    c = get_db()
    c.execute(sql, args)
    c.commit()
    c.close()

# ─────────────────────────────────────────
# STATUS HELPERS
# ─────────────────────────────────────────

def status(avg):
    if avg >= 80: return 'Safe'
    if avg >= 40: return 'Average'
    return 'At Risk'

def status_cls(avg):
    if avg >= 80: return 'safe'
    if avg >= 40: return 'average'
    return 'at-risk'

def enrich(students):
    """Add avg, status, status_cls to a list of student row dicts."""
    out = []
    for s in students:
        d = dict(s)
        avg = round(d.get('avg_marks') or 0, 1)
        d['avg'] = avg
        d['status'] = status(avg)
        d['status_cls'] = status_cls(avg)
        out.append(d)
    return out

# ─────────────────────────────────────────
# AUTH DECORATORS
# ─────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def w(*a, **kw):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*a, **kw)
    return w

def role_required(*roles):
    def dec(f):
        @wraps(f)
        def w(*a, **kw):
            if session.get('role') not in roles:
                flash('Access denied.', 'error')
                return redirect(url_for('login'))
            return f(*a, **kw)
        return w
    return dec

# ─────────────────────────────────────────
# AUTH ROUTES
# ─────────────────────────────────────────

@app.route('/')
def index():
    if 'role' in session:
        return redirect(url_for(session['role'] + '_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if 'role' in session:
        return redirect(url_for(session['role'] + '_dashboard'))
    if request.method == 'POST':
        u = request.form.get('username','').strip()
        p = request.form.get('password','').strip()
        user = qdb('SELECT * FROM users WHERE username=? AND password=?', (u,p), one=True)
        if user:
            session.update(user_id=user['id'], username=user['username'],
                           role=user['role'], display_name=user['display_name'])
            return redirect(url_for(user['role'] + '_dashboard'))
        flash('Invalid credentials. Please try again.', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─────────────────────────────────────────
# STUDENT DASHBOARD
# ─────────────────────────────────────────

@app.route('/student/dashboard')
@login_required
@role_required('student')
def student_dashboard():
    stu = qdb('SELECT * FROM students WHERE user_id=?', (session['user_id'],), one=True)
    marks = qdb('SELECT * FROM marks WHERE student_id=? ORDER BY subject', (stu['id'],))
    total = sum(m['marks'] for m in marks)
    avg   = round(total / len(marks), 1) if marks else 0
    return render_template('student_dashboard.html',
        stu=stu, marks=marks, total=round(total,1),
        avg=avg, status=status(avg), status_cls=status_cls(avg))

# ─────────────────────────────────────────
# FACULTY DASHBOARD
# ─────────────────────────────────────────

@app.route('/faculty/dashboard')
@login_required
@role_required('faculty')
def faculty_dashboard():
    fac = qdb('SELECT * FROM faculty WHERE user_id=?', (session['user_id'],), one=True)
    perf_filter = request.args.get('perf','')

    students = enrich(qdb('''
        SELECT s.*, AVG(m.marks) as avg_marks
        FROM students s LEFT JOIN marks m ON s.id=m.student_id
        WHERE s.class_name=? GROUP BY s.id ORDER BY s.name
    ''', (fac['assigned_class'],)))

    if perf_filter:
        students = [s for s in students if s['status'] == perf_filter]

    safe  = sum(1 for s in students if s['status']=='Safe')
    avg_c = sum(1 for s in students if s['status']=='Average')
    risk  = sum(1 for s in students if s['status']=='At Risk')

    return render_template('faculty_dashboard.html',
        fac=fac, students=students, perf_filter=perf_filter,
        safe=safe, avg_count=avg_c, risk=risk)

# ─────────────────────────────────────────
# COORDINATOR DASHBOARD
# ─────────────────────────────────────────

@app.route('/coordinator/dashboard')
@login_required
@role_required('coordinator')
def coordinator_dashboard():
    cls_f  = request.args.get('class_filter','')
    fac_f  = request.args.get('faculty_filter','')
    perf_f = request.args.get('perf_filter','')

    all_classes  = qdb('SELECT DISTINCT class_name FROM students ORDER BY class_name')
    all_faculties= qdb('SELECT * FROM faculty ORDER BY name')

    sql = '''SELECT s.*, AVG(m.marks) as avg_marks
             FROM students s LEFT JOIN marks m ON s.id=m.student_id'''
    conds, params = [], []
    if cls_f:
        conds.append('s.class_name=?'); params.append(cls_f)
    if fac_f:
        frow = qdb('SELECT assigned_class FROM faculty WHERE id=?',(fac_f,),one=True)
        if frow:
            conds.append('s.class_name=?'); params.append(frow['assigned_class'])
    if conds:
        sql += ' WHERE '+' AND '.join(conds)
    sql += ' GROUP BY s.id ORDER BY s.class_name, s.name'

    students = enrich(qdb(sql, params))
    if perf_f:
        students = [s for s in students if s['status']==perf_f]

    class_perf = qdb('''
        SELECT s.class_name, ROUND(AVG(m.marks),1) as avg_marks, COUNT(DISTINCT s.id) as cnt
        FROM students s LEFT JOIN marks m ON s.id=m.student_id
        GROUP BY s.class_name ORDER BY s.class_name
    ''')

    safe  = sum(1 for s in students if s['status']=='Safe')
    avg_c = sum(1 for s in students if s['status']=='Average')
    risk  = sum(1 for s in students if s['status']=='At Risk')

    return render_template('coordinator_dashboard.html',
        students=students, all_classes=all_classes, all_faculties=all_faculties,
        cls_f=cls_f, fac_f=fac_f, perf_f=perf_f,
        class_perf=class_perf, safe=safe, avg_count=avg_c, risk=risk)

# ─────────────────────────────────────────
# DEAN DASHBOARD
# ─────────────────────────────────────────

@app.route('/dean/dashboard')
@login_required
@role_required('dean')
def dean_dashboard():
    cls_f  = request.args.get('class_filter','')
    fac_f  = request.args.get('faculty_filter','')
    perf_f = request.args.get('perf_filter','')

    all_classes  = qdb('SELECT DISTINCT class_name FROM students ORDER BY class_name')
    all_faculties= qdb('SELECT * FROM faculty ORDER BY name')

    sql = '''SELECT s.*, AVG(m.marks) as avg_marks
             FROM students s LEFT JOIN marks m ON s.id=m.student_id'''
    conds, params = [], []
    if cls_f:
        conds.append('s.class_name=?'); params.append(cls_f)
    if fac_f:
        frow = qdb('SELECT assigned_class FROM faculty WHERE id=?',(fac_f,),one=True)
        if frow:
            conds.append('s.class_name=?'); params.append(frow['assigned_class'])
    if conds:
        sql += ' WHERE '+' AND '.join(conds)
    sql += ' GROUP BY s.id ORDER BY s.class_name, s.name'

    students = enrich(qdb(sql, params))
    if perf_f:
        students = [s for s in students if s['status']==perf_f]

    class_perf = qdb('''
        SELECT s.class_name, ROUND(AVG(m.marks),1) as avg_marks, COUNT(DISTINCT s.id) as cnt
        FROM students s LEFT JOIN marks m ON s.id=m.student_id
        GROUP BY s.class_name ORDER BY s.class_name
    ''')

    safe  = sum(1 for s in students if s['status']=='Safe')
    avg_c = sum(1 for s in students if s['status']=='Average')
    risk  = sum(1 for s in students if s['status']=='At Risk')
    total = len(students)
    overall_avg = round(sum(s['avg'] for s in students)/total,1) if total else 0

    top10  = sorted(students, key=lambda x: x['avg'], reverse=True)[:10]
    weak10 = sorted([s for s in students if s['avg']<40], key=lambda x: x['avg'])[:10]

    return render_template('dean_dashboard.html',
        students=students, all_classes=all_classes, all_faculties=all_faculties,
        cls_f=cls_f, fac_f=fac_f, perf_f=perf_f,
        class_perf=class_perf, safe=safe, avg_count=avg_c, risk=risk,
        total=total, overall_avg=overall_avg,
        top10=top10, weak10=weak10)

# ─────────────────────────────────────────
# STUDENT PROFILE (shared)
# ─────────────────────────────────────────

@app.route('/profile/<int:sid>')
@login_required
def student_profile(sid):
    # Students can only see own profile
    if session['role'] == 'student':
        own = qdb('SELECT id FROM students WHERE user_id=?',(session['user_id'],),one=True)
        if not own or own['id'] != sid:
            flash('Access denied.','error')
            return redirect(url_for('student_dashboard'))

    stu   = qdb('SELECT * FROM students WHERE id=?',(sid,),one=True)
    if not stu:
        flash('Student not found.','error')
        return redirect(url_for(session['role']+'_dashboard'))

    marks = qdb('SELECT * FROM marks WHERE student_id=? ORDER BY subject',(sid,))
    total = round(sum(m['marks'] for m in marks),1)
    avg   = round(total/len(marks),1) if marks else 0

    return render_template('student_profile.html',
        stu=stu, marks=marks, total=total, avg=avg,
        status=status(avg), status_cls=status_cls(avg))

# ─────────────────────────────────────────
# JSON API — for dynamic chart updates
# ─────────────────────────────────────────

@app.route('/api/class-stats')
@login_required
def api_class_stats():
    cls_f = request.args.get('class','')
    sql = '''SELECT s.class_name,
                    ROUND(AVG(m.marks),1) as avg_marks,
                    COUNT(DISTINCT s.id) as cnt
             FROM students s LEFT JOIN marks m ON s.id=m.student_id'''
    if cls_f:
        sql += f" WHERE s.class_name='{cls_f}'"
    sql += ' GROUP BY s.class_name ORDER BY s.class_name'
    rows = qdb(sql)
    return jsonify({
        'labels': [r['class_name'] for r in rows],
        'avgs':   [r['avg_marks'] or 0 for r in rows],
        'counts': [r['cnt'] for r in rows],
    })

@app.route('/api/risk-distribution')
@login_required
def api_risk_distribution():
    cls_f = request.args.get('class','')
    sql = '''SELECT s.id, AVG(m.marks) as avg_marks
             FROM students s LEFT JOIN marks m ON s.id=m.student_id'''
    if cls_f:
        sql += f" WHERE s.class_name='{cls_f}'"
    sql += ' GROUP BY s.id'
    rows = qdb(sql)
    safe = sum(1 for r in rows if (r['avg_marks'] or 0) >= 80)
    avg  = sum(1 for r in rows if 40 <= (r['avg_marks'] or 0) < 80)
    risk = sum(1 for r in rows if (r['avg_marks'] or 0) < 40)
    return jsonify({'safe':safe,'average':avg,'risk':risk})

@app.context_processor
def inject_globals():
    logo_path = os.path.join(app.root_path, 'static', 'images', 'logo.png')
    return {'logo_exists': os.path.exists(logo_path)}

if __name__ == '__main__':
    app.run(debug=True, port=5000)
