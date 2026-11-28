#!/usr/bin/env python3
"""Launch the new scaffold-native dataset runner; execution remains opt-in."""
import importlib.util
from pathlib import Path
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ('formal', 'return'):
        raise ValueError('Usage: python scripts/run-where-experiment.py formal|return --run-id NEW_ID [--execute]')
    cohort, options = argv[0], argv[1:]
    backend = Path(__file__).resolve().parents[1]
    lab = backend.parents[1]
    directory = lab / 'dataset/WikiSQL_Where/experiment'
    if cohort == 'return':
        if not any(option.split('=', 1)[0] == '--dataset-root' for option in options):
            options += ['--dataset-root', str(lab / 'dataset/WikiSQL_Where_return')]
        if not any(option.split('=', 1)[0] == '--output-root' for option in options):
            options += ['--output-root', str(backend / 'engineering-runs/return')]
        if not any(option.split('=', 1)[0] == '--arms' for option in options):
            options += ['--arms', 'E1', 'E2', 'E3']
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(directory))
    spec = importlib.util.spec_from_file_location('scaffold_where_experiment_v2', directory / 'run_ablation.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.main(options)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'ERROR: {error}', file=sys.stderr)
        sys.exit(1)
