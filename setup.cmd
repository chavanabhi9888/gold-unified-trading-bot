@echo off
cd /d C:\GOLD_UNIFIED
python -m pip install -r requirements.txt
python -m pytest -q
