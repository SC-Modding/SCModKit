# Builds SC Mod Studio's sidecar as one program: sidecar\dist\scmk-sidecar.exe (PyInstaller, a console program
# without a window; the Studio talks to it over stdin and stdout).
#
#   powershell -ExecutionPolicy Bypass -File tools\SCModStudio\sidecar\build_sidecar.ps1
#
# Needs Python 3 with PyInstaller, ctranslate2 and sentencepiece (python -m pip install pyinstaller ctranslate2
# sentencepiece). It bundles the kit's scripts (the checker), tools\scmk_new.py, scmk_translate.py, scmk_pack.py,
# scmk_convert.py, template\ and the translation libraries, as the Mod Maker's build does (the Studio downloads the
# models).
# Check it: python -I tools\SCModStudio\sidecar\tests\test_sidecar.py (runs the built program too).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Resolve-Path (Join-Path $here "..\..\..")
Push-Location $here
try {
    python -c "import PyInstaller" 2>$null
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
    python -m PyInstaller --noconfirm --onefile --console --name scmk-sidecar `
        --add-data "$stage\SCModKit${sep}SCModKit" `
        --add-data "$repo\tools\scmk_new.py${sep}tools" `
        --add-data "$repo\tools\scmk_translate.py${sep}tools" `
        --add-data "$repo\tools\scmk_pack.py${sep}tools" `
        --add-data "$repo\tools\scmk_convert.py${sep}tools" `
        --collect-all ctranslate2 --collect-all sentencepiece `
        --paths "$repo\tools\SCRig" --hidden-import scrig_core.rigfile --hidden-import scrig_core.kitmath `
        --hidden-import scmk_rig_project --hidden-import scmk_rig_motion --hidden-import scmk_ai_fill --hidden-import scrig_core.gen `
        --add-data "$repo\template${sep}template" `
        --distpath "$here\dist" --workpath "$here\build" --specpath "$here\build" `
        "$here\scmk_sidecar.py"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
    Write-Host "made $here\dist\scmk-sidecar.exe"
}
finally {
    Pop-Location
}
