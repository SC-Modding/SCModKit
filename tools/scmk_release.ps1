# SC Mod Kit release tool: tags a mod's repo and builds its release zip from the tag.
#
#   scmk_release.ps1 -Repo C:\mods\MyMod -Tag v1.0.0 -Message "First version"
#   scmk_release.ps1 -Repo C:\mods\MyMod -Tag v1.0.0 -ZipOnly            (zip an existing tag again)
#   scmk_release.ps1 ... -Pack img,assets/MyMod -Rpa mymod_img.rpa      (also a zip with those folders in an .rpa)
#
# The zip holds only what is committed at the tag, in one folder named like the mod folder, ready to unzip
# into the game's mods folder. -ModDir is the mod folder inside the repo ("." when the repo is the mod folder,
# "SCModKit" for the kit's own repo). The tag must match "version" in that folder's mod.json.
# Tags are annotated (and signed if your git signs tags). Nothing is pushed.

param(
    [Parameter(Mandatory = $true)][string]$Repo,
    [Parameter(Mandatory = $true)][string]$Tag,
    [string]$Message = "",
    [string]$ModDir = ".",
    [string]$Name = "",
    [string]$OutDir = "",
    [string[]]$Pack = @(),
    [string]$Rpa = "",
    [string[]]$Exclude = @("dev", "docs", "tools", "template", "examples"),
    [switch]$ZipOnly
)

$ErrorActionPreference = "Stop"
Set-Location $Repo

if ($Tag -notmatch '^v\d+\.\d+\.\d+[a-z]?$') { throw "Tag must look like v1.2.3 or v1.2.3b, got '$Tag'" }
$modJson = Join-Path $Repo (Join-Path $ModDir "mod.json")
if (-not (Test-Path $modJson)) { throw "No mod.json in $ModDir" }
if (-not $Name) { $Name = if ($ModDir -eq ".") { Split-Path $Repo -Leaf } else { Split-Path $ModDir -Leaf } }
if (-not $OutDir) { $OutDir = Join-Path (Split-Path (Split-Path $Repo -Parent) -Parent) (Join-Path "releases" $Name) }

if (-not $ZipOnly) {
    if (-not $Message) { throw "Give a tag message: -Message ""...""" }
    if (git status --porcelain) { throw "Working tree is not clean. Commit first, then tag." }
    $ver = (Get-Content $modJson -Raw | ConvertFrom-Json).version
    if ("v$ver" -ne $Tag) { throw "mod.json says version $ver but the tag is $Tag. Fix mod.json and commit first." }
    git tag -a $Tag -m $Message
    if ($LASTEXITCODE -ne 0) { throw "git tag failed" }
    Write-Host "Tagged $Tag"
}
elseif (-not (git tag -l $Tag)) { throw "Tag $Tag does not exist" }

New-Item -ItemType Directory -Force $OutDir | Out-Null
$zip = Join-Path $OutDir ($Name + $Tag + ".zip")
if (Test-Path $zip) { Remove-Item $zip -Force }

if ($ModDir -eq ".") {
    $ex = @(':(exclude).gitignore', ':(exclude).gitattributes') + ($Exclude | ForEach-Object { ":(exclude)$_" })
    git archive --format=zip --prefix="$Name/" -o $zip $Tag -- . @ex
}
else {
    git archive --format=zip --prefix="$Name/" -o $zip "${Tag}:$ModDir"
}
if ($LASTEXITCODE -ne 0) { throw "git archive failed" }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::OpenRead($zip); $count = $z.Entries.Count; $z.Dispose()
Write-Host "Zip ready: $zip ($count entries)"

if ($Pack.Count -gt 0) {
    if (-not $Rpa) { throw "-Pack needs -Rpa, the archive name (for example mymod_img.rpa)" }
    $packer = Join-Path $PSScriptRoot "scmk_pack.py"
    $packed = Join-Path $OutDir ($Name + $Tag + "-packed.zip")
    if (Test-Path $packed) { Remove-Item $packed -Force }
    $dirArgs = $Pack | ForEach-Object { "--dir"; $_ }
    & python -I $packer pack $zip $packed --rpa $Rpa @dirArgs
    if ($LASTEXITCODE -ne 0) { Write-Warning "Packing failed, only the plain zip was made" }
}
