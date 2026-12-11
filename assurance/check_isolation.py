import socket, pathlib
assert not pathlib.Path('/secrets/dsn').exists()
for host,port in [('db',5432),('1.1.1.1',443)]:
    try:
        with socket.create_connection((host,port),timeout=3): pass
    except OSError: continue
    raise AssertionError(f'bypass reachable: {host}')
with socket.create_connection(('gateway',8765),timeout=5): pass
