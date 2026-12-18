@echo off
rem kokbar (Windows) - 1) python3 / python (3.11+)  2) node (16+). KOKBAR_RUNTIME=python^|node 로 고정.
rem 둘 다 없으면 한 줄 안내 후 1. 막대는 그래도 클립보드 복사로 쓸 수 있다.
setlocal EnableExtensions
chcp 65001 >nul
set "ROOT=%~dp0.."
set "PY="
set "NODE="
for %%P in (python3 python) do (
    if not defined PY (
        where %%P >nul 2>nul && (
            %%P -P -c "import sys" >nul 2>nul && set "PY=%%P"
        )
    )
)
where node >nul 2>nul && if exist "%ROOT%\server\node\kokbar.mjs" set "NODE=node"

if /i "%KOKBAR_RUNTIME%"=="python" (
    if not defined PY ( echo KOKBAR_RUNTIME=python 인데 python3^(3.11+^) 을 쓸 수 없다 1>&2 & exit /b 1 )
    goto run_py
)
if /i "%KOKBAR_RUNTIME%"=="node" (
    if not defined NODE ( echo KOKBAR_RUNTIME=node 인데 node 가 없다 1>&2 & exit /b 1 )
    goto run_node
)
if not "%KOKBAR_RUNTIME%"=="" ( echo KOKBAR_RUNTIME 은 python 또는 node 다: %KOKBAR_RUNTIME% 1>&2 & exit /b 1 )
if defined PY goto run_py
if defined NODE goto run_node
echo kokbar 를 돌릴 python3^(3.11+^) 도 node^(16+^) 도 없다 - 둘 중 하나를 설치한다. 그 전에도 막대는 쓸 수 있다: 막대에서 클립보드 복사 -^> AI 세션에 붙여넣기 1>&2
exit /b 1

:args
rem 첫 인자 별명(-h · help · 빈 것 → --help, -V · --version → version) 은 그 한 칸만 넘긴다. 나머지는 %* 그대로
set "ALIAS="
if "%~1"=="" set "ALIAS=--help"
if "%~1"=="-h" set "ALIAS=--help"
if "%~1"=="help" set "ALIAS=--help"
if "%~1"=="-V" set "ALIAS=version"
if "%~1"=="--version" set "ALIAS=version"
exit /b 0

:run_py
call :args %1
set "PYTHONPATH=%ROOT%\server;%PYTHONPATH%"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONUTF8=1"
if defined ALIAS ( %PY% -P -m kokbar_server %ALIAS% & exit /b )
%PY% -P -m kokbar_server %*
exit /b

:run_node
call :args %1
if defined ALIAS ( node "%ROOT%\server\node\kokbar.mjs" %ALIAS% & exit /b )
node "%ROOT%\server\node\kokbar.mjs" %*
exit /b
