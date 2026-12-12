"""Isolated adapter regressions. No physical webcam or existing private data."""
from datetime import date
from pathlib import Path
import csv, io, json, threading, time
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from detection import api


def wait(client, statuses=('completed','failed','stopped'), timeout=10):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        state=client.get('/api/state').json()
        if state['job']['status'] in statuses:return state
        time.sleep(.02)
    raise AssertionError('Native job did not reach expected status')

@pytest.fixture
def setup(tmp_path):
    calls=[]
    def private():calls.append(True);return tmp_path
    app=api.create_app(private_home_factory=private)
    with TestClient(app,base_url='http://127.0.0.1:8604',client=('127.0.0.1',42100)) as client:
        initial=client.get('/api/state').json()
        client.headers['x-csrf-token']=initial['csrf_token']
        yield client,app,calls,tmp_path


def test_idle_and_boundary_and_auth(setup):
    client,app,calls,_=setup
    state=client.get('/api/state').json()
    assert state['model'] is None and state['summary']['latest_count'] is None
    assert state['summary']['processing_fps'] is None and state['summary']['latency_ms'] is None
    assert state['job']['settings']['min_score']==.3 and state['job']['settings']['max_width']==640
    assert client.get('/api/preview').status_code==404 and not calls
    assert client.get('/api/health').json()['camera']=='not probed by health'
    for headers in ({'Host':'evil.example'},{'Origin':'https://evil.example'},{'X-Forwarded-For':'127.0.0.1'},{'Forwarded':'for=127.0.0.1'},{'Sec-Fetch-Site':'cross-site'}):
        assert client.get('/api/state',headers=headers).status_code==403
    token=client.headers.pop('x-csrf-token')
    assert client.post('/api/jobs/synthetic',json={}).status_code==403
    client.headers['x-csrf-token']=token
    assert client.post('/api/jobs/webcam',json={}).status_code==403
    assert client.post('/api/jobs/image',content=b'invalid').status_code==403
    assert client.post('/api/jobs/video',content=b'invalid').status_code==403
    assert client.get('/api/export.json').status_code==409


def test_real_native_geometry_and_exact_filtered_exports(setup):
    client,app,calls,_=setup
    assert client.post('/api/jobs/synthetic',json={}).status_code==202
    state=wait(client)
    assert state['job']['status']=='completed' and state['summary']['analyzed_frames']==6
    assert state['summary']['processing_fps']>0 and state['summary']['latency_ms']>0
    assert len(state['model']['weights_sha256'])==64 and not calls
    rows=client.get('/api/history?source=synthetic_geometry').json()['items']
    assert len(rows)==6 and all(r['source']=='synthetic_geometry' for r in rows)
    assert all(r['people_in_frame']==len(r['detections']) for r in rows)
    assert all(r['score_threshold']==.3 and r['max_width']==640 for r in rows)
    assert client.get('/api/preview').headers['content-type']=='image/jpeg'
    report=client.get('/api/export.json?source=synthetic_geometry').json()
    assert report['observations']==rows
    exported=list(csv.DictReader(io.StringIO(client.get('/api/export.csv?source=synthetic_geometry').text)))
    assert [r['frame_index'] for r in exported]==[str(r['frame_index']) for r in rows]
    assert report['summary']['exported_rows']==6
    assert client.get('/api/history?source=webcam').json()['items']==[]
    assert client.get('/api/export.csv?source=webcam').status_code==409
    assert client.get('/api/history?page_size=2&page=2').json()['items']==rows[2:4]


def test_controls_and_invalid_inputs(setup):
    client,_,calls,_=setup
    for body in ({'min_score':-1},{'min_score':4},{'max_width':800},{'max_width':True},{'max_frames':301},{'max_seconds':31},{'stride':0},{'camera_index':3},{'extra':True}):
        assert client.post('/api/jobs/synthetic',json=body).status_code==422
    assert client.post('/api/jobs/image?consent=true&min_score=nan',files={'file':('x.png',b'x')}).status_code==422
    assert client.post('/api/jobs/image?consent=true',files={'wrong':('x.png',b'x')}).status_code==422
    assert client.post('/api/jobs/image?consent=true',files={'file':('x.png',b'x')},data={'field':'not allowed'}).status_code==422
    assert client.post('/api/jobs/image?consent=true',files={'file':('x.png',b'x'*(8*1024*1024+1))}).status_code==413
    assert client.post('/api/jobs/image?consent=true',files={'file':('x.png',b'not an image')}).status_code==202
    assert wait(client)['job']['status']=='failed'
    assert not calls
    for path in ('/api/history?source=wrong','/api/history?page_size=101','/api/history?start=2026-02-02&end=2026-01-01'):
        assert client.get(path).status_code==422
    # A failed/stopped previous job must not poison a subsequent upload.
    ok,encoded=cv2.imencode('.png',np.zeros((240,320,3),dtype=np.uint8));assert ok
    assert client.post('/api/jobs/image?consent=true&max_width=320&min_score=1.2',files={'file':('../../ignored.png',encoded.tobytes())}).status_code==202
    state=wait(client);assert state['job']['status']=='completed'
    assert state['summary']['latest_count']==0 and state['summary']['maximum_svm_score'] is None
    assert state['model']['min_score']==1.2 and state['model']['max_width']==320


class ControlledCapture:
    def __init__(self):self.released=threading.Event();self.reads=0
    def isOpened(self):return True
    def get(self,key):
        return {cv2.CAP_PROP_FPS:10,cv2.CAP_PROP_FRAME_WIDTH:320,cv2.CAP_PROP_FRAME_HEIGHT:240}.get(key,0)
    def read(self):
        time.sleep(.015);self.reads+=1
        return True,np.zeros((240,320,3),dtype=np.uint8)
    def release(self):self.released.set()

@pytest.fixture
def camera(monkeypatch):
    captures=[]
    def create(*args):
        cap=ControlledCapture();captures.append(cap);return cap
    monkeypatch.setattr(cv2,'VideoCapture',create)
    return captures


def test_pause_resume_busy_stop_release(setup,camera):
    client,app,_,_=setup
    assert client.post('/api/jobs/webcam',json={'consent':True,'max_seconds':30,'max_frames':300,'stride':1}).status_code==202
    wait(client,('running',))
    before=client.post('/api/job/pause').json()
    paused=wait(client,('paused',));count=paused['job']['frames'];job_id=paused['job']['id']
    assert paused['job']['capture_released'] is False
    time.sleep(.08);assert client.get('/api/state').json()['job']['frames']==count
    assert client.post('/api/jobs/synthetic',json={}).status_code==409
    assert client.post('/api/jobs/image?consent=true',files={'file':('x',b'x')}).status_code==409
    now=client.get('/api/state').json()
    assert now['job']['id']==job_id and now['job']['status']=='paused' and now['preview_version']==paused['preview_version']
    assert client.post('/api/job/resume').status_code==200
    deadline=time.monotonic()+5
    while client.get('/api/state').json()['job']['frames']==count and time.monotonic()<deadline:time.sleep(.02)
    assert client.get('/api/state').json()['job']['frames']>count
    stopped=client.post('/api/job/stop').json();assert stopped['job']['status']=='stopping'
    final=wait(client)
    assert final['job']['status']=='stopped' and final['job']['capture_released'] is True
    assert camera[0].released.is_set()
    assert client.post('/api/job/resume').status_code==409
    assert client.post('/api/jobs/synthetic',json={'max_frames':1}).status_code==202
    assert wait(client)['job']['status']=='completed'


def test_session_ownership_clear_and_capture_cleanup(setup,camera):
    client,app,_,_=setup
    assert client.post('/api/jobs/webcam',json={'consent':True,'max_seconds':30,'stride':1}).status_code==202
    wait(client,('running',))
    client.post('/api/job/pause');wait(client,('paused',))
    with TestClient(app,base_url='http://127.0.0.1:8604',client=('127.0.0.1',42101)) as other:
        assert other.get('/api/preview').status_code==401
        own=other.get('/api/state').json();other.headers['x-csrf-token']=own['csrf_token']
        assert other.get('/api/preview').status_code==404
        assert other.get('/api/history').json()['items']==[]
        assert other.post('/api/job/stop').status_code==409
        assert client.delete('/api/session').status_code==200
        assert camera[0].released.wait(5)
        assert client.get('/api/preview').status_code==401


def test_expiry_stops_paused_capture(setup,camera):
    client,app,_,_=setup
    client.post('/api/jobs/webcam',json={'consent':True,'max_seconds':30,'stride':1})
    wait(client,('running',));client.post('/api/job/pause');wait(client,('paused',))
    with app.state.sessions.lock:
        session=next(iter(app.state.sessions.sessions.values()));session.touched-=1900
        app.state.sessions.sweep()
    assert camera[0].released.wait(5) and session.preview is None and not session.rows
    assert client.get('/api/history').status_code==401


def test_bounded_history_and_identical_export_filters(setup):
    client,app,_,_=setup
    client.post('/api/jobs/synthetic',json={'max_frames':1});wait(client)
    with app.state.sessions.lock:
        s=next(iter(app.state.sessions.sessions.values()));row=dict(s.rows[0])
        s.rows=[{**row,'frame_index':i,'source':'synthetic_geometry' if i%2 else 'consented_photo'} for i in range(500)]
    data=client.get('/api/history?source=consented_photo&page_size=100').json()
    assert data['total']==250 and data['retained_limit']==500 and data['pages']==3
    rows=client.get('/api/export.json?source=consented_photo').json()['observations']
    paged=[]
    for page in (1,2,3):paged+=client.get(f'/api/history?source=consented_photo&page_size=100&page={page}').json()['items']
    assert rows==paged and len(rows)==250
    client.post('/api/jobs/synthetic',json={'max_frames':1});wait(client)
    assert client.get('/api/history').json()['total']==500


def test_actual_video_owned_tempfile_cleanup(setup):
    client,app,calls,tmp=setup
    unrelated=tmp/'preserve.txt';unrelated.write_text('preserve')
    fixture=tmp/'generated.avi'
    writer=cv2.VideoWriter(str(fixture),cv2.VideoWriter_fourcc(*'MJPG'),10,(320,240))
    assert writer.isOpened()
    try:
        for _ in range(9):writer.write(np.zeros((240,320,3),dtype=np.uint8))
    finally:writer.release()
    raw=fixture.read_bytes();fixture.unlink()
    result=client.post('/api/jobs/video?consent=true&max_seconds=10',files={'file':('../../preserve.txt',raw,'video/x-msvideo')})
    assert result.status_code==202
    state=wait(client)
    assert state['job']['status']=='completed' and state['job']['capture_released'] is True
    assert state['summary']['analyzed_frames']==3 and state['summary']['complete_video'] is True
    assert state['summary']['latest_count']==0 and calls
    assert [p.name for p in tmp.iterdir()]==['preserve.txt'] and unrelated.read_text()=='preserve'
    assert all(r['source']=='uploaded_video' for r in client.get('/api/history').json()['items'])


def test_video_stop_cleanup_only_after_release(setup,camera):
    client,app,calls,tmp=setup
    keep=tmp/'keep';keep.write_text('existing')
    client.post('/api/jobs/video?consent=true&max_seconds=30&stride=1',files={'file':('ignored.mp4',b'controlled fixture')})
    wait(client,('running',));client.post('/api/job/pause');wait(client,('paused',))
    assert len(list(tmp.glob('vision-owned-*')))==1
    client.post('/api/job/stop');state=wait(client)
    assert state['job']['capture_released'] and camera[0].released.is_set()
    assert not list(tmp.glob('vision-owned-*')) and keep.read_text()=='existing'


def test_no_private_storage_for_unconsented_media(setup):
    client,app,calls,_=setup
    assert client.post('/api/jobs/video',files={'file':('x.mp4',b'x')}).status_code==403
    assert not calls
    assert client.post('/api/jobs/video?consent=true',files={'file':('x.mp4',b'')}).status_code==413
    assert not calls


def test_pause_bound_and_session_limit_without_hardware(monkeypatch):
    sessions=api.Sessions(1,1,lambda:None)
    s=api.Session();sessions.sessions[s.sid]=s;s.pause.set();s.touched-=2
    try:
        with pytest.raises(api.Interrupted):sessions.boundary(s)
        s.touched=time.monotonic();sessions.ttl=1800
        monkeypatch.setattr(api,'PAUSE_SECONDS',.02)
        with pytest.raises(api.Interrupted,match='Pause exceeded'):sessions.boundary(s)
        with pytest.raises(ValueError):api.Sessions(5,1,lambda:None)
        with pytest.raises(ValueError):api.Sessions(1,1801,lambda:None)
    finally:sessions.executor.shutdown()


def test_actual_session_capacity(setup):
    client,_,_,_=setup
    for _ in range(3):
        client.cookies.clear();assert client.get('/api/state').status_code==200
    client.cookies.clear();assert client.get('/api/state').status_code==429


def test_pause_wait_is_excluded_from_inference_measurements(setup,monkeypatch):
    # Controlled clock/model fixture verifies timer scope, not hardware speed.
    from types import SimpleNamespace
    import detection.engine as native
    client,app,_,_=setup
    clock=[0.0]
    class ControlledDetector:
        def __init__(self,min_score,max_width):
            self.min_score=min_score;self.max_width=max_width
            self.metadata={'weights_sha256':'0'*64,'model':'controlled timing fixture'}
        def detect(self,frame):
            clock[0]+=.125
            return []
    original=api.Sessions.boundary
    def boundary(owner,session):
        clock[0]+=10.0  # stand-in for waiting at a safe frame boundary
        return original(owner,session)
    monkeypatch.setattr(api,'PeopleDetector',ControlledDetector)
    monkeypatch.setattr(api.Sessions,'boundary',boundary)
    monkeypatch.setattr(native,'time',SimpleNamespace(perf_counter=lambda:clock[0]))
    assert client.post('/api/jobs/synthetic',json={'max_frames':1}).status_code==202
    result=wait(client)
    assert result['job']['status']=='completed'
    assert result['timeline'][0]['processing_seconds']==pytest.approx(.125)
    assert result['summary']['latency_ms']==pytest.approx(125)
