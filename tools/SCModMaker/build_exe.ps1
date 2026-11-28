# Builds SCModMaker.exe (one file) for people without Python, with the kit's checker, the tools it uses and the
# templates inside it. Needs PyInstaller once:  python -m pip install pyinstaller
#
#   pwsh tools/SCModMaker/build_exe.ps1            -> tools/SCModMaker/dist/SCModMaker.exe
#
# Check the build: SCModMaker.exe --selftest makes a mod from each bundled template, checks it, writes
# %TEMP%\scmk_maker_selftest.txt ("ok" per template) and closes by itself.
#
# Windows may warn about a new program from an unknown publisher (it isn't signed). Say so where you share it,
# and share the .pyw too for people who prefer to run the source.

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here "..\..")
Push-Location $here
try {
    python -m PyInstaller --version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller is missing: python -m pip install pyinstaller" }
    $sep = ";"
    # the kit's scripts only: no compiled .rpyc, logs or caches from a game run
    $stage = Join-Path $here "build\stage"
    if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
    New-Item -ItemType Directory -Force $stage | Out-Null
    Copy-Item -Recurse "$repo\SCModKit" "$stage\SCModKit"
    Get-ChildItem -Recurse "$stage\SCModKit" -Include *.rpyc, *.pyc | Remove-Item -Force
    foreach ($d in "mod_logs", "__pycache__") {
        Get-ChildItem -Recurse -Directory "$stage\SCModKit" -Filter $d | Remove-Item -Recurse -Force
    }
    python -m PyInstaller --noconfirm --onefile --windowed --name SCModMaker `
        --add-data "$stage\SCModKit${sep}SCModKit" `
        --add-data "$repo\tools\scmk_new.py${sep}tools" `
        --add-data "$repo\template${sep}template" `
        --distpath "$here\dist" --workpath "$here\build" --specpath "$here\build" `
        "$here\SCModMaker.pyw"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
    Write-Host "made $here\dist\SCModMaker.exe"
}
finally {
    Pop-Location
}
