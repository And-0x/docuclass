$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

$tesseract = $env:TESSERACT_CMD
if (-not $tesseract) { $tesseract = 'C:\Program Files\Tesseract-OCR\tesseract.exe' }
if (-not (Test-Path -LiteralPath $tesseract)) {
    $found = Get-Command tesseract -ErrorAction SilentlyContinue
    if ($found) { $tesseract = $found.Source }
}
if (-not (Test-Path -LiteralPath $tesseract)) {
    throw 'Falta Tesseract OCR. Consulta README.md para instalarlo.'
}
$env:TESSERACT_CMD = $tesseract
$tessdata = Join-Path $PSScriptRoot 'tessdata'
if (Test-Path -LiteralPath $tessdata) { $env:TESSDATA_PREFIX = $tessdata }
$languages = & $tesseract --list-langs 2>&1 | Out-String
if ($LASTEXITCODE -ne 0 -or $languages -notmatch '(?m)^spa\s*$' -or $languages -notmatch '(?m)^eng\s*$') {
    Write-Host 'Descargando modelos spa y eng a tessdata (sin permisos de administrador)...'
    New-Item -ItemType Directory -Force -Path $tessdata | Out-Null
    foreach ($lang in @('spa', 'eng')) {
        $target = Join-Path $tessdata "$lang.traineddata"
        if (-not (Test-Path -LiteralPath $target)) {
            $partial = "$target.part"
            try {
                Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$lang.traineddata" -OutFile $partial
                Move-Item -LiteralPath $partial -Destination $target -Force
            } finally {
                Remove-Item -LiteralPath $partial -ErrorAction SilentlyContinue
            }
        }
    }
    $env:TESSDATA_PREFIX = $tessdata
    $languages = & $tesseract --list-langs 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $languages -notmatch '(?m)^spa\s*$' -or $languages -notmatch '(?m)^eng\s*$') {
        throw 'No se pudieron cargar los modelos OCR. Revisa tessdata y README.md.'
    }
}

$python = $null
$pythonArgs = @()
if ($env:DOCUCLASS_PYTHON -and (Test-Path -LiteralPath $env:DOCUCLASS_PYTHON)) {
    $python = $env:DOCUCLASS_PYTHON
} else {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($version in @('-3.14', '-3.13', '-3.12', '-3.11', '-3.10', '-3')) {
            & $launcher.Source $version -c 'import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) {
                $python = $launcher.Source
                $pythonArgs = @($version)
                break
            }
        }
    }
    if (-not $python) {
        foreach ($command in @('python3.14', 'python3.13', 'python3.12', 'python3.11', 'python3.10', 'python')) {
            $found = Get-Command $command -ErrorAction SilentlyContinue
            if (-not $found -or $found.Source -like '*\Microsoft\WindowsApps\*') { continue }
            & $found.Source -c 'import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) {
                $python = $found.Source
                break
            }
        }
    }
    if (-not $python -and $env:APPDATA) {
        $uvRoot = Join-Path $env:APPDATA 'uv\python'
        if (Test-Path -LiteralPath $uvRoot) {
            $managed = Get-ChildItem -LiteralPath $uvRoot -Directory -Filter 'cpython-3.*' |
                Sort-Object Name -Descending
            foreach ($entry in $managed) {
                $candidate = Join-Path $entry.FullName 'python.exe'
                if (-not (Test-Path -LiteralPath $candidate)) { continue }
                & $candidate -c 'import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>$null | Out-Null
                if ($LASTEXITCODE -eq 0) {
                    $python = $candidate
                    break
                }
            }
        }
    }
}
if (-not $python) {
    throw 'Falta Python 3.10 o superior con Tkinter. Instala Python para Windows y vuelve a abrir iniciar_docuclass.bat.'
}

$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host 'Preparando entorno Python local...'
    & $python @pythonArgs -m venv (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear .venv. Comprueba que Python incluya venv y pip.' }
}
& $venvPython -c 'import tkinter, sqlite3'
if ($LASTEXITCODE -ne 0) { throw 'Python no tiene Tkinter o SQLite. Reinstala Python con los componentes estándar.' }

$ErrorActionPreference = 'Continue'
& $venvPython -m pip show pypdf 2>$null | Out-Null
$pypdfFound = $LASTEXITCODE -eq 0
$ErrorActionPreference = 'Stop'
if (-not $pypdfFound) {
    Write-Host 'Instalando pypdf para leer PDF con texto...'
    $ErrorActionPreference = 'Continue'
    & $venvPython -m pip install --disable-pip-version-check --timeout 5 --retries 1 -r (Join-Path $PSScriptRoot 'requirements.txt')
    $installExitCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($installExitCode -ne 0) {
        Write-Warning 'No se pudo instalar pypdf. JPG y PNG funcionan; para PDF con texto instala la dependencia indicada en README.md.'
    }
}
if (-not (Get-Command pdftoppm -ErrorAction SilentlyContinue)) {
    Write-Host 'PDF escaneados: instala Poppler y agrega pdftoppm al PATH si vas a usarlos.'
}

& $venvPython (Join-Path $PSScriptRoot 'app.py')
if ($LASTEXITCODE -ne 0) { throw 'La aplicación terminó con un error. Revisa el mensaje anterior.' }
