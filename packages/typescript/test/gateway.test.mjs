import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {executeSecureGateway} from '../dist/index.js';

test('gateway forwards exact signed envelope, rejects denial without retry', async () => {
  let calls=0;
  const envelope={body:{provenance:'untrusted',neuralese:{codec:'latent',digest:'a'.repeat(64)}},signature:'abc'};
  const server=createServer(async (req,res)=>{
    calls++;
    let raw=''; for await(const chunk of req) raw+=chunk;
    assert.equal(req.url,'/v1/execute');
    assert.deepEqual(JSON.parse(raw),{envelope});
    res.writeHead(calls===1?200:403,{'Content-Type':'application/json'});
    res.end(JSON.stringify(calls===1?{result:{ok:true}}:{error:'denied'}));
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  try {
    const url=`http://127.0.0.1:${server.address().port}`;
    assert.deepEqual(await executeSecureGateway(url,envelope),{ok:true});
    await assert.rejects(executeSecureGateway(url,envelope));
    assert.equal(calls,2);
    await assert.rejects(executeSecureGateway('http://example.com',envelope));
  } finally {server.close();}
});
