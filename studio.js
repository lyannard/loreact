/* Local, single-browser experience. All role switches are for UI testing. */
function createStudio({audio,knowledge,D,navigate,render,show,notify,modal,field,input,select,btn,tag,kv,panel,table,title,esc:e,download,theme,current}) {
    const $ = q => document.querySelector(q);
    const stage = $('#stage');
    const app = $('.app');
    const icon = (n,w=18) => `<svg aria-hidden="true" width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${window.studioIcons[n]}</svg>`;
    const button = (name,label,style='secondary',id='',image='') =>
        `<button type="button" class="${style}" data-ui="${name}" data-key="${e(id)}">${image?icon(image):''}${e(label)}</button>`;
    const primary = (name,label,id='',img='') => button(name,label,'primary',id,img);
    const small = (name,label,img) => `<button type="button" data-ui="${name}" title="${label}" aria-label="${label}">${icon(img)}</button>`;
    const identity = window.LoreactPreview;
    const email = identity.current();
    const key = 'lr.studio.v3.directory';
    const personalKey = 'lr.studio.v3.progress.' + email;
    const uid = () => crypto.randomUUID();
    const saved = JSON.parse(localStorage.getItem(personalKey) || '{}');
    const db = {
        spaces:JSON.parse(localStorage.getItem(key) || '[]'),
        active:saved.active || '', user:saved.user || '', form:saved.form || null
    };
    const space = () => db.spaces.find(o => o.id === db.active);
    const member = () => space()?.people.find(p => p.id === db.user && p.email === email);
    const mine = () => db.spaces.filter(o => o.people.some(p => p.email === email && p.ready && !p.pending));
    const profileKey = () => window.LoreactAccount.profileKey();
    function uniqueCode() {
        const used = new Set(db.spaces.map(o => o.code));
        if(used.size >= 1000000) throw Error('Organization code capacity reached.');
        let code;
        do code=identity.digits(); while(used.has(code));
        return code;
    }
    function matchingInvite(org) {
        if (org?.joiningPaused) return;
        return org?.people.find(p=>p.email===email && p.pending && p.expires>Date.now());
    }
    function validProgress() {
        const p=member();
        return !db.form?.person || (p && p.id===db.form.person && (p.ready || p===matchingInvite(space())));
    }
    const system = window.LoreactSystem;
    let directory = localStorage.getItem(key);
    let progress = localStorage.getItem(personalKey);
    function changed() {
        const latest = localStorage.getItem(key);
        if (directory !== latest) {
            const org = JSON.parse(latest || '[]').find(o=>o.id===db.active);
            const next = org?.people.find(p=>p.id===db.user && p.email===email);
            if (member()?.ready && (!next?.ready || next.role!==role())) return 'access';
            return 'stale';
        }
        return progress !== localStorage.getItem(personalKey) ? 'stale' : '';
    }
    addEventListener('storage',event=>{
        if (!system.check()) return;
        if (event.key === 'lr.studio.space.' + db.active ||
            (db.user && event.key === profileKey())) system.problem('stale');
    });
    const profile=()=>JSON.parse(localStorage.getItem(profileKey())||'{}');
    const role=()=>member()?.role;
    const owner=()=>role()==='Administrator';
    const expert=()=>owner()||role()==='Expert';
    const finance=()=>owner()||role()==='Finance reviewer';
    const operator=()=>owner()||role()==='Employee';
    const people=()=>space().people;
    const initials=n=>e(n.trim().split(/\s+/).slice(0,2).map(v=>v[0]).join('').toUpperCase());
    function save(){
        const next = JSON.stringify(db.spaces);
        const personal = JSON.stringify({active:db.active,user:db.user,form:db.form});
        if (!system.check()) throw Error('Reload the workspace before saving.');
        let wroteDirectory = false;
        try {
            if (next !== directory) {
                localStorage.setItem(key,next);
                wroteDirectory = true;
            }
            if (personal !== progress) localStorage.setItem(personalKey,personal);
        } catch (error) {
            if (wroteDirectory) {
                if (directory === null) localStorage.removeItem(key);
                else localStorage.setItem(key,directory);
            }
            const prior = JSON.parse(progress || '{}');
            db.spaces = JSON.parse(directory || '[]');
            db.active = prior.active || '';
            db.user = prior.user || '';
            db.form = prior.form || null;
            system.problem('directory');
            throw Error('Workspace changes could not be saved.');
        }
        directory = next;
        progress = personal;
    }
    const logo=()=>`<img class="wordmark" src="assets/logo${document.documentElement.classList.contains('dark')?'-light':''}.png" alt="Loreact">`;
    const roles=['Expert','Employee','Finance reviewer'];
    const rights={
        Administrator:'Manage the organization, teach workflows and approve charges.',
        Expert:'Teach workflows, approve rules and resolve technical exceptions.',
        Employee:'Submit jobs and track deliveries using approved rules.',
        'Finance reviewer':'Review charges, settle results and manage disputes.'
    };
    function screen(html) {
        $('.rays').hidden=true;
        stage.hidden=false;
        app.hidden=true;
        app.inert=true;
        stage.innerHTML=html;
        stage.scrollTop=0;
        stage.querySelector('h1')?.setAttribute('tabindex','-1');
        stage.querySelector('h1')?.focus({preventScroll:true});
    }
    function closeStage() {
        $('.rays').hidden=true;
        stage.hidden=true;
        stage.replaceChildren();
        app.hidden=false;
        app.inert=false;
    }
    function layout(body) {
        const dark=document.documentElement.classList.contains('dark');
        document.documentElement.dataset.theme=dark?'dark':'light';
        screen(`<div class="setup">
            <div class="setup-top"><a href="index.html">← Back to home</a>
                ${small('appearance','Change appearance',dark?'Sun':'Moon')}</div>
            <div class="paper">
                <img class="authmark" alt="Loreact" src="assets/symbol${dark?'-light':''}.png">
                ${body}
                <div class="signed">${e(email)} · ${button('signout','Log out','plain')}</div>
            </div>
        </div>`);
        $('.rays').hidden=false;
        dispatchEvent(new Event('resize'));
    }
    function choice(action,img,text,hint,id='') {
        return `<button class="choice" data-ui="${action}" data-key="${e(id)}">${icon(img,22)}<span><b>${e(text)}</b><small>${e(hint)}</small></span>${icon('ChevronRight')}</button>`;
    }
    function start() {
        db.form=null;
        save();
        layout(`<h1>Welcome to Loreact</h1><p>How would you like to get started?</p>
            ${choice('create','Building2','Create an organization','Set up a workspace and invite your team.')}
            ${choice('join','Mail','Join an organization','Enter the six-digit code from your invitation.')}
            ${mine().length?button('switch','My organizations','plain','','ArrowLeft'):''}`);
    }
    function join() {
        layout(`<h1>Join an organization</h1><p>Enter the code from your administrator. Your invitation must match your verified email.</p>
            <form id="joinForm">
                <label for="orgCode">Organization code</label>
                <input class="single digits" id="orgCode" inputmode="numeric" autocomplete="off" pattern="[0-9]{6}" maxlength="6" placeholder="000000" required>
                <div class="err" role="alert"></div>
                <div class="between">${button('start','Back','plain','','ArrowLeft')}<button class="primary">Continue</button></div>
            </form>`);
        $('#joinForm').onsubmit=event=>{
            event.preventDefault();
            const org=db.spaces.find(o=>o.code===$('#orgCode').value);
            const invitation=matchingInvite(org);
            if(!invitation) {
                $('.err').textContent='Check the code and your invited email, or ask an administrator for a new invitation.';
                return;
            }
            layout(`<h1>Join ${e(org.name)}?</h1><p>${e(invitation.role)} · ${e(rights[invitation.role])}</p>
              <div class="between">${button('join','Back','plain','','ArrowLeft')}${primary('accept','Accept invitation',invitation.id)}</div>`);
        };
    }
    function enter(org,p) {
        if(!org||!p||p.email!==email||(!p.ready&&matchingInvite(org)!==p))return join();
        db.active=org.id;
        db.user=p.id;
        window.profileId=p.id;
        D.switchOrg(org.id);
        db.form=null;
        save();
        if(!p.ready) return begin(p);
        if(!profile().name) localStorage.setItem(profileKey(),JSON.stringify({name:p.name,email:p.email,jobTitle:p.job}));
        closeStage();
        navigate('Overview');
    }
    function switcher() {
        layout(`<h1>Your organizations</h1><p>Choose a workspace to continue.</p>
            ${mine().map(org=>{
                const p=org.people.find(x=>x.email===email);
                return choice('enter','Building2',org.name,p.role+(p.id===db.user?' · Current':''),p.id);
            }).join('')}
            ${button('start','Create or join an organization','plain','','Plus')}`);
    }
    const questions=[
        ['name','What’s your name?','Your display name','Jamie Santos'],
        ['company','What’s your organization called?','Organization name','Mekar Teknik'],
        ['industry','Which industry are you in?','Select your primary industry.',['Furniture hardware','Industrial components','Electrical equipment','Construction supplies','Other']],
        ['business','How does your company operate?','Choose the closest match.',['Manufacturer','Distributor','Wholesaler','Retailer','Other']],
        ['size','How large is your team?','Include everyone in the organization.',['1–10','11–50','51–200','201–500','501+']],
        ['job','What’s your job title?','Job title','Procurement manager'],
        ['team','Which department do you work in?','Select your main department.',['Operations','Procurement','Product data','Engineering','Finance','Other']],
        ['duties','What do you work on?','Select all that apply.',['Supplier catalogs','Pricing and purchasing','Quality checks','Data entry','Team management','Other'],true],
        ['tools','Which tools do you use?','Select all that apply.',['Excel','Google Sheets','ERP','PIM','Email and PDFs','Other'],true],
        ['goal','What would you like to improve first?','Pick one priority.',['Reduce repetitive work','Validate new product records','Preserve specialist knowledge','Clear a supplier backlog','Other']]
    ];
    function begin(p=null,edit=false) {
        db.form={step:0,person:p?.id,edit,values:p?{...p,name:edit?profile().name:p.name,job:edit?profile().jobTitle:p.job}:{}};
        wizard();
    }
    function validCompany(n) {
        if(!n||db.spaces.some(o=>o.id!==db.active&&o.name.toLowerCase()===n.toLowerCase())) throw Error('Choose a unique organization name.');
        return n;
    }
    function wizard() {
        save();
        const f=db.form,v=f.values;
        const steps=questions.filter(([k])=>!f.person||!['company','industry','size','business'].includes(k));
        const [k,q,h,options,multi]=steps[f.step];
        const last=f.step===steps.length-1;
        const array=Array.isArray(options);
        const selected=[v[k]||''].flat();
        const custom=selected.find(x=>x&&!options.includes(x));
        layout(`<div class="progress-label"><span>${f.person?e(space().name):'Organization setup'}</span><span>${f.step+1} / ${steps.length}</span></div>
        <progress value="${f.step+1}" max="${steps.length}"></progress>
        <form id="question"><h1>${e(q)}</h1><p>${e(h)}</p>
        ${array?options.map(x=>`<label class="option"><input type="${multi?'checkbox':'radio'}" name="answer" value="${e(x)}" ${selected.includes(x)||(x==='Other'&&custom)?'checked':''}>${e(x)}</label>`).join('')+
        (options.includes('Other')?`<input class="custom" name="other" aria-label="Other answer" maxlength="80" placeholder="Please specify" value="${e(custom||'')}">`:''):
        `<input name="answer" class="single" aria-label="${e(h)}" maxlength="80" required value="${e(v[k]||'')}" placeholder="${e(options)}">`}
        <div role="alert" class="err"></div><div class="between">${button('back','Back','plain','','ArrowLeft')}
        <button class="primary">${last?'Finish setup':'Continue'} ${icon('ArrowRight',16)}</button></div></form>`,f.person?'Personal profile':'Organization setup');
        const form=$('#question');
        const read=()=>{
            const data=new FormData(form);
            const list=data.getAll('answer').map(x=>(x==='Other'&&array?data.get('other'):x)?.trim());
            v[k]=multi?list:list[0]||'';
            return list.length&&list.every(Boolean);
        };
        form.oninput=()=>{read();save();};
        form.onsubmit=ev=>{
            ev.preventDefault();
            try{
                if(!read()) throw Error('Enter or select an answer to continue.');
                if(k==='company'&&db.spaces.some(o=>o.name.toLowerCase()===v.company.toLowerCase())) throw Error('This workspace already exists. Choose another name or switch workspaces.');
                if(!last){ f.step++; return wizard(); }
                finishSetup(f);
            }catch(err){$('.err').textContent=err.message;}
        };
    }
    function finishSetup(f) {
        if(!validProgress())throw Error('Invitation expired. Request a new one from your administrator.');
        const before = structuredClone(db);
        const previousId = window.profileId;
        let newKey, profile, oldProfile;
        try {
            completeSetup(f, id=>{ newKey = 'lr.studio.space.' + id; }, key=>{
                profile = key;
                oldProfile = localStorage.getItem(key);
            });
        } catch (error) {
            Object.assign(db,before);
            db.form = f;
            window.profileId = previousId;
            try {
                if (newKey) localStorage.removeItem(newKey);
                if (profile && oldProfile === null) localStorage.removeItem(profile);
                else if (profile && oldProfile !== undefined) localStorage.setItem(profile,oldProfile);
            } catch { system.problem('blocked'); }
            if (error.name === 'QuotaExceededError' || error.name === 'SecurityError') system.failure(error);
            throw error;
        }
        if(f.edit) {closeStage();return navigate('Account');}
        const p=member();
        layout(`<h1>You’re ready, ${e(p.name.split(' ')[0])}.</h1><p>${e(space().name)} · ${e(p.role)}</p>
        ${choice('tour','Monitor','Take the product tour','See how work moves from an interview to delivery.')}
        ${choice('home','ArrowRight','Skip to workspace','You can start the tour later from Getting started.')}`);
    }
    function completeSetup(f, created, backup) {
        const {company,industry,business,size,...personal}=f.values;
        let p=member();
        if(!f.person) {
            p={...personal,id:uid(),role:'Administrator',email};
            const org={name:company,id:uid(),code:uniqueCode(),people:[p],business,size};
            db.spaces.push(org);
            db.active=org.id;
            db.user=p.id;
            const seed=D.seed();
            D.switchOrg(org.id,{...seed,company,industry,jobs:[],rules:[],members:[],tourDone:true});
            created(org.id);
        }else Object.assign(p,personal);
        p.ready=true;
        p.pending=false;delete p.expires;
        window.profileId=p.id;
        backup(profileKey());
        localStorage.setItem(profileKey(),JSON.stringify({...profile(),name:p.name,email:p.email,jobTitle:p.job}));
        db.form=null;
        save();
    }

    const sections=['Expert interviews','Rules & knowledge','Test & validation'];
    function allowed(n) {
        if(sections.includes(n)||n==='Review inbox') return expert();
        if(['Settings','Analytics','Support'].includes(n)) return owner();
        if(['Billing','Audit log'].includes(n)) return finance();
        return true;
    }
    function can(a) {
        if(['newJob','cancelJob','retryJob'].includes(a))return operator();
        if(['settle','deposit','resolveDispute','auditExport'].includes(a))return finance();
        if(['memberAdd','reset','memberRemove'].includes(a))return owner();
        if(['clarify','reviewMatch','newInterview','interview','rule','newRule','revise','runTests','activate','addScenario','editScenario','retire','exportRule'].includes(a))return expert();
        return true;
    }
    function action(a,id) {
        if(!can(a)){notify('This action requires another workspace role.');return false;}
        if(modal.open&&['tour','newInterview','interview'].includes(a))modal.close();
        if(a==='newInterview'){lobby();return false;}
        if(a==='interview'){navigate(sections[0],id);return false;}
        
        return true;
    }
    function noRule(){
        show('An active rule is required',`<p>${expert()?'Teach a workflow, test its requirements and approve it before submitting a job.':'Ask an expert to activate a rule first.'}</p>${expert()?btn('Start interview','newInterview')+btn('View rules','go',sections[1]):''}`);
    }
    function codePanel(){
        if(!owner())return '';
        return `<section class="org-code"><div><b>Organization code</b><small>${space().joiningPaused?'Joining is paused.':'Only invited emails can join. Invitations expire after seven days.'}</small></div>
            <strong>${space().code}</strong>${button('copy','Copy code','secondary')}</section>
            <div class="tools access-tools">${button('pauseJoin',space().joiningPaused?'Resume joining':'Pause joining')}
            ${button('replaceCode','Replace code')}</div>`;
    }
    function team(){
        return title('People','Manage access to '+space().name,owner()?primary('invite','Invite member','','Plus'):'')+
        codePanel()+`<div class="roster">${people().map(p=>`<div class="personrow"><span class="face">${initials(p.name)}</span><div><b>${e(p.name)}${p.id===db.user?' (you)':''}</b><small>${e(p.email)}</small></div>
        <span>${e(p.role)}${p.pending?(p.expires<Date.now()?' · Expired':' · Invited'):''}</span><div class="tools">
        ${owner()&&p.id!==db.user?button('manage','Manage','secondary',p.id):''}
        ${p.pending&&owner()?button('renew','Renew invite','secondary',p.id):''}</div></div>`).join('')}</div>
        <h2>Role permissions</h2>${Object.entries(rights).map(([r,t])=>kv(r,t)).join('')}`;
    }
    function invite(assign=false) {
        if(space().joiningPaused)return notify('Resume joining in People before inviting anyone.');
        show(assign?'Invite a domain expert':'Invite a member',
            field('iname','Full name',input('iname','','text','required maxlength="70"'))+
            field('iemail','Work email',input('iemail','','email','required maxlength="120"'))+
            field('irole','Workspace role',select('irole',(assign?['Expert']:roles).map(r=>[r,r])))+
            `<p>Share code <b>${space().code}</b> with this person. The preview saves the invitation in this browser for seven days. No email is sent.</p>`,()=>{
                const name=$('#iname').value.trim(),email=$('#iemail').value.trim().toLowerCase();
                if(!email.endsWith('@example.com'))throw Error('Invite an @example.com address in this demo.');
                if(!name||people().some(p=>p.email===email))throw Error('Enter a name and an unused email.');
                const p={id:uid(),name,email,role:$('#irole').value,pending:true,expires:Date.now()+604800000};
                people().push(p);
                save();
                if(!assign)navigate('People');
                else if($('#prepare')){
                    $('#who').add(new Option(name+' · Invited',p.id));
                    $('#who').value=p.id;
                    $('#who').onchange();
                } else lobby(p.id);
                notify('Local invitation created');
            });
    }
    function manage(id) {
        const p=people().find(p=>p.id===id);
        if(!owner()||p.id===db.user)return;
        show('Manage '+p.name,field('newRole','Role',select('newRole',roles.map(x=>[x,x]),p.role))+
        button('remove',p.pending?'Revoke invitation':'Remove member','danger-action',id),()=>{
            const next=$('#newRole').value;
            if(next!=='Expert'&&assigned(id))throw Error('Reassign this person’s open interviews first.');
            p.role=next;save();
        });
    }
    const assigned=id=>D.view().interviews.some(i=>i.assignee===id&&!i.ruleId);
    function remove(id) {
        show('Remove access?','<p>Previous work stays with this organization.</p>',()=>{
            if(assigned(id))throw Error('Reassign open interviews first.');
            space().people=people().filter(p=>p.id!==id||p.id===db.user);
            save();
        });
    }
    function page(n,s,id) {
        if(n==='Data exports')return title(n,'Search settled records and download matching rows. Open disputes pause exports.')+'<div class="dx" id="records"></div>';
        if(n==='People')return team();
        if(n==='Analytics'||n==='Support')return owner()?title(n,n==='Analytics'?s.company:'Organization requests')+'<div class="lr-report" id="reports"></div>':'';
        if(n===sections[0]){
            const item=s.interviews.find(x=>x.id===id);
            if(item)return detail(item);
            return title(n,'Capture the decisions behind a supplier workflow.',btn('New interview','newInterview','','primary'))+
            (s.interviews.length?`<div class="roster">${s.interviews.map(i=>`<div class="personrow">${icon('AudioLines',22)}<div><b>${e(i.name)}</b><small>${e(byId(i.assignee))} · ${new Date(i.created).toLocaleDateString()}</small></div>${tag(i.status)}${button('open',i.status==='Ready for review'?'Review':'Open','secondary',i.id)}</div>`).join('')}</div>`:
            `<div class="intro"><h2>Start with one supplier catalog</h2><p>Walk through an example, identify required fields and decide when a person should review a row.</p>${owner()?button('assign','Invite an expert'):''}</div>`);
        }
        if(n==='Overview'&&!s.jobs.length){
            const item=s.interviews.find(x=>!x.ruleId&&(owner()||x.assignee===db.user));
            const rule=s.rules[0];
            let next=expert()?item?'Continue your interview':'Teach your first workflow':'Waiting for an approved workflow';
            let copy=expert()?'Use the sample fastener catalog to explain how you review incoming records.':'Your expert can set up the product requirements.';
            let cta=expert()?item?primary('open','Open interview',item.id):primary('lobby','Start interview','','AudioLines'):'';
            if(rule){
                next=rule.status==='Active'?'Process your first catalog':'Review the workflow';
                copy=rule.name+' · '+rule.status;
                cta=rule.status==='Active'&&operator()?btn('New job','newJob',rule.id,'primary'):expert()?btn('Open rule','rule',rule.id,'primary'):'';
            }
            return title('Overview',s.company+' · '+role())+`<div class="intro"><h2>${next}</h2><p>${e(copy)}</p><div class="tools">${cta}${owner()?button('invite','Invite a member'):''}</div></div>
            <div class="split2">${panel('Your workspace',kv('Industry',s.industry)+kv('Priority',member().goal)+kv('Tools',member().tools.join(', ')))}${panel('Team',kv('Members',people().filter(p=>!p.pending).length)+kv('Invitations',people().filter(p=>p.pending).length)+button('people','View people','secondary team-people'))}</div>`;
        }
    }
    function decorate(s) {
        const n=current().page;
        const p=profile();
        if(space().name!==s.company||p.name!==member().name||member().job!==p.jobTitle){
            space().name=s.company;
            member().name=p.name;member().job=p.jobTitle;save();
        }
        $('#org').innerHTML=`<button class="orgswitch" data-ui="switch"><span class="avatar">${initials(s.company)}</span><span><b>${e(s.company)}</b><small>Demo · ${e(role())}</small></span>${icon('ChevronDown',14)}</button>`;
        $('#nav').insertAdjacentHTML('beforeend',`<button data-page="People" class="${n==='People'?'active':''}"><span class="nav-icon">${icon('Users',16)}</span>People</button>`);
        $('#nav [data-page="Results"]').insertAdjacentHTML('afterend',`<button data-page="Data exports" class="${n==='Data exports'?'active':''}"><span class="nav-icon">${icon('Download',16)}</span>Data exports</button>`);
        if(n==='Data exports')LoreactDelivery.mount($('#records'),s.jobs.filter(j=>j.status==='Settled'&&!j.disputes.some(d=>d.status==='Open')).map(j=>({id:j.id,title:j.name,rows:D.exportRows(j.id)})),id=>navigate('Jobs',id));
        if(owner()){
            for(const [key,image] of [['Analytics','ReportBars'],['Support','CircleHelp']]){
                const link=`<button data-page="${key}" class="${n===key?'active':''}"><span class="nav-icon">${icon(image,16)}</span>${key}</button>`;
                if(key==='Analytics')$('#nav [data-page="Overview"]').insertAdjacentHTML('afterend',link);
                else $('#nav').insertAdjacentHTML('beforeend',link);
            }
            if(n==='Analytics')LoreactInsights.mount($('#reports'),{
                snapshot:D.view(),local:true,now:Date.now(),
                open:(type,id)=>type==='job'?navigate('Jobs',id):navigate(({Rules:'Rules & knowledge',Tasks:'My tasks'})[id]||id)
            });
            if(n==='Support')LoreactOperations.mount($('#reports'),demoOperations(space(),s.jobs.length,save));
        }
        for(const b of document.querySelectorAll('.app [data-action],.app [data-page]')) {
            b.hidden=!can(b.dataset.action)||!allowed(b.dataset.page)||b.dataset.action==='go'&&!allowed(b.dataset.id);
        }
        for(const b of document.querySelectorAll('#nav label')){
            if(b.textContent==='Knowledge') b.hidden=!expert();
        }
        const waiting=s.interviews.find(i=>i.assignee===db.user&&!i.ruleId);
        if(n==='Overview'&&s.jobs.length&&waiting) $('.sub').insertAdjacentHTML('afterend',panel('Assigned to you',kv('Workflow',waiting.name)+button('open','Continue interview','secondary',waiting.id)));
        if(n==='Account')$('.page').insertAdjacentHTML('beforeend',panel('Work profile',kv('Organization',s.company)+kv('Access',role())+kv('Department',member().team)+kv('Responsibilities',member().duties.join(', '))+kv('Tools',member().tools.join(', '))+kv('Priority',member().goal)+button('edit','Edit work profile')));
        if(n==='Settings')$('.page').insertAdjacentHTML('beforeend',codePanel()+panel('Organization',kv('Business type',space().business||'Manufacturer')+kv('Team size',space().size||'11–50')+button('people','Manage people')));
        if(n===sections[1]&&current().selected){
            const r=s.rules.find(x=>x.id===current().selected);
            if(r?.status==='Active'&&operator())
                $('.sub')?.insertAdjacentHTML('afterend',`<div class="tools">${btn('Process catalog','newJob',r.id,'primary')}</div>`);
        }
        if(n==='Overview'&&s.jobs.length&&expert())$('.sub')?.insertAdjacentHTML('afterend',`<div class="tools">${primary('lobby','Start interview','','AudioLines')}${button('interviews','All interviews')}</div>`);
        if(n===sections[2]&&!s.rules.length)$('.page').insertAdjacentHTML('beforeend',panel('No tests yet','<p>Create a rule from an interview to generate test cases.</p>'+button('interviews','View interviews')));
        if(n==='Jobs'&&current().selected&&s.jobs.find(j=>j.id===current().selected)?.status==='Needs review'&&!expert())$('.sub')?.insertAdjacentHTML('afterend','<p>A domain expert can resolve outstanding rows.</p>');
        if(!finance()&&n==='Jobs'&&current().tab==='Results')$('.page').insertAdjacentHTML('beforeend','<p>A finance reviewer or administrator handles acceptance.</p>');
        if(n==='Overview'&&s.jobs.length&&!finance())document.querySelector('.metrics .metric:last-child')?.remove();
    }
    let step=0;
    const tour=[
        ['Overview','Start here','Track work in progress and see the next action for your team.'],
        ['People','Your organization','Check who can teach, process and approve results.'],
        [sections[0],'Expert interviews','Start a guided call or continue an existing session.'],
        [sections[1],'Review the rules','Check the transcript and confirm which fields must be present.'],
        [sections[2],'Test before approval','Run scenarios and inspect failures before activation.'],
        ['Jobs','Process a catalog','Choose an active rule and check the maximum cost before submitting.'],
        ['Review inbox','Resolve exceptions','Check source evidence for missing fields and possible duplicates.'],
        ['Results','Deliver the records','Preview verified records. After acceptance, download a CSV.'],
        ['Billing','Review spending','Follow each reservation, charge and refund.'],
        ['Audit log','Trace changes','Inspect the history of local workspace actions.'],
        ['Account','Personal preferences','Edit your profile or appearance. Replay this tour from Getting started.']
    ];
    function tourStep(index) {
        closeStage();
        $('#coach')?.remove();
        const all=tour.filter(([n])=>allowed(n));
        step=index;
        if(step<0||step>=all.length){navigate('Overview');return;}
        const [n,h,t]=all[step];
        navigate(n);
        document.body.insertAdjacentHTML('beforeend',`<div id="coach" role="dialog" aria-label="Product tour"><div class="between"><small>${step+1} of ${all.length}</small>${button('stopTour','Skip tour','plain')}</div><h2>${h}</h2><p>${t}</p><div class="between">${step?button('prevTour','Back','plain'):'<span></span>'}${primary('nextTour',step===all.length-1?'Finish':'Next')}</div></div>`);
        app.inert=true;
        $('#coach .primary').focus({preventScroll:true});
    }
    const guide={start:()=>tourStep(0),event(){},reset(){}};
    const byId=id=>people().find(p=>p.id===id)?.name||'Former member';
    function lobby(preselect='',existing=null) {
        const p=member();
        const opts=people().filter(x=>['Administrator','Expert'].includes(x.role)&&(owner()||x.id===db.user)).map(x=>[x.id,x.name+(x.pending?' · Invited':'')]);
        screen(`<div class="lobby"><div class="between">${logo()}${button('interviews','Back to interviews','plain','','ArrowLeft')}</div>
          <div class="lobbygrid"><div><div class="preview"><span class="live-label">Camera off</span><span class="self">${initials(p.name)}</span><strong>${e(p.name)} · You</strong></div>
          <p class="fine">Simulated meeting · No microphone or camera access. Only text and selected examples are saved.</p></div>
          <form id="prepare"><h1>${existing?'Reassign interview':'Set up your interview'}</h1>
          <p>${e(space().name)} · ${e(p.job)} · ${e(p.tools.join(', '))}</p>
          ${field('topic','Workflow name',input('topic',existing?.name||'Supplier catalog review','text','required maxlength="90"'))}
          ${field('goal','What should a finished record look like?',`<textarea id="goal" maxlength="500" required>${e(existing?.goal||'Validate fastener specifications before importing into '+p.tools[0]+'.')}</textarea>`)}
          ${field('who','Interview with',select('who',opts,preselect||existing?.assignee||db.user))}
          ${owner()&&!existing?button('assign','Invite another expert','plain','','Plus'):''}
          <details class="attach"><summary>Reference catalog · ${e(existing?.fileName||'sample-catalog.csv')}</summary>
          <p>Optionally choose a synthetic CSV. Only the first six rows are kept for the meeting.</p>
          <input type="file" id="reference" aria-label="Reference CSV" accept=".csv,text/csv">
          <a href="sample-catalog.csv" download>Download template</a></details>
          <label class="permission"><input type="checkbox" id="consent"  required>Save this demo transcript and its answers in this browser.</label>
          <button class="primary" id="joincall">Join meeting</button></form></div></div>`);
        const change=()=>$('#joincall').textContent=$('#who').value===db.user?'Join meeting':'Assign interview';
        $('#who').onchange=change;change();
        $('#prepare').onsubmit=async ev=>{
            ev.preventDefault();
            const name=$('#topic').value.trim(),goal=$('#goal').value.trim();
            if(!name||!goal)return notify('Enter a workflow and an objective.');
            const file=$('#reference').files[0];
            let preview=existing?.preview;
            if(file){
                const form=ev.target;
                $('#joincall').disabled=true;
                try {
                    if(file.size>1000000)throw Error('Choose a CSV under 1 MB.');
                    preview=D.csv(await file.text()).slice(0,6).map(({sku,material,pitch,pack})=>({sku:sku.slice(0,70),material:material.slice(0,70),pitch,pack}));
                } catch(error){ notify(error.message);return; }
                finally{form.querySelector('#joincall').disabled=false;}
                if(!form.isConnected)return;
            }
            try {
                const values = {name,goal,preview,fileName:file?.name||existing?.fileName,
                    assignee:$('#who').value,status:$('#who').value===db.user?'In progress':'Assigned'};
                const item = existing ? {...existing,...values} : D.createInterview(values);
                if (existing) D.updateInterview(item);
                if (item.assignee===db.user) meet(item);
                else {closeStage();navigate(sections[0],item.id);}
            } catch (error) { notify(error.message); }
        };
    }


    let call=null,timer,animation,tab='Transcript',paused=false,voice=false,muted=false,share=false,cam=false;
    const minutes=s=>[Math.floor(s/60),s%60].map(n=>String(n).padStart(2,'0')).join(':');
    function prompts(i){
        const p=member(),text=i.answers[0]?.answer||'';
        return [
            ['Source',`${p.name.split(' ')[0]}, you work in ${p.team} at ${space().name}. For “${i.name}”, what does a supplier send you, and where do you put the results?`,`I receive supplier spreadsheets and prepare validated rows for ${p.tools[0]}.`],
            ['Requirements',`${/pdf/i.test(text)?'When reading a PDF':/sheet|excel|csv/i.test(text)?'When checking a spreadsheet row':'For each incoming item'}, which fields must be present?`,'We require material grade, diameter, length, thread pitch, package quantity and package price.'],
            ['Exceptions',/pitch/i.test(i.answers[1]?.answer||'')?'If the thread pitch is missing, can you accept the record?':'If a required value is missing, how should the row be handled?','Hold the row for expert review. Never infer a missing value.'],
            ['Evidence','What evidence would allow you to correct a held row?','A supplier specification or a confirmed correction with a source reference.'],
            ['Duplicates','Two listings share the same material and dimensions. What happens next?','Flag them for comparison. Keep distinct listings or exclude a confirmed duplicate after review.']
        ];
    }
    function required(i) {
        const patterns={material:/material|grade|steel/i,diameter:/diameter|width/i,length:/length/i,pitch:/pitch/i,pack:/quantity|pack size|units per/i,cost:/price|cost/i};
        return D.fields.filter(k=>patterns[k].test(i.answers[1]?.answer||''));
    }
    function thread(i) {
        return i.answers.map((a,j)=>`<div class="turn"><b>Loreact</b> <time>${minutes(a.at||0)}</time><p>${e(a.question)}</p><b>${e(a.speaker||byId(i.assignee))}</b><p>${e(a.answer)}</p></div>`).join('');
    }
    function meet(i) {
        call=i;tab='Transcript';muted=cam=share=paused=voice=false;
        call.seconds=call.seconds||0;
        clearInterval(timer);
        timer=setInterval(()=>{
            if(!paused&&call&&$('#time'))$('#time').textContent=minutes(++call.seconds);
        },1000);
        room();
        audio.play('join');
    }
    function wave(){
        cancelAnimationFrame(animation);
        const canvas=$('#waves');
        if(!canvas)return;
        const ctx=canvas.getContext('2d');
        const draw=t=>{
            const w=canvas.width,h=canvas.height;
            ctx.clearRect(0,0,w,h);
            for(let j=0;j<29;j++){
                ctx.beginPath();
                for(let x=0;x<=w;x+=3){
                    const u=x/w, z=(j-14)/14;
                    const y=h/2+Math.pow(Math.sin(u*Math.PI),2)*(Math.sin(u*11-t/1200+z*2)*.23+Math.sin(u*18+t/900+z)*.085+z*.085)*h;
                    ctx.lineTo(x,y);
                }
                ctx.strokeStyle=`rgba(245,${155+j*2},${56+j*3},${.22+j*.013})`;
                ctx.lineWidth=1.6;ctx.stroke();
            }
            if(!paused&&!matchMedia('(prefers-reduced-motion: reduce)').matches)animation=requestAnimationFrame(draw);
        };
        draw(2000);
    }
    function speak(){
        window.speechSynthesis?.cancel();
        if(voice&&!paused&&call&&call.answers.length<5){
            const utter=new SpeechSynthesisUtterance(prompts(call)[call.answers.length][1]);
            utter.lang='en-US';
            utter.onerror=ev=>{if(!['canceled','interrupted'].includes(ev.error))notify('Voice unavailable. Read the question in the transcript.');};
            speechSynthesis.speak(utter);
        }
    }
    function room() {
        const i=call,j=i.answers.length,q=prompts(i),done=j===q.length;
        const ctl=(act,label,img,on=false)=>`<button type="button" title="${label}" aria-label="${label}" data-ui="${act}" class="control ${on?'on':''}">${icon(img,20)}<span>${label}</span></button>`;
        const catalog=`<div class="shared"><b>${e(i.fileName||'sample-catalog.csv')}</b>${table(['SKU','Grade','Pitch','Pack'],(i.preview||D.sample()).map(r=>[e(r.sku),e(r.material),r.pitch??'Missing',r.pack]))}</div>`;
        screen(`<div class="meeting">
          <div class="meethead"><img src="assets/symbol-light.png" width="27" alt="Loreact"><h1>${e(i.name)}</h1><span class="status">${paused?'Paused':'Simulation'}</span><time id="time">${minutes(i.seconds)}</time></div>
          <div class="roomgrid"><div class="floor">
            <div class="speaker"><span class="live-label">${icon('AudioLines')} Loreact · Interviewer</span>
            ${share?catalog:`<canvas id="waves" width="1200" height="440" aria-hidden="true"></canvas>`}
            <div class="selftile">${cam?'<div class="mockcam">'+icon('UserRound',52)+'</div>':`<span class="self">${initials(member().name)}</span>`}<small>${icon(muted?'MicOff':'Mic',13)} You${cam?' · Simulated':''}</small></div>
            <div class="floorstate">${paused?'Interview paused':done?'Ready for review':share?'Sharing catalog':q[j][0]+' · '+(j+1)+' of 5'}</div></div>
            <div class="controls">
              ${ctl('mute',muted?'Unmute':'Mute',muted?'MicOff':'Mic',muted)}
              ${ctl('camera',cam?'Camera off':'Camera','Video'+(cam?'':'Off'),cam)}
              ${ctl('share',share?'Stop sharing':'Share catalog',share?'MonitorOff':'MonitorUp',share)}
              ${ctl('voice',voice?'Stop reading':'Read aloud',voice?'Volume2':'VolumeX',voice)}
              ${ctl('pause',paused?'Resume':'Pause',paused?'Play':'Pause')}
              ${ctl('leaveCall','Leave','PhoneOff')}
            </div></div>
          <div class="notes"><div class="switchtabs">${['Transcript','Knowledge'].map(t=>button('tab',t,t===tab?'picked':'',t)).join('')}</div>
          <div class="scrollnotes">${tab==='Transcript'?thread(i):q.map(([topic],n)=>`<div class="turn"><b>${n<j?'✓ ':''}${topic}</b><p>${e(i.answers[n]?.answer||'Awaiting answer')}</p></div>`).join('')}
          ${tab==='Transcript'?`<div class="turn now" aria-live="polite"><b>Loreact</b><p>${done?'We’ve covered all five topics. Check your answers before creating a rule.':e(q[j][1])}</p></div>`:''}</div>
          <div class="composer">${paused?primary('pause','Resume interview'):done?primary('finish','End & review interview'):tab==='Knowledge'?button('tab','Return to transcript','secondary','Transcript'):
          `<form id="respond"><textarea id="reply" rows="3" maxlength="1500" required placeholder="Type your reply…" aria-label="Your reply">${e(i.partial||'')}</textarea>
          <div class="between">${button('example','Use sample answer','plain')}<button class="primary" aria-label="Send answer">Send ${icon('Send',15)}</button></div></form>`}</div></div></div></div>`);
        const sc=$('.scrollnotes');
        if(tab==='Transcript')sc.scrollTop=sc.scrollHeight;
        if($('#respond')){
            $('#reply').oninput=ev=>i.partial=ev.target.value;
            $('#respond').onsubmit=ev=>{
                ev.preventDefault();
                const a=$('#reply').value.trim();
                if(!a)return notify('Enter an answer first.');
                const next = structuredClone(i);
                next.answers.push({question:q[j][1],answer:a,at:i.seconds,speaker:member().name});
                next.partial='';
                next.status=next.answers.length===5?'Ready for review':'In progress';
                try { D.updateInterview(next); }
                catch (error) { return notify(error.message); }
                call=next;
                room();
                speak();
            };
        }
        wave();
    }
    function exitCall(){
        $('#toast')?.classList.remove('show');
        const id=call.id;
        D.updateInterview(call);
        window.speechSynthesis?.cancel();clearInterval(timer);cancelAnimationFrame(animation);
        audio.play('leave');
        call=null;closeStage();navigate(sections[0],id);
    }
    function detail(i) {
        const linked=D.view().rules.find(r=>r.id===i.ruleId);
        const ready=i.answers.length===5;
        const canEdit=owner()||db.user===i.assignee;
        const info=kv('Expert',byId(i.assignee))+kv('Reference',i.fileName||'sample-catalog.csv')+kv('Topics',i.answers.length+' / 5')+kv('Duration',minutes(i.seconds||0));
        let next=linked?kv('Rule status',linked.status)+'<div class="kr-actions">'+btn('Open rule','rule',linked.id,'primary')+'</div>':
          !ready?`<p>${i.assignee===db.user?'Continue from the last saved answer.':'Waiting for '+e(byId(i.assignee))+' to join.'}</p>
          ${i.assignee===db.user?primary('resume','Join meeting',i.id):button('people','View team')}
          ${owner()?button('reassign','Reassign','secondary',i.id):''}`:
          '<p>Waiting for the assigned expert to review.</p>';
        const reviewing=ready&&!linked&&canEdit;
        return btn('← Interviews','go',sections[0])+title(i.name,i.goal,tag(i.status))+
        (reviewing?knowledge.review(i,required(i),minutes,byId(i.assignee)):'')+
        `<div class="split2"><div>${panel('Interview summary',info+button('transcript','Download transcript','secondary',i.id,'Download'))}
        ${reviewing?'':panel(linked?'Linked rule':ready?'Verify requirements':'Interview progress',next)}</div><div>${panel('Transcript',i.answers.length?i.answers.map((a,n)=>`<div class="turn"><b>${e(a.question)}</b><p>${e(a.answer)}</p>${a.original?`<details><summary>Original answer</summary><p>${e(a.original)}</p></details>`:''}${!linked&&canEdit?button('correct','Correct answer','plain',String(n),'Pencil'):''}</div>`).join(''):'<p>No answers yet.</p>')}</div></div>`;
    }
    document.addEventListener('click', async event => {
        const target = event.target.closest('[data-review]');
        if (!target || !expert()) return;
        const item = D.view().interviews.find(x => x.id === current().selected);
        if (!item || (!owner() && item.assignee !== db.user) || item.ruleId) return;
        const section = $('#kr-review');
        if (!section || section.getAttribute('aria-busy') === 'true') return;
        section.setAttribute('aria-busy', 'true');
        section.inert = true;
        try {
            await knowledge.decide(item, required(item), target.dataset.review);
        } catch (error) {
            section.inert = false;
            section.removeAttribute('aria-busy');
            const alert = section.querySelector('.kr-error');
            alert.textContent = error.message;
            alert.scrollIntoView({ block: 'nearest' });
            target.focus({preventScroll:true});
        }
    });

    document.addEventListener('click',event=>{
        if($('#sidebar.open')&&event.target.closest('main')&&!event.target.closest('#menu')){
            $('#sidebar').classList.remove('open');
            $('#menu').setAttribute('aria-expanded','false');
            event.stopImmediatePropagation();
        }
    },true);
    function boot(){
        if(!validProgress()){db.form=null;db.active=db.user='';save();}
        if(db.form) {window.profileId=db.user; if(space())D.switchOrg(db.active);wizard();}
        else if(member())enter(space(),member());
        else start();
    }
    function leave(){
        identity.logout();location.replace('login.html');
    }
    document.addEventListener('keydown',ev=>{
        if(ev.key==='Escape'&&$('#coach'))tourStep(-1);
        if($('#coach')&&ev.ctrlKey)ev.stopImmediatePropagation();
    },true);
    window.addEventListener('loreact:locked',()=>{
        clearInterval(timer);
        cancelAnimationFrame(animation);
    });
    window.addEventListener('pagehide',()=>{
        if (call && system.check()) {
            try { D.updateInterview(call); } catch { /* No overwrite on stale or failed saves. */ }
        }
    });
    document.addEventListener('click',async ev=>{
        const b=ev.target.closest('[data-ui]');
        if(!b)return;
        const a=b.dataset.ui,id=b.dataset.key;
        const get=()=>D.view().interviews.find(x=>x.id===(id||current().selected));
        const person=()=>db.spaces.find(o=>o.people.some(x=>x.id===id));
        try{
            switch(a){
                case 'appearance':
                    theme();
                    $('.authmark').src=document.documentElement.classList.contains('dark')?'assets/symbol-light.png':'assets/symbol.png';
                    $('.setup-top button').innerHTML=icon(document.documentElement.classList.contains('dark')?'Sun':'Moon');
                    break;
                case 'start':start();break;
                case 'create':db.active=db.user='';begin();break;
                case 'join':join();break;
                case 'signout':leave();break;
                case 'pauseJoin':
                    if(owner()){
                        space().joiningPaused=!space().joiningPaused;
                        save();
                        render();
                        notify(space().joiningPaused?'Joining paused':'Joining resumed');
                    }
                    break;
                case 'replaceCode':
                    if(owner())show('Replace organization code?',
                        '<p>The previous code will stop working and all pending invitations will be revoked.</p>',()=>{
                            if(people().some(p=>p.pending&&assigned(p.id)))throw Error('Reassign pending interviews first.');
                            space().code=uniqueCode();
                            space().people=people().filter(p=>!p.pending);
                            save();
                            render();
                            notify('Organization code replaced');
                        });
                    break;
                case 'copy':
                    try{await navigator.clipboard.writeText(space().code);notify('Organization code copied');}
                    catch {show('Organization code',field('copyCode','Select and copy',input('copyCode',space().code,'text','readonly')));$('#copyCode').select();}
                    break;
                case 'renew':if(owner()){
                    const invited=people().find(x=>x.id===id&&x.pending);
                    if(invited){invited.expires=Date.now()+604800000;save();render();notify('Invitation extended for seven days');}
                }break;
                case 'switch':switcher();break;
                case 'accept':case 'enter':enter(person(),person().people.find(p=>p.id===id));break;
                case 'back':
                    if(db.form.step){db.form.step--;wizard();}
                    else if(db.form.edit){db.form=null;save();closeStage();navigate('Account');}
                    else start();
                    break;
                case 'edit':begin(member(),true);break;
                case 'home':closeStage();navigate('Overview');break;
                case 'people':navigate('People');break;
                case 'invite':case 'assign':if(owner())invite(a==='assign');break;
                case 'manage':manage(id);break;
                case 'remove':if(owner())remove(id);break;
                case 'tour':tourStep(0);break;
                case 'nextTour':tourStep(step+1);break;
                case 'prevTour':tourStep(step-1);break;
                case 'stopTour':tourStep(-1);break;
                case 'lobby':lobby();break;
                case 'interviews':closeStage();navigate(sections[0]);break;
                case 'open':navigate(sections[0],id);break;
                case 'resume':{
                    const item=get();
                    if(item.status==='Assigned'){
                        show('Join assigned interview?', '<p>Save answers and the simulated transcript in this browser.</p>',()=>{
                            item.status='In progress';
                            D.updateInterview(item);
                            meet(item);
                        });
                    }else meet(item);
                    break;
                }
                case 'reassign':lobby('',get());break;
                case 'tab':tab=id;room();break;
                case 'pause':paused=!paused;room();speak();break;
                case 'voice':
                    if(!window.speechSynthesis)return notify('This browser has no speech playback.');
                    voice=!voice;room();speak();break;
                case 'camera':cam=!cam;room();break;
                case 'mute':muted=!muted;room();notify(muted?'Simulated microphone muted. Text stays available.':'Simulated microphone on. Use text to reply.');break;
                case 'share':share=!share;room();break;
                case 'example':
                    $('#reply').value=call.partial=prompts(call)[call.answers.length][2];
                    $('#reply').focus();break;
                case 'leaveCall':case 'finish':exitCall();break;
                case 'transcript':
                    download(id+'.txt',get().answers.map(a=>'Loreact: '+a.question+'\n'+a.speaker+': '+a.answer).join('\n\n'),'text/plain');break;
                case 'correct':{
                    const i=D.view().interviews.find(x=>x.id===current().selected);
                    if (!i || i.ruleId || (!owner() && i.assignee !== db.user)) break;
                    const answer=i.answers[Number(id)];
                    show('Correct answer','<p>A corrected decision needs confirmation again. Your review notes will be kept.</p>'+field('revision',e(answer.question),`<textarea id="revision" rows="6" maxlength="1500" required>${e(answer.answer)}</textarea>`),()=>{
                        const updated=$('#revision').value.trim();
                        if(!updated)throw Error('Enter a correction.');
                        if (answer.answer === updated) return;
                        const review = $('#kr-review') ? knowledge.collect(i,required(i)) : null;
                        return D.correctAnswer(i.id, i.reviewVersion || 0, Number(id), updated, review);
                    });break;
                }
            }
        }catch(error){notify(error.message);}
    });
    const workContext = () => ({ org:db.active, user:db.user, people:people() });
    return {changed,workContext,icon,ready:()=>!!member()?.ready,boot,guide,action,allowed,page,decorate,noRule,validCompany,leave};
}

