"""Restricted reference profile. Deploy in a trusted separate process."""
from .assured_policy import AssuredPolicy
from .secure_gateway import SecureGateway
from .fenced_provider import FencedProvider
from .postgres_provider import PostgresFencedProvider


def build_assured_gateway(path, *, artifact, provider, keys, approvers, scopes,
                          max_calls=100, max_cost=10000, calls_per_minute=60):
    policy = AssuredPolicy(artifact)
    if type(provider) not in (FencedProvider, PostgresFencedProvider):
        raise ValueError('uncertified provider')
    destination = policy.artifact['destination']
    if provider.destination != destination:
        raise ValueError('provider destination mismatch')
    def disabled(**kwargs):
        raise PermissionError('direct execution disabled')
    return SecureGateway(path, keys=keys, approvers=approvers, scopes=scopes,
                         tools={'put': disabled}, validators={'put': lambda r: policy.check(destination, r)},
                         policy=policy.identity, approval_tools={'put'}, strict=True, governed=True,
                         providers={'put': provider}, costs={'put': policy.cost},
                         destinations={'put': {destination}}, information_policy=policy,
                         max_calls=max_calls, max_cost=max_cost, calls_per_minute=calls_per_minute)
