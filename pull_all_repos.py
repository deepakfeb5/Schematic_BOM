"""Clone / pull all reference repos.
Run: python pull_all_repos.py
"""
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent
REPOS_DIR = ROOT / 'eda_repos'
REPOS_DIR.mkdir(exist_ok=True)
REPOS = [
    ('pcb-checklist', 'https://github.com/azonenberg/pcb-checklist.git'),
    ('skidl', 'https://github.com/devbisme/skidl.git'),
    ('kicad-symbols', 'https://gitlab.com/kicad/libraries/kicad-symbols.git'),
    ('kicad-footprints', 'https://gitlab.com/kicad/libraries/kicad-footprints.git'),
    ('Orcad-libraries', 'https://github.com/ottoragam/Orcad-libraries.git'),
    ('Cadence-Library', 'https://github.com/WurthElektronik/Cadence-Library.git'),
    ('CadenceOSHW', 'https://github.com/Werni2A/CadenceOSHW.git'),
    ('radxa-som-projects', 'https://github.com/radxa/radxa-som-projects.git'),
    ('edatasheets.github.io', 'https://github.com/edatasheets/edatasheets.github.io.git'),
    ('Part-DB-server', 'https://github.com/Part-DB/Part-DB-server.git'),
]
def run(cmd, cwd=None):
    print('+', ' '.join(cmd)); subprocess.run(cmd, cwd=cwd, check=True)
for name, url in REPOS:
    path = REPOS_DIR / name
    if path.exists(): run(['git', 'pull'], cwd=path)
    else: run(['git', 'clone', url, str(path)])
print('\nEnvironment variables:')
for name, env in {
    'pcb-checklist':'PCB_CHECKLIST_DIR','kicad-symbols':'KICAD_SYMBOLS_DIR','kicad-footprints':'KICAD_FOOTPRINTS_DIR',
    'Orcad-libraries':'ORCAD_LIBS_DIR','Cadence-Library':'WURTH_CADENCE_LIB_DIR','CadenceOSHW':'CADENCE_OSHW_DIR',
    'radxa-som-projects':'RADXA_SOM_PROJECTS_DIR','edatasheets.github.io':'EDATASHEETS_SPEC_DIR','Part-DB-server':'PARTDB_SERVER_DIR'
}.items(): print(f'{env}={REPOS_DIR/name}')
