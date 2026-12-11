from pathlib import Path
import time,tempfile
import cv2,pandas as pd,streamlit as st
from detection.engine import PeopleDetector,DetectionError,synthetic_frames,observation,capture,image_bytes
from detection.storage import private_home
from detection.reporting import csv_report,json_report

st.set_page_config(page_title='Human Detection · Vision Desk',page_icon='◉',layout='wide')
st.markdown('''<style>.stApp{background:#f8f6f1}header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"]{background:#28313e}[data-testid="stSidebar"] *{color:#f0f3f7}[data-testid="stSidebar"] input,[data-testid="stSidebar"] button,[data-testid="stSidebar"] button *{color:#29313e}
.hero{background:linear-gradient(110deg,#28313e,#49576b);color:white;padding:30px 34px;border-radius:18px;margin:8px 0 20px}.hero h1{font-size:38px;color:white}.hero p{color:#e1e8f1;max-width:780px}.tag{font-size:12px;letter-spacing:2px;font-weight:700;color:#f4ca8b}
[data-testid="stMetric"]{background:white;padding:18px;border:1px solid #e4e0d8;border-radius:14px}[data-testid="stMetricValue"]{font-size:30px}[data-testid="stCaptionContainer"] p{color:#59616c !important}[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:#d0dbe9 !important}
</style>''',unsafe_allow_html=True)
with st.sidebar:
    st.title('◉ Vision Desk');st.caption('CPU HUMAN DETECTION');st.divider()
    source=st.radio('Observation source',['Synthetic geometry test','Consented photograph','Uploaded video','Local webcam'])
    score=st.slider('Minimum native SVM score',0.,3.,.3,.1)
    width=st.selectbox('Processing width (pixels)',[320,480,640],index=2)
    st.caption('Lower width reduces work; small/distant people can be missed. Scores are not probabilities.\n\nRebuilt portfolio edition · No paid API')
key=(score,width)
if st.session_state.get('model_key')!=key:st.session_state.model=PeopleDetector(score,width);st.session_state.model_key=key;st.session_state.latest=[];st.session_state.summary={};st.session_state.completed=False
if st.session_state.get('last_source')!=source:st.session_state.last_source=source;st.session_state.latest=[];st.session_state.summary={};st.session_state.completed=False;st.session_state.last_preview=None
model=st.session_state.model
if 'history' not in st.session_state:st.session_state.history=[]
if 'latest' not in st.session_state:st.session_state.latest=[]
latest=st.session_state.latest
st.markdown('<div class="hero"><div class="tag">VISION DESK · LOCAL PEDESTRIAN ANALYTICS</div><h1>Observe the scene.<br>Understand the limits.</h1><p>CPU-based person detection, actual model scores, frame-level counts, and transparent processing evidence. No identity recognition or cloud video API.</p></div>',unsafe_allow_html=True)
st.caption('Selected source: '+source+' · Synthetic inputs are never labelled actual people or camera measurements')
a,b,c,d=st.columns(4);a.metric('Analyzed frames',len(latest));b.metric('Latest frame count',latest[-1]['people_in_frame'] if latest else 'Unavailable');c.metric('Peak frame occupancy',max((r['people_in_frame'] for r in latest),default=0) if latest else 'Unavailable');d.metric('Processing FPS',f"{len(latest)/sum(r['processing_seconds'] for r in latest):.1f}" if latest else 'Unavailable')
tabs=st.tabs(['Detection desk','Session history','Reports & methods'])

def save(rows,summary):
    st.session_state.latest=rows;st.session_state.summary=summary;st.session_state.history=(st.session_state.history+rows)[-500:]
    st.session_state.completed=True;st.rerun()

with tabs[0]:
    st.subheader('Inspect actual detector output')
    if st.session_state.get('completed'):st.success('Analysis completed within the stated bounds. Read its source and scope below.')
    st.info('Counts represent people detected per analyzed frame, not unique tracked people. SVM scores are native decision margins, not calibrated confidence percentages. HOG is strongest for upright pedestrians.')
    live=st.empty();status=st.empty()
    def display(frame,row):
        st.session_state.last_preview=frame
        live.image(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB),caption=f"{row['source']} · frame{row['frame_index']} · detected{row['people_in_frame']} · processing{row['processing_fps']:.1f} FPS",width='stretch')
        status.caption('Only this preview is displayed; images are not included in history/exports.')
    try:
        if source=='Synthetic geometry test':
            st.warning('Generated shapes contain no actual people. This runs the real detector on synthetic negatives; it is not a person-detection accuracy evaluation.')
            if st.button('Run actual detector on synthetic test',type='primary'):
                start=time.perf_counter();rows=[]
                for index,frame in enumerate(synthetic_frames()):
                    row,preview=observation(model,frame,index,'synthetic_geometry');rows.append(row);display(preview,row)
                save(rows,{'source':'synthetic_geometry','wall_seconds':time.perf_counter()-start,'analyzed_frames':len(rows),'complete_video':False,'note':'Generated non-human geometry, not a real camera/video dataset'})
        elif source=='Consented photograph':
            consent=st.checkbox('I have consent or another appropriate lawful basis to process this photograph locally.')
            photo=st.file_uploader('Photograph up to8MB /12MP',type=['png','jpg','jpeg'])
            if st.button('Detect people in photograph',disabled=not consent or photo is None,type='primary'):
                row,preview=observation(model,image_bytes(photo.getvalue()),0,'consented_photo');display(preview,row)
                st.session_state.last_preview=preview;save([row],{'source':'consented_photo','analyzed_frames':1,'note':'No unique identity tracking'})
        elif source=='Uploaded video':
            st.write('Analyze at most120 sampled frames and15seconds of processing. Every third source frame is considered. Any partial result is labelled; original video files are not modified.')
            consent=st.checkbox('I have consent or another appropriate lawful basis to process this video locally.')
            video=st.file_uploader('Video up to50MB',type=['mp4','avi','mov','mkv'])
            if st.button('Analyze uploaded video',disabled=not consent or video is None,type='primary'):
                if video.size>50*1024*1024:raise DetectionError('Video exceeds50MB.')
                suffix=Path(video.name).suffix.lower()
                if suffix not in ('.mp4','.avi','.mov','.mkv'):raise DetectionError('Unsupported video extension.')
                path=None
                try:
                    with tempfile.NamedTemporaryFile(prefix='vision-owned-',suffix=suffix,dir=private_home(),delete=False) as file:file.write(video.getvalue());path=Path(file.name)
                    rows,summary=capture(model,str(path),display)
                finally:
                    if path is not None:path.unlink(missing_ok=True)
                save(rows,summary)
        else:
            st.write('The webcam belongs to the computer running this local server. Scan is bounded10seconds; no background capture.')
            consent=st.checkbox('Everyone visible has consented to this local camera scan; I will not use it for identity decisions.')
            camera=st.selectbox('Camera index',[0,1,2])
            if st.button('Scan webcam for10seconds',disabled=not consent,type='primary'):
                rows,summary=capture(model,camera,display,source='webcam',max_seconds=10,stride=1);save(rows,summary)
    except (DetectionError,cv2.error,OSError,RuntimeError) as error:st.error('Analysis stopped: '+str(error))
    if st.session_state.latest:
        summary=st.session_state.summary
        st.caption('Last result source: '+st.session_state.latest[-1]['source']+' · '+str(summary.get('analyzed_frames',len(st.session_state.latest)))+' analyzed frames')
        if summary.get('bounded_scan'):st.warning('Bounded/partial scan. These results do not represent every frame or an entire longer recording.')
        if st.session_state.get('last_preview') is not None:st.image(cv2.cvtColor(st.session_state.last_preview,cv2.COLOR_BGR2RGB),caption='Last detector output · source: '+st.session_state.latest[-1]['source']+' · session memory only',width='stretch')
        st.dataframe(pd.DataFrame(st.session_state.latest).drop(columns=['model_weights_sha256']).tail(20),hide_index=True,width='stretch')

with tabs[1]:
    st.subheader('Session processing history')
    st.caption('Retains the most recent500 frame observations in memory only. No images or identities in history. Older session entries are not retained; closing the session clears this nonpersistent history.')
    if st.session_state.history:st.dataframe(pd.DataFrame(st.session_state.history),hide_index=True,width='stretch')
    else:st.info('No observations yet. Select a source and run actual detection.')

with tabs[2]:
    st.subheader('Evidence, without invented confidence')
    st.json(model.metadata)
    st.write('OpenCV’s bundled HOG/linear SVM detector is a classical pretrained pedestrian baseline. It can miss seated, occluded, small, crowded or unusual poses and can produce false positives. This is not a safety-critical occupancy system or identity tracker.')
    if st.session_state.history:
        st.download_button('Download session CSV',csv_report(st.session_state.history),file_name='human_detection_observations.csv',mime='text/csv',on_click='ignore')
        st.download_button('Download evidence JSON',json_report(st.session_state.history,model.metadata,st.session_state.summary),file_name='human_detection_evidence.json',mime='application/json',on_click='ignore')
    else:st.info('Exports become available after actual processing.')
st.divider();st.caption('VISION DESK · Rebuilt portfolio edition · Actual processing, honest limitations')
