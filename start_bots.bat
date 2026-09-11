@echo off
chcp 65001 > nul
title Khoi dong ca 2 Bot Discord

echo ========================================================
echo   Dang khoi dong Bot 1 (Xyallia - Quan ly & Nhac nho)...
echo ========================================================
start "Bot 1 - Xyallia (Manager)" cmd /k "python main.py"

timeout /t 2 /nobreak > nul

echo ========================================================
echo   Dang khoi dong Bot 2 (Kiki - Phat Nhac 24/7)...
echo ========================================================
start "Bot 2 - Kiki (Music)" cmd /k "python music_bot.py"

echo ========================================================
echo   Ca 2 Bot da duoc bat thanh cong trong 2 cua so rieng!
echo ========================================================
