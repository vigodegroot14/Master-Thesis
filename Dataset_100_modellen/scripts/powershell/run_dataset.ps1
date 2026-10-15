# Een opdracht voor voorbereiden, rekenen, CSV-export en afbeeldingen.
[CmdletBinding()]
param(
    [switch]$Nieuw,
    [string]$BatchMap,
    [ValidateRange(1,9999)][int]$Aantal = 100,
    [int]$Seed,
    [switch]$AlleenVoorbereiden,
    [switch]$GeenAfbeeldingen,
    [ValidateRange(0,9999)][int]$AantalAfbeeldingen = 10,
    [switch]$GeenOverzicht,
    [ValidateRange(1,36000)][int]$TimeoutSeconden = 600,
    [string]$PythonExe = 'python',
    [string]$TechnosoftExe = 'C:\Program Files (x86)\Technosoft Structural Analysis\Raamwerken V6\twrmw.exe'
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$pythonRoot = Join-Path $root 'scripts\python'
$lock = $null
$transcriptStarted = $false
$workflowState = $null
$exitCode = 1

function Save-WorkflowState([string]$phase, [string]$message = '') {
    $workflowState.phase = $phase
    $workflowState.message = $message
    $workflowState.updated_at = [DateTime]::UtcNow.ToString('o')
    $path = Join-Path $BatchMap 'workflow_status.json'
    $temporary = $path + '.tmp'
    [IO.File]::WriteAllText($temporary, ($workflowState | ConvertTo-Json -Depth 5))
    if (Test-Path -LiteralPath $path) { [IO.File]::Replace($temporary, $path, ($path + '.vorige.bak')) }
    else { [IO.File]::Move($temporary, $path) }
}

function Invoke-PythonStep([string]$script, [string[]]$arguments) {
    & $PythonExe (Join-Path $pythonRoot $script) @arguments
    if ($LASTEXITCODE -ne 0) { throw "Python-stap mislukt: $script" }
}

try {
    if ($Nieuw -and $BatchMap) { throw 'Gebruik -Nieuw of -BatchMap, niet beide.' }
    & $PythonExe -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11 of nieuwer vereist"'
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 of nieuwer is nodig.' }
    $batchesRoot = Join-Path $root 'batches'
    $null = New-Item -ItemType Directory -Path $batchesRoot -Force
    if (-not $Nieuw -and -not $BatchMap) {
        $latest = Get-ChildItem -LiteralPath $batchesRoot -Directory |
            Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'batch.json') } |
            Sort-Object { (Get-Item -LiteralPath (Join-Path $_.FullName 'batch.json')).LastWriteTimeUtc } -Descending |
            Select-Object -First 1
        if ($null -ne $latest) { $BatchMap = $latest.FullName }
    }
    if ($BatchMap -and $PSBoundParameters.ContainsKey('Seed')) {
        throw 'Een bestaande batch houdt zijn eigen seed. Gebruik -Nieuw om een seed op te geven.'
    }
    if (-not $BatchMap) {
        $arguments = @((Join-Path $pythonRoot 'batchbeheer.py'), 'nieuw', '--aantal', [string]$Aantal)
        if ($PSBoundParameters.ContainsKey('Seed')) { $arguments += @('--seed', [string]$Seed) }
        $created = & $PythonExe @arguments
        if ($LASTEXITCODE -ne 0) { throw 'Voorbereiden van nieuwe batch mislukt.' }
        $BatchMap = [string]($created | Select-Object -Last 1)
    }
    $BatchMap = (Resolve-Path -LiteralPath $BatchMap).Path
    $lock = [IO.File]::Open((Join-Path $BatchMap '.workflow.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    $null = New-Item -ItemType Directory -Path (Join-Path $BatchMap 'logs') -Force
    $log = Join-Path $BatchMap ('logs\workflow_' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
    $null = Start-Transcript -LiteralPath $log
    $transcriptStarted = $true
    $workflowState = [ordered]@{ phase = ''; message = ''; updated_at = ''; complete = $false }
    Save-WorkflowState 'controleren'
    $progressText = & $PythonExe (Join-Path $pythonRoot 'batchbeheer.py') plan --batch $BatchMap
    if ($LASTEXITCODE -ne 0) { throw 'Batchcontrole mislukt.' }
    $progress = ($progressText -join "`n") | ConvertFrom-Json
    if ($PSBoundParameters.ContainsKey('Aantal') -and $Aantal -ne $progress.Count) {
        throw 'Aantal wijkt af van de bestaande batch. Gebruik -Nieuw voor een ander aantal.'
    }
    Write-Host "Batch: $BatchMap"
    Write-Host "$($progress.Count) modellen; $(@($progress.Success).Count) berekeningen al gereed."
    if ($AlleenVoorbereiden) {
        Save-WorkflowState 'voorbereid'
        Write-Host 'Invoer staat klaar. Technosoft is niet gestart.'
        exit 0
    }
    if (-not $GeenAfbeeldingen -or -not $GeenOverzicht) {
        & $PythonExe -c 'import matplotlib'
        if ($LASTEXITCODE -ne 0) { throw "Installeer de Python-pakketten: python -m pip install -r `"$root\requirements.txt`"" }
    }
    Save-WorkflowState 'berekenen'
    & (Join-Path $PSHOME 'powershell.exe') -NoProfile -ExecutionPolicy Bypass -File `
        (Join-Path $PSScriptRoot 'runtechnosoft_batch.ps1') -BatchMap $BatchMap `
        -TechnosoftExe $TechnosoftExe -PythonExe $PythonExe -TimeoutSeconden $TimeoutSeconden
    $calculationCode = $LASTEXITCODE
    if ($calculationCode -notin @(0,2)) { throw 'Berekening kon niet veilig worden gestart of afgerond. Zie het logbestand.' }
    Save-WorkflowState 'csv_exporteren'
    Invoke-PythonStep 'csv\exporteer_segment_dataset.py' @('--batch', $BatchMap)
    $dataset = Get-Content -LiteralPath (Join-Path $BatchMap 'uitvoer\dataset_status.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $GeenOverzicht) {
        Save-WorkflowState 'overzichten_maken'
        Invoke-PythonStep 'csv\plot_segment_dataset.py' @('--batch', $BatchMap)
    }
    if (-not $GeenAfbeeldingen) {
        Save-WorkflowState 'afbeeldingen_maken'
        Invoke-PythonStep 'afbeeldingen\maak_batch_afbeeldingen.py' @('--batch', $BatchMap, '--limiet', [string]$AantalAfbeeldingen)
    }
    $workflowState.complete = [bool]$dataset.complete
    if ($dataset.complete) {
        Save-WorkflowState 'klaar'
        Write-Host "Klaar: $($dataset.exported) rijen in de dataset." -ForegroundColor Green
        $exitCode = 0
    } else {
        Save-WorkflowState 'onvolledig' 'Voer dezelfde opdracht opnieuw uit om te hervatten.'
        Write-Warning "$($dataset.exported)/$($dataset.expected) rijen gereed. Dezelfde opdracht hervat de batch."
        $exitCode = 2
    }
} catch {
    if ($null -ne $workflowState) { Save-WorkflowState 'fout' $_.Exception.Message }
    Write-Error -Message $_.Exception.Message -ErrorAction Continue
    $exitCode = 1
} finally {
    if ($transcriptStarted) { $null = Stop-Transcript }
    if ($null -ne $lock) { $lock.Dispose() }
}
exit $exitCode
