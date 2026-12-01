$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$buildScript = Join-Path $projectRoot 'build_exe.ps1'
$watchedFiles = @(
    'database.py',
    'monitor.py',
    'servidores\main.py',
    'requirements.txt',
    'requirements-build.txt'
)

function Get-SourceFingerprint {
    $parts = foreach ($relativePath in $watchedFiles) {
        $path = Join-Path $projectRoot $relativePath
        if (Test-Path -LiteralPath $path) {
            $file = Get-Item -LiteralPath $path
            "$relativePath|$($file.Length)|$($file.LastWriteTimeUtc.Ticks)"
        }
    }
    return $parts -join ';'
}

$lastFingerprint = Get-SourceFingerprint
Write-Host 'Vigilando cambios. Mantén esta ventana abierta.'
Write-Host 'Al guardar cambios, se compilará el EXE; el programa debe estar cerrado para reemplazarlo.'

while ($true) {
    Start-Sleep -Milliseconds 750
    $candidateFingerprint = Get-SourceFingerprint
    if ($candidateFingerprint -eq $lastFingerprint) {
        continue
    }

    Start-Sleep -Seconds 2
    $stableFingerprint = Get-SourceFingerprint
    while ($stableFingerprint -ne $candidateFingerprint) {
        $candidateFingerprint = $stableFingerprint
        Start-Sleep -Seconds 2
        $stableFingerprint = Get-SourceFingerprint
    }

    while (Get-Process -Name 'IT_Command_Center' -ErrorAction SilentlyContinue) {
        Write-Host 'Cierra IT_Command_Center.exe para aplicar el nuevo compilado.'
        Start-Sleep -Seconds 3
    }

    try {
        & $buildScript
        $lastFingerprint = Get-SourceFingerprint
        Write-Host 'EXE actualizado. Ciérralo y vuelve a abrirlo para usar esta versión.'
    } catch {
        Write-Warning "Falló la compilación: $_"
        $lastFingerprint = Get-SourceFingerprint
    }
}
