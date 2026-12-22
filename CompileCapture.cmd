@echo off
setlocal
pushd "%~dp0outputs"
where cl.exe >nul 2>nul || (echo Use the x64 Native Tools Command Prompt for Visual Studio. & popd & exit /b 1)
if not exist "..\work\native" mkdir "..\work\native"
cl /nologo /std:c++17 /utf-8 /await /O2 /EHsc /MT /LD /Fo"..\work\native\WindowFrames.obj" WindowFrames.cpp /link /out:OracleWindow.dll /implib:"..\work\native\OracleWindow.lib" windowsapp.lib d3d11.lib dwmapi.lib user32.lib
set "result=%errorlevel%"
popd
exit /b %result%
