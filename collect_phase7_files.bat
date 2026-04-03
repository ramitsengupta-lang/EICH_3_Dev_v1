@echo off

REM ===== SET ROOT PATH =====
set ROOT=D:\Market Scopping and Research\EICH 3 Development\EICH_3_Development

REM ===== CREATE TARGET FOLDER =====
set TARGET=%ROOT%\Test Upload 3rd April 2026
mkdir "%TARGET%"

echo Copying files...

REM ===== PSG BASELINE =====
for /d %%d in ("%ROOT%\output\report\Phase 7 Testing\PSG_*") do (
    copy "%%d\04_validated.json" "%TARGET%\PSG_old_validated.json"
)

REM ===== PSG NEW REPORT =====
copy "%ROOT%\output\report\Phase 7 Testing\Unified Test Runner\PSG\*_report.json" "%TARGET%\PSG_report.json"

REM ===== PSG NEW INTELLIGENCE =====
copy "%ROOT%\output\report\Phase 7 Testing\Unified Test Runner\PSG\*_intelligence.json" "%TARGET%\PSG_intelligence.json"

REM ===== LOYOLA BASELINE =====
for /d %%d in ("%ROOT%\output\report\Phase 7 Testing\Loyola_*") do (
    copy "%%d\04_validated.json" "%TARGET%\Loyola_old_validated.json"
)

REM ===== LOYOLA NEW REPORT =====
copy "%ROOT%\output\report\Phase 7 Testing\Unified Test Runner\Loyola\*_report.json" "%TARGET%\Loyola_report.json"

REM ===== LOYOLA NEW INTELLIGENCE =====
copy "%ROOT%\output\report\Phase 7 Testing\Unified Test Runner\Loyola\*_intelligence.json" "%TARGET%\Loyola_intelligence.json"

echo Done.
pause