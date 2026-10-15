# Bereken alleen ontbrekende, mislukte of gewijzigde resultaten van een batch.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$BatchMap,
    [string]$TechnosoftExe = 'C:\Program Files (x86)\Technosoft Structural Analysis\Raamwerken V6\twrmw.exe',
    [string]$PythonExe = 'python',
    [ValidateRange(1,36000)][int]$TimeoutSeconden = 600,
    [string]$SettingsPath
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$exitCode = 1
$batchLock = $null
$settingsBackup = $null
$timer = [Diagnostics.Stopwatch]::StartNew()

function Save-BatchStatus {
    $temporary = $statusPath + '.tmp'
    $statuses | Export-Csv -LiteralPath $temporary -NoTypeInformation -Encoding UTF8
    [IO.File]::Replace($temporary, $statusPath, ($statusPath + '.vorige.bak'))
}

function Invoke-Technosoft {
    param([string[]]$Arguments, [string]$WorkingDirectory)
    $process = $null
    $watch = [Diagnostics.Stopwatch]::StartNew()
    try {
        $process = Start-Process -FilePath $TechnosoftExe -ArgumentList $Arguments `
            -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru
        $dialogs = New-Object TechnosoftDialogs.Reinitialisatie
        while (-not $process.WaitForExit(250)) {
            if ($watch.Elapsed.TotalSeconds -ge $TimeoutSeconden) {
                throw "Timeout na $TimeoutSeconden seconden. Alleen de door deze batch gestarte sessie wordt gestopt."
            }
            if ($dialogs.Confirm($process.Id) -gt 0) {
                Write-Host 'Herinitialisatie belastingcombinatiegenerator: Ja bevestigd.'
            }
        }
        if ($process.ExitCode -notin @(0, 1)) { throw "Technosoft-afsluitcode: $($process.ExitCode)" }
        return $process.ExitCode
    } finally {
        if ($null -ne $process) {
            if (-not $process.HasExited) {
                Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
                $null = $process.WaitForExit(10000)
            }
            $process.Dispose()
        }
        $watch.Stop()
    }
}

try {
    $BatchMap = (Resolve-Path -LiteralPath $BatchMap).Path
    $batchLock = [IO.File]::Open((Join-Path $BatchMap '.calculation.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    $manager = Join-Path $PSScriptRoot '..\python\batchbeheer.py'
    $planText = & $PythonExe $manager plan --batch $BatchMap
    if ($LASTEXITCODE -ne 0) { throw 'Batchinvoer of status is ongeldig; niets berekend.' }
    $plan = ($planText -join "`n") | ConvertFrom-Json
    if (@($plan.Retry).Count -eq 0) {
        Write-Host "Alle $($plan.Count) modellen zijn al geslaagd en gecontroleerd."
        exit 0
    }
    $TechnosoftExe = (Resolve-Path -LiteralPath $TechnosoftExe).Path
    $processName = [IO.Path]::GetFileNameWithoutExtension($TechnosoftExe)
    if (@(Get-Process -Name $processName -ErrorAction SilentlyContinue).Count -gt 0) {
        throw 'Sluit Raamwerken eerst. Bestaande sessies worden niet afgesloten.'
    }
    . (Join-Path $PSScriptRoot 'technosoft_hulpfuncties.ps1')
    $statusPath = Join-Path $BatchMap 'batch_status.csv'
    $statuses = @(Import-Csv -LiteralPath $statusPath)
    $manifest = Get-Content -LiteralPath (Join-Path $BatchMap 'batch.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    if (-not $SettingsPath) {
        $SettingsPath = Join-Path $env:APPDATA 'Technosoft Structural Analysis\Raamwerken V6\twrmw.xml'
    }
    $SettingsPath = (Resolve-Path -LiteralPath $SettingsPath).Path
    $backupRoot = Join-Path $BatchMap 'uitvoer\backups'
    $sessionId = (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [guid]::NewGuid().ToString('N').Substring(0,6)
    $settingsBackup = Join-Path $backupRoot ("twrmw.$sessionId.voor-export.bak")
    Set-TechnosoftXmlSelection -SettingsPath $SettingsPath -BackupPath $settingsBackup
    Write-Host "$(@($plan.Success).Count) al gereed; $(@($plan.Retry).Count) modellen te berekenen."
    $failed = 0
    foreach ($item in @($plan.Retry)) {
        $name = [string]$item.Model
        $row = $statuses | Where-Object { $_.Model -eq $name }
        $row.Status = 'bezig'
        $row.Attempts = [string]([int]$row.Attempts + 1)
        $row.StartedAt = [DateTime]::UtcNow.ToString('o')
        $row.FinishedAt = ''; $row.ExitCode = ''; $row.Fout = ''
        $row.RWWSHA256 = ''; $row.MechanicsSHA256 = ''
        $row.InputSHA256 = $manifest.input_sha256.$name
        Save-BatchStatus
        Write-Host "Berekenen: $name (poging $($row.Attempts))"
        try {
            # Nieuwe werkmap per poging: een oude export kan nooit als nieuwe uitvoer tellen.
            $work = Join-Path $backupRoot ("pogingen\$name\$sessionId")
            $null = New-Item -ItemType Directory -Path $work -Force
            $inputFile = Join-Path $BatchMap "invoer_xml\$name.xml"
            $rww = Join-Path $work "$name.rww"
            $xml = Join-Path $work ($name + '_mechanics.xml')
            $code = Invoke-Technosoft -Arguments @(
                ('"' + $inputFile + '"'), '/saveas', ('"' + $rww + '"'),
                '/xml_mechanics', ('"' + $xml + '"')
            ) -WorkingDirectory $work
            $row.ExitCode = [string]$code
            foreach ($file in @($rww, $xml)) {
                if (-not (Test-Path -LiteralPath $file -PathType Leaf) -or (Get-Item -LiteralPath $file).Length -eq 0) {
                    throw "Verwachte uitvoer ontbreekt of is leeg: $file"
                }
            }
            Select-TechnosoftEnvelopes -ExportPath $xml -InputPath $inputFile `
                -BackupPath (Join-Path $work ($name + '_mechanics.onbewerkt.bak'))
            & $PythonExe $manager controleer-resultaat --batch $BatchMap --model $name --bestand $xml
            if ($LASTEXITCODE -ne 0) { throw 'Mechanicaresultaten komen niet overeen met het model of de analyse.' }
            $finalRww = Join-Path $BatchMap "uitvoer\rww\$name.rww"
            $finalXml = Join-Path $BatchMap ("uitvoer\mechanics_xml\" + $name + '_mechanics.xml')
            foreach ($path in @($rww, $xml, $finalRww, $finalXml)) {
                if (-not [IO.Path]::GetFullPath($path).StartsWith($BatchMap + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
                    throw 'Uitvoerpad buiten de batchmap.'
                }
            }
            Move-Item -LiteralPath $rww -Destination $finalRww -Force
            Move-Item -LiteralPath $xml -Destination $finalXml -Force
            $row.RWWSHA256 = (Get-FileHash -LiteralPath $finalRww -Algorithm SHA256).Hash.ToLowerInvariant()
            $row.MechanicsSHA256 = (Get-FileHash -LiteralPath $finalXml -Algorithm SHA256).Hash.ToLowerInvariant()
            $row.Status = 'geslaagd'
            Write-Host "Klaar: $name" -ForegroundColor Green
        } catch {
            $row.Status = 'mislukt'
            $row.Fout = $_.Exception.Message
            $failed++
            Write-Warning "Mislukt: ${name}: $($row.Fout)"
        } finally {
            $row.FinishedAt = [DateTime]::UtcNow.ToString('o')
            Save-BatchStatus
        }
    }
    $exitCode = if ($failed -gt 0) { 2 } else { 0 }
} catch {
    Write-Error -Message $_.Exception.Message -ErrorAction Continue
    $exitCode = 1
} finally {
    if ($settingsBackup -and (Test-Path -LiteralPath $settingsBackup -PathType Leaf)) {
        try {
            [IO.File]::WriteAllBytes($SettingsPath, [IO.File]::ReadAllBytes($settingsBackup))
            Write-Host 'Oorspronkelijke Technosoft-exportinstellingen hersteld.'
        } catch {
            Write-Error "Instellingen konden niet worden hersteld. Reservekopie: $settingsBackup" -ErrorAction Continue
            $exitCode = 1
        }
    }
    if ($null -ne $batchLock) { $batchLock.Dispose() }
    $timer.Stop()
    Write-Host ('Berekeningstijd: {0:0.0} seconden' -f $timer.Elapsed.TotalSeconds)
}
exit $exitCode
