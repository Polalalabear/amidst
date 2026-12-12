$ErrorActionPreference = 'Stop'
$entry = Join-Path $PSScriptRoot 'reproduce.py'
if ($env:AMIDST_PYTHON) {
    & $env:AMIDST_PYTHON -I -B -X utf8 $entry @args
} elseif (Get-Command py.exe -ErrorAction SilentlyContinue) {
    & py.exe -3.12 -I -B -X utf8 $entry @args
} else {
    & python.exe -I -B -X utf8 $entry @args
}
exit $LASTEXITCODE
