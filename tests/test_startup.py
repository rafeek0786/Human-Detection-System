"""Focused launcher regressions; no model, private database or user browser is opened."""
from pathlib import Path
from types import SimpleNamespace
import errno
import importlib.util
import json
import socket
import sys
import threading
import pytest

SPEC = importlib.util.spec_from_file_location("tested_local_launcher", Path(__file__).resolve().parents[1]/"scripts/local_launcher.py")
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)
URL = "http://127.0.0.1:48601"


def test_reservation_is_exclusive_and_loopback_only():
    first = launcher.reserve_listener(0)
    try:
        host, port = first.getsockname()
        assert host == "127.0.0.1"
        with pytest.raises(OSError):
            launcher.reserve_listener(port)
    finally:
        first.close()


@pytest.mark.parametrize("status,body,expected", [(200,b'{"status":"ready"}',True),(200,b'{"status":"starting"}',False),(503,b'{"status":"ready"}',False),(200,b'not json',False),(200,b'[]',False),(200,b'x'*65537,False)])
def test_readiness_requires_valid_bounded_health(status,body,expected,monkeypatch):
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,limit):assert limit==65537;return body
    response=Response();response.status=status;calls=[]
    def build(handler):
        assert handler.proxies=={}
        return SimpleNamespace(open=lambda url,timeout:calls.append((url,timeout)) or response)
    monkeypatch.setattr(launcher.urllib.request,'build_opener',build)
    assert launcher.healthy(URL) is expected
    assert calls==[(URL+'/api/health',1)]


def test_transport_failure_is_not_ready(monkeypatch):
    def fail(*a,**k):raise OSError('not listening')
    monkeypatch.setattr(launcher.urllib.request,'build_opener',lambda *a:SimpleNamespace(open=fail))
    assert launcher.healthy(URL) is False


def test_windows_uses_default_external_browser_not_browser_env(monkeypatch):
    calls=[];monkeypatch.setattr(launcher,'WINDOWS',True)
    monkeypatch.setenv('BROWSER','code --open-url')
    monkeypatch.setattr(launcher.os,'startfile',lambda url:calls.append(url),raising=False)
    monkeypatch.setattr(launcher.webbrowser,'open',lambda *a,**k:pytest.fail('must not use VS Code/browser environment override'))
    launcher.open_external_browser(URL)
    assert calls==[URL]


def monitor_events():return threading.Event(),threading.Event(),threading.Event()


def test_browser_only_opens_once_after_own_server_and_health_ready(monkeypatch,capsys):
    server=SimpleNamespace(started=True,should_exit=False);calls=[];attempts=iter([False,True])
    monkeypatch.setattr(launcher,'healthy',lambda url:next(attempts))
    stop,ready,failed=monitor_events()
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:calls.append((url,ready.is_set())))
    launcher.monitor_ready(server,URL,2,stop,ready,failed,True)
    assert calls==[(URL,True)] and ready.is_set() and not failed.is_set()
    assert 'Application running successfully: '+URL in capsys.readouterr().out


def test_browser_failure_keeps_healthy_server_running(monkeypatch,capsys):
    server=SimpleNamespace(started=True,should_exit=False)
    monkeypatch.setattr(launcher,'healthy',lambda url:True)
    def fail(url):
        error=PermissionError('blocked test handoff');error.winerror=5;raise error
    monkeypatch.setattr(launcher,'open_external_browser',fail)
    stop,ready,failed=monitor_events();launcher.monitor_ready(server,URL,2,stop,ready,failed,True)
    assert ready.is_set() and not failed.is_set() and not server.should_exit
    message=capsys.readouterr().err
    assert URL+' manually' in message and 'Windows error 5' in message


def test_no_browser_mode_still_announces_success(monkeypatch,capsys):
    monkeypatch.setattr(launcher,'healthy',lambda url:True)
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:pytest.fail('browser disabled'))
    stop,ready,failed=monitor_events();launcher.monitor_ready(SimpleNamespace(started=True),URL,2,stop,ready,failed,False)
    assert ready.is_set() and 'Application running successfully' in capsys.readouterr().out


def test_startup_timeout_stops_only_new_server_without_opening_browser(monkeypatch,capsys):
    server=SimpleNamespace(started=False,should_exit=False)
    monkeypatch.setattr(launcher,'healthy',lambda url:pytest.fail('not started'))
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:pytest.fail('not ready'))
    stop,ready,failed=monitor_events();launcher.monitor_ready(server,URL,.02,stop,ready,failed,True)
    assert server.should_exit and failed.is_set() and not ready.is_set()
    assert 'startup timed out' in capsys.readouterr().err


def test_cancelled_monitor_does_not_open_browser(monkeypatch):
    stop,ready,failed=monitor_events();stop.set()
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:pytest.fail('cancelled'))
    launcher.monitor_ready(SimpleNamespace(started=True),URL,2,stop,ready,failed,True)
    assert not ready.is_set()


@pytest.fixture
def built_root(tmp_path,monkeypatch):
    path=tmp_path/'frontend/dist';path.mkdir(parents=True);(path/'index.html').write_text('<html></html>')
    monkeypatch.setattr(launcher.importlib.util,'find_spec',lambda name:object())
    return tmp_path


def test_missing_build_prints_actionable_error(tmp_path,capsys):
    assert launcher.main(tmp_path,'fixture:app',48601,[])==1
    output=capsys.readouterr();assert 'Starting application...' in output.out;assert 'frontend build is missing' in output.err


def test_missing_dependencies_do_not_start_server(built_root,monkeypatch,capsys):
    monkeypatch.setattr(launcher.importlib.util,'find_spec',lambda name:None)
    monkeypatch.setattr(launcher,'reserve_listener',lambda *a:pytest.fail('must not bind'))
    assert launcher.main(built_root,'fixture:app',48601,[])==1
    assert 'dependencies are missing' in capsys.readouterr().err


@pytest.mark.parametrize('args',[['--port','80'],['--port','65536'],['--startup-timeout','nan'],['--startup-timeout','inf'],['--startup-timeout','1'],['--startup-timeout','301']])
def test_invalid_port_or_timeout_is_rejected(built_root,monkeypatch,args):
    monkeypatch.setattr(launcher,'reserve_listener',lambda *a:pytest.fail('invalid options must not bind'))
    assert launcher.main(built_root,'fixture:app',48601,args)==1


def test_duplicate_does_not_start_or_open_anything(built_root,monkeypatch,capsys):
    def busy(port):raise OSError(errno.EADDRINUSE,'in use')
    monkeypatch.setattr(launcher,'reserve_listener',busy)
    monkeypatch.setattr(launcher,'open_external_browser',lambda *a:pytest.fail('duplicate'))
    assert launcher.main(built_root,'fixture:app',48601,[])==1
    assert 'No duplicate server was started' in capsys.readouterr().err


def fake_runtime(monkeypatch,behavior='normal'):
    closed=[];configs=[];passed=[];monitored=threading.Event()
    listener=SimpleNamespace(close=lambda:closed.append(True))
    monkeypatch.setattr(launcher,'reserve_listener',lambda port:listener)
    def monitor(server,url,timeout,stop,ready,failed,browser):
        passed.append((url,browser));ready.set();monitored.set()
    monkeypatch.setattr(launcher,'monitor_ready',monitor)
    def config(app,**options):configs.append((app,options));return options
    class Server:
        def __init__(self,config):self.started=True;self.should_exit=False
        def run(self,sockets):
            assert threading.current_thread() is threading.main_thread()
            assert sockets==[listener];assert monitored.wait(2)
            if behavior=='interrupt':raise KeyboardInterrupt()
            if behavior=='failure':raise RuntimeError('fixture failure')
    monkeypatch.setitem(sys.modules,'uvicorn',SimpleNamespace(Config=config,Server=Server))
    return closed,configs,passed


def test_main_keeps_foreground_ctrl_c_and_protected_binding(built_root,monkeypatch,capsys):
    closed,configs,passed=fake_runtime(monkeypatch)
    assert launcher.main(built_root,'fixture:app',48601,['--no-browser'])==0
    assert configs[0][1]['host']=='127.0.0.1' and configs[0][1]['proxy_headers'] is False
    assert passed==[(URL,False)] and closed==[True]
    assert 'Application stopped.' in capsys.readouterr().out


def test_keyboard_interrupt_closes_owned_listener(built_root,monkeypatch):
    closed,_,_=fake_runtime(monkeypatch,'interrupt')
    assert launcher.main(built_root,'fixture:app',48601,[])==0 and closed==[True]


def test_server_exception_is_clear_and_releases_listener(built_root,monkeypatch,capsys):
    closed,_,_=fake_runtime(monkeypatch,'failure')
    assert launcher.main(built_root,'fixture:app',48601,[])==1 and closed==[True]
    assert 'Application failed to start (RuntimeError)' in capsys.readouterr().err


def test_stopping_server_never_opens_browser(monkeypatch):
    server=SimpleNamespace(started=True,should_exit=True)
    monkeypatch.setattr(launcher,'healthy',lambda url:pytest.fail('stopping server'))
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:pytest.fail('stopping server'))
    stop,ready,failed=monitor_events();launcher.monitor_ready(server,URL,2,stop,ready,failed,True)
    assert not ready.is_set() and not failed.is_set()


def test_stop_during_health_probe_cannot_open_browser(monkeypatch):
    server=SimpleNamespace(started=True,should_exit=False)
    def probe(url):server.should_exit=True;return True
    monkeypatch.setattr(launcher,'healthy',probe)
    monkeypatch.setattr(launcher,'open_external_browser',lambda url:pytest.fail('shutdown raced with probe'))
    stop,ready,failed=monitor_events();launcher.monitor_ready(server,URL,2,stop,ready,failed,True)
    assert not ready.is_set()
