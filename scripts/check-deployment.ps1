# Read-only check of a frontend and an API. It does not deploy or change data.
#Requires -Version 5.1
param(
    [string]$FrontendUrl = "https://dukaandiq-web.vercel.app",
    [string]$BackendUrl = "https://dukaaniq-api-live.vercel.app"
)

$ErrorActionPreference = "Stop"
if (Get-Variable PSNativeCommandUseErrorActionPreference -ErrorAction SilentlyContinue) {
    $PSNativeCommandUseErrorActionPreference = $false
}
$FrontendUrl = $FrontendUrl.Trim().TrimEnd("/")
$BackendUrl = $BackendUrl.Trim().TrimEnd("/")

function Invoke-Probe {
    param(
        [string]$Url,
        [string[]]$Headers = @(),
        [string]$Method = "GET"
    )
    $bodyFile = New-TemporaryFile
    $headerFile = New-TemporaryFile
    try {
        $curlArgs = @("-sS", "-m", "30", "-D", $headerFile.FullName, "-o", $bodyFile.FullName, "-w", "%{http_code}", "-X", $Method)
        foreach ($header in $Headers) {
            $curlArgs += @("-H", $header)
        }
        $curlArgs += $Url
        $code = & curl.exe @curlArgs
        if ($LASTEXITCODE -ne 0) {
            return @{ Code = "curl-failed"; Headers = ""; Body = "" }
        }
        $headerText = Get-Content -Raw -ErrorAction SilentlyContinue $headerFile.FullName
        $bodyText = Get-Content -Raw -ErrorAction SilentlyContinue $bodyFile.FullName
        return @{ Code = $code; Headers = $headerText; Body = $bodyText }
    } finally {
        Remove-Item $bodyFile.FullName, $headerFile.FullName -Force -ErrorAction SilentlyContinue
    }
}

function Show-Result {
    param([string]$Name, [bool]$Ok, [string]$Detail)
    $mark = $(if ($Ok) { "PASS" } else { "FAIL" })
    Write-Host "$mark  $Name  $Detail"
    if (-not $Ok) { $script:Failed = $true }
}

$Failed = $false
Write-Host "Read-only deployment check"
Write-Host "Frontend: $FrontendUrl"
Write-Host "Backend:  $BackendUrl"
Write-Host "This check only reads the URLs above. It does not deploy, migrate, or change data."
Write-Host ""

if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) {
    Write-Host "curl.exe is required."
    exit 1
}

$homePage = Invoke-Probe $FrontendUrl
Show-Result "Frontend home" ($homePage.Code -eq "200") "HTTP $($homePage.Code)"

$loginPage = Invoke-Probe "$FrontendUrl/login"
Show-Result "Frontend /login" ($loginPage.Code -eq "200" -and $loginPage.Body -match "id=.root.") "HTTP $($loginPage.Code)"

$bundleOk = $false
$bundleDetail = "bundle was not found"
if ($homePage.Body -match 'src="(/assets/index-[^"]+\.js)"') {
    $scriptPath = $Matches[1]
    $scriptUrl = "$FrontendUrl$scriptPath"
    $scriptBody = Invoke-Probe $scriptUrl
    $backendHost = ([Uri]$BackendUrl).Host
    $pointsAtBackend = $scriptBody.Body -like "*${backendHost}*"
    $pointsAtLocal = $scriptBody.Body -like "*localhost:8000*" -or $scriptBody.Body -like "*127.0.0.1:8000*"
    $bundleOk = ($scriptBody.Code -eq "200" -and $pointsAtBackend -and -not $pointsAtLocal)
    $bundleDetail = "HTTP $($scriptBody.Code); contains $backendHost=$pointsAtBackend; local API fallback=$pointsAtLocal"
}
Show-Result "Frontend bundle API origin" $bundleOk $bundleDetail

$health = Invoke-Probe "$BackendUrl/api/health"
$healthOk = ($health.Code -eq "200" -and $health.Body -match '"status"\s*:\s*"ok"' -and $health.Body -match '"database"\s*:\s*"ok"')
Show-Result "Backend /api/health" $healthOk "HTTP $($health.Code) $($health.Body)"

$ready = Invoke-Probe "$BackendUrl/api/ready"
if ($ready.Code -eq "200") {
    Show-Result "Backend /api/ready" $true "HTTP 200"
} elseif ($ready.Code -eq "404") {
    Show-Result "Backend /api/ready" $false "HTTP 404. This API does not have the readiness route yet."
} else {
    Show-Result "Backend /api/ready" $false "HTTP $($ready.Code) $($ready.Body)"
}

$docs = Invoke-Probe "$BackendUrl/docs"
if ($docs.Code -eq "404") {
    Show-Result "API docs hidden" $true "HTTP 404, expected for the production image"
} elseif ($docs.Code -eq "200") {
    Show-Result "API docs hidden" $false "HTTP 200. Docs are public. The new production image hides /docs."
} else {
    Show-Result "API docs hidden" $false "HTTP $($docs.Code)"
}

$cors = Invoke-Probe "$BackendUrl/api/auth/login" @(
    "Origin: $FrontendUrl",
    "Access-Control-Request-Method: POST",
    "Access-Control-Request-Headers: authorization,content-type"
) "OPTIONS"
$allowOrigin = '(?im)^\s*Access-Control-Allow-Origin\s*:\s*' + [regex]::Escape($FrontendUrl) + '\s*$'
$allowsFrontend = $cors.Headers -match $allowOrigin
Show-Result "CORS preflight" ($cors.Code -eq "200" -and $allowsFrontend) "HTTP $($cors.Code); allow frontend=$allowsFrontend"

$me = Invoke-Probe "$BackendUrl/api/auth/me"
Show-Result "Auth without token" ($me.Code -eq "401") "HTTP $($me.Code)"

Write-Host ""
if ($Failed) {
    Write-Host "Check finished with failures. This does not mean a new deployment succeeded or failed, because this script only reads the URLs you named."
    exit 1
}
Write-Host "Check finished. The named URLs answered the read-only probes."
exit 0
