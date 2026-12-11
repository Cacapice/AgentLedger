"""Adapter for trusted provider APIs with authoritative, operation-bound receipts.
No generic exactly-once claim: the remote service must enforce fencing itself.
"""
from typing import Any, Callable
from .secure_gateway import digest

class ReceiptProvider:
    def __init__(self, destination: str, submit: Callable[..., Any], lookup: Callable[[str], Any]):
        self.destination, self.submit, self.lookup = destination, submit, lookup

    @staticmethod
    def _verify(receipt: Any, op: str, binding: str) -> Any:
        if receipt is None:
            return None
        if not isinstance(receipt, dict) or receipt.get('op') != op or receipt.get('binding') != binding:
            raise PermissionError('receipt binding mismatch')
        if receipt.get('state') != 'COMMITTED' or receipt.get('result') is None:
            return None
        return receipt['result']

    def apply(self, *, op: str, token: int, destination: str, request: dict[str, Any]) -> Any:
        if destination != self.destination or type(token) is not int or token <= 0:
            raise PermissionError('invalid destination or fence')
        binding = digest([destination, request])
        result = self._verify(self.submit(op=op, token=token, destination=destination, request=request, binding=binding), op, binding)
        if result is None:
            raise RuntimeError('provider outcome unknown')
        return result

    def receipt(self, op: str, binding: str) -> Any:
        return self._verify(self.lookup(op), op, binding)


class SignedReceiptProvider(ReceiptProvider):
    """Verify provider-signed receipts against a pinned Ed25519 public key."""
    def __init__(self, destination, submit, lookup, public_key):
        super().__init__(destination, submit, lookup)
        self.public_key = public_key

    def _verify(self, receipt, op, binding):
        from .jcs import canonicalize_bytes
        if receipt is None:
            return None
        body = receipt['body']
        self.public_key.verify(bytes.fromhex(receipt['signature']), canonicalize_bytes(body))
        if body.get('destination') != self.destination or type(body.get('token')) is not int or body['token'] <= 0:
            raise PermissionError('invalid provider receipt')
        return super()._verify(body, op, binding)

    def _verify_token(self, receipt, op, binding, token):
        result = self._verify(receipt, op, binding)
        if result is not None and receipt['body']['token'] != token:
            raise PermissionError('receipt fence mismatch')
        return result

    def apply(self, *, op, token, destination, request):
        if destination != self.destination or type(token) is not int or token <= 0:
            raise PermissionError('invalid destination or fence')
        binding = digest([destination, request])
        result = self._verify_token(self.submit(op=op, token=token, destination=destination,
                                                request=request, binding=binding), op, binding, token)
        if result is None:
            raise RuntimeError('provider outcome unknown')
        return result

    def receipt_for_token(self, op, binding, token):
        return self._verify_token(self.lookup(op), op, binding, token)
