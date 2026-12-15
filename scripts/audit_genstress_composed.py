"""Phase 7C-4D: individual and batch integrity audit CLI."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from genstress.composition.integrity import GenStressIntegrityAuditor

COMPOSED_REL = Path('networks/N1_corridor6/genstress_v1/composed')
REPORT_REL = Path('results/genstress_composed_audit')
SUMMARY_FIELDS = ('scenario_id', 'status', 'total_checks', 'passed_checks',
                  'failed_checks', 'provenance_status', 'error')
FAILURE_FIELDS = ('scenario_id', 'code', 'message')


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--scenario', help='Canonical scenario ID')
    selection.add_argument('--all', action='store_true', help='Audit all immediate scenario directories')
    parser.add_argument('--require-provenance', action='store_true', help='Require I16 verification')
    parser.add_argument('--output-root', type=Path, help='Override composed scenario directory')
    parser.add_argument('--report-dir', type=Path, help='Override report destination')
    parser.add_argument('--verbose', action='store_true', help='Print every check (default: failures and summary)')
    return parser


def error_record(scenario_id, output_root, exc, strict):
    return dict(scenario_id=scenario_id, scenario_dir=str(output_root / scenario_id),
                status='ERROR', passed=False, total_checks=0, passed_checks=0,
                failed_checks=0, checks=[], error=str(exc),
                provenance_status='NOT_VERIFIED' if strict else 'NOT_REQUESTED')


def audit_one(auditor, scenario_id, output_root, strict):
    try:
        result = auditor.audit(scenario_id, require_provenance=strict)
        record = result.as_dict()
        if record['status'] not in ('PASS', 'FAIL'):
            raise RuntimeError('Unexpected auditor status')
        checks = record['checks']
        if record['status'] == 'PASS' and (not checks or not record['passed'] or
                                            any(not c['passed'] for c in checks)):
            raise RuntimeError('Inconsistent PASS from auditor')
        i16 = [c for c in checks if c['code'].startswith('I16.')]
        verified = (len(i16) == 1 and i16[0]['code'] == 'I16.provenance'
                    and i16[0]['passed'] is True)
        if strict and record['status'] == 'PASS' and not verified:
            raise RuntimeError('Strict PASS without successful I16.provenance')
        record['provenance_status'] = ('VERIFIED' if verified else
                                       'FAILED' if any(not c['passed'] for c in i16) else
                                       'NOT_VERIFIED') if strict else 'NOT_REQUESTED'
        record['error'] = ''
        return record
    except Exception as exc:
        return error_record(scenario_id, output_root, exc, strict)


def atomic_write(path, writer):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='',
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            writer(stream)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_csv(path, fields, rows):
    def write(stream):
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    atomic_write(path, write)


def failure_rows(records):
    for record in records:
        for check in record['checks']:
            if not check['passed']:
                yield dict(scenario_id=record['scenario_id'], code=check['code'], message=check['message'])
        if record['status'] == 'ERROR':
            yield dict(scenario_id=record['scenario_id'], code='CLI.ERROR', message=record['error'])


def make_summary(records):
    counts = {status: sum(r['status'] == status for r in records)
              for status in ('PASS', 'FAIL', 'ERROR')}
    status = 'ERROR' if counts['ERROR'] else 'FAIL' if counts['FAIL'] else 'PASS'
    return dict(status=status, scenarios=len(records), passed=counts['PASS'],
                failed=counts['FAIL'], errors=counts['ERROR'],
                total_checks=sum(r['total_checks'] for r in records),
                passed_checks=sum(r['passed_checks'] for r in records),
                failed_checks=sum(r['failed_checks'] for r in records))


def main(argv=None, *, project_root=None):
    args = make_parser().parse_args(argv)
    project_root = Path(project_root or ROOT).resolve()
    output_root = (args.output_root or project_root / COMPOSED_REL).resolve()
    report_dir = (args.report_dir or project_root / REPORT_REL).resolve()
    mode = 'strict' if args.require_provenance else 'ordinary'
    scope = 'all' if args.all else 'single'
    try:
        if report_dir.is_relative_to(output_root):
            raise ValueError('Report directory must be outside the composed scenario directory')
        if args.all:
            if not output_root.is_dir():
                raise ValueError(f'Composed directory does not exist: {output_root}')
            # Include incomplete/invalid directories; do not filter by manifest presence.
            scenario_ids = sorted(p.name for p in output_root.iterdir() if p.is_dir() or p.is_symlink())
            if not scenario_ids:
                raise ValueError('No scenarios found; empty batch cannot pass')
        else:
            scenario_ids = [args.scenario]
        auditor = GenStressIntegrityAuditor(project_root=project_root, output_root=output_root)
        records = []
        print(f'GENSTRESS COMPOSED INTEGRITY AUDIT | {mode.upper()}')
        for scenario_id in scenario_ids:
            # Do not follow a symlink/junction to a different scenario or outside the root.
            candidate = output_root / scenario_id
            if (candidate.is_symlink() or getattr(candidate, 'is_junction', lambda: False)()):
                record = error_record(scenario_id, output_root, 'Scenario directory link is not allowed', args.require_provenance)
            else:
                record = audit_one(auditor, scenario_id, output_root, args.require_provenance)
            records.append(record)
            print(f"{record['scenario_id']} | {record['status']} | Checks: {record['passed_checks']}/{record['total_checks']} | Provenance: {record['provenance_status']}")
            for c in record['checks']:
                if args.verbose or not c['passed']:
                    label = 'PASS' if c['passed'] else 'FAIL'
                    print(f"  [{label}] {c['code']}: {c['message']}")
            if record['error']:
                print(f"  [ERROR] {record['error']}", file=sys.stderr)
        summary = make_summary(records)
        report_dir.mkdir(parents=True, exist_ok=True)
        prefix = f'genstress_composed_audit_{scope}_{mode}'
        summary_path = report_dir / f'{prefix}.csv'
        detail_path = report_dir / f'{prefix}.json'
        failures_path = report_dir / f'{prefix}_failures.csv'
        report = dict(schema_version='1.0', mode=mode, scope=scope,
                      require_provenance=args.require_provenance, summary=summary, scenarios=records)
        write_csv(summary_path, SUMMARY_FIELDS, records)
        write_csv(failures_path, FAILURE_FIELDS, failure_rows(records))
        atomic_write(detail_path, lambda stream: json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False))
        print(f"Scenarios: {summary['scenarios']} | PASS: {summary['passed']} | FAIL: {summary['failed']} | ERROR: {summary['errors']}")
        print(f"FINAL STATUS: {summary['status']}")
        print(f'CSV: {summary_path}\nJSON: {detail_path}\nFAILURES: {failures_path}')
        return {'PASS': 0, 'FAIL': 1, 'ERROR': 2}[summary['status']]
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'FINAL STATUS: ERROR | {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
