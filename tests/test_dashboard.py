from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_actual_negative_demo_and_source_invalidation():
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run(timeout=30)
    assert not app.exception and app.session_state['latest']==[]
    next(b for b in app.button if b.label=='Run actual detector on synthetic test').click().run(timeout=60)
    assert not app.exception and len(app.session_state['latest'])==6
    assert all(r['source']=='synthetic_geometry' for r in app.session_state['history'])
    app.radio[0].set_value('Local webcam').run()
    assert not app.exception and app.session_state['latest']==[]
    assert next(b for b in app.button if b.label=='Scan webcam for10seconds').disabled
