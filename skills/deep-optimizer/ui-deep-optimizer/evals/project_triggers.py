#!/usr/bin/env python3
"""Derive the disposable trigger projection from this bundle's scoped corpus.

trigger-corpus.jsonl beside this script is the append-only source. trigger-eval.json
is its balanced projection (10 queries that should trigger and 10 that should not)
and is the file evaluators read. Run with no arguments to rewrite the projection,
or with --check to compare it without writing.

Exit status: 0 the projection was written or already matches, 1 --check found it
stale, 2 the corpus is missing or a row is invalid.
"""
import argparse
import json
from pathlib import Path
import sys


def project(directory):
    source = directory / 'trigger-corpus.jsonl'
    if not source.is_file():
        raise FileNotFoundError(
            f'{source.name} not found in {directory}. It is the source of trigger-eval.json: '
            'restore it before projecting or checking.')
    latest = {}
    # Rows end at a line feed only. str.splitlines() would also break a row at
    # U+2028 and similar characters, which JSON allows inside a string.
    for number, line in enumerate(source.read_text(encoding='utf-8').split('\n'), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as error:
            raise ValueError(f'{source.name} line {number}: not valid JSON ({error})') from None
        if not isinstance(row, dict) or not isinstance(row.get('query'), str):
            raise ValueError(f'{source.name} line {number}: each row needs a string query')
        query = row['query']
        latest.pop(query, None)
        if row.get('retired'):
            continue
        if not isinstance(row.get('should_trigger'), bool):
            raise ValueError(f'{source.name} line {number}: should_trigger must be boolean')
        selected = row.get('selected_for_standard')
        if selected is not None and not isinstance(selected, bool):
            raise ValueError(
                f'{source.name} line {number}: selected_for_standard must be boolean when set')
        latest[query] = row
    # Keep all source history. Project a balanced working subset, preferring
    # explicitly selected rows, then the newest unmarked rows per class.
    chosen = set()
    for label in (True, False):
        eligible = [row for row in latest.values()
                    if row['should_trigger'] is label
                    and row.get('selected_for_standard') is not False]
        preferred = [row for row in eligible if row.get('selected_for_standard') is True][-10:]
        unmarked = [row for row in eligible if row.get('selected_for_standard') is not True]
        needed = 10 - len(preferred)
        selection = preferred + (unmarked[-needed:] if needed else [])
        if len(selection) != 10:
            raise ValueError('scoped trigger corpus needs at least 10 eligible queries of each class')
        chosen.update(row['query'] for row in selection)
    rows = [{'query': row['query'], 'should_trigger': row['should_trigger']}
            for row in latest.values() if row['query'] in chosen]
    return json.dumps(rows, ensure_ascii=False, indent=2) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true',
                        help='compare trigger-eval.json with the projection and write nothing')
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent
    try:
        candidate = project(directory)
    except (OSError, ValueError) as error:
        print(f'project_triggers.py: {error}', file=sys.stderr)
        raise SystemExit(2)
    output = directory / 'trigger-eval.json'
    if args.check:
        if not output.is_file() or output.read_text(encoding='utf-8') != candidate:
            raise SystemExit('trigger projection is stale; run project_triggers.py')
    else:
        output.write_text(candidate, encoding='utf-8')


if __name__ == '__main__':
    main()
