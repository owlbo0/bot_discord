@echo off
chcp 65001 > nul
cd /d "%~dp0"
title Cloudflare Tunnel - Web Dashboard (Port 8080)
python -X utf8 -u run_tunnel.py
pause
