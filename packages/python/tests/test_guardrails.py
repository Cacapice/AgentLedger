from concurrent.futures import ThreadPoolExecutor
from agent_ledger import Guardrails, ToolRule


def gateway(tmp_path, approval=True):
    return Guardrails(str(tmp_path / 'guard.db'), policy_id='v1', rules={
        'pay': ToolRule(frozenset({'alice'}), lambda r: set(r)=={'amount'} and type(r['amount']) is int and r['amount']>0, lambda r:r['amount'], approval)},
        max_cost=10, max_calls=3, calls_per_minute=2)


def test_approval_scope_and_replay(tmp_path):
    g = gateway(tmp_path)
    g.approve('alice','pay',{'amount':3})
    assert g.authorize('bob','pay',{'amount':3}).decision == 'DENY'
    assert g.authorize('alice','pay',{'amount':4}).decision == 'REQUIRE_APPROVAL'
    assert g.authorize('alice','pay',{'amount':3}).decision == 'ALLOW'
    assert g.authorize('alice','pay',{'amount':3}).decision == 'REQUIRE_APPROVAL'


def test_concurrent_budget_and_stop(tmp_path):
    g = gateway(tmp_path, False)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: g.authorize('alice','pay',{'amount':4}).decision, range(8)))
    assert results.count('ALLOW') == 2
    g.emergency_stop()
    assert g.authorize('alice','pay',{'amount':1}).decision == 'DENY'


def test_invalid_and_unknown(tmp_path):
    g = gateway(tmp_path, False)
    for request in ({'amount':True}, {'amount':-1}, {'amount':1,'extra':1}):
        assert g.authorize('alice','pay',request).decision == 'DENY'
    assert g.authorize('alice','shell',{}).decision == 'DENY'
