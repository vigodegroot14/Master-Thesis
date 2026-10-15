"""Workflowtests met fictieve mechanica en een testprogramma, zonder Technosoft.

Deze tests controleren automatisering en gegevenstoewijzing, geen constructieberekening.
Run: python -m unittest discover -s Dataset_100_modellen/tests -v
"""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[1]
PYTHON = BASE / 'scripts/python'
sys.path.insert(0, str(PYTHON))
from batchbeheer import create_batch, load_batch, plan, sha256, STATUS_FIELDS


def fixture_mechanics(model, output):
    source = ET.parse(model).getroot()
    nodes = {n.get('ID'): (float(n.get('X')), float(n.get('Z'))) for n in source.findall('Nodes/Node')}
    doc = ET.Element('Technosoft_Structural_Analysis')
    displacement = ET.SubElement(doc, 'EnvelopeDisplacements')
    bars = ET.SubElement(doc, 'EnvelopeIntermediateBarResults')
    reactions = ET.SubElement(doc, 'EnvelopeSupportReactions')
    for kind in ('Fundamental', 'Characteristic', 'Frequent', 'Quasi - Permanent', 'Permanent'):
        common = dict(LoadCombinationType=kind, GeometricalAnalysis='1st order',
                      MaterialBehaviour='Linear elastic', MaterialProperties='Mechanical')
        for node in nodes:
            ET.SubElement(displacement, 'Displacement', dict(common, NodeID=node))
        for support in source.findall('FixedSupports/FixedSupport'):
            ET.SubElement(reactions, 'Reaction', dict(common, NodeID=support.get('NodeID')))
        for bar in source.findall('Bars/Bar'):
            bid = int(bar.get('ID'))
            length = math.dist(nodes[bar.get('StartNodeID')], nodes[bar.get('EndNodeID')])
            for position in (0., length/2, length):
                attrs = dict(common, BarID=str(bid), LocalXPosition=str(position))
                for quantity, factor in (('BendingMoment', 2), ('ShearForce', 1)):
                    attrs['Minimum'+quantity] = str(-factor*bid-position)
                    attrs['Maximum'+quantity] = str(factor*bid+position)
                    attrs['LoadCombinationMinimum'+quantity] = '1'
                    attrs['LoadCombinationMaximum'+quantity] = '2'
                ET.SubElement(bars, 'IntermediateBarResult', attrs)
    ET.ElementTree(doc).write(output, encoding='utf-8', xml_declaration=True)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='technosoft_workflow_')
        self.folder = Path(self.temporary.name).resolve()
        self.assertTrue(self.folder.is_relative_to(Path(tempfile.gettempdir()).resolve()))

    def tearDown(self):
        self.temporary.cleanup()

    def run_python(self, script, *arguments):
        result = subprocess.run([sys.executable, str(PYTHON / script), *map(str, arguments)],
                                capture_output=True, text=True, encoding='utf-8', errors='replace')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def populate(self, batch):
        manifest, _, _, statuses = load_batch(batch)
        for row in statuses:
            name = row['Model']
            xml = batch / 'uitvoer/mechanics_xml' / f'{name}_mechanics.xml'
            rww = batch / 'uitvoer/rww' / f'{name}.rww'
            fixture_mechanics(batch / 'invoer_xml' / f'{name}.xml', xml)
            rww.write_text('TESTBESTAND - GEEN ECHT RWW', encoding='utf-8')
            row.update(Status='geslaagd', Attempts='1', ExitCode='0',
                       RWWSHA256=sha256(rww), MechanicsSHA256=sha256(xml))
        with (batch / 'batch_status.csv').open('w', newline='', encoding='utf-8-sig') as handle:
            writer = csv.DictWriter(handle, fieldnames=STATUS_FIELDS)
            writer.writeheader()
            writer.writerows(statuses)

    def test_100_unique_models_export_pagination_and_plot_cache(self):
        batch = create_batch(100, 17, self.folder / 'batch')
        other = create_batch(100, 17, self.folder / 'repeat')
        manifest, _, parameters, _ = load_batch(batch)
        self.assertEqual(manifest['parameters_sha256'], load_batch(other)[0]['parameters_sha256'])
        self.assertEqual(len(parameters), 100)
        self.assertEqual(len(plan(batch)['Retry']), 100)
        for row in parameters:
            self.assertEqual(row['betonklasse'], 'C30/37')
            root = ET.parse(batch / 'invoer_xml' / f'{row["model_id"]}.xml').getroot()
            self.assertEqual(len(root.findall('Nodes/Node')), 30)
            self.assertEqual(len(root.findall('Bars/Bar')), 44)
            self.assertEqual(len(root.findall('BarLoads/BarLoad')), 20)
            self.assertAlmostEqual(float(row['vloerdikte_m']), float(row['belastingbreedte_m'])/30, places=5)
            for load in root.findall('BarLoads/BarLoad'):
                self.assertEqual(float(load.get('LoadStart')), -float(row['permanente_lijnbelasting_kn_m']))
        self.populate(batch)
        self.run_python('csv/exporteer_segment_dataset.py', '--batch', batch)
        with (batch / 'uitvoer/segment_dataset.csv').open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle, delimiter=';'))
        self.assertEqual(len(rows), 100)
        self.assertEqual(len(rows[0]), 25)
        for row in rows:
            span = float(row['overspanning_m'])
            self.assertEqual(float(row['S25_links_V_min_kN']), -25.)
            self.assertEqual(float(row['S25_rechts_V_max_kN']), 25. + span)
            self.assertEqual(float(row['S26_links_V_min_kN']), -26.)
            self.assertEqual(float(row['S26_rechts_V_max_kN']), 26. + span)
            self.assertEqual(float(row['S25_midden_M_min_kNm']), -50. - span/2)
        self.assertTrue(json.loads((batch / 'uitvoer/dataset_status.json').read_text())['complete'])
        self.run_python('csv/plot_segment_dataset.py', '--batch', batch, '--dpi', 50)
        pages = sorted((batch / 'uitvoer/overzichten').glob('*.png'))
        self.assertEqual(len(pages), 10)
        timestamps = [p.stat().st_mtime_ns for p in pages]
        self.run_python('csv/plot_segment_dataset.py', '--batch', batch, '--dpi', 50)
        self.assertEqual([p.stat().st_mtime_ns for p in pages], timestamps)
        self.run_python('afbeeldingen/maak_batch_afbeeldingen.py', '--batch', batch, '--limiet', 1, '--dpi', 50)
        images = sorted((batch / 'uitvoer/afbeeldingen').rglob('*.png'))
        self.assertEqual(len(images), 4)
        timestamps = [p.stat().st_mtime_ns for p in images]
        self.run_python('afbeeldingen/maak_batch_afbeeldingen.py', '--batch', batch, '--limiet', 1, '--dpi', 50)
        self.assertEqual([p.stat().st_mtime_ns for p in images], timestamps)
        # Een gewijzigde invoer mag nooit stilzwijgend bestaande resultaten hergebruiken.
        with (batch / 'invoer_xml/model_0001.xml').open('a') as handle:
            handle.write(' ')
        with self.assertRaisesRegex(ValueError, 'gewijzigd'):
            load_batch(batch)

    @unittest.skipUnless(sys.platform == 'win32', 'PowerShell/Windows-integratietest')
    def test_resume_failure_timeout_and_settings_restore(self):
        batch = create_batch(3, 21, self.folder / 'batch')
        for name in load_batch(batch)[0]['model_ids']:
            fixture_mechanics(batch / 'invoer_xml' / f'{name}.xml', self.folder / f'{name}_mechanics.xml')
        source = self.folder / 'FakeTechnosoft.cs'
        source.write_text('''using System; using System.IO; using System.Threading;
class FakeTechnosoft {
  static int Main(string[] args) {
    string folder = AppDomain.CurrentDomain.BaseDirectory;
    string name = Path.GetFileNameWithoutExtension(args[0]);
    File.AppendAllText(Path.Combine(folder, "calls.txt"), name + Environment.NewLine);
    if (File.Exists(Path.Combine(folder, name + ".timeout"))) Thread.Sleep(30000);
    if (File.Exists(Path.Combine(folder, name + ".fail"))) return 3;
    File.WriteAllText(args[2], "TESTBESTAND - GEEN ECHT RWW");
    File.Copy(Path.Combine(folder, name + "_mechanics.xml"), args[4], true);
    return 0;
  }
}''', encoding='utf-8')
        exe = self.folder / 'FakeTechnosoft.exe'
        quote = lambda path: "'" + str(path).replace("'", "''") + "'"
        compiled = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
            f'Add-Type -Path {quote(source)} -OutputAssembly {quote(exe)} -OutputType ConsoleApplication'],
            capture_output=True, text=True)
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        settings = self.folder / 'settings.xml'
        keys = ['IsInit', 'XmlExportInput', 'XmlExportMechanics', 'XmlExportReinforcements',
                'LoadCaseMasterselect', 'LoadCombinationMasterselect', 'LoadEnvelopeMasterselect',
                'LoadEnvelopeNodeDisplacements', 'LoadEnvelopeSupportReactions', 'LoadEnvelopeIntermediateBarResults',
                'LoadEnvelopeFundamentalMasterselect', 'LoadEnvelopeCharacteristicMasterselect',
                'LoadEnvelopeFrequentMasterselect', 'LoadEnvelopeQuasi-PermanentMasterselect',
                'LoadEnvelopePermanentMasterselect', 'LoadEnvelopeFireMasterselect',
                'LoadEnvelopeAccidentalMasterselect', 'LoadEnvelopeEarthquakeMasterselect']
        settings.write_text('<Settings><XML_Result_Selection>' + ''.join(
            f'<{key} Value="0"/>' for key in keys) + '</XML_Result_Selection><Preserve>original</Preserve></Settings>', encoding='utf-8')
        original_settings = settings.read_bytes()

        def calculate(expected, timeout=10):
            result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                str(BASE / 'scripts/powershell/runtechnosoft_batch.ps1'), '-BatchMap', str(batch),
                '-TechnosoftExe', str(exe), '-PythonExe', sys.executable,
                '-SettingsPath', str(settings), '-TimeoutSeconden', str(timeout)],
                capture_output=True, text=True, errors='replace')
            self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
            self.assertEqual(settings.read_bytes(), original_settings)

        failure = self.folder / 'model_0002.fail'
        failure.touch()
        calculate(2)
        self.assertEqual(plan(batch)['Success'], ['model_0001', 'model_0003'])
        self.run_python('csv/exporteer_segment_dataset.py', '--batch', batch)
        state = json.loads((batch / 'uitvoer/dataset_status.json').read_text())
        self.assertFalse(state['complete'])
        self.assertEqual(state['exported'], 2)
        failure.unlink()
        calculate(0)
        self.assertEqual((self.folder / 'calls.txt').read_text().splitlines(),
                         ['model_0001', 'model_0002', 'model_0003', 'model_0002'])
        self.assertTrue(plan(batch)['Complete'])
        # Ongeldige oude uitvoer wordt opnieuw berekend, niet alleen op bestandsexistentie vertrouwd.
        (batch / 'uitvoer/rww/model_0003.rww').write_text('gewijzigd')
        marker = self.folder / 'model_0003.timeout'
        marker.touch()
        calculate(2, timeout=1)
        self.assertEqual(plan(batch)['Retry'][0]['Model'], 'model_0003')
        marker.unlink()
        calculate(0)
        calculate(0)  # Volledig geslaagde batch start geen nieuw proces.
        self.assertEqual((self.folder / 'calls.txt').read_text().splitlines().count('model_0003'), 3)
        self.run_python('csv/exporteer_segment_dataset.py', '--batch', batch)
        self.assertTrue(json.loads((batch / 'uitvoer/dataset_status.json').read_text())['complete'])
        # Volledige startopdracht hervat de geslaagde batch zonder nieuw rekenproces.
        calls_before = (self.folder / 'calls.txt').read_text()
        workflow = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
            str(BASE / 'scripts/powershell/run_dataset.ps1'), '-BatchMap', str(batch),
            '-TechnosoftExe', str(exe), '-PythonExe', sys.executable,
            '-GeenAfbeeldingen', '-GeenOverzicht'], capture_output=True, text=True, errors='replace')
        self.assertEqual(workflow.returncode, 0, workflow.stdout + workflow.stderr)
        self.assertTrue(json.loads((batch / 'workflow_status.json').read_text())['complete'])
        self.assertEqual((self.folder / 'calls.txt').read_text(), calls_before)

    def test_no_results_gives_explicit_incomplete_dataset(self):
        batch = create_batch(2, 31, self.folder / 'batch')
        self.run_python('csv/exporteer_segment_dataset.py', '--batch', batch)
        state = json.loads((batch / 'uitvoer/dataset_status.json').read_text())
        self.assertEqual(state['expected'], 2)
        self.assertEqual(state['exported'], 0)
        self.assertFalse(state['complete'])
        self.run_python('csv/plot_segment_dataset.py', '--batch', batch, '--dpi', 50)
        self.assertEqual(list((batch / 'uitvoer/overzichten').glob('*.png')), [])


if __name__ == '__main__':
    unittest.main()
