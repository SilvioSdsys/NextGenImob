param(
    [Parameter(Mandatory = $true)]
    [string]$Message
)

$ErrorActionPreference = "Stop"

Write-Host "==> Verificando repositório git..."
$isGitRepo = git rev-parse --is-inside-work-tree 2>$null
if ($LASTEXITCODE -ne 0 -or $isGitRepo -ne "true") {
    throw "Diretório atual não é um repositório git."
}

# Padrões de arquivos/pastas gerados localmente que não devem ir para commit.
$excludePatterns = @(
    "*/node_modules/*",
    "*/dist/*",
    "*/__pycache__/*",
    "*.pyc",
    "*.pyo",
    "*.pyd",
    ".pytest_cache/*",
    "*/.pytest_cache/*",
    "celerybeat-schedule*",
    "*.log"
)

Write-Host "==> Staging geral (git add -A)..."
git add -A

Write-Host "==> Removendo do stage artefatos locais..."
foreach ($pattern in $excludePatterns) {
    # --ignore-unmatch evita erro quando não existir match.
    git rm -r --cached --ignore-unmatch -- $pattern | Out-Null
}

Write-Host "==> Resumo do que vai ser commitado:"
git status --short

$stagedCount = (git diff --cached --name-only | Measure-Object -Line).Lines
if ($stagedCount -eq 0) {
    Write-Host "Nada staged para commit após filtros. Encerrando."
    exit 0
}

Write-Host "==> Criando commit..."
git commit -m $Message

Write-Host "==> Commit concluído com sucesso."
git status --short
