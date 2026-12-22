[CmdletBinding()]
param(
    [switch]$InstallOpenCode,
    [switch]$InstallOllama
)

$ErrorActionPreference = "Stop"

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

Write-Host "ZERO — YOUNG MASTER STUDIO | Windows local AI setup" -ForegroundColor Cyan

if (-not (Test-Command "node") -or -not (Test-Command "npm")) {
    Write-Warning "Node.js LTS and npm are required for the OpenCode npm installation option."
    if ($InstallOpenCode) { throw "Install Node.js LTS, reopen PowerShell, then rerun this script." }
}

if ($InstallOllama -and -not (Test-Command "ollama")) {
    if (-not (Test-Command "winget")) { throw "winget is unavailable. Install Ollama manually, then rerun." }
    winget install --id Ollama.Ollama --exact --accept-source-agreements --accept-package-agreements
}

if ($InstallOpenCode -and -not (Test-Command "opencode")) {
    npm install --global @opencode/cli
}

Write-Host ""
Write-Host "Detected runtimes:"
foreach ($tool in @("git", "python", "node", "npm", "ollama", "opencode", "ffmpeg", "ffprobe", "blender")) {
    if (Test-Command $tool) {
        Write-Host ("  [OK] " + $tool)
    } else {
        Write-Host ("  [--] " + $tool + " (optional or not installed)")
    }
}

if (Test-Command "ollama") {
    Write-Host ""
    Write-Host "Local Ollama models currently installed:"
    ollama list
    Write-Host "No model weights were downloaded by this script."
}

Write-Host ""
Write-Host "Next:"
Write-Host "  1. Start Ollama and confirm it listens on http://127.0.0.1:11434."
Write-Host "  2. Select an already-installed coding model with a large context window in OpenCode (/models)."
Write-Host "  3. From the repository root run: opencode"
Write-Host "  4. In ZERO run: python ZERO_YOUNG_MASTER_STUDIO/zero doctor"
Write-Host "  5. Install FFmpeg separately if it is not detected; ZERO uses it for local renders."
Write-Host ""
Write-Host "Model downloads are intentionally manual. Check model memory requirements and model-card license first."
