"""Local-only artifact storage. No uploaded data or models belong in the repository."""
from pathlib import Path
import os,json,subprocess

def private_home():
    root=Path(os.environ.get('PORTFOLIO_PRIVATE_ROOT',str(Path.home()/'Documents/PortfolioRebuild-Private'))).absolute()
    if any('onedrive' in p.lower() for p in root.resolve().parts):raise RuntimeError('Private storage must be outside OneDrive.')
    marker=root/'.portfolio-private-storage.json'
    if not marker.is_file():raise RuntimeError('Private storage is not initialized. Run scripts/install.py first.')
    if json.loads(marker.read_text())!={'kind':'portfolio-private-storage','schema':1}:raise RuntimeError('Unrecognized private storage marker.')
    if os.name=='nt':
        script="$a=Get-Acl -LiteralPath $env:HUMAN_ACL_PATH;$self=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;@{protected=$a.AreAccessRulesProtected;self=$self;rules=@($a.Access|ForEach-Object{@{sid=$_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value;allow=($_.AccessControlType -eq 'Allow');full=(($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]::FullControl) -eq [Security.AccessControl.FileSystemRights]::FullControl)}})}|ConvertTo-Json -Depth 4 -Compress"
        r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],env={**os.environ,'HUMAN_ACL_PATH':str(root)},capture_output=True,text=True,check=True)
        acl=json.loads(r.stdout);allowed={acl['self'],'S-1-5-18','S-1-5-32-544'}
        if not acl['protected'] or any(not rule['allow'] or rule['sid'] not in allowed for rule in acl['rules']):raise RuntimeError('Private folder ACL verification failed; do not save data.')
        if not any(rule['sid']==acl['self'] and rule['full'] for rule in acl['rules']):raise RuntimeError('Private folder is not writable by this user.')
    elif root.stat().st_mode&0o077:raise RuntimeError('Use private permissions (0700) for local storage.')
    output=root/'Human-Detection-System';output.mkdir(exist_ok=True)
    return output

