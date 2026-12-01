$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

if (Get-Process -Name 'IT_Command_Center' -ErrorAction SilentlyContinue) {
    throw 'Cierra IT_Command_Center.exe antes de generar una nueva versión.'
}

$python = (Get-Command python -ErrorAction Stop).Source
& $python -m pip install -r (Join-Path $projectRoot 'requirements-build.txt')
if ($LASTEXITCODE -ne 0) {
    throw 'No se pudieron instalar los requisitos de compilación.'
}

$scriptDirectories = @(
    (& $python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))").Trim(),
    (& $python -c "import sysconfig; print(sysconfig.get_path('scripts'))").Trim()
)
$fletPath = $null
foreach ($directory in $scriptDirectories) {
    $candidate = Join-Path $directory 'flet.exe'
    if (Test-Path -LiteralPath $candidate) {
        $fletPath = $candidate
        break
    }
}
if (-not $fletPath) {
    $fletCommand = Get-Command flet.exe -ErrorAction SilentlyContinue
    if ($fletCommand) {
        $fletPath = $fletCommand.Source
    } else {
        throw 'No se encontró flet.exe después de instalar requirements-build.txt.'
    }
}

$buildRoot = Join-Path $projectRoot 'build'
$workPath = Join-Path $buildRoot 'pyinstaller'
$stagePath = Join-Path $buildRoot ("dist-stage-" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $workPath, $stagePath -Force | Out-Null

$pyInstallerArgs = @(
    "--pyinstaller-build-args=--paths=$projectRoot"
    "--pyinstaller-build-args=--workpath=$workPath"
    "--pyinstaller-build-args=--specpath=$workPath"
    '--pyinstaller-build-args=--noconfirm'
    '--pyinstaller-build-args=--clean'
)
$python3tDll = Join-Path (Split-Path -Parent $python) 'abi3t-compat\python3t.dll'
if (Test-Path -LiteralPath $python3tDll) {
    $pyInstallerArgs += "--pyinstaller-build-args=--add-binary=$python3tDll;cryptography\hazmat\bindings"
}

& $fletPath pack (Join-Path $projectRoot 'servidores\main.py') `
    --name IT_Command_Center `
    --product-name 'IT Command Center' `
    --file-description 'Centro de control de IT' `
    --product-version 1.0.0 `
    --file-version 1.0.0.0 `
    --distpath $stagePath `
    --hidden-import database `
    --yes `
    @pyInstallerArgs

if ($LASTEXITCODE -ne 0) {
    throw 'Flet no pudo compilar el ejecutable.'
}

$stagedExe = Join-Path $stagePath 'IT_Command_Center.exe'
if (-not (Test-Path -LiteralPath $stagedExe)) {
    throw "No se encontró el ejecutable esperado en $stagePath."
}

$distPath = Join-Path $projectRoot 'dist'
New-Item -ItemType Directory -Path $distPath -Force | Out-Null
$finalExe = Join-Path $distPath 'IT_Command_Center.exe'
if (Test-Path -LiteralPath $finalExe) {
    $previousExe = Join-Path $stagePath 'previous.exe'
    [System.IO.File]::Replace($stagedExe, $finalExe, $previousExe)
} else {
    Move-Item -LiteralPath $stagedExe -Destination $finalExe
}

Remove-Item -LiteralPath $stagePath -Recurse -Force
Write-Host "Ejecutable actualizado: $finalExe"
