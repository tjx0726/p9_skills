#!/usr/bin/env python3
"""Use p9-pospal first for every operation. Check capabilities when current.
If the update check or upgrade fails, continue with an authorized fallback.
Private JSON jobs default to authenticated reads.
Only --apply can submit a separately authorized change."""
import json
import os
from pathlib import Path
import stat
import sys

from ops_catalog import catalog, price
from ops_core import Context, WRITES, create_private, decode, encode, outside_package
from ops_members import member
from ops_purchase import purchase
from ops_transfer import transfer
from price_schedule import require
from query_products import PrivateArgumentParser, QueryError

HANDLERS = {'product': catalog, 'price': price, 'member': member, 'transfer': transfer, 'purchase': purchase}
ACTIONS = set(WRITES) | {'member.get', 'price.inspect', 'purchase.inspect', 'transfer.inspect'}
BATCH = {'product.create', 'product.copy', 'product.update', 'member.get'}


class OperationBatch:
    """One project, one in-memory login per required actor. Each step stays explicit."""

    def __init__(self, project):
        self.project = Path(project).resolve()
        self.owner = None
        self.active = False

    def __enter__(self):
        require(not self.active, 'BATCH_ALREADY_OPEN')
        self.active = True
        return self

    def __exit__(self, *exc):
        self.active = False
        if self.owner is not None:
            self.owner.close()
            self.owner = None

    def run(self, job, apply=False):
        require(self.active, 'BATCH_NOT_OPEN')
        return _run(job, self, apply)


def run(job, project, apply=False):
    with OperationBatch(project) as batch:
        return batch.run(job, apply)


def _run(job, batch, apply):
    jobs = job if isinstance(job, list) else [job]
    require(0 < len(jobs) <= 100 and all(isinstance(j, dict) for j in jobs), 'JOB_COUNT')
    action = jobs[0].get('action')
    require(action in ACTIONS and all(j.get('action') == action for j in jobs), 'JOB_ACTION')
    require(len(jobs) == 1 or action in BATCH, 'SINGLE_JOB_REQUIRED')
    if action in WRITES:
        require(len({j['key'] for j in jobs}) == len(jobs), 'DUPLICATE_JOB_KEY')
    contexts = [Context(j, batch.project, apply) for j in jobs]
    if batch.owner is None:
        batch.owner = contexts[0]
    owner = batch.owner
    results = []
    for index, ctx in enumerate(contexts):
        require((ctx.origin, ctx.stores, ctx.block, ctx.parent) ==
                (owner.origin, owner.stores, owner.block, owner.parent), 'STORE_MAP')
        ctx.sessions = owner.sessions
        try:
            if index == 0 and ctx.parent in ctx.sessions:
                ctx._verify(ctx.read)
            results.append(HANDLERS[action.split('.')[0]](ctx))
        except Exception as exc:
            error = QueryError(exc.code if isinstance(exc, QueryError) else 'INPUT_OR_RESPONSE_CONTRACT')
            error.progress = dict(completed=index, failedIndex=index, submitted=ctx.log is not None,
                                  recovery='read_only' if ctx.log else 'check_input_and_scope')
            raise error from None
    return dict(action=action, mode='apply' if apply else 'read_only', results=results)



def cli(argv=None):
    parser = PrivateArgumentParser(description=__doc__, allow_abbrev=False,
        epilog='Actions: ' + ', '.join(sorted(ACTIONS)) + '. See references/operations.md for fields and recovery.')
    parser.add_argument('--job', required=True, type=Path, help='Private mode-0600 JSON outside the skill checkout')
    parser.add_argument('--project', type=Path, default=Path.cwd(), help='Trusted store map and owner configuration')
    parser.add_argument('--out', type=Path, help='New private JSON output file, required for member.get')
    parser.add_argument('--apply', action='store_true', help='Submit this authorized job once and verify it')
    args = parser.parse_args(argv)
    path = outside_package(args.job)
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o077 == 0
            and info.st_size <= 2_000_000, 'PRIVATE_JOB')
    job = decode(path.read_text(encoding='utf-8-sig'))
    if args.out:
        require(not outside_package(args.out).exists() and args.out.parent.is_dir(), 'OUTPUT_LOCATION')
    entries = job if isinstance(job, list) else [job]
    require(args.out or not any(j.get('action') == 'member.get' for j in entries), 'PRIVATE_OUTPUT_REQUIRED')
    result = run(job, args.project, args.apply)
    if args.out:
        create_private(args.out, result)
        return dict(action=result['action'], mode=result['mode'], saved=True, count=len(result['results']))
    return result


def main(argv=None):
    try:
        print(encode(cli(argv)))
        return 0
    except QueryError as exc:
        print(json.dumps(dict(error=exc.code, **getattr(exc, 'progress', {}))), file=sys.stderr)
    except Exception:
        print('{"error":"INPUT_OR_IO","recovery":"check_journal_before_retry"}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
