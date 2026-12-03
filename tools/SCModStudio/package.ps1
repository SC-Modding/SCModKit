# Builds SC Mod Studio's package: tools\SCModStudio\dist\SCModStudio\ (not in git), the folder the modder download
# carries as tools\SCModStudio\app\:
#   sc-mod-studio.exe   the app (a release build, its window inside)
#   scmk-sidecar.exe    its Python helper (the kit's checker, translation, Convert, the rig maths), found next to it
#   LICENSES\           the licences of everything bundled (licenses.py), INDEX.txt first
#   README.txt          how to start it
#   VERSION.txt
#
#   powershell -ExecutionPolicy Bypass -File tools\SCModStudio\package.ps1
#
# Needs what each part needs: Rust and Node (the app; ui\node_modules installed), Python 3 with PyInstaller, ctranslate2
# and sentencepiece (the sidecar). Check it: python -I -m unittest discover -s tools\SCModStudio\sidecar\tests
# (test_package.py runs the package from another folder with no Python on the PATH).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $here "dist\SCModStudio"
Push-Location $here
try {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $here "sidecar\build_sidecar.ps1")
    if ($LASTEXITCODE -ne 0) { throw "the sidecar's build failed" }
    & node (Join-Path $here "ui\node_modules\@tauri-apps\cli\tauri.js") build
    if ($LASTEXITCODE -ne 0) { throw "the app's build failed" }
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    New-Item -ItemType Directory -Force $out | Out-Null
    Copy-Item (Join-Path $here "src-tauri\target\release\sc-mod-studio.exe") $out
    Copy-Item (Join-Path $here "sidecar\dist\scmk-sidecar.exe") $out
    & python -I (Join-Path $here "licenses.py") --out (Join-Path $out "LICENSES")
    if ($LASTEXITCODE -ne 0) { throw "a bundled package has no licence text (python -I licenses.py --check)" }
    $version = (Get-Content -Raw (Join-Path $here "src-tauri\tauri.conf.json") | ConvertFrom-Json).version
    [IO.File]::WriteAllText((Join-Path $out "VERSION.txt"), "SC Mod Studio $version`n")
    $readme = @"
SC Mod Studio $version (SC Mod Kit's desktop app)

Start it: double-click sc-mod-studio.exe. Keep scmk-sidecar.exe next to it: it is the Studio's helper (the kit's own
checks, translation, Convert and the rig maths), and the Studio starts it by itself. Nothing needs installing:
Windows 11 has WebView2, which draws the window (on Windows 10, install Microsoft's WebView2 Runtime if it doesn't
open).

Windows may say it doesn't know the publisher: the program isn't signed. Choose More info, then Run anyway, if you
got it from SC Mod Kit's own download.

What it writes: your mods and rigs, where you choose; its settings in %APPDATA%\dev.scmodkit.studio; translation
models, once downloaded, in %LOCALAPPDATA%\SCModKit\translate_models. In a game folder it writes only when you press
Try it in the game (your mod, copied into the game's mods folder). The game's pictures are read where they are and
never copied.

Check it: sc-mod-studio.exe --selftest (no window; one line per check, also in %TEMP%\scmk_studio_selftest.txt).

LICENSES\INDEX.txt lists everything bundled, with its licence; each has its folder.
"@
    [IO.File]::WriteAllText((Join-Path $out "README.txt"), ($readme -replace "`r`n", "`n"))
    $mb = (Get-ChildItem -Recurse -File $out | Measure-Object -Sum Length).Sum / 1MB
    "made {0} ({1:N1} MB)" -f $out, $mb
}
finally {
    Pop-Location
}
