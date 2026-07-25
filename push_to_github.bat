@echo off
cd /d "%~dp0"
git branch -M main
set /p GH_TOKEN=Paste your GitHub token (starts with ghp_) then press Enter:
git push https://sangpd3969-pixel:%GH_TOKEN%@github.com/sangpd3969-pixel/crypto-info-dashboard.git main:main
pause
