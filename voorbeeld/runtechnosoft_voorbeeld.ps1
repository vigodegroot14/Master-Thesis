# Importeer XML, sla op als RWW en exporteer alleen de geselecteerde mechanica-omhullendes naar XML.
# Start vanuit een terminal met:
# powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\voorbeeld\runtechnosoft_voorbeeld.ps1'
[CmdletBinding()]
param(
    [string]$TechnosoftExe = 'C:\Program Files (x86)\Technosoft Structural Analysis\Raamwerken V6\twrmw.exe'
)

$totalTimer = [System.Diagnostics.Stopwatch]::StartNew()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Zoek uitsluitend het opgegeven dialoogvenster van het gestarte proces.
# Rechtstreeks Ja activeren voorkomt dat Enter in een ander venster terechtkomt.
if (-not ('TechnosoftDialogs.Reinitialisatie' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
namespace TechnosoftDialogs {
    public sealed class Reinitialisatie {
        private delegate bool EnumProc(IntPtr hwnd, IntPtr param);
        [DllImport("user32.dll")] private static extern bool EnumWindows(EnumProc callback, IntPtr param);
        [DllImport("user32.dll")] private static extern bool EnumChildWindows(IntPtr parent, EnumProc callback, IntPtr param);
        [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int length);
        [DllImport("user32.dll", CharSet=CharSet.Unicode)] private static extern int GetClassName(IntPtr hwnd, StringBuilder text, int length);
        [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
        [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr hwnd);
        [DllImport("user32.dll")] private static extern bool IsWindowEnabled(IntPtr hwnd);
        [DllImport("user32.dll")] private static extern int GetDlgCtrlID(IntPtr hwnd);
        [DllImport("user32.dll")] private static extern IntPtr GetParent(IntPtr hwnd);
        [DllImport("user32.dll", SetLastError=true)] private static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr wparam, IntPtr lparam);
        private readonly HashSet<IntPtr> confirmed = new HashSet<IntPtr>();
        private static string Text(IntPtr hwnd) {
            var text = new StringBuilder(512);
            GetWindowText(hwnd, text, text.Capacity);
            return text.ToString();
        }
        public int Confirm(int processId) {
            var visible = new HashSet<IntPtr>();
            int count = 0;
            EnumWindows(delegate(IntPtr dialog, IntPtr unused) {
                uint pid;
                GetWindowThreadProcessId(dialog, out pid);
                if (pid != (uint)processId || !IsWindowVisible(dialog) || !IsWindowEnabled(dialog) ||
                    Text(dialog) != "Belastingcombinatiegenerator herinitialisatie") return true;
                visible.Add(dialog);
                if (confirmed.Contains(dialog)) return true;
                var buttons = new List<IntPtr>();
                EnumChildWindows(dialog, delegate(IntPtr child, IntPtr ignored) {
                    var className = new StringBuilder(128);
                    GetClassName(child, className, className.Capacity);
                    if (className.ToString() == "Button" && IsWindowVisible(child) && IsWindowEnabled(child) &&
                        Text(child).Replace("&", "").Trim() == "Ja") buttons.Add(child);
                    return true;
                }, IntPtr.Zero);
                if (buttons.Count == 1) {
                    IntPtr button = buttons[0];
                    int id = GetDlgCtrlID(button);
                    // WM_COMMAND + BN_CLICKED (0): dezelfde melding als een klik op Ja.
                    if (id > 0 && PostMessage(GetParent(button), 0x0111, new IntPtr(id & 0xffff), button)) {
                        confirmed.Add(dialog);
                        count++;
                    }
                }
                return true;
            }, IntPtr.Zero);
            confirmed.IntersectWith(visible);
            return count;
        }
    }
}
'@
}

function Set-TechnosoftXmlSelection {
    param([string]$SettingsPath, [string]$BackupPath)

    # Deze gebruikersinstellingen horen bij het venster 'Uitvoerselectie XML uitvoer'.
    # Het volledige Technosoft-instellingenbestand kan niet-standaard XML-namen bevatten.
    # Lees daarom alleen het exportblok als XML en behoud de rest letterlijk.
    $settingsBytes = [System.IO.File]::ReadAllBytes($SettingsPath)
    $settingsText = [System.IO.File]::ReadAllText($SettingsPath)
    $blocks = [regex]::Matches($settingsText, '(?s)<XML_Result_Selection>.*?</XML_Result_Selection>')
    if ($blocks.Count -ne 1) { throw "Geen uniek XML-exportinstellingenblok in $SettingsPath" }
    $block = $blocks[0]
    $settings = New-Object System.Xml.XmlDocument
    $settings.PreserveWhitespace = $true
    $settings.LoadXml($block.Value)
    $selection = $settings.DocumentElement

    $values = [ordered]@{
        IsInit = '123'
        XmlExportInput = '0'
        XmlExportMechanics = '1'
        XmlExportReinforcements = '0'
        LoadCaseMasterselect = '0'
        LoadCombinationMasterselect = '0'
        LoadEnvelopeMasterselect = '1'
        LoadEnvelopeNodeDisplacements = '1'
        LoadEnvelopeSupportReactions = '1'
        LoadEnvelopeIntermediateBarResults = '1'
        LoadEnvelopeFundamentalMasterselect = '1'
        LoadEnvelopeCharacteristicMasterselect = '1'
        LoadEnvelopeFrequentMasterselect = '1'
        'LoadEnvelopeQuasi-PermanentMasterselect' = '1'
        LoadEnvelopePermanentMasterselect = '1'
        LoadEnvelopeFireMasterselect = '0'
        LoadEnvelopeAccidentalMasterselect = '0'
        LoadEnvelopeEarthquakeMasterselect = '0'
    }
    foreach ($name in $values.Keys) {
        $setting = $selection.SelectSingleNode($name)
        if ($null -eq $setting) { throw "XML-exportinstelling '$name' ontbreekt in $SettingsPath" }
        $setting.SetAttribute('Value', $values[$name])
    }
    # Niet elke versie bewaart een afzonderlijke schakelaar voor staalresultaten.
    $steelSetting = $selection.SelectSingleNode('XmlExportSteel')
    if ($null -ne $steelSetting) { $steelSetting.SetAttribute('Value', '0') }

    Copy-Item -LiteralPath $SettingsPath -Destination $BackupPath -ErrorAction Stop
    $updatedText = $settingsText.Remove($block.Index, $block.Length).Insert($block.Index, $selection.OuterXml)
    $hasBom = $settingsBytes.Length -ge 3 -and $settingsBytes[0] -eq 239 -and $settingsBytes[1] -eq 187 -and $settingsBytes[2] -eq 191
    [System.IO.File]::WriteAllText($SettingsPath, $updatedText, (New-Object System.Text.UTF8Encoding($hasBom)))
}

function Select-TechnosoftEnvelopes {
    param([string]$ExportPath, [string]$InputPath)

    $document = New-Object System.Xml.XmlDocument
    $document.PreserveWhitespace = $true
    $document.Load($ExportPath)
    if ($document.DocumentElement.Name -ne 'Technosoft_Structural_Analysis') {
        throw "Geen Technosoft-XML: $ExportPath"
    }
    [xml]$model = Get-Content -LiteralPath $InputPath -Raw
    $types = @('Fundamental', 'Characteristic', 'Frequent', 'Quasi - Permanent', 'Permanent')
    $groups = [ordered]@{
        EnvelopeDisplacements = @('NodeID', '/Technosoft_Structural_Analysis/Nodes/Node[@ID]', 'ID')
        EnvelopeIntermediateBarResults = @('BarID', '/Technosoft_Structural_Analysis/Bars/Bar[@ID]', 'ID')
        EnvelopeSupportReactions = @('NodeID', '/Technosoft_Structural_Analysis/FixedSupports/FixedSupport[@NodeID]', 'NodeID')
    }
    foreach ($name in $groups.Keys) {
        $group = $document.DocumentElement.SelectSingleNode($name)
        if ($null -eq $group) { throw "Resultatengroep '$name' ontbreekt in $ExportPath" }
        $spec = $groups[$name]
        $expected = @($model.SelectNodes($spec[1]) | ForEach-Object { $_.GetAttribute($spec[2]) } | Sort-Object -Unique)
        if ($expected.Count -eq 0) { throw "Geen modelreferenties beschikbaar voor controle van $name" }
        foreach ($type in $types) {
            $rows = @($group.SelectNodes('*[@LoadCombinationType]') | Where-Object { $_.GetAttribute('LoadCombinationType') -eq $type })
            $actual = @($rows | ForEach-Object { $_.GetAttribute($spec[0]) } | Sort-Object -Unique)
            if ($actual.Count -eq 0 -or @(Compare-Object $expected $actual).Count -gt 0) {
                throw "Ontbrekende of afwijkende modelreferenties voor $name / $type in $ExportPath"
            }
        }
    }

    # De commandoregel kan meer exporteren dan de opgeslagen schermselectie.
    # Bewaar de onbewerkte export en selecteer expliciet de gevraagde resultaten.
    Copy-Item -LiteralPath $ExportPath -Destination ($ExportPath + '.onbewerkt.bak') -ErrorAction Stop
    foreach ($group in @($document.DocumentElement.SelectNodes('*'))) {
        if ($group.Name -eq 'BasicData') { continue }
        if (-not $groups.Contains($group.Name)) {
            $null = $document.DocumentElement.RemoveChild($group)
            continue
        }
        foreach ($row in @($group.SelectNodes('*'))) {
            if ($row.GetAttribute('LoadCombinationType') -notin $types) { $null = $group.RemoveChild($row) }
        }
    }
    $document.Save($ExportPath)
}

function Invoke-Technosoft {
    param([string[]]$Arguments, [string]$WorkingDirectory)
    $process = Start-Process -FilePath $TechnosoftExe -ArgumentList $Arguments `
        -WorkingDirectory $WorkingDirectory -PassThru
    $dialogWatcher = New-Object TechnosoftDialogs.Reinitialisatie
    while (-not $process.WaitForExit(250)) {
        if ($dialogWatcher.Confirm($process.Id) -gt 0) {
            Write-Host 'Herinitialisatie belastingcombinatiegenerator: Ja automatisch bevestigd.'
        }
    }
    if ($process.ExitCode -notin @(0, 1)) {
        throw "Technosoft is afgesloten met foutcode $($process.ExitCode)."
    }
    return $process.ExitCode
}

try {
    if (-not (Test-Path -LiteralPath $TechnosoftExe -PathType Leaf)) {
        throw "Technosoft niet gevonden: $TechnosoftExe"
    }
    if (@(Get-Process twrmw -ErrorAction SilentlyContinue).Count -gt 0) {
        throw 'Sluit Raamwerken eerst, zodat deze verwerking een eigen sessie kan starten.'
    }

    # Gebruik uitsluitend het invoermodel van dit voorbeeld.
    $inputPath = Join-Path (Join-Path $PSScriptRoot 'invoer') 'voorbeeld_raamwerk.xml'
    if (-not (Test-Path -LiteralPath $inputPath -PathType Leaf)) {
        throw "Invoerbestand niet gevonden: $inputPath"
    }
    $inputs = @(Get-Item -LiteralPath $inputPath)
    foreach ($inputFile in $inputs) {
        $document = [xml](Get-Content -LiteralPath $inputFile.FullName -Raw)
        if ($document.DocumentElement.Name -ne 'Technosoft_Structural_Analysis') {
            throw "Geen Technosoft-model: $($inputFile.Name)"
        }
    }

    # Eigen uitvoermap per run voorkomt dat een export de bron-XML overschrijft.
    $runName = (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [guid]::NewGuid().ToString('N').Substring(0,6)
    $berekeningenDirectory = Join-Path $PSScriptRoot 'resultaten'
    $null = New-Item -ItemType Directory -Path $berekeningenDirectory -Force
    $outputDirectory = Join-Path $berekeningenDirectory $runName
    $null = New-Item -ItemType Directory -Path $outputDirectory
    Write-Host "Uitvoermap: $outputDirectory"
    $settingsPath = Join-Path $env:APPDATA 'Technosoft Structural Analysis\Raamwerken V6\twrmw.xml'
    Set-TechnosoftXmlSelection -SettingsPath $settingsPath -BackupPath (Join-Path $outputDirectory 'twrmw.xml.voor-export.bak')
    Write-Host 'XML-export: alleen mechanica-omhullendes, met knoopverplaatsingen, reacties en staafkrachten/-verplaatsingen.'
    Write-Host 'Herinitialisatie wordt automatisch met Ja bevestigd. Andere meldingen moet je zelf bevestigen. Als Raamwerken open blijft, sluit het na de bewerking om door te gaan.'

    foreach ($inputFile in $inputs) {
        $rwwFile = Join-Path $outputDirectory ($inputFile.BaseName + '.rww')
        $exportFile = Join-Path $outputDirectory ($inputFile.BaseName + '_mechanics.xml')
        Write-Host "Importeren, opslaan en mechanicaresultaten exporteren: $($inputFile.Name)"
        $beforeExport = Get-Date
        # Importeer de bron-XML en maak beide bestanden in dezelfde Technosoft-sessie.
        $technosoftExitCode = Invoke-Technosoft -Arguments @(
            ('"' + $inputFile.FullName + '"'),
            '/saveas', ('"' + $rwwFile + '"'),
            '/xml_mechanics', ('"' + $exportFile + '"')
        ) -WorkingDirectory $outputDirectory
        if (-not (Test-Path -LiteralPath $rwwFile -PathType Leaf)) {
            throw "Import/opslag heeft geen RWW-bestand opgeleverd: $rwwFile"
        }
        if ((Get-Item -LiteralPath $rwwFile).Length -eq 0) { throw "Leeg RWW-bestand: $rwwFile" }

        if (-not (Test-Path -LiteralPath $exportFile -PathType Leaf)) {
            throw "Geen mechanica-XML gevonden: $exportFile. Controleer de exportmelding in Technosoft."
        }
        $export = Get-Item -LiteralPath $exportFile
        if ($export.Length -eq 0 -or $export.LastWriteTime -lt $beforeExport.AddSeconds(-2)) {
            throw "Geen nieuwe, gevulde mechanica-XML gevonden: $exportFile"
        }
        Select-TechnosoftEnvelopes -ExportPath $exportFile -InputPath $inputFile.FullName
        if ($technosoftExitCode -eq 1) {
            Write-Warning 'Technosoft gaf afsluitcode 1. RWW en XML zijn aangemaakt; de gevraagde omhullendes bevatten alle verwachte knopen, staven en steunpunten. De betekenis van afsluitcode 1 is niet vastgesteld; dit is geen controle van de rekenkundige juistheid.'
        }
        Write-Host "Mechanica-XML: $exportFile"
    }
    Write-Host "Klaar. Bestanden staan in: $outputDirectory" -ForegroundColor Green
} catch {
    Write-Error -Message $_.Exception.Message -ErrorAction Continue
    exit 1
} finally {
    $totalTimer.Stop()
    Write-Host ('Totale looptijd: {0:0.00} seconden' -f $totalTimer.Elapsed.TotalSeconds)
}
