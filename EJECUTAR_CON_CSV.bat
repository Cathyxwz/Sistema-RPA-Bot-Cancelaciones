@echo off
rem Doble clic: cancela las pólizas de la plantilla CSV más reciente de la carpeta "plantilla".
rem También puede arrastrar un archivo .csv encima de este acceso directo.
rem El bot escribe en la misma plantilla el ESTADO, la OBSERVACION BOT y la FECHA DE CANCELACION.
rem Las filas que ya digan "Cancelada" o "Intento fallido" no se vuelven a procesar.
rem No use el mouse ni el teclado mientras el bot trabaja.
cd /d "%~dp0"
chcp 65001 >nul

echo ============================================
echo   BOT DE CANCELACIONES - CON PLANTILLA CSV
echo ============================================

set "PLANTILLA=%~1"
if defined PLANTILLA goto :ejecutar
for /f "delims=" %%f in ('dir /b /a-d /o-d "plantilla\*.csv" 2^>nul') do (
    set "PLANTILLA=plantilla\%%f"
    goto :ejecutar
)
echo No hay ninguna plantilla .csv en la carpeta "plantilla".
echo Copie el modelo de "plantilla\modelo", llénelo y guárdelo en "plantilla".
goto :fin

:ejecutar
echo Plantilla: %PLANTILLA%
echo Cierre la plantilla en Excel antes de seguir: el bot escribe los resultados en ella.
echo NO toque el mouse ni el teclado mientras corre.
echo Para abortar: mouse a la esquina superior izquierda.
echo.
".venv\Scripts\python.exe" -m bot.main --prueba-csv "%PLANTILLA%"

:fin
echo.
echo Terminado. Detalle en bot.log y capturas en la carpeta "capturas".
echo Esta ventana se cierra sola en 15 segundos.
timeout /t 15 >nul