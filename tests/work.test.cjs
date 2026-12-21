'use strict';
const assert = require('node:assert/strict');
const {session} = require('../work-model.js');
const {waveform,create} = require('../chimes.js');
const makeApi = require('../api-client.js');
const people = ['Administrator','Expert','Employee','Finance reviewer'].map((role,i) =>
    ({id:String(i), name:'User '+i, role, ready:true}));
const today = new Date(2026,11,18,12).getTime();
const empty = {jobs:[],interviews:[],rules:[]};
const as = (user, prior, time=today) => session(prior?.data,{people,user:String(user)},time);
const admin = as(0);
admin.sync(empty);
admin.change({action:'readAll'});
const cmd = {action:'create', title:'Check order', note:'Verify quantity', due:'2026-12-18', assignee:'2', priority:'High'};
admin.change(cmd);
const id = admin.tasks()[0].id;
const employee = as(2,admin);
employee.sync(empty);
employee.sync(empty);
assert.deepEqual(employee.alerts().map(a=>a.title),['Due today','New task']);
assert.equal(as(1,employee).tasks().length,0);
assert.throws(()=>as(1,employee).change({action:'complete',id}));
assert.throws(()=>as(1,employee).change({action:'read',id:employee.alerts()[0].id,read:true}));
assert.throws(()=>employee.change({...cmd,assignee:'0'}));
assert.throws(()=>employee.change({...cmd,due:'2026-02-31'}));
assert.throws(()=>employee.change({...cmd,action:'edit',id}));
employee.change({action:'readAll'});
employee.change({action:'preferences',meetings:true,notices:false});
assert.equal(as(0,employee).prefs().notices,true);
const tomorrow = as(2,employee,today+86400000);
tomorrow.sync(empty);
tomorrow.sync(empty);
assert.deepEqual(tomorrow.alerts().filter(a=>!a.read).map(a=>a.title),['Overdue']);
assert.equal(tomorrow.prefs().notices,false);
for(const action of ['start','complete','reopen','complete']) tomorrow.change({action,id});
assert.throws(()=>tomorrow.change({action:'start',id}));
assert.equal(as(0,tomorrow).alerts()[0].title,'Task · Completed');
assert.equal(as(2).alerts().length,0);

const expert = as(1);
const interview = {id:'i',name:'Orders',answers:[],assignee:'1'};
const flow = {...empty,interviews:[interview]};
expert.sync(flow);
for (let i=0;i<5;i++) {
    interview.answers.push('example');
    expert.sync(flow);
}
assert.equal(expert.alerts().length,2);
assert.match(expert.tasks()[0].title,/Verify knowledge/);
interview.ruleId='r';
flow.rules=[{id:'r',name:'Orders',status:'Draft',tests:[],version:1}];
expert.sync(flow);
assert.equal(expert.tasks()[1].status,'Completed');
const rule = expert.tasks()[0];
expert.change({action:'claim',id:rule.id});
assert.throws(()=>expert.change({action:'complete',id:rule.id}));
assert.throws(()=>expert.change({action:'claim',id:rule.id}));
expert.change({action:'release',id:rule.id});
assert.throws(()=>as(2,expert).change({action:'claim',id:rule.id}));
flow.rules[0].status='Active';
flow.jobs=[{id:'j',name:'Order',status:'Needs review',counts:{review:4}}];
expert.sync(flow);
const before = expert.alerts().length;
flow.jobs[0].counts.review=3;
expert.sync(flow);
assert.equal(expert.alerts().length,before);
assert.equal(rule.status,'Completed');
flow.jobs[0].status='Awaiting acceptance';
expert.sync(flow);
assert.equal(expert.tasks().filter(expert.active).length,0);
const finance = as(3,expert);
assert.equal(finance.tasks()[0].source,'accept:j');
flow.jobs[0].status='Settled';
finance.sync(flow);
assert.equal(finance.tasks()[0].status,'Completed');

for (const rate of [44100,48000]) {
    const signals = ['join','leave','notice'].map(k=>waveform(k,rate));
    assert.notDeepEqual(signals[0],signals[1]);
    assert.ok(signals[2].length < signals[0].length);
    for(const signal of signals) {
        const peak = signal.reduce((m,x)=>Math.max(m,Math.abs(x)),0);
        assert.ok(peak>.1 && peak<.35);
        assert.ok(Math.abs(signal.at(-1))<.0001 && signal[0]===0);
    }
}
global.document={addEventListener(){},removeEventListener(){}};
let starts=0;
global.AudioContext=class {
    state='running';
    sampleRate=48000;
    createBuffer(){return {copyToChannel(){}};}
    createBufferSource(){return {connect(){},stop(){},start(){starts++;}};}
};
const player=create();
assert.ok(player.play('join',true));
assert.equal(player.play('notice'),false);
player.configure({meetings:false,notices:true});
assert.equal(player.play('leave'),false);
assert.ok(player.play('leave',true));
player.configure({meetings:true,notices:false});
assert.equal(player.play('notice'),false);
assert.ok(player.play('join'));
assert.equal(starts,3);

(async()=>{
    let calls=0;
    global.fetch=async (url,options)=>{
        calls++;
        if(url.endsWith('/workspace')) return Response.json({workspace:{jobs:[],work:employee.data},jobDetails:{},csrfToken:'test'});
        assert.equal(url,'/api/v1/work/actions');
        assert.equal(options.method,'POST');
        assert.equal(options.headers['X-CSRF-Token'],'test');
        assert.ok(options.headers['Idempotency-Key']);
        assert.deepEqual(JSON.parse(options.body),{command:{action:'readAll'},expectedVersion:7});
        return Response.json({ok:true});
    };
    const api=makeApi({},{});
    await api.refresh();
    await api.workAction({action:'readAll'},7);
    assert.equal(calls,3);
    console.log('PASS: role visibility, deadlines, queues, alerts, audio, HTTP adapter');
})().catch(err=>{console.error(err);process.exitCode=1;});
