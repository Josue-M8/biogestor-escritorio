@echo off
cd /d "%~dp0"
python -c "import matplotlib, numpy" 2>nul || python -m pip install --user -r requirements.txt
start "" pythonw main.py
