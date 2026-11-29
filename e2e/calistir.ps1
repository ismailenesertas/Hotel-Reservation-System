<#
.SYNOPSIS
  Uçtan uca (E2E) tarayıcı testlerini tek komutla çalıştırır.

.DESCRIPTION
  Yalnızca TEST veritabanını (otel_db_test) kullanır; asıl veritabanına (otel_db) dokunmaz.
    1) otel_db_test'i temiz şemayla kurar ve örnek veriyi (seed.sql) yükler
    2) Örnek hesapları her çalıştırmada RASTGELE üretilen bir parolayla oluşturur
    3) Test sunucusunu 5001 portunda başlatır (5000'deki sunucunuzla çakışmaz)
    4) e2e/calistir.mjs ile senaryoları başsız Edge/Chrome'da çalıştırır
    5) Sunucuyu durdurur ve otel_db_test'i yeniden temiz şemaya döndürür

  Gereksinimler: Docker (otel_postgres_db çalışıyor), Node.js 22+, Edge veya Chrome,
  .venv içinde requirements.txt kurulu, backend/.env dolu.

.PARAMETER EkranGoruntuleri
  Testler yerine rapor için ekran görüntülerini alır (docs/ekran_goruntuleri/*.png).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File e2e\calistir.ps1
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File e2e\calistir.ps1 -EkranGoruntuleri
#>
param([switch]$EkranGoruntuleri)
$ErrorActionPreference = 'Stop'

$Kok = Split-Path -Parent $PSScriptRoot
$Konteyner = 'otel_postgres_db'
$Port = 5001
$Python = Join-Path $Kok '.venv\Scripts\python.exe'

function Write-Adim([string]$Metin) { Write-Host "`n>> $Metin" -ForegroundColor Cyan }

# Harici programlar (docker, psql, python) çıkış koduyla denetlenir. PowerShell 5.1'de
# 'Stop' tercihi, programın stderr'e yazdığı her satırı (ör. psql NOTICE) hata sayardı.
function Invoke-Harici([string]$Aciklama, [scriptblock]$Komut) {
    $eski = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { $cikti = & $Komut 2>&1 } finally { $ErrorActionPreference = $eski }
    if ($LASTEXITCODE -ne 0) { throw "$Aciklama başarısız: $($cikti | Out-String)" }
    return $cikti
}

function Invoke-Psql([string]$Veritabani, [string]$Dosya) {
    Invoke-Harici "psql ($Dosya)" { docker exec $Konteyner psql -U postgres -d $Veritabani -q -v ON_ERROR_STOP=1 -f $Dosya } | Out-Null
}

function Reset-TestDb {
    Invoke-Harici 'docker exec rm' { docker exec $Konteyner rm -rf /tmp/database } | Out-Null
    Invoke-Harici 'docker cp' { docker cp (Join-Path $Kok 'database\.') "${Konteyner}:/tmp/database" } | Out-Null
    Invoke-Psql 'postgres' '/tmp/database/test_veritabani_kur.sql'
}

function Test-Konteyner {
    $eski = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { $durum = docker inspect -f '{{.State.Running}}' $Konteyner 2>$null } finally { $ErrorActionPreference = $eski }
    return ($LASTEXITCODE -eq 0 -and "$durum".Trim() -eq 'true')
}

# Bu betiğin değiştirdiği ortam değişkenleri; sonunda eski değerleri geri yüklenir
$Degiskenler = 'DB_NAME', 'DB_HOST', 'FLASK_PORT', 'FLASK_DEBUG', 'PYTHONDONTWRITEBYTECODE', 'E2E_TABAN', 'E2E_SIFRE'
$EskiDegerler = @{}
foreach ($d in $Degiskenler) { $EskiDegerler[$d] = [Environment]::GetEnvironmentVariable($d, 'Process') }

$Sunucu = $null
$TestDbDegisti = $false
$Sonuc = 1
try {
    Write-Adim 'Ön koşullar'
    if (-not (Test-Path $Python)) { throw ".venv bulunamadı: $Python" }
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js bulunamadı' }
    if (-not (Test-Konteyner)) {
        throw "$Konteyner konteyneri çalışmıyor. Docker Desktop'ı açın ve gerekirse: docker compose --env-file backend/.env up -d --wait"
    }
    if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) { throw "$Port portu kullanımda" }

    Write-Adim 'Test veritabanı (otel_db_test): temiz şema + örnek veri'
    $TestDbDegisti = $true
    Reset-TestDb
    Invoke-Psql 'otel_db_test' '/tmp/database/seed.sql'

    $env:DB_NAME = 'otel_db_test'
    $env:DB_HOST = '127.0.0.1'
    $env:FLASK_PORT = "$Port"
    $env:FLASK_DEBUG = '0'
    $env:PYTHONDONTWRITEBYTECODE = '1'

    Write-Adim 'Örnek hesaplar (rastgele parola)'
    $Sifre = 'E2e.' + (-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ }))
    Push-Location (Join-Path $Kok 'backend')
    try { Invoke-Harici 'Örnek hesaplar' { & $Python -m scripts.ornek_kullanicilar --sifre $Sifre } | Out-Host }
    finally { Pop-Location }

    Write-Adim "Test sunucusu: http://127.0.0.1:$Port"
    $Sunucu = Start-Process -FilePath $Python -ArgumentList 'run.py' -WorkingDirectory (Join-Path $Kok 'backend') `
        -PassThru -WindowStyle Hidden
    $hazir = $false
    for ($i = 0; $i -lt 40 -and -not $hazir; $i++) {
        try { Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/api/db-test" -TimeoutSec 2 | Out-Null; $hazir = $true }
        catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $hazir) { throw 'Test sunucusu başlamadı' }

    $env:E2E_TABAN = "http://127.0.0.1:$Port"
    $env:E2E_SIFRE = $Sifre
    if ($EkranGoruntuleri) {
        Write-Adim 'Ekran görüntüleri'
        node (Join-Path $PSScriptRoot 'ekran_goruntuleri.mjs')
    }
    else {
        Write-Adim 'Senaryolar'
        node (Join-Path $PSScriptRoot 'calistir.mjs')
    }
    $Sonuc = $LASTEXITCODE
}
catch {
    Write-Host "`nHATA: $($_.Exception.Message)" -ForegroundColor Red
    $Sonuc = 1
}
finally {
    Write-Adim 'Temizlik'
    if ($Sunucu) {
        # venv python.exe asıl yorumlayıcıyı alt süreç olarak başlatır; ikisini de durdur
        Get-CimInstance Win32_Process -Filter "ParentProcessId=$($Sunucu.Id)" -ErrorAction SilentlyContinue |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Stop-Process -Id $Sunucu.Id -Force -ErrorAction SilentlyContinue
        Write-Host 'Test sunucusu durduruldu.'
    }
    if ($TestDbDegisti) {
        try { Reset-TestDb; Write-Host 'otel_db_test temiz şemaya döndürüldü.' }
        catch { Write-Warning "Test veritabanı temizlenemedi: $_" }
    }
    foreach ($d in $Degiskenler) { [Environment]::SetEnvironmentVariable($d, $EskiDegerler[$d], 'Process') }
}

$Is = if ($EkranGoruntuleri) { 'EKRAN GÖRÜNTÜLERİ' } else { 'E2E TESTLERİ' }
if ($Sonuc -eq 0) { Write-Host "`n$Is TAMAMLANDI" -ForegroundColor Green }
else { Write-Host "`n$Is BAŞARISIZ (çıkış kodu $Sonuc)" -ForegroundColor Red }
exit $Sonuc
