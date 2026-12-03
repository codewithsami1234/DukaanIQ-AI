# Builds the Vercel frontend against an https API origin.
# Reading this file does nothing. It does not run git, migrations, or AWS commands.
# A local build starts only when you execute the script.
# Vercel production deploy runs only after you type YES.
#Requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$ApiUrl
)

$ErrorActionPreference = "Stop"
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
$RepoRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $RepoRoot "frontend"

function Confirm-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host $Message
    $answer = Read-Host "Type YES to continue, or anything else to stop"
    if ($answer -cne "YES") {
        Write-Host "Stopped. The Vercel project was not deployed."
        exit 1
    }
}

$ApiUrl = $ApiUrl.Trim().TrimEnd("/")
if ([string]::IsNullOrWhiteSpace($ApiUrl)) {
    Write-Host "VITE_API_URL is empty. Pass the https API origin, for example https://dukaaniq-api-live.vercel.app."
    exit 1
}

try {
    $parsed = [Uri]$ApiUrl
} catch {
    Write-Host "VITE_API_URL is not an absolute URL."
    exit 1
}

$hostName = $parsed.Host.ToLowerInvariant()
$blockedHosts = @(
    "localhost", "127.0.0.1", "::1",
    "example.com", "api.example.com", "placeholder.invalid"
)
if ($parsed.Scheme -ne "https" -or $blockedHosts -contains $hostName) {
    Write-Host "Refusing '$ApiUrl'. Production VITE_API_URL must be https and must not be localhost or a placeholder host."
    exit 1
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Host "npm is not installed."
    exit 1
}
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "frontend\node_modules is missing. From the frontend folder run: npm install"
    exit 1
}

Write-Host "Production API origin: $ApiUrl"
Write-Host "The existing site https://dukaandiq-web.vercel.app stays as it is until you confirm the Vercel deploy."
Confirm-Step "Build the frontend locally with this API origin? This does not publish the site."

Push-Location $FrontendDir
try {
    $env:VITE_API_URL = $ApiUrl
    npm run build
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Frontend build failed. Nothing was published."
        exit 1
    }
} finally {
    Pop-Location
    Remove-Item Env:VITE_API_URL -ErrorAction SilentlyContinue
}

$bundle = Get-ChildItem (Join-Path $FrontendDir "dist\assets\index-*.js") | Select-Object -First 1
if (-not $bundle) {
    Write-Host "The production bundle was not created. Nothing was published."
    exit 1
}
$bundleText = Get-Content -Raw $bundle.FullName
$hasApi = $bundleText -like "*${hostName}*"
$hasLocal = ($bundleText -like "*localhost:8000*") -or ($bundleText -like "*127.0.0.1:8000*")
if (-not $hasApi -or $hasLocal) {
    Write-Host "The built bundle does not point only at $hostName. Nothing was published."
    exit 1
}

Write-Host "Local build finished in frontend\dist and contains $hostName."
Confirm-Step "Publish to the existing Vercel project dukaandiq-web with this API origin? This replaces the live frontend."

if (-not (Get-Command npx -ErrorAction SilentlyContinue)) {
    Write-Host "npx is not available. The local build is ready. Deploy it from the Vercel dashboard instead."
    exit 1
}

Push-Location $FrontendDir
try {
    $env:VITE_API_URL = $ApiUrl
    npx vercel --prod --yes --build-env "VITE_API_URL=$ApiUrl"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Vercel deploy did not succeed. Check the output above."
        exit 1
    }
} finally {
    Pop-Location
    Remove-Item Env:VITE_API_URL -ErrorAction SilentlyContinue
}

Write-Host "Vercel production deploy command finished. Run scripts\check-deployment.ps1 against the live URLs before treating the site as ready."
