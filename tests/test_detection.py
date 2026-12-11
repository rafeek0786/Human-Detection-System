import json
import cv2,numpy as np,pytest
from detection.engine import PeopleDetector,DetectionError,suppress,iou,observation,capture,image_bytes,annotate
from detection.reporting import csv_report,json_report

@pytest.fixture(scope='module')
def detector():return PeopleDetector()

def test_actual_pretrained_detector_on_blank_negative(detector):
    assert not cv2.ocl.useOpenCL()
    blank=np.zeros((360,640,3),dtype=np.uint8)
    assert detector.detect(blank)==[]
    row,preview=observation(detector,blank,0,'synthetic_geometry')
    assert row['people_in_frame']==0 and row['source']=='synthetic_geometry'
    assert row['processing_seconds']>0 and row['processing_fps']>0 and row['maximum_svm_score'] is None
    assert len(detector.metadata['weights_sha256'])==64 and preview.shape==blank.shape

def test_nms_preserves_native_scores_and_coordinates():
    boxes=[(0,0,100,200),(5,5,100,200),(200,0,100,200)]
    assert iou(boxes[0],boxes[1])>.4
    assert suppress(boxes,[.8,.5,.6])==[0,2]

def test_resize_mapping_and_score_threshold(monkeypatch,detector):
    class FakeHog:
        def detectMultiScale(self,*a,**k):return [(10,20,64,128),(200,20,64,128)],np.array([1.25,.1])
    monkeypatch.setattr(detector,'hog',FakeHog())
    result=detector.detect(np.zeros((720,1280,3),dtype=np.uint8))
    assert result==[{'bbox':[20,40,128,256],'svm_score':1.25}]
    image=annotate(np.zeros((720,1280,3),dtype=np.uint8),result);assert image.any()

def test_actual_generated_video_processing_and_release(tmp_path):
    path=tmp_path/'generated_negative.avi';writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),10,(320,240))
    assert writer.isOpened(),'MJPG codec needed for this actual video fixture'
    try:
        for _ in range(9):writer.write(np.zeros((240,320,3),dtype=np.uint8))
    finally:writer.release()
    seen=[];rows,summary=capture(PeopleDetector(),str(path),lambda image,row:seen.append(row),source='synthetic_fixture',max_seconds=10,stride=3)
    assert len(rows)==3 and len(seen)==3 and summary['complete_video']
    assert all(row['people_in_frame']==0 for row in rows)
    assert [row['source_time_seconds'] for row in rows]==pytest.approx([0,.3,.6])
    path.unlink();assert not path.exists()  # Windows capture must release its handle.

def test_capture_cleanup_when_unavailable_or_callback_fails(monkeypatch):
    class FakeCapture:
        released=False
        def isOpened(self):return True
        def get(self,p):return 0
        def read(self):return True,np.zeros((240,320,3),dtype=np.uint8)
        def release(self):self.released=True
    cap=FakeCapture();monkeypatch.setattr(cv2,'VideoCapture',lambda *a:cap)
    def fail(*a):raise DetectionError('Injected failure')
    with pytest.raises(DetectionError):capture(PeopleDetector(),0,fail,source='webcam')
    assert cap.released
    cap.released=False;cap.isOpened=lambda:False
    with pytest.raises(DetectionError):capture(PeopleDetector(),0,fail,source='webcam')
    assert cap.released

def test_bounds_and_image_validation(detector):
    for frame in (None,np.zeros((20,20)),np.zeros((20,20,3),dtype=float)):
        with pytest.raises(DetectionError):detector.detect(frame)
    assert detector.detect(np.zeros((64,64,3),dtype=np.uint8))==[]
    with pytest.raises(DetectionError):PeopleDetector(4)
    with pytest.raises(DetectionError):image_bytes(b'invalid')

def test_reports_use_actual_rows_and_escape_formula(detector):
    row,_=observation(detector,np.zeros((240,320,3),dtype=np.uint8),0,'synthetic_geometry')
    report=json.loads(json_report([row],detector.metadata,{}))
    assert report['observations']==[row] and report['model']['weights_sha256']==detector.metadata['weights_sha256']
    assert 'processing_fps' in csv_report([row]).decode()
    row['source']='=malicious';assert "'=malicious" in csv_report([row]).decode()
