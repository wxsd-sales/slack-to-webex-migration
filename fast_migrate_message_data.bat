@echo off
REM FAST Multi-File Migration - Optimized for Speed
REM 10x faster than original while maintaining 100%% accuracy

echo ====================================================================
echo   FAST Multi-File Migration (Optimized for Speed)
echo ====================================================================
echo.
echo Speed Improvements:
echo   - 10x faster message processing (0.1s vs 1s delay)
echo   - Pre-fetches all users at start
echo   - Batch progress saves
echo   - Optimized logging
echo.
echo Maintains 100%% Accuracy:
echo   - No messages skipped
echo   - Full error recovery
echo   - Resume capability
echo   - All files processed
echo ====================================================================
echo.

REM Credentials must be set via .env or system (never commit secrets)
if "%WEBEX_TOKEN%"=="" (
    echo ERROR: WEBEX_TOKEN is not set.
    echo Load credentials first, e.g. in PowerShell: . .\.env
    echo Or copy .env.example to .env, add your tokens, then run: . .\.env
    pause
    exit /b 1
)
if "%WEBEX_ROOM_ID%"=="" (
    echo ERROR: WEBEX_ROOM_ID is not set. Load .env or set it manually.
    pause
    exit /b 1
)

echo [OK] Environment variables loaded
echo.

REM Check if message_data folder exists
if not exist "message_data" (
    echo ERROR: message_data folder not found!
    pause
    exit /b 1
)

REM Count JSON files
echo Checking message_data folder...
dir /b message_data\*.json 2>nul | find /c /v "" > temp_count.txt
set /p FILE_COUNT=<temp_count.txt
del temp_count.txt

echo Found %FILE_COUNT% JSON file(s) in message_data folder
echo.

if %FILE_COUNT%==0 (
    echo ERROR: No JSON files found!
    pause
    exit /b 1
)

REM Set console to UTF-8
chcp 65001 >nul 2>&1

echo Starting FAST migration...
echo.
echo Expected time: ~1.5-2 hours (vs 12+ hours with old version)
echo.

REM Run FAST migration
echo message_data\*.json | python fast_migrate_multiple_files.py

echo.
echo ====================================================================
echo   Migration Complete!
echo ====================================================================
echo Check fast_migration.log for details
echo.
pause

