"""CTRL_FREAKS ED-04 showcase prototype. Self-contained SQLite demo; not production deployment."""
from __future__ import annotations
import base64, hashlib, hmac, json, os, secrets, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv('DEMO_DB_PATH', ROOT / 'showcase.db'))
SECRET = os.getenv('DEMO_SECRET', 'local-showcase-secret-change-before-deployment').encode()
app = FastAPI(title='CTRL_FREAKS | ED-04 Campus ERP', version='1.0.0')

@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback(); raise
    finally: con.close()

def pw_hash(p): return hashlib.pbkdf2_hmac('sha256', p.encode(), b'ctrl-freaks-demo', 160000).hex()
def token_make(user):
    payload = json.dumps({'uid':user['id'],'role':user['role'],'exp':int(time.time())+8*3600},separators=(',',':')).encode()
    body=base64.urlsafe_b64encode(payload).decode().rstrip('=')
    sig=base64.urlsafe_b64encode(hmac.new(SECRET,body.encode(),hashlib.sha256).digest()).decode().rstrip('=')
    return body+'.'+sig

def current_user(authorization: Optional[str]):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Login required')
    try:
        body,sig=authorization[7:].split('.',1)
        expected=base64.urlsafe_b64encode(hmac.new(SECRET,body.encode(),hashlib.sha256).digest()).decode().rstrip('=')
        if not hmac.compare_digest(sig,expected): raise ValueError()
        payload=json.loads(base64.urlsafe_b64decode(body+'='*((4-len(body)%4)%4)))
        if payload['exp'] < time.time(): raise ValueError()
        with db() as c: user=c.execute('SELECT id,name,email,role,department_id FROM users WHERE id=?',(payload['uid'],)).fetchone()
        if not user: raise ValueError()
        return dict(user)
    except Exception: raise HTTPException(401,'Invalid or expired session')

def require(user, *roles):
    if user['role'] not in roles: raise HTTPException(403,'Insufficient permissions')

def audit(c,user,action,entity,entity_id=None):
    c.execute('INSERT INTO audit(user_id,role,action,entity,entity_id,created_at) VALUES(?,?,?,?,?,?)',(user['id'],user['role'],action,entity,str(entity_id or ''),int(time.time())))

def init_db():
  with db() as c:
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password_hash TEXT,role TEXT,department_id INTEGER);
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY,user_id INTEGER,roll_no TEXT,department_id INTEGER,semester INTEGER,section TEXT,cgpa REAL,prev_cgpa REAL,attendance REAL,prev_attendance REAL,internal_avg REAL,prev_internal REAL,backlogs INTEGER,mentor_id INTEGER);
    CREATE TABLE IF NOT EXISTS mentors(id INTEGER PRIMARY KEY,user_id INTEGER,department_id INTEGER,capacity INTEGER);
    CREATE TABLE IF NOT EXISTS flags(id INTEGER PRIMARY KEY,student_id INTEGER,kind TEXT,severity TEXT,reason TEXT,active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS rooms(id INTEGER PRIMARY KEY,name TEXT,capacity INTEGER);
    CREATE TABLE IF NOT EXISTS faculty(id INTEGER PRIMARY KEY,name TEXT,department_id INTEGER);
    CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY,day TEXT,period INTEGER);
    CREATE TABLE IF NOT EXISTS classes(id INTEGER PRIMARY KEY,course TEXT,student_group TEXT,group_size INTEGER,faculty_id INTEGER,room_id INTEGER,slot_id INTEGER);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,user_id INTEGER,role TEXT,action TEXT,entity TEXT,entity_id TEXT,created_at INTEGER);
    ''')
    if c.execute('SELECT COUNT(*) FROM users').fetchone()[0]: return
    # Four demo identities; synthetic records are clearly labelled as demo data.
    depts=[1,2]
    accounts=[('Demo Student','student@ycce.edu','STUDENT',1),('Demo Mentor','mentor@ycce.edu','MENTOR',1),('Demo HOD','hod@ycce.edu','HOD',1),('Demo Admin','admin@ycce.edu','ADMIN',None)]
    for name,email,role,dept in accounts: c.execute('INSERT INTO users(name,email,password_hash,role,department_id) VALUES(?,?,?,?,?)',(name,email,pw_hash('Demo@12345'),role,dept))
    for i in range(1,7):
      c.execute('INSERT INTO mentors(id,user_id,department_id,capacity) VALUES(?,?,?,?)',(i,2 if i==1 else 0,1 if i<=3 else 2,15))
      c.execute('INSERT INTO faculty(id,name,department_id) VALUES(?,?,?)',(i,f'Faculty {i}',1 if i<=3 else 2))
    import random
    r=random.Random(404)
    for i in range(1,61):
      dept=1 if i<=40 else 2
      att=r.randint(78,98); prevatt=min(100,att+r.randint(-4,8)); cgpa=round(r.uniform(5.5,9.5),2); prev=round(cgpa+r.uniform(-.3,.5),2)
      # planted cohort: first 8 have clear risk signals
      if i<=3: att=65+i; prevatt=91; 
      if 4<=i<=5: cgpa=round(prev-.8,2)
      if 6<=i<=8: pass
      internal= r.randint(45,88); prevint=r.randint(45,88); backlog=0
      if i in (6,7,8): backlog=2
      uid=(c.execute('SELECT id FROM users WHERE email=?',('student@ycce.edu',)).fetchone()[0] if i==1 else c.execute('INSERT INTO users(name,email,password_hash,role,department_id) VALUES(?,?,?,?,?)',(f'Student {i:03}',f's{i:03}@student.ycce.edu',pw_hash('Student@123'), 'STUDENT',dept)).lastrowid)
      c.execute('INSERT INTO students(id,user_id,roll_no,department_id,semester,section,cgpa,prev_cgpa,attendance,prev_attendance,internal_avg,prev_internal,backlogs,mentor_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(i,uid,f'YCCE{i:04}',dept,(i%8)+1,'A',cgpa,prev,att,prevatt,internal,prevint,backlog,None))
    for i in range(1,11): c.execute('INSERT INTO rooms VALUES(?,?,?)',(i,f'Room {i:02}',40 if i<8 else 25))
    for i,day in enumerate(['MON','TUE','WED','THU','FRI']):
      for p in range(1,7): c.execute('INSERT INTO slots(day,period) VALUES(?,?)',(day,p))
    # Six groups x three classes = 18 classes. Seed an intentionally empty schedule; generate live.
    for g in range(1,7):
      for k in range(1,4):
        fac=((g+k-2)%6)+1
        c.execute('INSERT INTO classes(course,student_group,group_size,faculty_id) VALUES(?,?,?,?)',(f'Course {k}',f'DEPT{1 if g<=4 else 2}-S{(g%8)+1}-A',28,fac))

def risk_eval(s):
  flags=[]
  if s['attendance'] is not None and s['attendance']<75: flags.append(('ATTENDANCE','HIGH' if s['attendance']<65 else 'MED',f'Attendance is {s["attendance"]:.1f}%, below 75%'))
  if s['prev_attendance'] is not None and s['attendance'] is not None and s['prev_attendance']-s['attendance']>15: flags.append(('ATTENDANCE_DROP','MED',f'Attendance dropped {s["prev_attendance"]-s["attendance"]:.1f} percentage points'))
  if s['prev_internal'] and s['internal_avg'] is not None:
    drop=(s['prev_internal']-s['internal_avg'])/s['prev_internal']*100
    if drop>20: flags.append(('MARKS','HIGH' if s['internal_avg']<40 else 'MED',f'Internal average dropped {drop:.1f}%'))
  if s['internal_avg'] is not None and s['internal_avg']<40: flags.append(('MARKS_LOW','HIGH',f'Internal average is {s["internal_avg"]:.1f}%, below 40%'))
  if s['cgpa'] is not None and s['prev_cgpa'] is not None and s['prev_cgpa']-s['cgpa']>=.5: flags.append(('CGPA','MED',f'CGPA declined by {s["prev_cgpa"]-s["cgpa"]:.2f}'))
  if s['backlogs']>=2: flags.append(('BACKLOG','HIGH',f'{s["backlogs"]} active backlogs'))
  at_risk=any(x[1]=='HIGH' for x in flags) or sum(x[1]=='MED' for x in flags)>=2
  return flags,at_risk

def conflict_check(rows, rooms):
  issues=[]; seen=set(); cap={x['id']:x['capacity'] for x in rooms}
  for x in rows:
    for key in [('room_id',x['room_id']),('faculty_id',x['faculty_id']),('group',x['student_group'])]:
      marker=(key[0],key[1],x['slot_id'])
      if marker in seen: issues.append(f'{key[0]} clash at slot {x["slot_id"]}')
      seen.add(marker)
    if x['group_size']>cap.get(x['room_id'],0): issues.append(f'Room capacity violation for class {x["id"]}')
  return issues

def build_schedule(c):
  classes=[dict(x) for x in c.execute('SELECT * FROM classes ORDER BY (SELECT COUNT(*) FROM classes z WHERE z.student_group=classes.student_group) DESC,id')]
  rooms=[dict(x) for x in c.execute('SELECT * FROM rooms ORDER BY capacity,id')]
  facs=[dict(x) for x in c.execute('SELECT * FROM faculty ORDER BY id')]
  slots=[dict(x) for x in c.execute('SELECT * FROM slots ORDER BY id')]
  assigned=[]
  def search(i):
    if i==len(classes): return True
    cl=classes[i]
    for sl in slots:
      for room in rooms:
       if room['capacity']<cl['group_size']: continue
       for f in facs:
        if f['id']!=cl['faculty_id']: continue
        if any(a['slot_id']==sl['id'] and (a['room_id']==room['id'] or a['faculty_id']==f['id'] or a['student_group']==cl['student_group']) for a in assigned): continue
        assigned.append({'id':cl['id'],'course':cl['course'],'student_group':cl['student_group'],'group_size':cl['group_size'],'faculty_id':f['id'],'room_id':room['id'],'slot_id':sl['id']})
        if search(i+1): return True
        assigned.pop()
    return False
  if not search(0): raise HTTPException(409,'No conflict-free timetable exists for the current constraints')
  return assigned

@app.on_event('startup')
def startup(): init_db()

@app.get('/health')
def health(): return {'status':'ok','database':'sqlite-demo','prototype':True}

class Login(BaseModel): email:str; password:str
class DisruptionIn(BaseModel): kind:str; target_id:int; slot_id:int

@app.post('/api/login')
def login(body:Login):
  with db() as c: u=c.execute('SELECT * FROM users WHERE email=?',(body.email.lower(),)).fetchone()
  if not u or not hmac.compare_digest(u['password_hash'],pw_hash(body.password)): raise HTTPException(401,'Incorrect email or password')
  return {'access_token':token_make(dict(u)),'user':{'id':u['id'],'name':u['name'],'email':u['email'],'role':u['role']}}

@app.get('/api/me')
def me(authorization:Optional[str]=Header(None)): return current_user(authorization)

@app.get('/api/dashboard')
def dashboard(authorization:Optional[str]=Header(None)):
  u=current_user(authorization)
  with db() as c:
    if u['role']=='STUDENT':
      s=c.execute('SELECT * FROM students WHERE user_id=?',(u['id'],)).fetchone()
      if not s: return {'role':u['role'],'my_profile':None,'my_flags':[]}
      f=c.execute('SELECT * FROM flags WHERE student_id=? AND active=1',(s['id'],)).fetchall()
      return {'role':u['role'],'my_profile':dict(s),'my_flags':[dict(x) for x in f]}
    if u['role']=='MENTOR':
      mentor=c.execute('SELECT id FROM mentors WHERE user_id=?',(u['id'],)).fetchone(); mid=mentor['id'] if mentor else -1
      mentees=c.execute('SELECT COUNT(*) FROM students WHERE mentor_id=?',(mid,)).fetchone()[0]
      flagged=c.execute('SELECT COUNT(DISTINCT f.student_id) FROM flags f JOIN students s ON s.id=f.student_id WHERE f.active=1 AND s.mentor_id=?',(mid,)).fetchone()[0]
      scheduled=c.execute('SELECT COUNT(*) FROM classes WHERE slot_id IS NOT NULL AND faculty_id=?',(mid,)).fetchone()[0]
      return {'role':u['role'],'at_risk':flagged,'mentees':mentees,'scheduled_classes':scheduled}
    if u['role']=='HOD':
      dept=c.execute('SELECT COUNT(*) FROM students WHERE department_id=?',(u['department_id'],)).fetchone()[0]
      flagged=c.execute('SELECT COUNT(DISTINCT f.student_id) FROM flags f JOIN students s ON s.id=f.student_id WHERE f.active=1 AND s.department_id=?',(u['department_id'],)).fetchone()[0]
      scheduled=c.execute('SELECT COUNT(*) FROM classes WHERE slot_id IS NOT NULL AND student_group LIKE ?',(f'DEPT{u["department_id"]}-%',)).fetchone()[0]
      return {'role':u['role'],'department_students':dept,'at_risk':flagged,'scheduled_classes':scheduled}
    total=c.execute('SELECT COUNT(*) FROM students').fetchone()[0]
    flagged=c.execute('SELECT COUNT(DISTINCT student_id) FROM flags WHERE active=1').fetchone()[0]
    mentors=c.execute('SELECT COUNT(*) FROM mentors').fetchone()[0]
    scheduled=c.execute('SELECT COUNT(*) FROM classes WHERE slot_id IS NOT NULL').fetchone()[0]
    return {'role':u['role'],'total_students':total,'at_risk':flagged,'mentors':mentors,'scheduled_classes':scheduled,'timetable_conflicts':0 if scheduled else None}

@app.get('/api/students')
def students(authorization:Optional[str]=Header(None)):
  u=current_user(authorization)
  with db() as c:
    if u['role']=='STUDENT': rows=c.execute('SELECT s.*,u.name FROM students s JOIN users u ON u.id=s.user_id WHERE s.user_id=?',(u['id'],)).fetchall()
    elif u['role']=='MENTOR':
      mentor=c.execute('SELECT id FROM mentors WHERE user_id=?',(u['id'],)).fetchone(); mid=mentor['id'] if mentor else -1
      rows=c.execute('SELECT s.*,u.name FROM students s JOIN users u ON u.id=s.user_id WHERE s.mentor_id=?',(mid,)).fetchall()
    elif u['role']=='HOD': rows=c.execute('SELECT s.*,u.name FROM students s JOIN users u ON u.id=s.user_id WHERE s.department_id=?',(u['department_id'],)).fetchall()
    else: rows=c.execute('SELECT s.*,u.name FROM students s JOIN users u ON u.id=s.user_id').fetchall()
    return [dict(x) for x in rows]

@app.post('/api/mentors/allocate')
def allocate(authorization:Optional[str]=Header(None)):
  u=current_user(authorization); require(u,'ADMIN')
  with db() as c:
    mentors=[dict(x) for x in c.execute('SELECT * FROM mentors ORDER BY department_id,id')]
    students=[dict(x) for x in c.execute('SELECT * FROM students ORDER BY department_id,id')]
    loads={m['id']:0 for m in mentors}; mapping={}
    for s in students:
      choices=[m for m in mentors if m['department_id']==s['department_id'] and loads[m['id']]<m['capacity']]
      if not choices: continue
      m=min(choices,key=lambda x:(loads[x['id']],x['id'])); mapping[s['id']]=m['id']; loads[m['id']]+=1
    if len(mapping)!=len(students): raise HTTPException(409,f'Insufficient mentor capacity: {len(students)-len(mapping)} students unallocated')
    for sid,mid in mapping.items(): c.execute('UPDATE students SET mentor_id=? WHERE id=?',(mid,sid))
    audit(c,u,'ALLOCATE_MENTORS','students',len(mapping))
    return {'allocated':len(mapping),'mentor_loads':loads,'capacity_violations':0}

@app.post('/api/risk/recompute')
def recompute(authorization:Optional[str]=Header(None)):
  u=current_user(authorization); require(u,'ADMIN')
  with db() as c:
    rows=c.execute('SELECT * FROM students').fetchall(); c.execute('UPDATE flags SET active=0')
    count=0; at_risk=0
    for row in rows:
      s=dict(row); flags,isrisk=risk_eval(s); at_risk+=int(isrisk)
      for kind,sev,reason in flags:
        c.execute('INSERT INTO flags(student_id,kind,severity,reason,active) VALUES(?,?,?,?,1)',(s['id'],kind,sev,reason)); count+=1
    audit(c,u,'RECOMPUTE_RISK','students',len(rows))
    return {'students_scanned':len(rows),'flags_created':count,'at_risk_students':at_risk,'rules':'deterministic-thresholds'}

@app.get('/api/risk/flags')
def risk_flags(authorization:Optional[str]=Header(None)):
  u=current_user(authorization)
  with db() as c:
    q='SELECT f.*,u.name,s.roll_no FROM flags f JOIN students s ON s.id=f.student_id JOIN users u ON u.id=s.user_id WHERE f.active=1'
    params=[]
    if u['role']=='STUDENT': q+=' AND s.user_id=?'; params=[u['id']]
    elif u['role']=='MENTOR':
      mentor=c.execute('SELECT id FROM mentors WHERE user_id=?',(u['id'],)).fetchone(); q+=' AND s.mentor_id=?'; params=[mentor['id'] if mentor else -1]
    elif u['role']=='HOD': q+=' AND s.department_id=?'; params=[u['department_id']]
    return [dict(x) for x in c.execute(q+' ORDER BY CASE severity WHEN "HIGH" THEN 1 WHEN "MED" THEN 2 ELSE 3 END,student_id',params)]

@app.post('/api/schedule/generate')
def schedule_generate(authorization:Optional[str]=Header(None)):
  u=current_user(authorization); require(u,'ADMIN')
  with db() as c:
    assignments=build_schedule(c)
    for a in assignments: c.execute('UPDATE classes SET room_id=?,slot_id=? WHERE id=?',(a['room_id'],a['slot_id'],a['id']))
    audit(c,u,'GENERATE_TIMETABLE','classes',len(assignments))
    rooms=[dict(x) for x in c.execute('SELECT * FROM rooms')]
    issues=conflict_check([dict(x) for x in c.execute('SELECT * FROM classes')],rooms)
    if issues: raise HTTPException(500,'Independent timetable check failed: '+ '; '.join(issues))
    return {'scheduled':len(assignments),'conflicts':len(issues),'entries':assignments}

@app.get('/api/schedule')
def schedule_get(authorization:Optional[str]=Header(None)):
  u=current_user(authorization)
  with db() as c:
    q='SELECT cl.*,r.name room_name,r.capacity room_capacity,sl.day,sl.period,f.name faculty_name FROM classes cl LEFT JOIN rooms r ON r.id=cl.room_id LEFT JOIN slots sl ON sl.id=cl.slot_id LEFT JOIN faculty f ON f.id=cl.faculty_id WHERE cl.slot_id IS NOT NULL'
    params=[]
    if u['role']=='STUDENT':
      s=c.execute('SELECT department_id,semester,section FROM students WHERE user_id=?',(u['id'],)).fetchone()
      if not s: return []
      q+=' AND cl.student_group=?'; params=[f'DEPT{s["department_id"]}-S{s["semester"]}-{s["section"]}']
    elif u['role']=='MENTOR':
      mentor=c.execute('SELECT id FROM mentors WHERE user_id=?',(u['id'],)).fetchone(); q+=' AND cl.faculty_id=?'; params=[mentor['id'] if mentor else -1]
    elif u['role']=='HOD': q+=' AND cl.student_group LIKE ?'; params=[f'DEPT{u["department_id"]}-%']
    rows=c.execute(q+' ORDER BY sl.id,cl.room_id',params).fetchall()
    return [dict(x) for x in rows]

@app.post('/api/schedule/disrupt')
def disrupt(body:DisruptionIn,authorization:Optional[str]=Header(None)):
  u=current_user(authorization); require(u,'ADMIN')
  if body.kind not in ('ROOM','FACULTY'): raise HTTPException(422,'kind must be ROOM or FACULTY')
  with db() as c:
    field='room_id' if body.kind=='ROOM' else 'faculty_id'
    affected=c.execute(f'SELECT * FROM classes WHERE {field}=? AND slot_id=?',(body.target_id,body.slot_id)).fetchall()
    if not affected: return {'moved':0,'conflicts':0,'message':'No classes affected by this disruption'}
    rooms=[dict(x) for x in c.execute('SELECT * FROM rooms')]; slots=[dict(x) for x in c.execute('SELECT * FROM slots')]; facs=[dict(x) for x in c.execute('SELECT * FROM faculty')]
    all_rows=[dict(x) for x in c.execute('SELECT * FROM classes')]; moved=[]
    for entry in affected:
      e=dict(entry); chosen=None
      for sl in slots:
       for room in rooms:
        for fac in facs:
         if body.kind=='ROOM' and room['id']==body.target_id and sl['id']==body.slot_id: continue
         if body.kind=='FACULTY' and fac['id']==body.target_id and sl['id']==body.slot_id: continue
         if room['capacity']<e['group_size'] or fac['id']!=e['faculty_id']: continue
         collision=any(x['id']!=e['id'] and x['slot_id']==sl['id'] and (x['room_id']==room['id'] or x['faculty_id']==fac['id'] or x['student_group']==e['student_group']) for x in all_rows)
         if not collision: chosen=(room,sl,fac); break
        if chosen: break
       if chosen: break
      if not chosen: raise HTTPException(409,f'Cannot safely repair class {e["id"]}; no feasible alternative')
      room,sl,fac=chosen; c.execute('UPDATE classes SET room_id=?,slot_id=? WHERE id=?',(room['id'],sl['id'],e['id']))
      all_rows=[dict(x) for x in c.execute('SELECT * FROM classes')]
      moved.append({'class_id':e['id'],'from_room':e['room_id'],'to_room':room['id'],'from_slot':e['slot_id'],'to_slot':sl['id']})
    final=[dict(x) for x in c.execute('SELECT * FROM classes')]; issues=conflict_check(final,rooms)
    if issues: raise HTTPException(500,'Repair validation failed: '+'; '.join(issues))
    audit(c,u,'REPAIR_TIMETABLE','classes',len(moved))
    return {'moved':len(moved),'changes':moved,'conflicts':len(issues),'unaffected_entries_preserved':True}

@app.get('/api/audit')
def audit_list(authorization:Optional[str]=Header(None)):
  u=current_user(authorization); require(u,'ADMIN','HOD')
  with db() as c:
    if u['role']=='HOD':
      rows=c.execute('SELECT a.* FROM audit a JOIN users usr ON usr.id=a.user_id WHERE usr.department_id=? ORDER BY a.id DESC LIMIT 100',(u['department_id'],)).fetchall()
    else:
      rows=c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100').fetchall()
    return [dict(x) for x in rows]

@app.get('/',response_class=HTMLResponse)
def home(): return HTML

HTML=r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CTRL_FREAKS | Campus ERP</title><style>
:root{--bg:#0b1020;--panel:#141c30;--panel2:#1b2740;--text:#edf3ff;--muted:#9aabc8;--line:#293650;--cyan:#5de1d0;--blue:#7198ff;--red:#ff7889;--yellow:#f4c96b}*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 15% 0%,#1b3151 0,#0b1020 40%);color:var(--text);font:14px Inter,system-ui,Arial}.wrap{max-width:1320px;margin:auto;padding:26px}.top{display:flex;justify-content:space-between;align-items:center;gap:20px;margin-bottom:24px}.brand{font-size:20px;font-weight:800;letter-spacing:.5px}.brand span{color:var(--cyan)}.muted{color:var(--muted)}.pill{border:1px solid var(--line);padding:7px 11px;border-radius:99px;color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.card{background:linear-gradient(145deg,#17233a,#121a2d);border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 12px 35px #0002}.stat{font-size:30px;font-weight:800;margin-top:10px}.label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:1px}.layout{display:grid;grid-template-columns:1.3fr .7fr;gap:14px;margin-top:14px}.sectionhead{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px}h2{font-size:16px;margin:0}button{background:var(--cyan);color:#071522;border:0;padding:10px 13px;border-radius:9px;font-weight:750;cursor:pointer;margin:3px}button.secondary{background:#263754;color:var(--text);border:1px solid #3b4d6d}button.warn{background:#f4c96b}button:disabled{opacity:.5;cursor:wait}input,select{background:#0e1729;color:var(--text);border:1px solid var(--line);padding:11px;border-radius:9px;width:100%;margin:6px 0}.login{max-width:420px;margin:9vh auto}.login h1{font-size:28px}.row{display:flex;gap:8px;align-items:center}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{text-align:left;padding:10px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-size:11px;text-transform:uppercase}.tag{border-radius:99px;padding:4px 8px;font-size:11px;font-weight:800}.HIGH{background:#4c2435;color:#ff9baa}.MED{background:#4c3b1e;color:#ffd987}.LOW{background:#1d3d3a;color:#8ef0d7}.actions{display:flex;flex-wrap:wrap;gap:4px}.notice{padding:10px;border-radius:10px;background:#172d43;color:#b8d9ff;margin:12px 0}.error{background:#492534;color:#ffd5dd}.hidden{display:none}.small{font-size:12px}.schedule{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}.day{background:#0e1729;border:1px solid var(--line);border-radius:10px;padding:10px;min-height:130px}.classitem{background:#233451;padding:8px;border-radius:8px;margin:7px 0;font-size:12px}.footer{margin:22px 0;color:var(--muted);font-size:11px}@media(max-width:850px){.grid{grid-template-columns:repeat(2,1fr)}.layout{grid-template-columns:1fr}.schedule{grid-template-columns:1fr 1fr}}@media(max-width:520px){.wrap{padding:14px}.grid{grid-template-columns:1fr 1fr}.top{align-items:flex-start;flex-direction:column}}
</style></head><body><div class="wrap"><div class="top"><div><div class="brand">CTRL<span>_FREAKS</span> <span style="color:#edf3ff">/ CAMPUS ERP</span></div><div class="muted small">YCCE HACKumbh 2026 · Problem ED-04</div></div><div class="row"><span id="who" class="pill">Not signed in</span><button id="logout" class="secondary hidden" onclick="logout()">Sign out</button></div></div>
<div id="login" class="card login"><div class="label">Secure access portal</div><h1>Welcome back.</h1><p class="muted">Sign in to your role-specific campus workspace.</p><input id="email" placeholder="Email" value="admin@ycce.edu"><input id="password" type="password" placeholder="Password" value="Demo@12345"><button style="width:100%;margin:8px 0" onclick="login()">Sign in →</button><div id="loginmsg" class="muted small">Demo password: Demo@12345 · Student demo password: Student@123</div><div class="notice small">Prototype uses synthetic demonstration records. Do not enter real student information.</div></div>
<div id="app" class="hidden"><div id="msg" class="notice hidden"></div><div class="grid" id="stats"></div><div class="layout"><div class="card"><div class="sectionhead"><div><div class="label">Live operations</div><h2>Control centre</h2></div><span class="pill" id="rolepill">ROLE</span></div><div id="actions" class="actions"></div><div class="sectionhead" style="margin-top:20px"><h2>Student risk overview</h2><button class="secondary" onclick="loadFlags()">Refresh</button></div><div class="tablewrap"><table><thead><tr><th>Student</th><th>Roll no.</th><th>Risk type</th><th>Severity</th><th>Reason</th></tr></thead><tbody id="flags"></tbody></table></div></div><div class="card"><div class="sectionhead"><div><div class="label">System integrity</div><h2>Verification snapshot</h2></div><span class="tag LOW">LIVE</span></div><div id="checks"></div><div class="sectionhead" style="margin-top:18px"><h2>Recent audit activity</h2><button class="secondary" onclick="loadAudit()">Refresh</button></div><div id="audit" class="small muted">Admin/HOD only</div></div></div>
<div class="card" style="margin-top:14px"><div class="sectionhead"><div><div class="label">Academic operations</div><h2>Timetable</h2></div><button class="secondary" onclick="loadSchedule()">Refresh timetable</button></div><div id="schedule" class="muted">Generate a timetable to view the weekly schedule.</div></div>
<div class="card" style="margin-top:14px"><div class="sectionhead"><h2>Student directory</h2><span class="muted small">Backend-scoped results</span></div><div class="tablewrap"><table><thead><tr><th>Name</th><th>Roll no.</th><th>Department</th><th>Semester</th><th>Attendance</th><th>CGPA</th><th>Backlogs</th></tr></thead><tbody id="students"></tbody></table></div></div></div><div class="footer">CTRL_FREAKS · ED-04 · Showcase prototype · Synthetic demo data · Local demo authentication</div></div></div>
<script>
let token='',me=null;const $=id=>document.getElementById(id);async function api(path,opts={}){let r=await fetch(path,{...opts,headers:{'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{}),...(opts.headers||{})}});let d=await r.json().catch(()=>({detail:'Unexpected response'}));if(!r.ok)throw Error(d.detail||r.statusText);return d}function msg(t,err=false){$('msg').textContent=t;$('msg').className='notice'+(err?' error':'');$('msg').classList.remove('hidden')}async function login(){try{let d=await api('/api/login',{method:'POST',body:JSON.stringify({email:$('email').value,password:$('password').value})});token=d.access_token;me=d.user;sessionStorage.setItem('ed04token',token);await showApp()}catch(e){$('loginmsg').textContent=e.message;$('loginmsg').style.color='var(--red)'}}async function showApp(){ $('login').classList.add('hidden');$('app').classList.remove('hidden');$('logout').classList.remove('hidden');$('who').textContent=me.name;$('rolepill').textContent=me.role;await Promise.all([loadDashboard(),loadStudents(),loadFlags(),loadSchedule(),loadAudit()]);buildActions()}function logout(){token='';me=null;sessionStorage.removeItem('ed04token');$('app').classList.add('hidden');$('login').classList.remove('hidden');$('logout').classList.add('hidden');$('who').textContent='Not signed in'}function buildActions(){let role=me.role,items=[];if(role==='ADMIN')items=[['Allocate mentors','/api/mentors/allocate'],['Recompute risk flags','/api/risk/recompute'],['Generate timetable','/api/schedule/generate'],['Simulate room outage','disrupt'],['Run integrity check','verify']];else if(role==='HOD'||role==='MENTOR')items=[['Recompute risk flags','/api/risk/recompute']];$('actions').innerHTML='';items.forEach(([label,act])=>{let b=document.createElement('button');b.textContent=label;b.onclick=()=>action(act);$('actions').appendChild(b)})}async function action(act){try{if(act==='disrupt'){let sched=await api('/api/schedule');if(!sched.length)throw Error('Generate the timetable first');let x=sched[0];let d=await api('/api/schedule/disrupt',{method:'POST',body:JSON.stringify({kind:'ROOM',target_id:x.room_id,slot_id:x.slot_id})});msg('Disruption repaired. '+d.moved+' class(es) moved; '+d.conflicts+' conflicts.');}else if(act==='verify'){let [s,f]=await Promise.all([api('/api/schedule'),api('/api/risk/flags')]);let conflicts=checkSchedule(s);msg('Independent browser verification: '+(conflicts.length?'FAIL — '+conflicts.join('; '):'PASS — zero timetable conflicts')+'. '+f.length+' active risk flags currently visible.');}else{let d=await api(act,{method:'POST',body:'{}'});msg(JSON.stringify(d));}await Promise.all([loadDashboard(),loadStudents(),loadFlags(),loadSchedule(),loadAudit()])}catch(e){msg(e.message,true)}}async function loadDashboard(){let d=await api('/api/dashboard');let entries=me.role==='STUDENT'?[['Your attendance',d.my_profile?.attendance+'%'],['Your CGPA',d.my_profile?.cgpa],['Active flags',d.my_flags?.length||0],['Semester',d.my_profile?.semester]]:me.role==='MENTOR'?[['Students',d.total_students],['At risk',d.at_risk],['My mentees',d.mentees],['Scheduled classes',d.scheduled_classes]]:me.role==='HOD'?[['Department students',d.department_students],['At risk',d.at_risk],['Scheduled classes',d.scheduled_classes],['Role',d.role]]:[['Total students',d.total_students],['At-risk students',d.at_risk],['Mentors',d.mentors],['Scheduled classes',d.scheduled_classes]];$('stats').innerHTML=entries.map(([k,v])=>`<div class="card"><div class="label">${k}</div><div class="stat">${v??'—'}</div></div>`).join('')}async function loadStudents(){let d=await api('/api/students');$('students').innerHTML=d.slice(0,100).map(s=>`<tr><td>${s.name}</td><td>${s.roll_no}</td><td>${s.department_id}</td><td>${s.semester}</td><td>${s.attendance}%</td><td>${s.cgpa}</td><td>${s.backlogs}</td></tr>`).join('')||'<tr><td colspan="7">No scoped student records</td></tr>'}async function loadFlags(){let d=await api('/api/risk/flags');$('flags').innerHTML=d.map(f=>`<tr><td>${f.name}</td><td>${f.roll_no}</td><td>${f.kind}</td><td><span class="tag ${f.severity}">${f.severity}</span></td><td>${f.reason}</td></tr>`).join('')||'<tr><td colspan="5" class="muted">No active flags. Admin can recompute risk.</td></tr>';$('checks').innerHTML=`<p>Active flags visible: <b>${d.length}</b></p><p>Role scope: <b>${me.role}</b></p><p>Risk engine: <span class="tag LOW">RULE-BASED</span></p>`}function checkSchedule(rows){let seen=new Set(),issues=[];for(let x of rows){for(let [k,v] of [['room',x.room_id],['faculty',x.faculty_id],['group',x.student_group]]){let key=k+':'+v+':'+x.slot_id;if(seen.has(key))issues.push(k+' clash');seen.add(key)}if(x.group_size>x.room_capacity)issues.push('capacity violation')}return issues}async function loadSchedule(){let d=await api('/api/schedule');if(!d.length){$('schedule').textContent='No timetable generated yet. Admin can generate it from Control Centre.';return}let days=['MON','TUE','WED','THU','FRI'];$('schedule').innerHTML='<div class="schedule">'+days.map(day=>`<div class="day"><b>${day}</b>${d.filter(x=>x.day===day).map(x=>`<div class="classitem"><b>${x.course}</b><br>${x.student_group}<br>${x.faculty_name} · ${x.room_name}<br>Period ${x.period}</div>`).join('')}</div>`).join('')+'</div><p class="small muted">Independent constraint check: '+(checkSchedule(d).length?'Issues detected':'0 clashes · room capacity valid')+'</p>'}async function loadAudit(){if(!['ADMIN','HOD'].includes(me.role)){$('audit').textContent='Not available for this role.';return}try{let d=await api('/api/audit');$('audit').innerHTML=d.slice(0,7).map(x=>`<p>${x.action} · ${x.entity} · ${new Date(x.created_at*1000).toLocaleTimeString()}</p>`).join('')||'No activity yet'}catch(e){$('audit').textContent=e.message}}(async()=>{let t=sessionStorage.getItem('ed04token');if(t){token=t;try{me=await api('/api/me');await showApp()}catch(e){logout()}}})();
</script></body></html>'''
