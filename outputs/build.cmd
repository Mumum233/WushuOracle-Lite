@echo off
cd /d "%~dp0"
"%windir%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /codepage:65001 /target:winexe /win32icon:Oracle.ico /out:Observer.next.exe /platform:x64 /r:System.Security.dll /r:System.Web.Extensions.dll Observer.cs Brand.cs Options.cs GameWindow.cs KnowledgeHud.cs ReviewTrail.cs
if errorlevel 1 exit /b 1
