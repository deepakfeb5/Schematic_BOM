# Agentic Hardware Checker + Part-DB + Electronic Datasheets Export

Localhost Python app for schematic PDF + BOM + optional netlist + optional datasheet PDFs.

Outputs:
- ERC and checklist report
- power tree graph
- normalized component table
- Electronic Datasheet JSON files
- Part-DB CSV/JSON import bundle
- Radxa-style hardware-db JSON/YAML export
- downloadable report ZIP

## Install

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Linux/macOS:

```bash
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Open: `http://127.0.0.1:5050`

## Pull all reference repos

```bash
python pull_all_repos.py
```

This clones pcb-checklist, SKiDL, KiCad symbols/footprints, OrCAD/Cadence libraries, CadenceOSHW, Radxa SoM projects, edatasheets spec, and Part-DB-server.

## Part-DB note

This app generates a safe import/review bundle (`partdb_parts.csv` and `partdb_parts.json`). Direct live Part-DB writes are not enabled by default because API authentication/import settings vary by installation. Review the exported files before importing to your Part-DB server.


## BOM and Symbol Checklist

Added file:

```text
checklist_rules/bom-symbol-checklist.md
```

The app now shows a separate BOM and Symbol Checklist section covering BOM completeness, symbol rules, symbol-to-footprint consistency, and Part-DB fields.
