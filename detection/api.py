"""Loopback-only, RAM-session adapter for the unchanged native detector."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
import ipaddress, math, secrets, threading, time, tempfile
from urllib.parse import urlsplit
import cv2
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.formparsers import MultiPartParser, MultiPartException
from starlette.datastructures import UploadFile
from .engine import PeopleDetector, DetectionError, observation, synthetic_frames, capture, image_bytes
from .storage import private_home
from .reporting import csv_report, json_report

MAX_BYTES=50*1024*1024
MAX_REQUEST=MAX_BYTES+256*1024
COOKIE='vision_session'
WORKER=threading.Lock()
PAUSE_SECONDS=30
SOURCES=('synthetic_geometry','consented_photo','uploaded_video','webcam')
LIMITATIONS=['Counts are per analyzed frame, not unique tracked people.',
    'Native SVM margins are not calibrated confidence probabilities.',
    'HOG targets upright pedestrians; misses and false positives are possible.',
    'Synthetic geometry contains no actual people and is not an accuracy benchmark.',
    'History retains only the latest 500 observations per RAM session.',
    'Capture stops at frame boundaries; a blocked device read must return before release can finish.']

class BodyTooLarge(Exception):pass

class LocalBoundary:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type'] not in ('http','websocket'):return await self.app(scope,receive,send)
        if scope['type']=='websocket':return await send({'type':'websocket.close','code':1008})
        pairs=scope['headers'];headers={k.decode('latin1').lower():v.decode('latin1') for k,v in pairs}
        host=headers.get('host','')
        try:
            parsed=urlsplit('http://'+host)
            valid=parsed.hostname in ('localhost','127.0.0.1','::1') and not parsed.path and not parsed.query and not parsed.fragment and parsed.username is None and parsed.password is None and (parsed.port is None or 1<=parsed.port<=65535)
            valid=valid and ipaddress.ip_address(scope.get('client',('',0))[0]).is_loopback
        except (ValueError,TypeError):valid=False
        error=None
        if sum(k.lower()==b'host' for k,v in pairs)!=1 or not valid:error='Loopback host and client required.'
        elif any(k.startswith('x-forwarded-') or k=='forwarded' for k in headers):error='Proxy headers are not trusted.'
        elif headers.get('origin') is not None and headers['origin']!=scope.get('scheme','http')+'://'+host:error='Same-origin requests only.'
        elif headers.get('sec-fetch-site')=='cross-site':error='Cross-site requests refused.'
        if error:return await JSONResponse({'detail':error},status_code=403)(scope,receive,send)
        try:
            length=int(headers.get('content-length','0'))
            if length<0:raise ValueError()
            if length>MAX_REQUEST:return await JSONResponse({'detail':'Request exceeds 50 MB plus bounded multipart overhead.'},status_code=413)(scope,receive,send)
        except ValueError:return await JSONResponse({'detail':'Invalid content length.'},status_code=400)(scope,receive,send)
        total=0;started=False
        async def bounded():
            nonlocal total
            event=await receive()
            if event['type']=='http.request':
                total+=len(event.get('body',b''))
                if total>MAX_REQUEST:raise BodyTooLarge()
            return event
        async def secured(event):
            nonlocal started
            if event['type']=='http.response.start':
                started=True
                extra=[(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),(b'referrer-policy',b'no-referrer'),(b'content-security-policy',b"default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'")]
                if scope['path'].startswith('/api/'):extra.append((b'cache-control',b'no-store'))
                event={**event,'headers':list(event.get('headers',[]))+extra}
            await send(event)
        try:return await self.app(scope,bounded,secured)
        except BodyTooLarge:
            if not started:return await JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)(scope,receive,secured)

class Settings(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    min_score:float=Field(.3,ge=0,le=3)
    max_width:int=Field(640,strict=True)
    max_frames:int=Field(120,ge=1,le=300,strict=True)
    max_seconds:int=Field(15,ge=1,le=30,strict=True)
    stride:int=Field(3,ge=1,le=10,strict=True)
    camera_index:int=Field(0,ge=0,le=2,strict=True)
    consent:bool=False

    @field_validator('max_width')
    @classmethod
    def width(cls,value):
        if value not in (320,480,640):raise ValueError('Use width 320, 480 or 640.')
        return value

@dataclass
class Session:
    sid:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    csrf:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    touched:float=field(default_factory=time.monotonic)
    job:dict=field(default_factory=lambda:{'id':None,'status':'idle','source':None,'frames':0,'settings':Settings().model_dump(exclude={'consent'}),'capture_released':None})
    model:dict|None=None
    rows:list=field(default_factory=list)
    current:list=field(default_factory=list)
    summary:dict=field(default_factory=dict)
    preview:bytes|None=None
    preview_version:int=0
    cancel:threading.Event=field(default_factory=threading.Event)
    pause:threading.Event=field(default_factory=threading.Event)

class Interrupted(Exception):pass

class Sessions:
    def __init__(self,max_sessions,ttl,private_factory):
        if not 1<=max_sessions<=4 or not 1<=ttl<=1800:raise ValueError('Use 1–4 sessions and TTL 1–1800 seconds.')
        self.sessions={};self.lock=threading.RLock();self.max_sessions=max_sessions;self.ttl=ttl
        self.private_factory=private_factory
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='vision-native')
    def sweep(self):
        for s in list(self.sessions.values()):
            if time.monotonic()-s.touched>self.ttl:self.drop(s)
    def drop(self,s):
        s.cancel.set();s.pause.clear();s.preview=None;s.rows.clear();s.current.clear()
        self.sessions.pop(s.sid,None)
    def get(self,request,create=False):
        self.sweep();s=self.sessions.get(request.cookies.get(COOKIE))
        if s is None and create:
            if len(self.sessions)>=self.max_sessions:raise HTTPException(429,'Local session limit reached; wait for idle expiry.')
            s=Session();self.sessions[s.sid]=s
        if s is None:raise HTTPException(401,'Session expired. Reload to create a local session.')
        s.touched=time.monotonic()
        if request.method not in ('GET','HEAD','OPTIONS') and not secrets.compare_digest(request.headers.get('x-csrf-token',''),s.csrf):raise HTTPException(403,'Missing or invalid CSRF token.')
        return s
    def active(self,s):
        return self.sessions.get(s.sid) is s and not s.cancel.is_set() and time.monotonic()-s.touched<=self.ttl
    def boundary(self,s):
        with self.lock:
            if not self.active(s):raise Interrupted('Stop or session expiry requested.')
            if not s.pause.is_set():return
            s.job['status']='paused'
        deadline=time.monotonic()+PAUSE_SECONDS
        while s.pause.is_set():
            if not self.active(s):raise Interrupted('Stop or session expiry requested.')
            if time.monotonic()>=deadline:raise Interrupted('Pause exceeded 30 seconds; capture stopped.')
            s.cancel.wait(.05)
        with self.lock:
            if not self.active(s):raise Interrupted('Stop or session expiry requested.')
            s.job['status']='running'

def payload(s):
    rows=s.current;seconds=sum(r['processing_seconds'] for r in rows)
    summary={**s.summary,'analyzed_frames':len(rows),'latest_count':rows[-1]['people_in_frame'] if rows else None,
        'peak_count':max((r['people_in_frame'] for r in rows),default=None),
        'processing_fps':len(rows)/seconds if seconds>0 else None,
        'latency_ms':1000*seconds/len(rows) if rows else None,
        'maximum_svm_score':max((r['maximum_svm_score'] for r in rows if r['maximum_svm_score'] is not None),default=None)}
    return {'csrf_token':s.csrf,'job':dict(s.job),'summary':summary,'model':s.model,
        'preview_version':s.preview_version,'timeline':[dict(r) for r in rows[-30:]],
        'limits':{'sessions':4,'history_rows':500,'timeline_rows':30,'image_bytes':8*1024*1024,'video_bytes':MAX_BYTES,'image_pixels':12000000,'preview_bytes':2*1024*1024,'pause_seconds':30},'limitations':LIMITATIONS}

async def memory_upload(request,limit):
    if request.headers.get('content-type','').split(';',1)[0].strip().lower()!='multipart/form-data':raise HTTPException(415,'Use multipart/form-data with one file field.')
    parser=MultiPartParser(request.headers,request.stream(),max_files=1,max_fields=0,max_part_size=8192)
    parser.spool_max_size=MAX_REQUEST+1
    form=None
    try:
        form=await parser.parse();parts=list(form.multi_items())
        if len(parts)!=1 or parts[0][0]!='file' or not isinstance(parts[0][1],UploadFile):raise HTTPException(422,'Use exactly one file field.')
        raw=await parts[0][1].read(limit+1)
        if not raw or len(raw)>limit:raise HTTPException(413,'Empty upload or upload exceeds this source limit.')
        return raw
    except MultiPartException as error:raise HTTPException(422,'Invalid multipart fields.') from error
    except BaseException:
        for file in getattr(parser,'_files_to_close_on_error',[]):file.close()
        raise
    finally:
        if form is not None:await form.close()

def history_rows(s,start,end,source,page=1,page_size=20):
    if start>end or source not in ('',*SOURCES) or not 1<=page<=1000000 or not 1<=page_size<=100:raise DetectionError('Use ordered dates, supported source, positive page and page size 1–100.')
    rows=[dict(r) for r in reversed(s.rows) if start.isoformat()<=r['observed_at_utc'][:10]<=end.isoformat() and (not source or r['source']==source)]
    return rows,{'items':rows[(page-1)*page_size:page*page_size],'total':len(rows),'page':page,'page_size':page_size,'pages':math.ceil(len(rows)/page_size),'retained_limit':500}

def create_app(*,max_sessions=4,ttl=1800,frontend_dir=None,private_home_factory=private_home):
    sessions=Sessions(max_sessions,ttl,private_home_factory)
    @asynccontextmanager
    async def lifespan(app):
        yield
        with sessions.lock:
            for s in list(sessions.sessions.values()):sessions.drop(s)
        sessions.executor.shutdown(wait=True,cancel_futures=True)
    app=FastAPI(title='Vision Command local API',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.sessions=sessions;app.add_middleware(LocalBoundary)
    @app.exception_handler(DetectionError)
    async def invalid(request,error):return JSONResponse({'detail':str(error)},status_code=422)
    @app.exception_handler(BodyTooLarge)
    async def oversized(request,error):return JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)
    @app.get('/api/health')
    def health():return {'status':'ready','mode':'loopback_only','camera':'not probed by health','storage':'RAM; explicitly uploaded videos use guarded private storage'}
    @app.get('/api/state')
    def state(request:Request,response:Response):
        with sessions.lock:
            s=sessions.get(request,True);response.set_cookie(COOKIE,s.sid,httponly=True,samesite='strict',path='/api',max_age=ttl,secure=False);return payload(s)

    def reserve(s):
        # Refuse busy requests before modifying a running job or preview.
        if not WORKER.acquire(False):raise HTTPException(409,'One vision operation is already running. Stop it and wait for release.')

    def launch(s,settings,source,raw=None):
        s.cancel=threading.Event();s.pause=threading.Event();s.current=[];s.summary={'source':source,'bounded_scan':source in ('webcam','uploaded_video'),'complete_video':False};s.model=None;s.preview=None;s.preview_version+=1
        job={'id':secrets.token_hex(12),'status':'queued','source':source,'frames':0,'settings':settings.model_dump(exclude={'consent'}),'capture_released':False if source in ('webcam','uploaded_video') else None}
        s.job=job
        def run():
            path=None;release_confirmed=False;capture_started=False;outcome='failed'
            try:
                sessions.boundary(s)
                # All native model construction, decoding, preparation and inference
                # run in this one worker, never on the asynchronous request loop.
                model=PeopleDetector(settings.min_score,settings.max_width)
                class ObservedModel:
                    min_score=model.min_score;max_width=model.max_width;metadata=model.metadata
                    detections=[]
                    def detect(self,frame):
                        with sessions.lock:
                            if not sessions.active(s):raise Interrupted('Stop or session expiry requested.')
                        self.detections=model.detect(frame);return self.detections
                measured=ObservedModel()
                with sessions.lock:
                    if not sessions.active(s):raise Interrupted('Session ended before model preparation finished.')
                    s.model=dict(model.metadata);job['status']='running'
                def publish(preview,row):
                    # A stop during inference discards the unfinished result.
                    with sessions.lock:
                        if not sessions.active(s):raise Interrupted('Stop or session expiry requested.')
                    h,w=preview.shape[:2]
                    if max(h,w)>960:preview=cv2.resize(preview,None,fx=960/max(h,w),fy=960/max(h,w))
                    ok,jpeg=cv2.imencode('.jpg',preview,[cv2.IMWRITE_JPEG_QUALITY,75])
                    item={**row,'job_id':job['id'],'detections':measured.detections}
                    with sessions.lock:
                        if not sessions.active(s):raise Interrupted('Stop or session expiry requested.')
                        s.current.append(item);s.rows.append(item);s.rows=s.rows[-500:]
                        s.preview=jpeg.tobytes() if ok and jpeg.nbytes<=2*1024*1024 else None
                        s.preview_version+=1;job['frames']=len(s.current)
                    sessions.boundary(s)
                if source in ('webcam','uploaded_video'):
                    if source=='uploaded_video':
                        # Never trust the client filename or touch unrelated files.
                        root=Path(sessions.private_factory())
                        with tempfile.NamedTemporaryFile(prefix='vision-owned-',suffix='.video',dir=root,delete=False) as file:
                            path=Path(file.name);file.write(raw)
                        target=str(path)
                    else:target=settings.camera_index
                    try:
                        capture_started=True
                        _,summary=capture(measured,target,publish,source=source,max_frames=settings.max_frames,max_seconds=settings.max_seconds,stride=settings.stride)
                        release_confirmed=True
                    except (Interrupted,DetectionError):
                        # These controlled exceptions reached us only after the
                        # native capture finally returned successfully.
                        release_confirmed=True
                        raise
                else:
                    started=time.perf_counter()
                    frames=[image_bytes(raw)] if source=='consented_photo' else synthetic_frames(min(settings.max_frames,6))
                    for index,frame in enumerate(frames):
                        if time.perf_counter()-started>=settings.max_seconds:break
                        sessions.boundary(s);row,preview=observation(measured,frame,index,source);publish(preview,row)
                    summary={'analyzed_frames':len(s.current),'wall_seconds':time.perf_counter()-started,'complete_video':False,'bounded_scan':False}
                with sessions.lock:
                    if sessions.active(s):s.summary=summary;outcome='completed'
                    else:outcome='stopped'
            except Interrupted as error:
                outcome='stopped'
                with sessions.lock:job['detail']=str(error)
            except Exception as error:
                with sessions.lock:
                    job['detail']=str(error) if isinstance(error,DetectionError) else 'Local analysis failed. No substitute result is presented.'
            finally:
                # Native capture's finally has completed before this point. Its
                # owned file can now be removed, including on interruption.
                if path is not None and (release_confirmed or not capture_started):
                    try:path.unlink(missing_ok=True)
                    except OSError:
                        with sessions.lock:job['cleanup_error']='Owned temporary video could not be removed; review guarded private storage.'
                with sessions.lock:
                    if source in ('webcam','uploaded_video'):
                        job['capture_released']=release_confirmed
                        if not release_confirmed:job['release_detail']='Capture release could not be confirmed; no release claim is made.'
                    s.pause.clear()
                    WORKER.release();job['status']=outcome
        try:sessions.executor.submit(run)
        except RuntimeError:
            job['status']='failed';WORKER.release();raise HTTPException(503,'Vision worker unavailable.')
        return payload(s)

    @app.post('/api/jobs/synthetic',status_code=202)
    def synthetic(body:Settings,request:Request):
        with sessions.lock:
            s=sessions.get(request);reserve(s);return launch(s,body,'synthetic_geometry')
    @app.post('/api/jobs/webcam',status_code=202)
    def webcam(body:Settings,request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if body.consent is not True:raise HTTPException(403,'Explicit consent of everyone visible is required before opening the local camera.')
            reserve(s);return launch(s,body,'webcam')

    async def upload(request,source,consent,min_score,max_width,max_frames,max_seconds,stride):
        with sessions.lock:
            s=sessions.get(request)
            if consent is not True:raise HTTPException(403,'Explicit consent or appropriate lawful basis is required before parsing media.')
            try:settings=Settings(min_score=min_score,max_width=max_width,max_frames=max_frames,max_seconds=max_seconds,stride=stride,consent=True)
            except ValueError as error:raise HTTPException(422,'Use score 0–3, width 320/480/640 and bounded capture settings.') from error
            reserve(s)
        try:raw=await memory_upload(request,8*1024*1024 if source=='consented_photo' else MAX_BYTES)
        except BaseException:WORKER.release();raise
        with sessions.lock:
            if sessions.sessions.get(s.sid) is not s or time.monotonic()-s.touched>sessions.ttl:WORKER.release();raise HTTPException(409,'Session ended during upload; media discarded.')
            return launch(s,settings,source,raw)
    @app.post('/api/jobs/image',status_code=202)
    async def image(request:Request,consent:bool=False,min_score:float=.3,max_width:int=640):
        return await upload(request,'consented_photo',consent,min_score,max_width,1,15,1)
    @app.post('/api/jobs/video',status_code=202)
    async def video(request:Request,consent:bool=False,min_score:float=.3,max_width:int=640,max_frames:int=120,max_seconds:int=15,stride:int=3):
        return await upload(request,'uploaded_video',consent,min_score,max_width,max_frames,max_seconds,stride)

    @app.post('/api/job/{action}')
    def control(action:str,request:Request):
        with sessions.lock:
            s=sessions.get(request);status=s.job['status']
            if action not in ('pause','resume','stop'):raise HTTPException(404,'Unknown control.')
            if status not in ('queued','running','pausing','paused','stopping'):raise HTTPException(409,'No active analysis job.')
            if action=='stop':s.cancel.set();s.pause.clear();s.job['status']='stopping'
            elif action=='pause':
                if status not in ('queued','running','pausing','paused'):raise HTTPException(409,'Job is stopping.')
                s.pause.set()
                if status!='paused':s.job['status']='pausing'
            else:
                if status not in ('paused','pausing'):raise HTTPException(409,'Job is not paused.')
                s.pause.clear();s.job['status']='running'
            return payload(s)
    @app.get('/api/preview')
    def preview(request:Request):
        with sessions.lock:
            s=sessions.get(request)
            if s.preview is None:raise HTTPException(404,'No current analyzed frame preview.')
            return Response(s.preview,media_type='image/jpeg')
    @app.get('/api/history')
    def history(request:Request,start:date=date(1970,1,1),end:date=date(9999,12,31),source:str='',page:int=1,page_size:int=20):
        with sessions.lock:return history_rows(sessions.get(request),start,end,source,page,page_size)[1]
    @app.get('/api/export.{kind}')
    def export(kind:str,request:Request,start:date=date(1970,1,1),end:date=date(9999,12,31),source:str=''):
        if kind not in ('csv','json'):raise HTTPException(404,'Use CSV or JSON.')
        with sessions.lock:
            s=sessions.get(request);rows,_=history_rows(s,start,end,source)
            if not rows:raise HTTPException(409,'No observations match these filters.')
            models={r['job_id']:{'weights_sha256':r['model_weights_sha256'],'min_score':r['score_threshold'],'max_width':r['max_width']} for r in rows}
            data=csv_report(rows) if kind=='csv' else json_report(rows,{'jobs':models},{'exported_rows':len(rows),'retained_limit':500,'source_filter':source,'start':str(start),'end':str(end)})
        return Response(data,media_type='text/csv' if kind=='csv' else 'application/json',headers={'Content-Disposition':f'attachment; filename="vision-observations.{kind}"'})
    @app.delete('/api/session')
    def clear(request:Request,response:Response):
        with sessions.lock:s=sessions.get(request);sessions.drop(s)
        response.delete_cookie(COOKIE,path='/api');return {'status':'cleared','detail':'RAM data cleared; capture cancellation requested. Release follows native capture finally.'}
    build=Path(frontend_dir) if frontend_dir else Path(__file__).resolve().parents[1]/'frontend'/'dist'
    if (build/'assets').is_dir():app.mount('/assets',StaticFiles(directory=build/'assets'),name='assets')
    @app.get('/{path:path}')
    def frontend(path:str):
        if path=='api' or path.startswith('api/') or '..' in Path(path).parts or '\\' in path:raise HTTPException(404,'Unknown path.')
        if not (build/'index.html').is_file():return JSONResponse({'detail':'Build the frontend first.'},status_code=503)
        candidate=(build/path).resolve()
        if build.resolve() in candidate.parents and candidate.is_file():return FileResponse(candidate)
        return FileResponse(build/'index.html',headers={'Cache-Control':'no-cache'})
    return app

app=create_app()
