import json, ssl, urllib.request, sys

if __name__=='__main__':
    payload=json.load(sys.stdin)
    req=urllib.request.Request('https://gateway:8765/v1/execute',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,context=ssl.create_default_context(cafile='/config/ca.crt'),timeout=15) as response:
        print(response.read().decode())
