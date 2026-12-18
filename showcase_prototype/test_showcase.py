import os, tempfile
from fastapi.testclient import TestClient

def test_judge_flow_and_rbac(monkeypatch):
    path=tempfile.mktemp(suffix='.db')
    monkeypatch.setenv('DEMO_DB_PATH',path)
    from app import app
    with TestClient(app) as client:
        assert client.get('/health').status_code==200
        def login(email):
            r=client.post('/api/login',json={'email':email,'password':'Demo@12345'})
            assert r.status_code==200
            return {'Authorization':'Bearer '+r.json()['access_token']}
        admin=login('admin@ycce.edu')
        assert client.post('/api/mentors/allocate',headers=admin,json={}).json()['capacity_violations']==0
        risk=client.post('/api/risk/recompute',headers=admin,json={})
        assert risk.status_code==200 and risk.json()['at_risk_students']>0
        generated=client.post('/api/schedule/generate',headers=admin,json={})
        assert generated.status_code==200 and generated.json()['conflicts']==0
        schedule=client.get('/api/schedule',headers=admin).json()
        assert len(schedule)==18
        first=schedule[0]
        repair=client.post('/api/schedule/disrupt',headers=admin,json={'kind':'ROOM','target_id':first['room_id'],'slot_id':first['slot_id']})
        assert repair.status_code==200 and repair.json()['conflicts']==0
        assert client.get('/api/audit',headers=admin).status_code==200
        student=login('student@ycce.edu')
        assert len(client.get('/api/students',headers=student).json())==1
        assert client.post('/api/mentors/allocate',headers=student,json={}).status_code==403
        assert len(client.get('/api/risk/flags',headers=student).json())<=len(client.get('/api/risk/flags',headers=admin).json())
        mentor=login('mentor@ycce.edu')
        assert len(client.get('/api/students',headers=mentor).json())>0
        assert client.get('/api/audit',headers=mentor).status_code==403
        hod=login('hod@ycce.edu')
        assert len(client.get('/api/students',headers=hod).json())==40
        assert client.get('/api/audit',headers=hod).status_code==200
    if os.path.exists(path): os.remove(path)
