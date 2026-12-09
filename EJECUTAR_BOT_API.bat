@echo off
rem Doble clic para ejecutar el bot.
rem  - Si el .env tiene APPSCRIPT_URL: lee pendientes de la hoja configurada.
rem  - Si no: usa la plantilla CSV más reciente de la carpeta "plantilla".
rem No use el mouse ni el teclado mientras el bot trabaja.
cd /d "%~dp0"
chcp 65001 >nul

echo ============================================
echo   RPA DE CANCELACIONES - CON API (GOOGLE SHEETS)
echo ============================================
echo NO toque el mouse ni el teclado mientras corre.
echo Para abortar: mouse a la esquina superior izquierda.
echo.

findstr /r /c:"^APPSCRIPT_URL=https://" .env >nul 2>&1
if %errorlevel%==0 goto :sheets

set "PLANTILLA="
for /f "delims=" %%f in ('dir /b /o-d "plantilla\*.csv" 2^>nul') do (
    set "PLANTILLA=plantilla\%%f"
    goto :plantilla
)
echo No hay APPSCRIPT_URL en el .env ni plantilla .csv en la carpeta "plantilla".
goto :fin

:sheets
echo Origen: Google Sheets (hoja configurada)
echo.
".venv\Scripts\python.exe" -m bot.main
goto :fin

:plantilla
echo Origen: %PLANTILLA%
echo.
".venv\Scripts\python.exe" -m bot.main --prueba-csv "%PLANTILLA%"

:fin
echo.
echo Terminado. Detalle en bot.log y capturas en la carpeta "capturas".
echo Esta ventana se cierra sola en 15 segundos.
timeout /t 15 >nul
