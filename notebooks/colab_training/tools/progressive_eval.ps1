# Évaluation progressive du benchmark pendant la génération (CPU seulement, basse priorité).
# S'arrête dès que le juge LLM démarre (judge.log) : le rapport final est alors produit par la chaîne principale.
param([int]$IntervalMin = 15)
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "reports\benchmark_smartcampus_v1"
Set-Location $root
while (-not (Test-Path (Join-Path $out "judge.log"))) {
    Start-Sleep -Seconds ($IntervalMin * 60)
    if (Test-Path (Join-Path $out "judge.log")) { break }
    $p = Start-Process python -ArgumentList '-X', 'utf8', 'tools/benchmark.py', 'score', '--threads', '2' -NoNewWindow -PassThru `
        -RedirectStandardOutput (Join-Path $out "score_partial.log") -RedirectStandardError (Join-Path $out "score_partial.err")
    try { $p.PriorityClass = 'BelowNormal' } catch {}
    $p.WaitForExit()
    $line = Get-Content (Join-Path $out "score_partial.log") -Encoding utf8 | Select-String "Questions" | Select-Object -Last 1
    "$(Get-Date -Format 'HH:mm') évaluation progressive : $line" | Out-File (Join-Path $out "progressive.log") -Append -Encoding utf8
}
"$(Get-Date -Format 'HH:mm') arrêt : le juge a démarré, la chaîne principale produit le rapport final." |
    Out-File (Join-Path $out "progressive.log") -Append -Encoding utf8
