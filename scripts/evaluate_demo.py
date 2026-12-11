from pathlib import Path
import argparse,sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from detection.engine import PeopleDetector,synthetic_frames,observation
parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
model=PeopleDetector();start=time.perf_counter();rows=[]
for index,frame in enumerate(synthetic_frames()):
    row,_=observation(model,frame,index,'synthetic_geometry');rows.append(row)
report={'evaluation':'Actual native detector on generated non-human geometry; not human detection accuracy','model':model.metadata,'frames':len(rows),'detections_by_frame':[row['people_in_frame'] for row in rows],'wall_seconds':time.perf_counter()-start,'inference_fps':len(rows)/sum(row['processing_seconds'] for row in rows),'observations':rows}
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ('observations','model')},indent=2))
