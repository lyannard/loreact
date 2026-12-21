'use strict';
const assert=require('node:assert/strict');
const {billingRecords,paymentStatus}=require('../billing.js');
const makeApi=require('../api-client.js');
const store=new Map();
let denied=false;
global.localStorage={
    getItem:key=>store.get(key)??null,
    setItem(key,value){
        if (denied) throw new DOMException('Test quota','QuotaExceededError');
        store.set(key,value);
    }
};
const D=require('../demo-service.js');
const view=D.view;
D.switchOrg('first',D.seed());
const job='JOB-104';
const reconcile=()=>{
    const s=view();
    assert.equal(s.credits,s.ledger.reduce((total,row)=>total+row.amount,0));
    assert.equal(s.credits,s.available+s.reserved);
    assert.ok(s.available>=0);
};
reconcile();
for(const invalid of [-1,0,999,1.3,1e8,'3000',NaN]) {
    assert.throws(()=>D.startPayment(invalid,'QRIS'));
}
assert.throws(()=>D.startPayment(1500,'unknown'));
D.setBillingDetails({name:'PT Example',email:'billing@example.com',address:'Bandung'});
const first=D.startPayment(100000,'Bank transfer');
assert.throws(()=>D.startPayment(1000,'QRIS'));
assert.throws(()=>D.finishPayment(first,'Unknown'));
assert.equal(D.finishPayment(first,'Failed'),'Failed');
assert.throws(()=>D.finishPayment(first,'Paid'));
D.finishPayment(D.startPayment(2000,'QRIS'),'Cancelled');
const expired=D.startPayment(2000,'QRIS');
const realNow=Date.now;
Date.now=()=>realNow()+16*60000;
try {
    assert.equal(paymentStatus(view().payments[0]),'Expired');
    assert.equal(D.finishPayment(expired,'Paid'),'Expired');
} finally { Date.now=realNow; }
assert.equal(view().credits,2000000);
const successful=D.startPayment(150000,'Bank transfer');
D.switchOrg('first');
denied=true;
assert.throws(()=>D.finishPayment(successful,'Paid'),/Save failed/);
assert.equal(view().payments[0].status,'Pending');
assert.equal(view().credits,2000000);
denied=false;
assert.equal(D.finishPayment(successful,'Paid'),'Paid');
assert.throws(()=>D.finishPayment(successful,'Paid'));
assert.equal(view().credits,2150000);
assert.equal(view().ledger.filter(r=>r.paymentId===successful).length,1);
assert.equal(D.settle(job),12500);
assert.equal(view().reserved,0);
assert.equal(view().ledger[0].release,2500);
assert.equal(view().available,2137500);
assert.throws(()=>D.settle(job));
const original=billingRecords(view())[0];
assert.equal(original.kind,'Invoice');
D.setBillingDetails({name:'Changed billing name',email:'',address:''});
D.dispute(job,'Defect');
assert.throws(()=>D.dispute(job,'Again'),/already open/);
assert.throws(()=>D.exportRows(job),/dispute/);
const dispute=D.summary(job).disputes[0].id;
assert.throws(()=>D.resolve(job,dispute,12501));
D.resolve(job,dispute,100);
assert.throws(()=>D.resolve(job,dispute,100));
D.dispute(job,'Second issue');
const next=D.summary(job).disputes[1].id;
assert.throws(()=>D.resolve(job,next,12401));
D.resolve(job,next,12400);
assert.equal(view().available,2150000);
const records=billingRecords(view());
assert.equal(records[0].customer.name,'PT Example');
assert.equal(records[0].kind,'Credit note');
assert.equal(records.find(x=>x.kind==='Invoice').ref,original.ref);
assert.equal(new Set(records.map(x=>x.ref)).size,records.length);
reconcile();
D.switchOrg('second',D.seed());
assert.equal(view().payments,undefined);
D.dispute(job,'Quality');
assert.throws(()=>D.cancel(job));
D.resolve(job,D.summary(job).disputes[0].id,0);
D.cancel(job);
assert.equal(view().available,2000000);
assert.equal(view().ledger.length,1);
D.switchOrg('first');
assert.equal(view().credits,2150000);
reconcile();

D.bindBillingRole(()=>false);
assert.equal(view().ledger,undefined);
assert.equal(view().billingDetails,undefined);
assert.equal(view().payments,undefined);
assert.throws(()=>D.startPayment(1000,'QRIS'),/Finance access/);
assert.throws(()=>D.deposit(1000),/Finance access/);
D.bindBillingRole(()=>true);
reconcile();

async function contract() {
    const calls=[];
    global.fetch=async (url,options)=>{
        if(url.endsWith('/workspace')) return Response.json({workspace:{jobs:[]},csrfToken:'test',jobDetails:{}});
        calls.push({url,options});
        if(url.endsWith('/pdf')) return new Response('%PDF-test',{headers:{'Content-Type':'application/pdf'}});
        return Response.json({id:'pay1',status:'Pending'});
    };
    const api=makeApi({},{});
    await api.refresh();
    assert.equal(await api.createCheckout(10000,'QRIS','operation-1'),'pay1');
    assert.equal(calls[0].options.headers['Idempotency-Key'],'operation-1');
    assert.equal(calls[0].options.headers['X-CSRF-Token'],'test');
    assert.deepEqual(JSON.parse(calls[0].options.body),{amount:10000,method:'QRIS',currency:'IDR'});
    await api.paymentStatus('pay1');
    await api.cancelCheckout('pay1');
    await api.updateBillingProfile({name:'Tiga',email:'',address:''},3);
    assert.equal((await api.downloadBillingDocument('invoice/1')).type,'application/pdf');
    assert.ok(calls.at(-1).url.endsWith('invoice%2F1/pdf'));
    assert.equal(api.finishPayment,undefined);
    await assert.rejects(api.deposit(1000));
}
contract().then(()=>console.log('PASS: IDR ledger, holds, checkout, expiry, duplicate prevention, rollback, documents, refunds and mock API'))
    .catch(error=>{console.error(error);process.exitCode=1;});
