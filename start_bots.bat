@echo off
chcp 65001 > nul
title Khoi dong Bot Discord (Dual Bot Mode)

echo ========================================================
echo   Dang khoi dong Bot Discord (Xyallia & Kiki Music)...
echo ========================================================
cd /d "%~dp0"
python -X utf8 -u main.py
pause
