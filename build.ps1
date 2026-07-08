<#
.SYNOPSIS
    Build reproductible de BELIFE NIU Automate.

.DESCRIPTION
    Reconstruit un environnement Python propre à partir de requirements.txt,
    compile l'exécutable avec PyInstaller, puis télécharge le Chromium
    Playwright DIRECTEMENT dans le dossier de sortie avec ce même environnement.

    Ceci élimine la cause la plus fréquente du message "navigateur introuvable"
    en production : un dossier 'browsers' généré à un moment différent, avec
    une version de Playwright différente de celle embarquée dans l'exe. En
    régénérant toujours les deux (exe + browsers) dans le même environnement
    virtuel au même instant, ils restent forcément en phase.

.OUTPUTS
    dist\NUI-Automate.exe
    dist\browsers\   (à distribuer obligatoirement à côté de l'exe)
#>

$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$venvPath = Join-Path $root ".venv-build"
$distPath = Join-Path $root "dist"
$browsersPath = Join-Path $distPath "browsers"

Write-Host "==> Recreation de l'environnement de build : $venvPath"
if (Test-Path $venvPath) { Remove-Item -Recurse -Force $venvPath }
python -m venv $venvPath

$venvPython = Join-Path $venvPath "Scripts\python.exe"

Write-Host "==> Installation des dependances exactes (requirements.txt)"
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $root "requirements.txt")
& $venvPython -m pip install pyinstaller

Write-Host "==> Construction de l'executable (PyInstaller)"
if (Test-Path $distPath) { Remove-Item -Recurse -Force $distPath }
& $venvPython -m PyInstaller --noconfirm --onefile --windowed --name "NUI-Automate" (Join-Path $root "nui-scraping.py")

Write-Host "==> Telechargement du Chromium correspondant a CETTE version de Playwright, directement dans dist\browsers"
$env:PLAYWRIGHT_BROWSERS_PATH = $browsersPath
& $venvPython -m playwright install chromium

Write-Host ""
Write-Host "==> Build termine."
Write-Host "    Executable  : dist\NUI-Automate.exe"
Write-Host "    Navigateurs : dist\browsers\"
Write-Host "    Distribuez TOUJOURS les deux ensemble (ou passez par installer.iss)."
