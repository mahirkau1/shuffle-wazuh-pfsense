# =====================================================================
#  Mini-SOC - tek komutla GitHub'a yukle
#  Kullanim:  PowerShell'de repo klasorunde ->  .\publish.ps1
#  Gereksinim: git + GitHub CLI (gh) kurulu ve "gh auth login" yapilmis
# =====================================================================
$ErrorActionPreference = "Stop"
$RepoName = "shuffle-wazuh-pfsense"
$GhUser   = "mahirkau1"
$Public   = $true   # repoyu gizli istersen $false yap

Write-Host "==> Secret taramasi..." -ForegroundColor Cyan
# .md / .ps1 / .env.example ve attack-simulation (bilerek sahte/lab creds icerir) haric tut
$pattern = '(?i)(api[_-]?key|secret|token|password|passwd)\s*[:=]\s*["'']?[A-Za-z0-9/_\.\-]{12,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----'
$files = Get-ChildItem -Recurse -File | Where-Object {
    $_.Extension -notin '.md','.ps1' -and $_.Name -ne '.env.example' -and
    $_.FullName -notmatch '[\\/]attack-simulation[\\/]' -and $_.FullName -notmatch '[\\/]\.git[\\/]'
}
$hits = $files | Select-String -Pattern $pattern -ErrorAction SilentlyContinue
if ($hits) {
    Write-Host "!! Olasi secret bulundu - push DURDURULDU:" -ForegroundColor Red
    $hits | Select-Object Path, LineNumber | Format-Table -AutoSize
    Write-Host "Bu degerleri .env'e tasiyip koddan cikar, sonra tekrar calistir." -ForegroundColor Yellow
    exit 1
}
Write-Host "   temiz." -ForegroundColor Green

Write-Host "==> Git hazirlik..." -ForegroundColor Cyan
if (-not (Test-Path .git)) { git init | Out-Null; git branch -M main }
git add .
git commit -m "Initial commit: home blue-team mini-SOC (pfSense + Suricata + Wazuh + Shuffle + MISP)" | Out-Null

Write-Host "==> GitHub'a gonderiliyor..." -ForegroundColor Cyan
$exists = (gh repo view "$GhUser/$RepoName" 2>$null)
if (-not $exists) {
    $vis = if ($Public) { "--public" } else { "--private" }
    gh repo create "$RepoName" $vis --source=. --remote=origin --push
} else {
    git remote remove origin 2>$null
    git remote add origin "https://github.com/$GhUser/$RepoName.git"
    git push -u origin main
}
Write-Host "==> Bitti: https://github.com/$GhUser/$RepoName" -ForegroundColor Green
