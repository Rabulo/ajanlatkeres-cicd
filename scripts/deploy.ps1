<#
Telepíti az alkalmazás megadott verzióját a sandboxba (a helyi Dockerbe).

Menete:
  1. betölti a pipeline-ban elkészült image-et,
  2. leállítja, de még megtartja a most futó verziót,
  3. elindítja az újat, és kipróbálja rajta az üzleti funkciókat,
  4. siker esetén törli a régit, hiba esetén visszaállítja.

Használat: deploy.ps1 -Version a1b2c3d -Archive image.tar.gz
Az -Archive elhagyható, ha az image már be van töltve.
#>
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [string]$Archive,
    [int]$Port = 8090
)

$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }

$Image = 'ajanlatkero'
$Current = 'ajanlatkero'
$Previous = 'ajanlatkero-elozo'
$Volume = 'ajanlatkero-adatok'
$Url = "http://127.0.0.1:$Port"

function Invoke-Docker {
    & docker @args
    if ($LASTEXITCODE -ne 0) { throw "Sikertelen parancs: docker $($args -join ' ')" }
}

function Test-Container([string]$Name) {
    [bool](Invoke-Docker ps -a --quiet --filter "name=^$Name`$")
}

function Invoke-Api([string]$Method, [string]$Path, $Body) {
    $request = @{ Uri = "$Url$Path"; Method = $Method; TimeoutSec = 10 }
    if ($Body) {
        $request.Body = $Body | ConvertTo-Json
        $request.ContentType = 'application/json'
    }
    Invoke-RestMethod @request
}

# Megvárja, amíg az alkalmazás válaszol, és visszaadja a futó verziót.
function Wait-ForApp {
    for ($i = 1; $i -le 30; $i++) {
        try { return (Invoke-Api GET '/health').version } catch { Start-Sleep -Seconds 1 }
    }
    throw 'Az alkalmazás 30 próbálkozás után sem válaszol.'
}

# Végigvisz egy ajánlatkérést a teljes életútján, majd törli, így nem marad utána tesztadat.
function Test-BusinessFunctions {
    $created = Invoke-Api POST '/api/requests' @{
        name        = 'Pipeline ellenorzes'
        email       = 'pipeline@example.com'
        description = 'Automatikus ellenorzes telepites utan.'
    }
    $path = "/api/requests/$($created.id)"
    try {
        Invoke-Api PATCH $path @{ status = 'folyamatban' } | Out-Null
        $closed = Invoke-Api PATCH $path @{ status = 'lezarva' }
        if ($closed.status -ne 'lezarva') { throw 'A kérés lezárása nem sikerült.' }

        $refused = $false
        try { Invoke-Api PATCH $path @{ status = 'folyamatban' } | Out-Null }
        catch { $refused = $_.Exception.Response.StatusCode.value__ -eq 409 }
        if (-not $refused) { throw 'A lezárt kérés újranyitását az alkalmazás nem utasította el.' }

        Invoke-Api DELETE $path | Out-Null
    }
    catch {
        # Hibás verziónál is igyekszünk eltüntetni a tesztadatot: lezárás, majd törlés.
        foreach ($status in 'folyamatban', 'lezarva') {
            try { Invoke-Api PATCH $path @{ status = $status } | Out-Null } catch { }
        }
        try { Invoke-Api DELETE $path | Out-Null } catch { }
        throw
    }
}

if ($Archive) {
    Write-Host "Image betöltése: $Archive"
    Invoke-Docker load --input $Archive
}
Invoke-Docker image inspect "${Image}:$Version" --format 'Image: {{.Id}}'

# Ha egy korábbi telepítés félbeszakadt, a megtartott régi konténer az utolsó jó állapot.
if (Test-Container $Previous) {
    if (Test-Container $Current) { Invoke-Docker rm --force $Current | Out-Null }
}
elseif (Test-Container $Current) {
    Invoke-Docker rename $Current $Previous
}
$hasPrevious = Test-Container $Previous
if ($hasPrevious) { Invoke-Docker stop $Previous | Out-Null }

try {
    Write-Host "Indítás: ${Image}:$Version"
    # A 127.0.0.1 miatt a sandbox csak erről a gépről érhető el.
    Invoke-Docker run --detach --name $Current --restart unless-stopped `
        --publish "127.0.0.1:${Port}:8000" --volume "${Volume}:/data" "${Image}:$Version" | Out-Null
    $running = Wait-ForApp
    if ($running -ne $Version) { throw "Nem a várt verzió fut: $running (várt: $Version)" }
    Write-Host 'Az alkalmazás elindult, a várt verzió fut.'
    Test-BusinessFunctions
    Write-Host 'Az üzleti funkciók működnek.'
}
catch {
    Write-Host "HIBA: $($_.Exception.Message)"
    if (Test-Container $Current) {
        Write-Host '--- Az új konténer naplója ---'
        cmd /c "docker logs --tail 30 $Current 2>&1"
        Write-Host '------------------------------'
        Invoke-Docker rm --force $Current | Out-Null
    }
    if ($hasPrevious) {
        Invoke-Docker rename $Previous $Current
        Invoke-Docker start $Current | Out-Null
        Write-Host "Az előző verzió visszaállítva, ez fut: $(Wait-ForApp)"
    }
    exit 1
}

if ($hasPrevious) { Invoke-Docker rm $Previous | Out-Null }

# A három legfrissebb image marad meg, a régebbiek ne foglalják a lemezt.
Invoke-Docker images $Image --format '{{.Tag}}' | Select-Object -Skip 3 |
    Where-Object { $_ -ne $Version } |
    ForEach-Object { Invoke-Docker rmi "${Image}:$_" | Out-Null }

Write-Host "KÉSZ: a(z) $Version verzió fut itt: $Url"
