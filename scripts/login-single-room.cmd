@echo off
setlocal

if "%~1"=="" (
  echo Usage: scripts\login-single-room.cmd ACCOUNT_ID
  echo Example: scripts\login-single-room.cmd douyin-002-edge
  exit /b 2
)

set "ACCOUNT_ID=%~1"
set "PROFILE_ROOT=%SINGLE_ROOM_PROFILE_ROOT%"
set "DEBUG_DIR=%SINGLE_ROOM_DEBUG_DIR%"
set "BROWSER_CHANNEL=%SINGLE_ROOM_BROWSER_CHANNEL%"

if "%PROFILE_ROOT%"=="" set "PROFILE_ROOT=.\data\profiles"
if "%DEBUG_DIR%"=="" set "DEBUG_DIR=.\data\single-room\debug"
if "%BROWSER_CHANNEL%"=="" set "BROWSER_CHANNEL=msedge"

if not exist "%PROFILE_ROOT%" mkdir "%PROFILE_ROOT%" 2>nul
if not exist "%DEBUG_DIR%" mkdir "%DEBUG_DIR%" 2>nul

python -m douyin_capture.cli login-profile --account-id "%ACCOUNT_ID%" --profile-root "%PROFILE_ROOT%" --url "https://www.douyin.com/" --browser-channel %BROWSER_CHANNEL% --login-timeout-seconds 300 --debug-dir "%DEBUG_DIR%"
exit /b %ERRORLEVEL%
