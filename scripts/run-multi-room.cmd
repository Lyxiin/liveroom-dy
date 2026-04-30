@echo off
setlocal

if "%~2"=="" (
  echo Usage: scripts\run-multi-room.cmd ROOMS_CSV ACCOUNT_ID
  echo Example: scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
  echo Defaults: interval=50 reload=5 wait_seconds=random 8-10 browser_channel=msedge
  echo Edit the CSV while this is running to add, disable, remove rooms, or change timing.
  echo Auto-loads .\multi-room-abnormal-rules.csv when it exists.
  echo Optional: set MULTI_ROOM_PAUSE_NTFY_URL to receive phone alerts on risk-control pause.
  echo Optional: set MULTI_ROOM_PAUSE_STOP_REASONS to choose pause+ntfy reasons, e.g. login_required,blocked_or_verification.
  echo Optional: set MULTI_ROOM_ABNORMAL_RULES_CSV to choose record/pause/notify per stop reason.
  exit /b 2
)

set "ROOMS_CSV=%~1"
set "ACCOUNT_ID=%~2"
set "PROFILE_ROOT=%MULTI_ROOM_PROFILE_ROOT%"
set "OUTPUT_DIR=%MULTI_ROOM_OUTPUT_DIR%"
set "REPORT_PATH=%MULTI_ROOM_REPORT_PATH%"
set "INTERVAL_SECONDS=%MULTI_ROOM_INTERVAL_SECONDS%"
set "RELOAD_SECONDS=%MULTI_ROOM_RELOAD_SECONDS%"
set "WAIT_MIN_SECONDS=%MULTI_ROOM_WAIT_MIN_SECONDS%"
set "WAIT_MAX_SECONDS=%MULTI_ROOM_WAIT_MAX_SECONDS%"
set "BROWSER_CHANNEL=%MULTI_ROOM_BROWSER_CHANNEL%"
set "MAX_CAPTURES=%MULTI_ROOM_MAX_CAPTURES%"
set "ABNORMAL_RULES_CSV=%MULTI_ROOM_ABNORMAL_RULES_CSV%"
set "DRY_RUN_FLAG="
set "REPORT_PATH_FLAG="
set "MAX_CAPTURES_FLAG="
set "ABNORMAL_RULES_CSV_FLAG="

if "%PROFILE_ROOT%"=="" set "PROFILE_ROOT=.\data\profiles"
if "%OUTPUT_DIR%"=="" set "OUTPUT_DIR=.\data\single-room\output"
if "%INTERVAL_SECONDS%"=="" set "INTERVAL_SECONDS=50"
if "%RELOAD_SECONDS%"=="" set "RELOAD_SECONDS=5"
if "%WAIT_MIN_SECONDS%"=="" set "WAIT_MIN_SECONDS=8"
if "%WAIT_MAX_SECONDS%"=="" set "WAIT_MAX_SECONDS=10"
if "%BROWSER_CHANNEL%"=="" set "BROWSER_CHANNEL=msedge"
if /i "%DOUYIN_CAPTURE_DRY_RUN%"=="1" set "DRY_RUN_FLAG=--dry-run"
if not "%REPORT_PATH%"=="" set REPORT_PATH_FLAG=--report-path "%REPORT_PATH%"
if not "%MAX_CAPTURES%"=="" set "MAX_CAPTURES_FLAG=--max-captures %MAX_CAPTURES%"
if not "%ABNORMAL_RULES_CSV%"=="" set ABNORMAL_RULES_CSV_FLAG=--abnormal-rules-csv "%ABNORMAL_RULES_CSV%"

if not exist "%PROFILE_ROOT%" mkdir "%PROFILE_ROOT%" 2>nul
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%" 2>nul
if not "%REPORT_PATH%"=="" for %%I in ("%REPORT_PATH%") do if not exist "%%~dpI" mkdir "%%~dpI" 2>nul

python -m douyin_capture.cli multi-room %DRY_RUN_FLAG% --rooms-csv "%ROOMS_CSV%" --account-id "%ACCOUNT_ID%" --profile-root "%PROFILE_ROOT%" --output-dir "%OUTPUT_DIR%" %REPORT_PATH_FLAG% --default-interval-seconds %INTERVAL_SECONDS% --reload-seconds %RELOAD_SECONDS% --wait-min-seconds %WAIT_MIN_SECONDS% --wait-max-seconds %WAIT_MAX_SECONDS% --browser-channel %BROWSER_CHANNEL% %MAX_CAPTURES_FLAG% %ABNORMAL_RULES_CSV_FLAG%
exit /b %ERRORLEVEL%
