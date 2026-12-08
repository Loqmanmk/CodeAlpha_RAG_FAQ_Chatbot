<#
.SYNOPSIS
    Windows PowerShell equivalent of the Makefile. Every task wraps Docker.
.EXAMPLE
    .\tasks.ps1 up
    .\tasks.ps1 test
    .\tasks.ps1 add-py -Pkg httpx
    .\tasks.ps1 nlp -Text "Where is my parcel?"
#>
param(
    [Parameter(Position = 0)]
    [string]$Task = "help",
    [string]$Pkg = "",
    [string]$Text = ""
)

# Docker prints progress on stderr; Windows PowerShell 5.1 would turn that into
# terminating errors under "Stop". Failures are detected via $LASTEXITCODE instead.
$ErrorActionPreference = "Continue"

function Invoke-Step {
    param([string[]]$Cmd)
    Write-Host "> $($Cmd -join ' ')" -ForegroundColor DarkGray
    & $Cmd[0] $Cmd[1..($Cmd.Length - 1)]
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

function Invoke-Backend { param([string]$Shell) Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "backend", "sh", "-c", $Shell) }
function Invoke-Frontend { param([string]$Shell) Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "frontend", "sh", "-c", $Shell) }
function Assert-Pkg { if (-not $Pkg) { Write-Error "Pass a package name: .\tasks.ps1 $Task -Pkg <name>" } }

$FeInstall = "pnpm install --frozen-lockfile"

$tasks = [ordered]@{
    "up"             = { Invoke-Step @("docker", "compose", "up", "-d", "--build") }
    "down"           = { Invoke-Step @("docker", "compose", "down") }
    "logs"           = { Invoke-Step @("docker", "compose", "logs", "-f") }
    "build"          = { Invoke-Step @("docker", "compose", "build") }
    "ps"             = { Invoke-Step @("docker", "compose", "ps") }
    "test-backend"   = { Invoke-Backend "uv run --frozen pytest" }
    "test-frontend"  = { Invoke-Frontend "$FeInstall && pnpm test" }
    "test"           = { & $tasks["test-backend"]; & $tasks["test-frontend"] }
    "lint-backend"   = { Invoke-Backend "uv run --frozen ruff check . && uv run --frozen black --check ." }
    "lint-frontend"  = { Invoke-Frontend "$FeInstall && pnpm lint && pnpm format:check" }
    "lint"           = { & $tasks["lint-backend"]; & $tasks["lint-frontend"] }
    "format"         = {
        Invoke-Backend "uv run --frozen ruff check --fix . && uv run --frozen black ."
        Invoke-Frontend "$FeInstall && pnpm format"
    }
    "typecheck"      = {
        Invoke-Backend "uv run --frozen mypy"
        Invoke-Frontend "$FeInstall && pnpm typecheck"
    }
    "check"          = { & $tasks["lint"]; & $tasks["typecheck"]; & $tasks["test"] }
    "audit"          = {
        Invoke-Backend "sh scripts/audit.sh"
        Invoke-Frontend "$FeInstall && pnpm audit --prod"
    }
    "nlp"            = { Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "backend", "uv", "run", "--frozen", "python", "-m", "app.nlp", $Text) }
    "eval"           = { Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "backend", "uv", "run", "--frozen", "python", "-m", "app.eval") }
    "llm-up"         = { Invoke-Step @("docker", "compose", "--profile", "llm", "up", "-d", "--build") }
    "llm-pull"       = { Assert-Pkg; Invoke-Step @("docker", "compose", "--profile", "llm", "exec", "ollama", "ollama", "pull", $Pkg) }
    "admin-credentials" = { Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "backend", "uv", "run", "--frozen", "python", "-m", "app.tools.admin_credentials") }
    "lock"           = { Invoke-Backend "uv lock"; Invoke-Frontend "pnpm install" }
    "add-py"         = { Assert-Pkg; Invoke-Backend "uv add $Pkg" }
    "add-py-dev"     = { Assert-Pkg; Invoke-Backend "uv add --dev $Pkg" }
    "add-js"         = { Assert-Pkg; Invoke-Frontend "pnpm add $Pkg" }
    "add-js-dev"     = { Assert-Pkg; Invoke-Frontend "pnpm add -D $Pkg" }
    "shell-backend"  = { Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "backend", "sh") }
    "shell-frontend" = { Invoke-Step @("docker", "compose", "run", "--rm", "--no-deps", "frontend", "sh") }
    "prod-up"        = { Invoke-Step @("docker", "compose", "-f", "docker-compose.prod.yml", "up", "-d", "--build") }
    "prod-down"      = { Invoke-Step @("docker", "compose", "-f", "docker-compose.prod.yml", "down") }
    "prod-logs"      = { Invoke-Step @("docker", "compose", "-f", "docker-compose.prod.yml", "logs", "-f") }
}

if ($Task -eq "help" -or -not $tasks.Contains($Task)) {
    Write-Host "Usage: .\tasks.ps1 <task> [-Pkg <name>]`n"
    $tasks.Keys | ForEach-Object { Write-Host "  $_" }
    exit 0
}

& $tasks[$Task]
