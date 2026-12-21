function createWorkCenter({D, remote, context, current, navigate, render, show, modal, notify, esc:e,
    field, input, select, title, icon, audio}) {
    const $ = q => document.querySelector(q);
    const taskPage = 'My tasks';
    const inboxPage = 'Notifications';
    let scope, view, ctx, snapshot, previous, initialized, pending = false;
    let filter = 'Open', unreadOnly = false, memberFilter = '', query = '';
    let back = {page:'Overview'};
    const fmt = date => new Intl.DateTimeFormat('en-GB',{day:'numeric', month:'short',year:'numeric'}).format(date);
    const stamp = at => fmt(at)+' · '+new Date(at).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});
    const button = (op, label, id='', cls='secondary') =>
        `<button type="button" class="${cls}" data-work="${op}" data-ref="${e(id)}">${e(label)}</button>`;
    const tab = (op, label, active) =>
        `<button type="button" data-work="${op}" aria-pressed="${active}">${e(label)}</button>`;
    const memberName = id => {
        if (!id) return 'Unclaimed';
        const p = view.person(id);
        return p ? (id===ctx.user?'You':p.name)+(p.pending?' · Invited':'') : 'Former member';
    };
    const roleLabel = {expert:'Expert',operations:'Employee',finance:'Finance'};
    const empty = (heading,copy) => `<div class="wk-empty"><h2>${e(heading)}</h2><p>${e(copy)}</p></div>`;

    function refresh(s) {
        ctx = context();
        snapshot = s;
        const key = ctx.org + '/' + ctx.user;
        if (scope !== key) {
            scope = key; initialized = false; previous = new Set();
            filter = 'Open'; query = memberFilter = ''; unreadOnly = false;
            back = {page:'Overview'};
        }
        view = LoreactWork.session(s.work,ctx);
        if (!remote) {
            view.sync(s);
            if (JSON.stringify(view.data) !== JSON.stringify(s.work)) {
                try { D.saveWork(view.data); }
                catch (error) {
                    notify(error.message);
                    view = LoreactWork.session(s.work,ctx);
                }
            }
        }
        audio.configure(view.prefs());
        const notices = view.alerts();
        const count = notices.filter(a=>!a.read).length;
        if (initialized && notices.some(a=>!a.read && !previous.has(a.id))) audio.play('notice');
        previous = new Set(notices.map(a=>a.id));
        initialized = true;
        const bell = $('#work-bell');
        bell.setAttribute('aria-label','Notifications, '+count+' unread');
        bell.setAttribute('aria-pressed',String(current().page===inboxPage));
        $('#work-count').textContent = count ? (count>99?'99+':count) : '';
        const open = view.tasks().filter(t=>view.mine(t) && view.active(t)).length;
        const selected = current().page === taskPage;
        $('#nav [data-page="My tasks"]')?.remove();
        $('#nav button').insertAdjacentHTML('afterend',
            `<button data-page="My tasks" class="${selected?'active':''}" ${selected?'aria-current="page"':''}>
             <span class="nav-icon">${icon('ListChecks',16)}</span><span class="nav-label">My tasks</span>
             ${open?`<span class="count">${open}</span>`:''}</button>`);
    }

    // Refresh local due dates without replacing a form or interrupting an interview.
    function refreshDay() {
        if (remote || !view || document.hidden || pending || modal.open ||
            !$('#stage').hidden || $('.catalog') || $('#coach') || view.today === LoreactWork.day(new Date())) return;
        if ([taskPage,inboxPage].includes(current().page) && !document.activeElement.matches('input,select,textarea')) {
            render();
        } else {
            refresh(D.view());
        }
    }
    setInterval(refreshDay, 60000);
    document.addEventListener('visibilitychange',refreshDay);

    async function commit(command) {
        if (pending) throw Error('Wait for the current change to finish.');
        pending = true;
        try {
            if (remote) {
                await D.workAction(command,view.data.version);
            } else {
                const session = LoreactWork.session(D.view().work,context());
                session.change(command);
                D.saveWork(session.data);
            }
        } finally { pending = false; }
    }

    function due(t) {
        if (!t.due) return '';
        const late = view.active(t) && t.due < view.today;
        const text = t.due===view.today ? 'Today' : fmt(new Date(t.due+'T12:00:00'));
        return `<time class="${late?'wk-late':''}" datetime="${e(t.due)}">${late?'Overdue · ':''}${e(text)}</time>`;
    }
    function taskMeta(t) {
        return [t.priority==='High'?'<span class="wk-late">High priority</span>':'',
            e(t.assignee ? memberName(t.assignee) : roleLabel[t.group]+' queue'),due(t)].filter(Boolean).join('<i>·</i>');
    }
    function taskRows() {
        const rows = view.tasks().filter(t=>{
            if (filter!=='Team' && !view.mine(t)) return false;
            if (filter==='Team' && memberFilter && (t.assignee||'queue')!==memberFilter) return false;
            if (filter==='Open' && !view.active(t)) return false;
            if (filter==='Due' && (!view.active(t) || !t.due || t.due>view.today)) return false;
            if (filter==='Closed' && view.active(t)) return false;
            return [t.title,t.note,memberName(t.assignee)].join(' ').toLowerCase().includes(query.trim().toLowerCase());
        }).sort((a,b)=>Number(view.active(b))-Number(view.active(a)) ||
            (a.due||'9999').localeCompare(b.due||'9999') || Number(b.priority==='High')-Number(a.priority==='High') || b.updated-a.updated);
        if (!rows.length) return empty(query || memberFilter?'No matching tasks':filter==='Due'?'Nothing due today':
            filter==='Closed'?'No closed tasks':'No open tasks',query || memberFilter?'Try a different search or filter.':
            filter==='Open'?'Assignments and work for your role will appear here.':'Choose another view to see more tasks.');
        return rows.map(t=>`<button type="button" data-work="detail" data-ref="${e(t.id)}" class="wk-row">
            <span class="wk-symbol">${icon(!view.active(t)?'CheckCircle2':t.source?'Layers':'ClipboardList',18)}</span>
            <span class="wk-copy"><strong>${e(t.title)}</strong><small>${taskMeta(t)}</small></span>
            <span class="wk-state ${t.status==='Completed'?'wk-done':''}">${e(t.status)}</span>${icon('ChevronRight',16)}</button>`).join('');
    }
    function tasks() {
        const tabs = [tab('Open','Open',filter==='Open'),tab('Due','Due & overdue',filter==='Due'),
            tab('Closed','Closed',filter==='Closed'),view.manager?tab('Team','Team',filter==='Team'):''].join('');
        const choices = [['','All members'],['queue','Unclaimed'],...ctx.people.map(p=>[p.id,p.name])];
        return title(taskPage,'Your assignments and shared work for your role.',button('new','New task','','primary'))+
            `<div class="wk-filters"><div class="wk-tabs">${tabs}</div>
            <div class="wk-search">${filter==='Team'?select('wk-member',choices,memberFilter).replace('<select','<select aria-label="Assigned to"'):''}
            ${input('wk-query',query,'search','placeholder="Search tasks" aria-label="Search tasks"')}</div></div>
            <section id="wk-list" class="panel wk-list" aria-label="Tasks">${taskRows()}</section>`;
    }
    function detail(id) {
        const t = view.tasks().find(x=>x.id===id);
        const top = button('list','← My tasks');
        if (!t) return top+empty('Task unavailable','This task may have been reassigned.');
        const manage = view.manager || t.creator===ctx.user;
        const actions = [];
        if (t.source) {
            if (view.active(t) && !t.assignee) actions.push(button('claim','Claim task',id));
            if (view.active(t) && t.assignee && !t.source.startsWith('interview:')) actions.push(button('release','Return to queue',id));
            actions.push(button('link','Open '+({'Jobs':'job','Rules & knowledge':'rule','Expert interviews':'interview'}[t.link.page]||'work'),id,'primary'));
        } else if (view.active(t)) {
            if (manage) actions.push(button('edit','Edit task',id),button('cancel','Cancel task',id));
            if (t.status==='To do') actions.push(button('start','Start task',id));
            actions.push(button('complete','Mark complete',id,'primary'));
        } else if (manage || t.status==='Completed') actions.push(button('reopen','Reopen task',id));
        return top + title(t.title,t.source?'Linked workflow':'Created by '+memberName(t.creator))+
            `<section class="panel wk-detail"><div class="wk-facts">
            <div>Status<strong>${e(t.status)}</strong></div><div>Assigned to<strong>${e(memberName(t.assignee))}</strong></div>
            <div>Due date<strong>${due(t)||'None'}</strong></div><div>Priority<strong>${e(t.priority)}</strong></div></div>
            ${t.note ? `<p class="wk-note">${e(t.note)}</p>` : ''}
            ${t.source ? '<p>Linked tasks follow the status of the original work.</p>':''}
            <div class="wk-buttons">${actions.join('')}</div>
            <small>Updated ${e(stamp(t.updated))}</small></section>`;
    }
    function edit(t) {
        const members = ctx.people.filter(p=>view.manager || p.id===ctx.user)
            .filter(p=>!p.pending || p.expires>Date.now()).map(p=>[p.id,p.name+(p.pending?' (invited)':'')]);
        show(t?'Edit task':'New task',
            field('wk-name','Task name',input('wk-name',t?.title||'','text','required maxlength="100" placeholder="Check supplier specifications"'))+
            field('wk-note','Description (optional)',`<textarea id="wk-note" rows="3" maxlength="1000">${e(t?.note||'')}</textarea>`)+
            field('wk-assignee','Assigned to',select('wk-assignee',members,t?.assignee||ctx.user),
                view.manager?'Invited members see assignments after joining.':'Personal tasks are assigned to you.')+
            `<div class="wk-pair">${field('wk-date','Due date (optional)',input('wk-date',t?.due||'','date','max="9999-12-31"'))}
            ${field('wk-priority','Priority',select('wk-priority',[['Normal','Normal'],['High','High']],t?.priority||'Normal'))}</div>`,
            async()=>{
                const assignee = $('#wk-assignee').value;
                await commit({ action:t?'edit':'create', id:t?.id, title:$('#wk-name').value,
                    note:$('#wk-note').value, priority:$('#wk-priority').value, due:$('#wk-date').value, assignee });
                if (!t) {
                    filter=assignee===ctx.user?'Open':'Team'; memberFilter=query='';
                    navigate(taskPage);
                }
                notify(t?'Task updated':'Task created');
            });
        $('#modalForm button[type=submit]').textContent = t?'Save changes':'Create task';
    }

    function inbox() {
        const list = view.alerts();
        const unread = list.filter(a=>!a.read);
        const shown = unreadOnly?unread:list;
        return title('Notifications','Updates for '+snapshot.company+'.',button('sounds','Sound settings'))+
            `<div class="wk-filters"><div class="wk-tabs">${tab('all','All',!unreadOnly)}${tab('unread','Unread ('+unread.length+')',unreadOnly)}</div>
            ${unread.length?button('readAll','Mark all as read','','linkbtn'):''}</div>
            <section class="panel wk-list" aria-label="Notifications">${shown.length ? shown.map(a=>
                `<div class="wk-alert ${a.read?'':'wk-new'}"><button type="button" data-work="open" data-ref="${e(a.id)}">
                <span class="wk-copy"><strong>${e(a.title)}</strong><span>${e(a.text)}</span><small>${e(stamp(a.at))}</small></span>
                </button>${button('toggle',a.read?'Mark unread':'Mark read',a.id,'wk-toggle')}</div>`).join('') :
                empty(unreadOnly?'All caught up':'No notifications yet','Updates about your tasks, interviews and jobs appear here.')}</section>
            ${button('return','Back to workspace')}`;
    }
    function preferences() {
        const p = view.prefs();
        const toggle = (id, label, enabled) => `<label class="checkline"><input type="checkbox" id="${id}" ${enabled?'checked':''}>${label}</label>`;
        show('Sound settings',`<p>Choose which sounds play in this workspace. Visual alerts stay on.</p>
            <div class="wk-setting">${toggle('wk-meet','Joining and leaving meetings',p.meetings)}
            <div class="wk-buttons">${button('preview','Preview join','join')}${button('preview','Preview leave','leave')}</div></div>
            <div class="wk-setting">${toggle('wk-notices','New notifications',p.notices)}
            <div class="wk-buttons">${button('preview','Preview notification','notice')}</div></div>
            <small id="wk-audio-status" role="status"></small>`, ()=>
            commit({ action:'preferences', meetings:$('#wk-meet').checked, notices:$('#wk-notices').checked }));
        $('#modalForm button[type=submit]').textContent='Save sounds';
    }

    function follow(dest) {
        if (dest.page===taskPage && dest.id && !view.tasks().some(t=>t.id===dest.id)) {
            navigate(taskPage);
            return notify('This task is no longer assigned to you.');
        }
        navigate(dest.page,dest.id||'',dest.tab||'Overview');
    }
    document.addEventListener('input',event=>{
        if (event.target.id!=='wk-query') return;
        query=event.target.value;
        $('#wk-list').innerHTML=taskRows();
    });
    document.addEventListener('change',event=>{
        if (event.target.id!=='wk-member') return;
        memberFilter=event.target.value;
        $('#wk-list').innerHTML=taskRows();
    });
    document.addEventListener('click',async event=>{
        const target = event.target.closest('[data-work]');
        if (!target || !view || pending) return;
        const {work:op,ref:id} = target.dataset;
        const t = view.tasks().find(x=>x.id===id);
        try {
            if (op==='bell') {
                const p = current();
                if (p.page===inboxPage) return follow(back);
                back={page:p.page,id:p.selected,tab:p.tab};
                unreadOnly=false;
                return navigate(inboxPage);
            }
            if (op==='return') return follow(back);
            if (op==='sounds') return preferences();
            if (op==='preview') {
                const played = audio.play(id,true);
                $('#wk-audio-status').textContent = played?'Playing '+target.textContent.slice(8).toLowerCase()+' sound.':'Audio unavailable. Check your browser settings.';
                return;
            }
            if (op==='new' || op==='edit') return edit(t);
            if (op==='detail') return navigate(taskPage,id);
            if (op==='list') return navigate(taskPage);
            if (op==='link' && t?.link) return follow(t.link);
            if (['Team','Open','Closed','Due'].includes(op)) {
                if (op==='Team' && !view.manager) return;
                filter = op; memberFilter = query = '';
            } else if (op==='all' || op==='unread') unreadOnly=op==='unread';
            else if (op==='toggle' || op==='open') {
                const a = view.alerts().find(a=>a.id===id);
                if (!a) return;
                if (!a.read || op==='toggle') await commit({action:'read',id,read:!a.read});
                if (op==='open') return follow(a.dest);
            } else if (op==='cancel') {
                show('Cancel task?',`<p>${e(t.title)} will move to closed tasks.</p>`,()=>commit({action:'cancel',id}));
                $('#modalForm button[type=submit]').textContent='Cancel task';
                return;
            } else await commit({action:op,id});
            render();
            const next = Array.from(document.querySelectorAll('.page [data-work]')).find(el=>
                el.dataset.work===op && (el.dataset.ref||'')===(id||''));
            (next||$('#content')).focus({preventScroll:true});
        } catch (error) { notify(error.message); }
    });

    function page(name,id) {
        if (name===taskPage) return id ? detail(id) : tasks();
        if (name===inboxPage) return inbox();
    }
    return { refresh, page };
}
