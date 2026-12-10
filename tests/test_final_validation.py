"""Independent final validation: separate OS processes and consistent read snapshots."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import numpy as np
import pytest
from reval_npk.ledger import Ledger, LedgerError


def _worker(job):
    path, op, target = job
    ledger = Ledger(path)
    try:
        if op == 'reserve':
            return ledger.approve_reserve(target)['status']
        if op == 'verify':
            ledger.verify_return(target)
            return 'Verified'
        raise AssertionError(op)
    except LedgerError:
        return 'Denied'


def _run(path, op, targets):
    with ProcessPoolExecutor(max_workers=4, mp_context=mp.get_context('spawn')) as pool:
        return list(pool.map(_worker, [(str(path), op, t) for t in targets]))


def test_multiprocess_reservation(tmp_path):
    path = tmp_path / 'concurrent.db'
    l = Ledger(path); p = l.ensure_demo()
    ids = [l.request(p, 'export', .3) for _ in range(8)]
    result = _run(path, 'reserve', ids)
    assert result.count('Reserved') == 2 and result.count('Rejected') == 6
    s = l.summary(p)
    assert s['reserved'][2] == pytest.approx(18.96)
    assert s['remaining'][2] == pytest.approx(1.04)
    assert l.verify_chain()['ok']


def test_multiprocess_duplicate_credit(tmp_path):
    path = tmp_path / 'duplicate.db'
    l = Ledger(path); p = l.ensure_demo()
    t = l.request(p, 'biochar', .5)
    l.approve_reserve(t); l.dispatch(t)
    l.advance(t, 'Processing'); l.advance(t, 'Return pending')
    l.record_return(t, 'RACE-1', .15, (33, 1, 100))
    result = _run(path, 'verify', ['RACE-1'] * 4)
    assert result.count('Verified') == 1 and result.count('Denied') == 3
    s = l.summary(p)
    assert len([r for r in l.returns() if r['verified']]) == 1
    assert np.allclose(np.array(s['gross_export']) - s['verified_return'], s['net_export'])
    assert l.verify_chain()['ok']


def test_summary_consistent_during_dispatch(ledger, monkeypatch):
    p = 'DEMO-PLOT-01'
    t = ledger.request(p, 'biochar', .5)
    ledger.approve_reserve(t)
    original = Ledger.balances
    def interleaved(c, pid):
        b = original(c, pid)
        # Commit from a different connection between the summary's reads.
        ledger.dispatch(t)
        return b
    monkeypatch.setattr(Ledger, 'balances', staticmethod(interleaved))
    s = ledger.summary(p)
    assert s['status_counts'] == {'Reserved': 1}
    assert s['reserved'][2] == pytest.approx(15.8)
    assert s['gross_export'][2] == 0
    assert s['pending_return_exposure'][2] == 0
    monkeypatch.setattr(Ledger, 'balances', staticmethod(original))
    s = ledger.summary(p)
    assert s['status_counts'] == {'Dispatched': 1}
    assert s['reserved'][2] == 0
    assert s['gross_export'][2] == pytest.approx(15.8)
