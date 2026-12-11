from datetime import datetime,timezone
from io import BytesIO
import hashlib,os,time
import cv2,numpy as np
from PIL import Image

class DetectionError(ValueError):pass

def iou(a,b):
    x=max(a[0],b[0]);y=max(a[1],b[1]);right=min(a[0]+a[2],b[0]+b[2]);bottom=min(a[1]+a[3],b[1]+b[3])
    intersection=max(0,right-x)*max(0,bottom-y)
    return intersection/(a[2]*a[3]+b[2]*b[3]-intersection) if intersection else 0

def suppress(boxes,scores,threshold=.4):
    keep=[]
    for index in np.argsort(scores)[::-1][:100]:
        if all(iou(boxes[index],boxes[prior])<threshold for prior in keep):keep.append(int(index))
    return keep[:50]

class PeopleDetector:
    def __init__(self,min_score=.3,max_width=640):
        if not 0<=min_score<=3 or max_width not in (320,480,640):raise DetectionError('Use score0–3 and width320/480/640.')
        self.min_score=float(min_score);self.max_width=max_width
        cv2.ocl.setUseOpenCL(False)
        cv2.setNumThreads(2);self.hog=cv2.HOGDescriptor();weights=cv2.HOGDescriptor_getDefaultPeopleDetector();self.hog.setSVMDetector(weights)
        self.metadata={'model':'OpenCV default HOG + linear SVM pedestrian detector','opencv_version':cv2.__version__,'weights_sha256':hashlib.sha256(np.asarray(weights,dtype=np.float32).tobytes()).hexdigest(),'score_semantics':'Native SVM decision score, not calibrated confidence probability','min_score':min_score,'max_width':max_width}

    def detect(self,frame):
        if not isinstance(frame,np.ndarray) or frame.ndim!=3 or frame.shape[2]!=3 or frame.dtype!=np.uint8 or frame.shape[0]*frame.shape[1]>12_000_000:raise DetectionError('Use a BGR8 frame at most12megapixels.')
        h,w=frame.shape[:2]
        if not h or not w:raise DetectionError('Empty frame.')
        ratio=min(1,self.max_width/w);scaled=cv2.resize(frame,(max(1,int(w*ratio)),max(1,int(h*ratio)))) if ratio<1 else frame
        if scaled.shape[0]<128 or scaled.shape[1]<64:return []
        boxes,weights=self.hog.detectMultiScale(scaled,winStride=(8,8),padding=(8,8),scale=1.05,hitThreshold=0)
        scores=np.asarray(weights).reshape(-1)
        accepted=[i for i,score in enumerate(scores) if np.isfinite(score) and score>=self.min_score]
        candidate=[tuple(map(int,boxes[i])) for i in accepted];values=[float(scores[i]) for i in accepted]
        return [{'bbox':[int(v/ratio) for v in candidate[i]],'svm_score':values[i]} for i in suppress(candidate,values)]

def annotate(frame,detections):
    out=frame.copy()
    for item in detections:
        x,y,w,h=item['bbox'];cv2.rectangle(out,(x,y),(x+w,y+h),(60,190,235),2)
        cv2.putText(out,f"Person | SVM {item['svm_score']:.2f}",(x,max(20,y-8)),cv2.FONT_HERSHEY_SIMPLEX,.55,(60,190,235),2)
    return out

def image_bytes(payload):
    if not payload or len(payload)>8*1024*1024:raise DetectionError('Use an image up to8MB.')
    try:
        with Image.open(BytesIO(payload)) as header:
            if header.width*header.height>12_000_000:raise DetectionError('Image exceeds12megapixels.')
    except (OSError,Image.DecompressionBombError) as error:raise DetectionError('Invalid image header.') from error
    frame=cv2.imdecode(np.frombuffer(payload,dtype=np.uint8),cv2.IMREAD_COLOR)
    if frame is None:raise DetectionError('Image could not be decoded.')
    return frame

def observation(model,frame,index,source,source_time=None):
    start=time.perf_counter();detections=model.detect(frame);seconds=time.perf_counter()-start
    row={'observed_at_utc':datetime.now(timezone.utc).isoformat(),'source':source,'frame_index':index,'source_time_seconds':source_time,'people_in_frame':len(detections),'processing_seconds':seconds,'processing_fps':1/seconds if seconds>0 else None,'maximum_svm_score':max((d['svm_score'] for d in detections),default=None),'score_threshold':model.min_score,'max_width':model.max_width,'model_weights_sha256':model.metadata['weights_sha256']}
    return row,annotate(frame,detections)

def synthetic_frames(count=6):
    for i in range(count):
        frame=np.full((360,640,3),35,dtype=np.uint8);cv2.rectangle(frame,(40+i*15,140),(150+i*15,280),(60,70,90),-1)
        cv2.putText(frame,'SYNTHETIC GEOMETRY - NO ACTUAL PEOPLE',(20,40),cv2.FONT_HERSHEY_SIMPLEX,.6,(220,220,220),1)
        yield frame

def capture(model,input_source,on_frame,source='uploaded_video',max_frames=120,max_seconds=15,stride=3):
    if not 1<=max_frames<=300 or not 1<=max_seconds<=30 or not 1<=stride<=10:raise DetectionError('Invalid bounded capture settings.')
    webcam=source=='webcam'
    if webcam and input_source not in (0,1,2):raise DetectionError('Use local camera0–2.')
    cap=cv2.VideoCapture(input_source,cv2.CAP_DSHOW) if webcam and os.name=='nt' else cv2.VideoCapture(input_source)
    rows=[];read_count=0;ended=False;start=time.perf_counter()
    try:
        if not cap.isOpened():raise DetectionError('Camera/video unavailable, denied or unsupported. No synthetic substitute is presented.')
        fps=float(cap.get(cv2.CAP_PROP_FPS));expected=cap.get(cv2.CAP_PROP_FRAME_COUNT);width=cap.get(cv2.CAP_PROP_FRAME_WIDTH);height=cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        if width*height>12_000_000:raise DetectionError('Video resolution exceeds12megapixels.')
        while len(rows)<max_frames and time.perf_counter()-start<max_seconds:
            ok,frame=cap.read()
            if not ok:
                if webcam:raise DetectionError('Webcam frame unavailable; capture stopped.')
                if np.isfinite(expected) and expected>0 and read_count+1<expected:raise DetectionError('Video decoding ended before its declared frame count; file may be corrupt. Completion is not claimed.')
                ended=True;break
            index=read_count;read_count+=1
            if index%stride:continue
            timestamp=index/fps if np.isfinite(fps) and fps>0 and not webcam else None
            row,preview=observation(model,frame,index,source,timestamp);rows.append(row);on_frame(preview,row)
        if not rows:raise DetectionError('No analyzable frames were received.')
        return rows,{'read_frames':read_count,'analyzed_frames':len(rows),'wall_seconds':time.perf_counter()-start,'complete_video':ended and not webcam,'bounded_scan':webcam or not ended,'stride':stride}
    finally:cap.release()
