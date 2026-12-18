# Prints whoami, date and the student ID around the output of one step,
# so that every terminal screenshot shows all three.
# Usage: ./show.ps1 <step>       (for read / write the API must be running)
#   step: seed | tests | read | write
param(
    [Parameter(Mandatory = $true)][ValidateSet("seed", "tests", "read", "write")][string]$Step
)
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Show-Header {
    Write-Host ("-" * 60)
    Write-Host "whoami : $(whoami)"
    Write-Host "date   : $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    Write-Host "Ad     : Nihat Garibli (M656a4)"
    Write-Host "ID     : AT00372103 (seed: 372103)"
    Write-Host ("-" * 60)
}
Show-Header
switch ($Step) {
    "seed"  { python scripts/seed.py }
    "tests" { python -m pytest -v tests }
    "read"  { python scripts/client_demo.py read }
    "write" { python scripts/client_demo.py write }
}
Show-Header
