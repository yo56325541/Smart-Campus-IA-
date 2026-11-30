# Affichage en direct de l'avancement du benchmark (lecture seule, n'interfère pas avec le calcul).
$out = Join-Path (Split-Path -Parent $PSScriptRoot) "reports\benchmark_smartcampus_v1"
$models = @("smartcampus-derja-qwen3-4b", "qwen3-4b-original", "qwen2.5_3b")
$total = 247
$bench = @{}
Get-Content (Join-Path $out "benchmark.jsonl") -Encoding utf8 | ForEach-Object {
    $r = $_ | ConvertFrom-Json
    $q = ($r.messages | Where-Object { $_.role -eq "user" } | Select-Object -Last 1).content
    $bench[$r.id] = @{ q = $q; lang = $r.language; type = $r.question_type }
}
$subset = (Get-Content (Join-Path $out "benchmark_subset.json") -Raw -Encoding utf8 | ConvertFrom-Json).ids
while ($true) {
    Clear-Host
    Write-Host ("=== Benchmark SmartCampus AI - " + (Get-Date -Format "HH:mm:ss") + " ===") -ForegroundColor Cyan
    $done = @{}
    foreach ($m in $models) {
        $f = Join-Path $out "generations_$m.jsonl"
        $ids = @(Get-Content $f -Encoding utf8 | ForEach-Object { ($_ | ConvertFrom-Json).id } | Where-Object { $subset -contains $_ })
        $done[$m] = $ids
        $n = $ids.Count
        $bar = ("#" * [int](40 * $n / $total)).PadRight(40, ".")
        Write-Host ("{0,-28} [{1}] {2,3}/{3}" -f $m, $bar, $n, $total)
    }
    $common = @($subset | Where-Object { $done[$models[0]] -contains $_ -and $done[$models[1]] -contains $_ -and $done[$models[2]] -contains $_ }).Count
    $jf = Join-Path $out "judgments.jsonl"
    $nj = if (Test-Path $jf) { @(Get-Content $jf -Encoding utf8).Count } else { 0 }
    Write-Host ("Questions completes (3 modeles) : {0}/{1}   |   jugements : {2}" -f $common, $total, $nj) -ForegroundColor Green
    Write-Host ""
    Write-Host "--- Dernieres questions traitees ---" -ForegroundColor Yellow
    $last = @()
    foreach ($m in $models) {
        $f = Join-Path $out "generations_$m.jsonl"
        $l = Get-Content $f -Encoding utf8 -Tail 1 | ConvertFrom-Json
        $info = $bench[$l.id]
        $qtxt = ($info.q -replace "\s+", " ")
        if ($qtxt.Length -gt 110) { $qtxt = $qtxt.Substring(0, 110) + "..." }
        $ans = (($l.output) -replace "\s+", " ")
        if ($ans.Length -gt 160) { $ans = $ans.Substring(0, 160) + "..." }
        Write-Host ("[{0}] {1} ({2}, {3}) {4}s" -f $m, $l.id, $info.lang, $info.type, $l.latency_s) -ForegroundColor White
        Write-Host ("  Q : " + $qtxt)
        Write-Host ("  R : " + $ans) -ForegroundColor DarkGray
    }
    Write-Host ""
    Write-Host "--- Journal ---" -ForegroundColor Yellow
    Get-Content (Join-Path $out "run.log") -Tail 4
    Start-Sleep -Seconds 10
}
