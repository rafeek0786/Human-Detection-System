import json
import pandas as pd
def csv_report(rows):
    frame=pd.DataFrame(rows)
    for name in frame.select_dtypes(include=['object','string']):
        frame[name]=frame[name].map(lambda v:"'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v)
    return frame.to_csv(index=False).encode()
def json_report(rows,metadata,summary):return json.dumps({'edition':'Rebuilt portfolio edition','model':metadata,'summary':summary,'observations':rows,'limitations':['Counts are per analyzed frame, not unique tracked people.','Native SVM score is not a probability.','HOG targets upright pedestrians; misses and false positives are possible.']},indent=2).encode()
