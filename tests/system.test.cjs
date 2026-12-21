'use strict';
const assert = require('node:assert/strict');
const store = new Map();
let denied = false;
global.localStorage = {
    getItem:key=>store.get(key) ?? null,
    setItem(key,value) {
        if (denied) throw new DOMException('Test quota','QuotaExceededError');
        store.set(key,value);
    }
};
const demo = require('../demo-service.js');
const makeApi = require('../api-client.js');
const workspace = require('../docs/workspace-example.json');
const orgKey = 'lr.studio.space.test';
demo.switchOrg('test',demo.seed());
const start = demo.view();
const previous = store.get(orgKey);
denied = true;
for (const command of [
    ()=>demo.deposit(1000),
    ()=>demo.settle(start.jobs[0].id),
    ()=>demo.saveWork({version:0,tasks:[]}),
    ()=>demo.createInterview({name:'Quality',goal:'Check dimensions'})
]) {
    assert.throws(command,/Save failed/);
    assert.deepEqual(demo.view(),start);
    assert.equal(store.get(orgKey),previous);
}
denied = false;
demo.deposit(1000);
assert.equal(demo.view().credits,start.credits+1000);
store.set(orgKey,previous);
assert.throws(()=>demo.deposit(1000),/changed/);
assert.equal(store.get(orgKey),previous);
store.set('lr.studio.space.broken','{');
assert.throws(()=>demo.switchOrg('broken'),SyntaxError);
assert.throws(()=>demo.switchOrg('missing'),SyntaxError);
assert.equal(store.get('lr.studio.space.broken'),'{');
assert.equal(store.has('lr.studio.space.missing'),false);

async function transportTests() {
    const client = makeApi({},{});
    const ok = ()=>Response.json(workspace);
    global.fetch = async()=>ok();
    await client.refresh();
    for(const status of [400,403,404,409,410,413,415,422,429,500,503]) {
        global.fetch = async()=>Response.json({requestId:'test-43',message:'DO_NOT_SHOW'},{
            status,headers:{'Retry-After':'12'}
        });
        await assert.rejects(client.refresh(),error=>{
            assert.equal(error.status,status);
            assert.equal(error.requestId,'test-43');
            assert.ok(!error.message.includes('DO_NOT_SHOW'));
            if ([429,503].includes(status)) assert.match(error.message,/12 seconds/);
            return true;
        });
    }
    global.fetch = async()=>new Response('<html>broken</html>');
    await assert.rejects(client.refresh(),{code:'INVALID_RESPONSE'});
    await assert.rejects(client.downloadResult('a'),{code:'INVALID_EXPORT'});
    assert.equal(client.view().company,workspace.workspace.company);
    global.fetch = async()=>{throw new DOMException('expired','TimeoutError');};
    await assert.rejects(client.refresh(),{code:'TIMEOUT'});
    let calls = 0;
    global.fetch = async()=>{
        calls++;
        throw TypeError('Network interrupted');
    };
    await assert.rejects(client.addJob({quoteId:'q',operationKey:'abc'}),{code:'OUTCOME_UNKNOWN',key:'abc'});
    await assert.rejects(client.addJob({quoteId:'q'}),{code:'OUTCOME_UNKNOWN',key:'abc'});
    assert.equal(calls,1);
    global.fetch = async()=>ok();
    await client.refresh();
    let writes = 0;
    global.fetch = async(url,options)=>{
        if (options.method==='GET') return new Response('unavailable',{status:503});
        writes++;
        return Response.json({ok:true});
    };
    const accepted = client.cancel('a');
    await assert.rejects(client.cancel('a'),{code:'BUSY'});
    await assert.rejects(accepted,{code:'REFRESH_REQUIRED',accepted:true});
    await assert.rejects(client.cancel('a'),{code:'REFRESH_REQUIRED'});
    assert.equal(writes,1);
    global.fetch = async()=>new Response('',{status:401});
    await assert.rejects(client.refresh(),{status:401});
    assert.throws(()=>client.view(),/not loaded/);
    assert.throws(()=>client.getJob('JOB-104'),/not available/);
}
transportTests().then(()=>console.log('PASS: rollback, stale writes, malformed data, safe failures, timeouts, duplicates, session expiry'))
    .catch(error=>{console.error(error);process.exitCode=1;});
