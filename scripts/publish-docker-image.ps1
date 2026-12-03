# Build and push multi-arch image to Docker Hub.
#
# Usage:
#   $env:DOCKERHUB_USER = "myuser"
#   .\scripts\publish-docker-image.ps1
#
# Optional:
#   .\scripts\publish-docker-image.ps1 -Version 0.1.0 -Platforms linux/amd64
#   .\scripts\publish-docker-image.ps1 -LoadLocally   # build only, load into local docker

param(
    [string]$DockerHubUser = $env:DOCKERHUB_USER,
    [string]$Version = "",
    [string[]]$Platforms = @("linux/amd64", "linux/arm64"),
    [switch]$LoadLocally,
    [switch]$NoLatestTag
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path (Join-Path $Root "Dockerfile"))) {
    throw "Dockerfile not found under $Root"
}

$EnvFile = Join-Path $Root "docker\image.env"
if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match '^\s*([^#=]+)=(.*)$') {
            $name = $matches[1].Trim()
            $value = $matches[2].Trim()
            if (-not (Get-Item "Env:$name" -ErrorAction SilentlyContinue)) {
                Set-Item -Path "Env:$name" -Value $value
            }
        }
    }
    if (-not $DockerHubUser -and $env:DOCKER_IMAGE -match '^([^/]+)/') {
        $DockerHubUser = $Matches[1]
    }
}

if (-not $DockerHubUser) {
    throw "Set DOCKERHUB_USER (environment variable or docker/image.env)."
}

if (-not $Version) {
    $pyproject = Join-Path $Root "pyproject.toml"
    if (Test-Path $pyproject) {
        $line = Select-String -Path $pyproject -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
        if ($line) {
            $Version = $line.Matches.Groups[1].Value
        }
    }
    if (-not $Version) {
        $Version = "0.1.0"
    }
}

$ImageRepo = "docker.io/$DockerHubUser/intune-endpoint-ux-exporter"
$platformArg = ($Platforms -join ",")

Write-Host "Image: $ImageRepo"
Write-Host "Version tag: $Version"
Write-Host "Platforms: $platformArg"

docker version | Out-Null

$builder = "intune-ux-exporter-buildx"
docker buildx inspect $builder 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    docker buildx create --name $builder --use | Out-Null
} else {
    docker buildx use $builder | Out-Null
}

$tags = @("-t", "${ImageRepo}:$Version")
if (-not $NoLatestTag) {
    $tags += @("-t", "${ImageRepo}:latest")
}

$args = @(
    "buildx", "build",
    "--platform", $platformArg,
    "--build-arg", "VERSION=$Version",
    "--file", (Join-Path $Root "Dockerfile")
) + $tags

if ($LoadLocally) {
    if ($Platforms.Count -gt 1) {
        Write-Warning "LoadLocally uses only the first platform: $($Platforms[0])"
    }
    $args = @(
        "build",
        "--build-arg", "VERSION=$Version",
        "--file", (Join-Path $Root "Dockerfile"),
        "-t", "${ImageRepo}:$Version"
    )
    if (-not $NoLatestTag) {
        $args += @("-t", "${ImageRepo}:latest")
    }
    $args += (Join-Path $Root ".")
    Push-Location $Root
    try {
        & docker @args
    } finally {
        Pop-Location
    }
    exit $LASTEXITCODE
}

$args += @("--push", (Join-Path $Root "."))
Push-Location $Root
try {
    Write-Host "Logging in to Docker Hub (if not already authenticated)..."
    docker login docker.io
    & docker @args
} finally {
    Pop-Location
}

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "Published:"
    Write-Host "  docker pull ${ImageRepo}:$Version"
    if (-not $NoLatestTag) {
        Write-Host "  docker pull ${ImageRepo}:latest"
    }
    Write-Host ""
    Write-Host "Update README Docker Hub link:"
    Write-Host "  https://hub.docker.com/r/$DockerHubUser/intune-endpoint-ux-exporter"
}