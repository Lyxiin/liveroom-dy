@echo off
setlocal

if "%~2"=="" (
  echo Usage: scripts\run-single-room.cmd LIVE_URL ACCOUNT_ID [ROOM_ID]
  echo Example: scripts\run-single-room.cmd "https://live.douyin.com/732146168843" douyin-002-edge room-001
  echo Defaults: intervals=600,500,400,300 rounds_per_interval=3 wait_seconds=random 8-10 browser_channel=msedge
  exit /b 2
)

set "LIVE_URL=%~1"
set "ACCOUNT_ID=%~2"
set "ROOM_ID=%~3"
set "PROFILE_ROOT=%SINGLE_ROOM_PROFILE_ROOT%"
set "OUTPUT_DIR=%SINGLE_ROOM_OUTPUT_DIR%"
set "REPORT_PATH=%SINGLE_ROOM_REPORT_PATH%"
set "WAIT_MIN_SECONDS=%SINGLE_ROOM_WAIT_MIN_SECONDS%"
set "WAIT_MAX_SECONDS=%SINGLE_ROOM_WAIT_MAX_SECONDS%"
set "BROWSER_CHANNEL=%SINGLE_ROOM_BROWSER_CHANNEL%"
set "DRY_RUN_FLAG="

if "%ROOM_ID%"=="" set "ROOM_ID=room-001"
if "%PROFILE_ROOT%"=="" set "PROFILE_ROOT=.\data\profiles"
if "%OUTPUT_DIR%"=="" set "OUTPUT_DIR=.\data\single-room\output"
if "%REPORT_PATH%"=="" set "REPORT_PATH=.\data\single-room\reports\single-room-report.md"
if "%WAIT_MIN_SECONDS%"=="" set "WAIT_MIN_SECONDS=8"
if "%WAIT_MAX_SECONDS%"=="" set "WAIT_MAX_SECONDS=10"
if "%BROWSER_CHANNEL%"=="" set "BROWSER_CHANNEL=msedge"
if /i "%DOUYIN_CAPTURE_DRY_RUN%"=="1" set "DRY_RUN_FLAG=--dry-run"

if not exist "%PROFILE_ROOT%" mkdir "%PROFILE_ROOT%" 2>nul
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%" 2>nul
for %%I in ("%REPORT_PATH%") do if not exist "%%~dpI" mkdir "%%~dpI" 2>nul

python -m douyin_capture.cli single-room %DRY_RUN_FLAG% --url "%LIVE_URL%" --room-id "%ROOM_ID%" --account-id "%ACCOUNT_ID%" --profile-root "%PROFILE_ROOT%" --output-dir "%OUTPUT_DIR%" --report-path "%REPORT_PATH%" --wait-min-seconds %WAIT_MIN_SECONDS% --wait-max-seconds %WAIT_MAX_SECONDS% --browser-channel %BROWSER_CHANNEL%
exit /b %ERRORLEVEL%
