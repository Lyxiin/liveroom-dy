@echo off
setlocal

if "%~3"=="" (
  echo Usage: scripts\risk-probe-single.cmd LIVE_URL ROOM_ID ACCOUNT_ID [ROUNDS] [INTERVAL_SECONDS] [WAIT_SECONDS]
  echo Example: scripts\risk-probe-single.cmd "https://live.douyin.com/732146168843" room-001 douyin-002-edge 3 600 10
  exit /b 2
)

set "LIVE_URL=%~1"
set "ROOM_ID=%~2"
set "ACCOUNT_ID=%~3"
set "ROUNDS=%~4"
set "INTERVAL_SECONDS=%~5"
set "WAIT_SECONDS=%~6"
set "DRY_RUN_FLAG="

if "%ROUNDS%"=="" set "ROUNDS=3"
if "%INTERVAL_SECONDS%"=="" set "INTERVAL_SECONDS=600"
if "%WAIT_SECONDS%"=="" set "WAIT_SECONDS=10"
if /i "%DOUYIN_CAPTURE_DRY_RUN%"=="1" set "DRY_RUN_FLAG=--dry-run"

python -m douyin_capture.cli risk-probe %DRY_RUN_FLAG% --url "%LIVE_URL%" --room-id "%ROOM_ID%" --account-id "%ACCOUNT_ID%" --profile-root .\data\profiles --output-dir .\data\output --rounds %ROUNDS% --interval-seconds %INTERVAL_SECONDS% --wait-seconds %WAIT_SECONDS% --browser-channel msedge --report-path .\docs\risk-control\douyin-risk-control-probe-report.md
exit /b %ERRORLEVEL%
