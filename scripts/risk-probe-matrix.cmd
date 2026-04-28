@echo off
setlocal

if "%~2"=="" (
  echo Usage: scripts\risk-probe-matrix.cmd ROOMS_CSV ACCOUNT_ID [ROUNDS_PER_ROOM_PER_INTERVAL] [WAIT_SECONDS]
  echo Example: scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge 2 8
  exit /b 2
)

set "ROOMS_CSV=%~1"
set "ACCOUNT_ID=%~2"
set "ROUNDS_PER_ROOM_PER_INTERVAL=%~3"
set "WAIT_SECONDS=%~4"
set "INTERVALS=300,180,120,60,30,20,10"
set "DRY_RUN_FLAG="

if "%ROUNDS_PER_ROOM_PER_INTERVAL%"=="" set "ROUNDS_PER_ROOM_PER_INTERVAL=2"
if "%WAIT_SECONDS%"=="" set "WAIT_SECONDS=8"
if /i "%DOUYIN_CAPTURE_DRY_RUN%"=="1" set "DRY_RUN_FLAG=--dry-run"

python -m douyin_capture.cli risk-probe-matrix %DRY_RUN_FLAG% --rooms-csv "%ROOMS_CSV%" --account-id "%ACCOUNT_ID%" --profile-root .\data\profiles --output-dir .\data\output --report-path .\docs\risk-control\douyin-risk-control-matrix-report.md --intervals "%INTERVALS%" --rounds-per-room-per-interval %ROUNDS_PER_ROOM_PER_INTERVAL% --wait-seconds %WAIT_SECONDS% --browser-channel msedge
exit /b %ERRORLEVEL%
