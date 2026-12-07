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
    # the release exe's panic texts would name the build's folders (the cargo registry in the builder's user folder, this
    # repo's path in panic texts): mapped to short names, the user folder first (the last map that matches is used).
    # (the app's own repo_dir() is a development build's only, so no build folder is left in the exe: 1.0.16 M17)
    $cargoHome = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $env:USERPROFILE ".cargo" }
    $repo = (Resolve-Path (Join-Path $here "..\..")).Path
    $rustflags = $env:RUSTFLAGS
    $env:RUSTFLAGS = (@($rustflags, "--remap-path-prefix=$($env:USERPROFILE)=~", "--remap-path-prefix=$cargoHome=cargo",
        "--remap-path-prefix=$repo=SCModKit") | Where-Object { $_ }) -join " "
    try {
        & node (Join-Path $here "ui\node_modules\@tauri-apps\cli\tauri.js") build
        if ($LASTEXITCODE -ne 0) { throw "the app's build failed" }
    }
    finally {
        $env:RUSTFLAGS = $rustflags
    }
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
got it from SC Mod Kit's own download. Smart App Control (Windows 11, in Windows Security under App & browser
control) is stricter: while it is on, it blocks unsigned programs like this one with no Run anyway, so the Studio
can't start on that PC. Whether to change that setting is your call: on some Windows versions, turning it back on
later may need a reinstall.

What it writes: your mods and rigs, where you choose; its settings in %APPDATA%\dev.scmodkit.studio; its window's
own data (WebView2's) in %LOCALAPPDATA%\dev.scmodkit.studio; translation models, once downloaded, in
%LOCALAPPDATA%\SCModKit\translate_models; a few short-lived files in %TEMP%. In a game folder it writes only when you press
Try it in the game (your mod, copied into the game's mods folder). The game's pictures are read where they are and
never copied.

Check it: sc-mod-studio.exe --selftest (no window, and nothing shows in a console: its result, one line per check, is
written to %TEMP%\scmk_studio_selftest.txt).

LICENSES\INDEX.txt lists everything bundled, with its licence; each has its folder.
"@
    [IO.File]::WriteAllText((Join-Path $out "README.txt"), ($readme -replace "`r`n", "`n"))
    $mb = (Get-ChildItem -Recurse -File $out | Measure-Object -Sum Length).Sum / 1MB
    "made {0} ({1:N1} MB)" -f $out, $mb
}
finally {
    Pop-Location
}
