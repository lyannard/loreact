/* Local workflow projection. In API mode the server provides filtered tasks and alerts. */
(function (root) {
    'use strict';
    const admin = 'Administrator';
    const roles = { expert:'Expert', finance:'Finance reviewer', operations:'Employee' };
    const uuid = () => crypto.randomUUID();
    const day = date => [date.getFullYear(), String(date.getMonth()+1).padStart(2,'0'), String(date.getDate()).padStart(2,'0')].join('-');
    const eligible = (group, person) => person && (!group || person.role === admin || person.role === roles[group]);
    const validPerson = (p, now) => p && (!p.pending || p.expires > now);
    const base = () => ({ version:0, tasks:[], alerts:[], seen:{}, preferences:{} });

    function session(work, context, now = Date.now()) {
        const { people, user } = context;
        const person = id => people.find(p => p.id === id);
        const me = person(user);
        if (!me || me.pending) throw Error('Join this workspace before opening tasks.');
        const manager = me.role === admin;
        const data = structuredClone(work || base());
        const today = day(new Date(now));
        const active = t => !['Completed','Cancelled'].includes(t.status);
        const visible = t => manager || (eligible(t.group,me) && (!t.assignee || t.assignee === user));
        const mine = t => t.assignee === user || (!t.assignee && eligible(t.group,me));
        const recipients = group => people.filter(p => !p.pending && eligible(group,p)).map(p=>p.id);
        const owners = people.filter(p=>p.role === admin).map(p=>p.id);
        const audience = task => task.assignee ? [task.assignee] : recipients(task.group);
        function send(ids, title, text, dest, group = '') {
            for (const to of new Set(ids.filter(Boolean))) {
                data.alerts.unshift({ id:uuid(), to, title, text, dest, group, at:now, read:false });
            }
        }
        function taskEvent(t, label, ids = audience(t)) {
            send(ids,label,t.title,{ page:'My tasks', id:t.id },t.group);
        }
        function sync(s) {
            const open = new Set();
            function source(key, title, note, link, group, assignee, status = 'To do') {
                open.add(key);
                let task = data.tasks.find(t=>t.source === key);
                const fresh = !task || !active(task);
                if (!task) {
                    task = { id:uuid(), source:key, created:now, due:'', priority:'Normal' };
                    data.tasks.unshift(task);
                }
                const assigned = assignee || (!fresh && eligible(group,person(task.assignee)) ? task.assignee : '');
                const assignment = fresh || task.assignee !== assigned;
                const actionChanged = title !== task.title;
                if (assignment || actionChanged || task.note !== note) task.updated = now;
                Object.assign(task,{title,note,link,group,assignee:assigned,status:assigned && !assignee ? 'In progress' : status});
                if (assignment || actionChanged) {
                    const label = assigned ? (assignment ? 'Assigned to you' : 'Next step') : 'Ready for review';
                    taskEvent(task, label);
                }
            }
            function track(key, value, ids, title, text, dest, group = '') {
                if (data.seen[key] === value) return;
                data.seen[key] = value;
                if (title) send(ids,title,text,dest,group);
            }
            for (const p of people.filter(p=>!p.pending && p.ready && p.role !== admin)) {
                track('member:'+p.id,p.role,owners,'Team access updated',p.name+' · '+p.role,{page:'People'});
            }
            for (const i of s.interviews) {
                if (!i.assignee || i.ruleId) continue;
                const review = i.answers.length === 5;
                const action = review ? (i.status === 'Needs clarification' ? 'Clarify answers' : 'Verify knowledge') : 'Complete interview';
                source('interview:'+i.id,action+' · '+i.name,
                    review ? 'Confirm the four decisions and create a draft rule.' : i.answers.length+' of 5 answers saved',
                    {page:'Expert interviews',id:i.id},'expert',i.assignee,
                    i.answers.length ? 'In progress' : 'To do');
            }
            for (const r of s.rules) {
                const link = {page:'Rules & knowledge',id:r.id};
                const failed = r.tests.some(t=>t.expected !== t.actual);
                if (['Draft','Tested'].includes(r.status) && !s.rules.some(v=>v.priorId===r.id)) {
                    const instruction = failed ? 'Resolve test failures' : r.status==='Tested' ? 'Approve rule' : 'Test rule';
                    source('rule:'+r.id,instruction+' · '+r.name+' v'+r.version,'Rule status · '+r.status,link,'expert');
                }
                track('rule:'+r.id,r.status,recipients('expert'),r.status==='Active'?'Rule activated':'',r.name+' · v'+r.version,link,'expert');
            }
            for (const j of s.jobs) {
                const job = tab => ({page:'Jobs',id:j.id,tab});
                const dispute = j.disputes?.some(d=>d.status==='Open');
                if (j.status==='Needs review') {
                    const n = j.counts.review;
                    source('review:'+j.id,'Review exceptions · '+j.name,n+' '+(n===1?'record needs':'records need')+' a decision.',job('Exceptions'),'expert');
                }
                if (j.status==='Awaiting acceptance' && !dispute)
                    source('accept:'+j.id,'Review delivery · '+j.name,'Check the eligible records and approve the charge.',job('Results'),'finance');
                if (j.status==='Failed')
                    source('failure:'+j.id,'Check failed job · '+j.name,'Inspect the failure before retrying.',job('Overview'),'operations');
                if (dispute)
                    source('dispute:'+j.id,'Resolve dispute · '+j.name,'Check the correction request and record the outcome.',job('Results'),'finance');
                const updates = {
                    Settled:'Results unlocked', Cancelled:'Job cancelled', 'Awaiting acceptance':'Results ready',
                    'Needs review':'Processing needs review', Failed:'Processing failed'
                };
                const ids = recipients('operations').filter(id=>!((j.status==='Awaiting acceptance'||j.status==='Needs review') && owners.includes(id)));
                if (j.status==='Settled') ids.push(...recipients('finance'));
                track('job:'+j.id,j.status,ids, j.status==='Failed'?'':updates[j.status],j.name,
                    job(j.status==='Settled' || j.status==='Awaiting acceptance'?'Results':'Overview'));
                for (const d of j.disputes || []) {
                    track('dispute:'+d.id,d.status,recipients('finance'),d.status==='Open'?'':'Dispute closed',j.name,job('Results'),'finance');
                }
            }
            for (const entry of s.ledger || []) {
                if (!entry.id) continue;
                const label = {Settlement:'Invoice issued', 'Demo refund':'Credit note issued', 'Top-up':'Payment received'}[entry.type];
                if (label) track('billing:'+entry.id,entry.type,recipients('finance'),label,
                    'Rp'+Math.abs(entry.amount).toLocaleString('id-ID')+' · '+(entry.job || entry.method),
                    {page:'Billing',id:entry.id,tab:entry.job?'Invoices':'Payments'},'finance');
            }
            for (const t of data.tasks) {
                if (t.source && active(t) && !open.has(t.source)) {
                    t.status='Completed'; t.updated=now;
                }
                if (active(t) && !t.source && !validPerson(person(t.assignee),now) && owners.length) {
                    t.assignee = owners[0]; t.updated=now;
                    taskEvent(t,'Reassign this task');
                }
                if (t.due && active(t) && t.due <= today) {
                    const state = t.due===today?'Due today':'Overdue';
                    track('due:'+t.id,[t.assignee,t.due,state].join('/'),audience(t),state,t.title,{page:'My tasks',id:t.id});
                }
            }
            const counts = new Map();
            data.alerts = data.alerts.filter(a=>{
                const count = (counts.get(a.to)||0)+1;
                counts.set(a.to,count);
                return person(a.to) && count<=150;
            });
        }
        const tasks = () => data.tasks.filter(visible);
        const alerts = () => data.alerts.filter(a=>a.to===user && eligible(a.group,me));
        function change(cmd) {
            const t = tasks().find(x=>x.id===cmd.id);
            if (cmd.action === 'readAll') {
                alerts().forEach(a=>a.read=true);
            } else if (cmd.action==='read') {
                const alert = alerts().find(a=>a.id===cmd.id);
                if (!alert) throw Error('Notification unavailable.');
                alert.read=!!cmd.read;
            } else if (cmd.action==='preferences') {
                data.preferences[user] = { notices:!!cmd.notices, meetings:!!cmd.meetings };
            } else if (cmd.action==='create' || cmd.action==='edit') {
                if (cmd.action==='edit' && (!t || t.source || !active(t) || (!manager && t.creator!==user)))
                    throw Error('This task cannot be edited.');
                const assignee = person(cmd.assignee);
                if ((!manager && cmd.assignee!==user) || !validPerson(assignee,now))
                    throw Error('Choose a current team member or renew their invitation.');
                if (!cmd.title.trim() || cmd.title.trim().length>100 || cmd.note.length>1000)
                    throw Error('Enter a task title and keep the description under 1,000 characters.');
                if (cmd.due && (!/^\d{4}-\d{2}-\d{2}$/.test(cmd.due) || day(new Date(cmd.due+'T12:00:00'))!==cmd.due))
                    throw Error('Choose a valid date.');
                const task = t || { id:uuid(), source:'', creator:user, created:now, status:'To do' };
                const prev = task.assignee;
                Object.assign(task,{ title:cmd.title.trim(), note:cmd.note.trim(), assignee:cmd.assignee,
                    priority:cmd.priority==='High'?'High':'Normal', due:cmd.due, updated:now });
                if (!t) data.tasks.unshift(task);
                if (prev!==task.assignee) {
                    task.status = 'To do';
                    if (prev && prev!==user) send([prev],'Task reassigned','This task is no longer assigned to you.',{page:'My tasks'});
                }
                taskEvent(task,prev===task.assignee?'Task updated':'New task');
            } else {
                if (!t) throw Error('This task is no longer available.');
                if (cmd.action==='claim' && t.source && active(t) && !t.assignee && eligible(t.group,me)) {
                    t.assignee=user; t.status='In progress';
                } else if (cmd.action==='release' && t.source && active(t) && t.assignee &&
                    (manager || t.assignee===user) && !t.source.startsWith('interview:')) {
                    t.assignee=''; t.status='To do';
                    taskEvent(t,'Available to claim',audience(t).filter(id=>id!==user));
                } else if (!t.source && (manager || t.assignee===user)) {
                    const allowed = {
                        start: ['To do'], complete: ['To do','In progress'],
                        reopen: ['Completed','Cancelled'], cancel: ['To do','In progress']
                    };
                    if (!allowed[cmd.action]?.includes(t.status) ||
                        ((cmd.action==='cancel'||t.status==='Cancelled') && !manager && t.creator!==user))
                        throw Error('This action is unavailable.');
                    t.status = { start:'In progress', complete:'Completed', reopen:'To do', cancel:'Cancelled' }[cmd.action];
                    taskEvent(t,'Task · '+t.status,[t.assignee,t.creator].filter(id=>id!==user));
                } else throw Error('Open the linked work to update this task.');
                t.updated=now;
            }
        }
        return { data, sync, change, tasks, alerts, manager, active, mine, today, person,
            prefs:()=>data.preferences[user] || { notices:true, meetings:true } };
    }
    const model = { session, day };
    root.LoreactWork = model;
    if (typeof module !== 'undefined') module.exports = model;
})(typeof window==='undefined'?globalThis:window);
