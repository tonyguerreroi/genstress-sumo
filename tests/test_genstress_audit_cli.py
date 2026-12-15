"""Phase 7C-4D: CLI contract and end-to-end integration tests."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NEUTRAL = 'D0_A0_T0_C0_P0'
STRESSED = 'D2_AE1_TR1_C2_P3'


@pytest.fixture
def cli():
    spec = importlib.util.spec_from_file_location('genstress_audit_cli', ROOT / 'scripts/audit_genstress_composed.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def harness(cli, tmp_path, monkeypatch):
    from genstress.composition.integrity import IntegrityAuditResult, IntegrityCheck
    root = tmp_path / 'composed'
    root.mkdir()
    reports = tmp_path / 'reports'
    calls = []
    outcomes = {}

    class FakeAuditor:
        def __init__(self, *, project_root, output_root):
            assert output_root == root

        def audit(self, scenario_id, *, require_provenance=False):
            calls.append((scenario_id, require_provenance))
            outcome = outcomes.get(scenario_id, 'pass')
            if outcome == 'error':
                raise RuntimeError('controlled audit error')
            checks = [IntegrityCheck('I10.demand_hash', outcome != 'fail', 'test hash')]
            if require_provenance and outcome != 'missing_i16':
                checks.append(IntegrityCheck('I16.record' if outcome == 'legacy' else 'I16.provenance', outcome != 'legacy', 'test provenance'))
            return IntegrityAuditResult(scenario_id, str(root / scenario_id), tuple(checks))

    monkeypatch.setattr(cli, 'GenStressIntegrityAuditor', FakeAuditor)

    def run(*args):
        return cli.main([*args, '--output-root', str(root), '--report-dir', str(reports)], project_root=tmp_path)

    def report(scope='single', mode='ordinary'):
        return json.loads((reports / f'genstress_composed_audit_{scope}_{mode}.json').read_text(encoding='utf-8'))

    return root, reports, calls, outcomes, run, report


@pytest.mark.parametrize('args', [[], ['--all', '--scenario', NEUTRAL]])
def test_selection_required_and_exclusive(cli, args):
    with pytest.raises(SystemExit) as exc:
        cli.main(args)
    assert exc.value.code == 2


def test_help(cli, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(['--help'])
    assert exc.value.code == 0
    assert '--require-provenance' in capsys.readouterr().out


def test_individual_ordinary(harness):
    root, reports, calls, outcomes, run, report = harness
    assert run('--scenario', NEUTRAL) == 0
    assert calls == [(NEUTRAL, False)]
    assert report()['summary']['status'] == 'PASS'
    assert report()['scenarios'][0]['provenance_status'] == 'NOT_REQUESTED'


def test_individual_strict(harness):
    root, reports, calls, outcomes, run, report = harness
    assert run('--scenario', STRESSED, '--require-provenance') == 0
    assert calls == [(STRESSED, True)]
    assert report(mode='strict')['scenarios'][0]['provenance_status'] == 'VERIFIED'


def test_fail_exit_and_failure_csv(harness):
    root, reports, calls, outcomes, run, report = harness
    outcomes[STRESSED] = 'fail'
    assert run('--scenario', STRESSED) == 1
    with (reports / 'genstress_composed_audit_single_ordinary_failures.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert rows == [{'scenario_id': STRESSED, 'code': 'I10.demand_hash', 'message': 'test hash'}]
    assert report()['summary']['failed'] == 1


def test_strict_legacy_rejection(harness):
    root, reports, calls, outcomes, run, report = harness
    outcomes[NEUTRAL] = 'legacy'
    assert run('--scenario', NEUTRAL, '--require-provenance') == 1
    assert report(mode='strict')['scenarios'][0]['provenance_status'] == 'FAILED'


def test_strict_pass_without_i16_is_error(harness):
    root, reports, calls, outcomes, run, report = harness
    outcomes[STRESSED] = 'missing_i16'
    assert run('--scenario', STRESSED, '--require-provenance') == 2
    assert report(mode='strict')['summary']['errors'] == 1


def test_batch_sorted_including_incomplete_directory(harness):
    root, reports, calls, outcomes, run, report = harness
    for name in (STRESSED, NEUTRAL, 'incomplete'):
        (root / name).mkdir()
    (root / 'notes.txt').write_text('not a scenario')
    outcomes['incomplete'] = 'fail'
    assert run('--all') == 1
    assert calls == [(s, False) for s in sorted([STRESSED, NEUTRAL, 'incomplete'])]
    assert report('all')['summary']['scenarios'] == 3
    assert report('all')['summary']['failed'] == 1


def test_batch_all_pass_and_csv(harness):
    root, reports, calls, outcomes, run, report = harness
    for name in (NEUTRAL, STRESSED):
        (root / name).mkdir()
    assert run('--all') == 0
    with (reports / 'genstress_composed_audit_all_ordinary.csv').open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert [r['scenario_id'] for r in rows] == [NEUTRAL, STRESSED]
    assert all(r['status'] == 'PASS' for r in rows)
    assert report('all')['summary']['passed_checks'] == 2


def test_batch_continues_after_exception(harness):
    root, reports, calls, outcomes, run, report = harness
    for name in (NEUTRAL, STRESSED):
        (root / name).mkdir()
    outcomes[NEUTRAL] = 'error'
    assert run('--all') == 2
    assert len(calls) == 2
    assert report('all')['summary']['errors'] == 1
    assert report('all')['summary']['passed'] == 1


def test_empty_batch(harness):
    root, reports, calls, outcomes, run, report = harness
    assert run('--all') == 2
    assert not calls
    assert not reports.exists()


def test_missing_batch_root(harness):
    root, reports, calls, outcomes, run, report = harness
    root.rmdir()
    assert run('--all') == 2
    assert not calls


def test_reports_cannot_be_inside_scenarios(cli, tmp_path):
    root = tmp_path / 'composed'
    assert cli.main(['--all', '--output-root', str(root), '--report-dir', str(root / 'reports')], project_root=tmp_path) == 2
    assert not root.exists()


def test_report_destination_error(harness):
    root, reports, calls, outcomes, run, report = harness
    reports.write_text('not a directory')
    assert run('--scenario', NEUTRAL) == 2


@pytest.fixture
def real_scenario(cli, tmp_path):
    from genstress.composition.composer import GenStressComposer
    output = tmp_path / 'composed'
    reports = tmp_path / 'reports'
    result = GenStressComposer(project_root=ROOT, output_root=output).compose(STRESSED)
    def run(*args):
        return cli.main([*args, '--output-root', str(output), '--report-dir', str(reports)], project_root=ROOT)
    return result, reports, run


def test_real_ordinary_integrity(real_scenario):
    result, reports, run = real_scenario
    paths = [p for p in Path(result.scenario_dir).rglob('*') if p.is_file()]
    before = {p: p.read_bytes() for p in paths}
    assert run('--scenario', STRESSED) == 0
    assert before == {p: p.read_bytes() for p in paths}
    assert json.loads((reports / 'genstress_composed_audit_single_ordinary.json').read_text())['summary']['passed'] == 1


def test_real_modified_demand_rejected(real_scenario):
    result, reports, run = real_scenario
    with Path(result.demand_file).open('ab') as stream:
        stream.write(b'\n<!-- CLI integrity fault -->\n')
    assert run('--all') == 1
    report = json.loads((reports / 'genstress_composed_audit_all_ordinary.json').read_text())
    assert any(c['code'] == 'I10.demand_hash' and not c['passed'] for c in report['scenarios'][0]['checks'])


def test_real_legacy_strict_rejected(real_scenario):
    result, reports, run = real_scenario
    path = Path(result.manifest_file)
    manifest = json.loads(path.read_text(encoding='utf-8'))
    manifest.pop('provenance', None)
    path.write_text(json.dumps(manifest), encoding='utf-8')
    assert run('--scenario', STRESSED) == 0
    assert run('--scenario', STRESSED, '--require-provenance') == 1
    report = json.loads((reports / 'genstress_composed_audit_single_strict.json').read_text())
    assert any(c['code'] == 'I16.record' and not c['passed'] for c in report['scenarios'][0]['checks'])
