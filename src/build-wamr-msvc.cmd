@echo off
setlocal enabledelayedexpansion
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if not defined VS exit /b 2
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" || exit /b 2
cmake -G "Visual Studio 17 2022" -A x64 -S wamr\product-mini\platforms\windows -B wamr-msvc -DWAMR_BUILD_TARGET=X86_64 -DWAMR_BUILD_INTERP=0 -DWAMR_BUILD_AOT=1 -DWAMR_BUILD_JIT=0 -DWAMR_BUILD_FAST_JIT=0 -DWAMR_BUILD_LIBC_WASI=1 -DWAMR_BUILD_REF_TYPES=1 -DWAMR_BUILD_LIBC_BUILTIN=0 || exit /b 3
cmake --build wamr-msvc --config Release --target vmlib --parallel 4 || exit /b 4
set "WLIB="
for /r wamr-msvc %%i in (iwasm.lib vmlib.lib libiwasm.lib) do if exist "%%i" set "WLIB=%%i"
if not defined WLIB exit /b 5
cl /nologo /O2 /MD /std:c11 /DNATIVE_WAMR /DWASM_RUNTIME_API_EXTERN= /Iwamr\core\iwasm\include src\runner.c "!WLIB!" ws2_32.lib ntdll.lib psapi.lib bcrypt.lib userenv.lib advapi32.lib shlwapi.lib shell32.lib /Fe:out\wamr.exe || exit /b 6
exit /b 0
