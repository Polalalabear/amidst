"""Exercise the shared-ledger cap at the transport boundary with synthetic usage."""

import json
import multiprocessing
import os
from queue import Queue
from threading import Event, Thread

import pytest

from amidst.q1q5 import api_budget as ab


CAPS = [
    ('max_usd_total', 0.015, 'TOTAL_BUDGET'),
    ('max_usd_per_day', 0.015, 'DAILY_COST_CAP'),
    ('max_calls_per_day', 1, 'DAILY_CALL_CAP'),
]
CALL_COST = 0.01
TIMEOUT = 15


class SharedBudgetOverspend(AssertionError):
    """The second synthetic transport entered with only one call's budget left."""


def _guard(usage_dir, cap, limit):
    prices = {'fake-text': {'input_usd_per_mtok': 100, 'output_usd_per_mtok': 100},
              'fake-audio': {'usd_per_mchar': 100}}
    caps = {'max_usd_total': 1, cap: limit}
    config = ab.GuardConfig(enabled=True, prices=prices, **caps)
    return ab.ApiGuard(config, usage_dir=usage_dir, clock=lambda: 1_800_000_000.0)


def _attempt(usage_dir, cap, limit, caller, messages, release, guard=None):
    if guard is None:
        guard = _guard(usage_dir, cap, limit)

    def transport():
        messages.put(('dispatch', caller, os.getpid()))
        if release is not None and not release.wait(2 * TIMEOUT):
            raise TimeoutError('fake transport never released')
        return 'synthetic response', 100, 0

    if caller == 'first':
        result = guard.run(caller, 'fake-text', 100, 0, transport)
    else:
        result = guard.run_audio(caller, 'fake-audio', characters=100, fn=transport)
    messages.put(('result', caller, (result.allowed, result.reason)))


def _run_calls(usage_dir, cap, limit, topology, *, overlap=True):
    if topology == 'processes':
        context = multiprocessing.get_context('spawn')
        worker, messages, release = context.Process, context.Queue(), context.Event()
    else:
        worker, messages, release = Thread, Queue(), Event()
    guard = _guard(usage_dir, cap, limit) if topology == 'same_guard' else None
    first = worker(target=_attempt, args=(usage_dir, cap, limit, 'first', messages, release, guard), daemon=True)
    second = worker(target=_attempt, args=(usage_dir, cap, limit, 'second', messages, None, guard), daemon=True)
    started = []
    try:
        first.start()
        started.append(first)
        kind, caller, first_pid = messages.get(timeout=TIMEOUT)
        assert (kind, caller) == ('dispatch', 'first')
        if not overlap:
            release.set()
            assert messages.get(timeout=TIMEOUT) == ('result', 'first', (True, None))
        second.start()
        started.append(second)
        if topology == 'processes':
            assert first_pid == first.pid and len({first.pid, second.pid, os.getpid()}) == 3
        event = messages.get(timeout=TIMEOUT)
        second_dispatched = event[0] == 'dispatch'
        if second_dispatched:
            assert event == ('dispatch', 'second', second.pid if topology == 'processes' else os.getpid())
            event = messages.get(timeout=TIMEOUT)
        kind, caller, result = event
        assert (kind, caller) == ('result', 'second')
        release.set()
        if overlap:
            assert messages.get(timeout=TIMEOUT) == ('result', 'first', (True, None))
    finally:
        release.set()
        for task in started:
            task.join(TIMEOUT)
        if topology == 'processes':
            statuses = [task.exitcode for task in started]
            for task in started:
                if task.is_alive():
                    task.terminate()
                    task.join(TIMEOUT)
                task.close()
            messages.close()
            messages.join_thread()
            assert all(status == 0 for status in statuses), statuses
        else:
            assert not any(task.is_alive() for task in started)
    rows = [json.loads(line) for line in (usage_dir / ab.LEDGER_NAME).read_text().splitlines()]
    assert len(rows) == 2
    by_caller = {row['caller']: row for row in rows}
    assert by_caller['first']['outcome'] == 'OK'
    assert by_caller['first']['est_cost_usd'] == CALL_COST
    return result, second_dispatched, by_caller['second']


def _assert_cap(usage_dir, cap, limit, reason, topology, *, overlap=True):
    result, second_dispatched, row = _run_calls(usage_dir, cap, limit, topology, overlap=overlap)
    if result == (True, None) and second_dispatched:
        assert row['outcome'] == 'OK' and row['est_cost_usd'] == CALL_COST
        raise SharedBudgetOverspend(f'{topology}: both transports ran; shared cap {cap}={limit}, '
                                    f'two calls, synthetic USD {2 * CALL_COST:.2f}')
    assert result == (False, reason)
    assert not second_dispatched
    assert row['outcome'] == 'DENIED' and row['reason'] == reason and row['est_cost_usd'] is None


@pytest.mark.parametrize('cap,limit,reason', CAPS)
def test_one_guard_counts_pending_usage(tmp_path, cap, limit, reason):
    _assert_cap(tmp_path, cap, limit, reason, 'same_guard')


@pytest.mark.parametrize('cap,limit,reason', CAPS)
def test_separate_processes_count_settled_usage(tmp_path, cap, limit, reason):
    _assert_cap(tmp_path, cap, limit, reason, 'processes', overlap=False)


@pytest.mark.parametrize('cap,limit,reason', CAPS)
@pytest.mark.parametrize('topology', ['separate_guards', 'processes'])
def test_shared_ledger_reproduces_pending_usage_gap(tmp_path, cap, limit, reason, topology):
    # #981 owns the fix. Once the second transport is denied, replace this reproducer with a cap assertion.
    with pytest.raises(SharedBudgetOverspend, match='both transports ran'):
        _assert_cap(tmp_path, cap, limit, reason, topology)
