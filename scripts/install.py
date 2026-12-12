"""Windows-friendly private environment setup. Does not install into the source folder."""
from pathlib import Path
import argparse,csv,io,json,os,subprocess,sys,venv,shutil
PROJECT=Path(__file__).resolve().parents[1]
root=Path(os.environ.get('PORTFOLIO_PRIVATE_ROOT',str(Path.home()/'Documents/PortfolioRebuild-Private'))).absolute()
if any('onedrive' in p.lower() for p in root.resolve().parts):raise SystemExit('Choose an unsynchronized PORTFOLIO_PRIVATE_ROOT, for example under LOCALAPPDATA.')
marker=root/'.portfolio-private-storage.json'
if root.exists() and any(root.iterdir()) and not marker.is_file():raise SystemExit('Refusing an unrelated nonempty private directory.')
if not marker.exists():
    root.mkdir(parents=True,exist_ok=True)
    if os.name=='nt':
        script="""$ErrorActionPreference='Stop';$d=[Security.AccessControl.DirectorySecurity]::new();$d.SetAccessRuleProtection($true,$false);$ids=@([Security.Principal.WindowsIdentity]::GetCurrent().User.Value,'S-1-5-18','S-1-5-32-544');foreach($sid in $ids){$d.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new($sid),'FullControl','ContainerInherit,ObjectInherit','None','Allow'))};$f=[IO.DirectoryInfo]::new($env:PORTFOLIO_SETUP_HOME);$f.SetAccessControl($d)"""
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],env={**os.environ,'PORTFOLIO_SETUP_HOME':str(root)},check=True)
    else:root.chmod(0o700)
    marker.write_text(json.dumps({'kind':'portfolio-private-storage','schema':1}),encoding='utf-8')
sys.path.insert(0,str(PROJECT))
from detection.storage import private_home
private_home()  # Fail closed before installing or saving artifacts.
parser=argparse.ArgumentParser();parser.add_argument('--dev',action='store_true');args=parser.parse_args()
environment=root/'envs/Human-Detection-System'
if not environment.exists():venv.EnvBuilder(with_pip=True).create(environment)
python=environment/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
requirements=PROJECT/('requirements-dev.txt' if args.dev else 'requirements-api.txt')
subprocess.run([str(python),'-m','pip','install','-r',str(requirements),'-c',str(PROJECT/'requirements-lock.txt'),'--cache-dir',str(root/'package-cache')],check=True)
frontend=PROJECT/'frontend'
if frontend.is_dir():
    npm=shutil.which('npm.cmd' if os.name=='nt' else 'npm')
    if not npm:raise SystemExit('Node.js LTS/npm are required to build the vision interface. Install Node.js, then rerun setup.')
    subprocess.run([npm,'ci' if (frontend/'package-lock.json').is_file() else 'install'],cwd=frontend,check=True)
    subprocess.run([npm,'run','build'],cwd=frontend,check=True)
print('Setup complete. Run:')
print(str(python)+' '+str(PROJECT/'scripts/start.py'))

