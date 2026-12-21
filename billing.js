'use strict';

function billingRecords(s) {
    const jobs = new Map(s.jobs.map(j=>[j.id,j]));
    return s.ledger.map((entry,i)=>{
        const job = jobs.get(entry.job);
        const serial = String(s.ledger.length-i).padStart(5,'0');
        const kind = entry.type==='Settlement'?'Invoice':entry.type==='Demo refund'?'Credit note':
            entry.paymentId?'Receipt':'Credit';
        const prefix = {Invoice:'INV','Credit note':'CN',Receipt:'RCT',Credit:'CR'}[kind];
        const ref = prefix+'-'+entry.at.slice(0,4)+'-'+serial;
        return {...entry,ref,kind,id:entry.id || ref,jobInfo:job};
    });
}

function paymentStatus(p) {
    return p.status==='Pending' && Date.parse(p.expires)<=Date.now()?'Expired':p.status;
}

function createBilling({D,remote,navigate,render,notify,show,field,input,select,title,kv,rp,esc:e,
    download,authorized,current}) {
    const $ = q=>document.querySelector(q);
    const tabs = ['Activity','Invoices','Payments','Reservations'];
    const date = at=>new Date(at).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
    const time = at=>new Date(at).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});
    const btn = (op,label,id='',cls='secondary') =>
        `<button type="button" class="${cls}" data-bill="${op}" data-ref="${e(id)}">${e(label)}</button>`;
    const empty = (label,copy)=>`<div class="bl-empty"><h2>${label}</h2><p>${copy}</p></div>`;
    const amount = n=>`<strong class="bl-money">${rp(n)}</strong>`;
    let expiryTimer;
    const pending = s=>s.payments?.find(p=>paymentStatus(p)==='Pending');
    const line = (op,id,name,meta,badge,value,credit=false)=>{
        const tag = op?'button':'div';
        return `<${tag} class="bl-line" ${op?`type="button" data-bill="${op}" data-ref="${e(id)}"`:''}>
            <span class="bl-copy"><b>${e(name)}</b><small>${e(meta)}</small></span>
            <span class="bl-state">${e(badge)}</span>
            <strong class="bl-value ${credit?'bl-plus':''}">${e(value)}</strong>
            <span aria-hidden="true">${op?'›':''}</span></${tag}>`;
    };
    function invoiceLink(jobId) {
        return authorized()?btn('invoice','View invoice',jobId):'';
    }
    function confirmSettlement(job,done) {
        if (!authorized()) return;
        const count = job.counts.verified;
        if (!count) return notify('Resolve at least one record before acceptance.');
        if (job.disputes.some(d=>d.status==='Open')) return notify('Resolve the open dispute before acceptance.');
        const charge = count*job.price;
        show('Accept verified results?',`<p>${e(job.name)}</p><div class="bl-summary">
            ${kv(count+' accepted × '+rp(job.price),rp(charge))}
            ${kv('Records without a fee',job.counts.total-count)}
            ${kv('Unused credits released',rp(job.reserved-charge))}
            ${kv('Available after acceptance',rp(D.view().available+job.reserved-charge))}</div>
            <p>Accepting uses demo credits, unlocks the results and issues an invoice.</p>`,async()=>{
                await D.settle(job.id);
                done();
                notify('Results unlocked · Invoice issued');
            });
        $('#modalForm button[type=submit]').textContent='Accept for '+rp(charge);
    }
    function editProfile(s) {
        const c = s.billingDetails || {name:s.company};
        show('Billing details',`<p>Changes apply to future documents. Use sample information only.</p>`+
            field('bl-name','Bill to',input('bl-name',c.name,'text','required maxlength="100"'))+
            field('bl-email','Billing email (optional)',input('bl-email',c.email||'','email','maxlength="160"'),'No email is sent in the preview.')+
            field('bl-address','Address (optional)',`<textarea id="bl-address" rows="3" maxlength="240">${e(c.address)}</textarea>`),
            ()=>D.setBillingDetails({name:$('#bl-name').value,email:$('#bl-email').value,address:$('#bl-address').value}));
        $('#modalForm button[type=submit]').textContent='Save details';
    }
    function checkout(suggested=100000,after,existing) {
        if (remote || !authorized() || $('.bl-checkout')) return;
        const layer = document.createElement('dialog');
        layer.className='bl-checkout';
        layer.setAttribute('aria-labelledby','bl-title');
        document.body.append(layer);
        const find = q=>layer.querySelector(q);
        let id = existing || pending(D.view())?.id, timer, method='QRIS';
        const get = ()=>D.view().payments?.find(p=>p.id===id);
        const close = ()=>{
            clearTimeout(timer);
            layer.close();
            layer.remove();
            if (after) after();
            render();
        };
        layer.oncancel = event=>{event.preventDefault();close();};
        layer.addEventListener('close',()=>clearTimeout(timer));
        function draw() {
            clearTimeout(timer);
            const p = get();
            let body,heading,actions;
            if (!p) {
                heading='Add credits';
                const n = Math.min(10000000,Math.max(1000,suggested));
                body = `<p>Simulated payment. No money will move.</p>
                    ${field('bl-amount','Amount (IDR)',input('bl-amount',n,'number','min="1000" max="10000000" step="1" inputmode="numeric" required'),'Rp1.000 to Rp10.000.000 per payment')}
                    ${field('bl-method','Payment method',select('bl-method',[['QRIS','QRIS'],['Bank transfer','Bank transfer']],method))}
                    <div class="kv"><span>Available after payment</span><strong id="bl-projected">${rp(D.view().available+n)}</strong></div>`;
                actions=btn('close','Cancel')+'<button type="submit" class="primary">Review payment</button>';
            } else {
                const state=paymentStatus(p);
                const open=state==='Pending', paid=state==='Paid';
                heading=open?'Review payment':paid?'Credits added':'Payment '+state.toLowerCase();
                const copy=open?'This checkout simulates a provider response. No bank or wallet details are needed.':
                    paid?'Your demo balance has been updated. A receipt is available in Payments.':'No credits were added. You can start a new payment.';
                body=`<p>${copy}</p><div class="bl-summary">
                    ${kv('Payment ID',p.id)}${kv('Payment method',p.method)}${kv('Amount',rp(p.amount))}
                    ${open?kv('Expires',date(p.expires)+' · '+time(p.expires)):kv('Available now',rp(D.view().available))}</div>`;
                actions=open?btn('later','Finish later')+btn('Paid','Simulate payment','','primary'):
                    btn('close',after?'Return to import':'Done','',paid?'primary':'secondary')+
                    (paid?'':btn('again','Try again','','primary'));
                if (open) {
                    body+=`<div class="bl-links">${btn('Cancelled','Cancel payment','','linkbtn')}${btn('Failed','Simulate failure','','linkbtn')}</div>`;
                    timer=setTimeout(()=>{if(layer.open)draw();},Math.max(1,Date.parse(p.expires)-Date.now()+10));
                }
            }
            layer.innerHTML=`<h2 tabindex="-1" id="bl-title">${heading}</h2><form>${body}
                <p class="modal-error" role="alert"></p><div class="bl-actions">${actions}</div></form>`;
            if (!layer.open) layer.showModal();
            layer.scrollTop=0;
            find('h2').focus();
            if (!p) find('#bl-amount').oninput=event=>{
                const el=event.target;
                find('#bl-projected').textContent=el.validity.valid?rp(D.view().available+Number(el.value)):'—';
            };
        }
        layer.onsubmit=event=>{
            event.preventDefault();
            if (id || !authorized()) return;
            try {
                id=D.startPayment(Number(find('#bl-amount').value),find('#bl-method').value);
                draw();
            } catch (error) { find('[role=alert]').textContent=error.message; }
        };
        layer.onclick=event=>{
            const op=event.target.closest('[data-bill]')?.dataset.bill;
            if (!op || !authorized() || !layer.open) return;
            try {
                if (['close','later'].includes(op)) return close();
                if (op==='again') {
                    suggested=get().amount;
                    method=get().method;
                    id=pending(D.view())?.id;
                } else D.finishPayment(id,op);
                draw();
            } catch (error) { find('[role=alert]').textContent=error.message; }
        };
        draw();
    }
    function list(s,tab,records) {
        if (tab==='Reservations') {
            return s.jobs.filter(j=>j.reserved).map(j=>line('job',j.id,j.name,
                j.counts.total+' records × '+rp(j.price),j.status,rp(j.reserved))).join('') ||
                empty('No active reservations','Credits held for unfinished jobs will appear here.');
        }
        if (tab==='Payments') {
            return (s.payments||[]).map(p=>{
                const receipt=records.find(r=>r.paymentId===p.id);
                return line(receipt?'document':'payment',receipt?.id||p.id,p.method,
                    date(p.created)+' · '+p.id,paymentStatus(p),rp(p.amount));
            }).join('') || empty('No payments yet','Add credits to see your payments and receipts here.');
        }
        const docs=tab==='Invoices';
        return records.filter(r=>!docs || r.job).map(r=>{
            const name=r.kind==='Credit'?'Demo credits':r.kind==='Receipt'?'Top-up · '+r.method:r.jobInfo?.name;
            const label=docs ? r.kind+' '+r.ref : name;
            const meta=date(r.at)+(docs?' · '+name:r.kind==='Credit'?'':' · '+r.ref);
            const status=docs ? (r.kind==='Credit note'?'Credited':refundLabel(r)) :
                ({Invoice:'Settlement','Credit note':'Refund',Receipt:'Payment',Credit:'Credit'})[r.kind];
            return line(r.kind==='Credit'?'':'document',r.id,label,meta,status,
                (docs?'':r.amount>0?'+':'−')+rp(Math.abs(r.amount)),!docs && r.amount>0);
        }).join('') || empty('No invoices yet','Accept verified results to generate your first invoice.');
    }
    function refundLabel(r) {
        const n=r.jobInfo?.refunded||0;
        return !n?'Paid':n===Math.abs(r.amount)?'Refunded':'Partially refunded';
    }
    function details(record,records) {
        const r=record, j=r.jobInfo, c=r.customer;
        const invoice=r.kind==='Invoice';
        const original=records.find(x=>x.job===r.job && x.kind==='Invoice');
        const related=records.filter(x=>x.job===r.job && x.kind==='Credit note');
        const fields=[
            ['Issued',date(r.at)+' · '+time(r.at)],
            ['Bill to',c.name],['Email',c.email],['Address',c.address],
            ['Job',j?.name],['Job ID',r.job],['Payment',r.paymentId],['Method',r.method],
            ['Original invoice',!invoice && original?.ref],
            ['Accepted records',invoice && (j.settled/j.price)+' × '+rp(j.price)],
            ['Unbilled records',invoice && String(j.counts.total-j.settled/j.price)],
            ['Paid with',invoice && 'Workspace credits']
        ].filter(([,v])=>v);
        const total=[invoice?'Invoice total':j?'Credits returned':'Payment total',rp(Math.abs(r.amount))];
        return {fields,total,related,original,status:invoice?refundLabel(r):j?'Credited':'Paid'};
    }
    function documentPage(r,records,tab) {
        const {fields,total,related,original,status}=details(r,records);
        let more='';
        if (r.kind==='Invoice' && related.length) {
            more=`<section class="bl-adjust"><h2>Credit notes</h2>
                ${related.map(item=>line('document',item.id,item.ref,date(item.at),'Credited',rp(item.amount))).join('')}
                ${kv('Net charge',rp(-r.amount-r.jobInfo.refunded))}</section>`;
        }
        return `<div class="bl-document"><div class="bl-actions">${btn('tab','← '+tab,tab)}${btn('pdf','Download PDF',r.id,'primary')}</div>
            <section class="panel boxpad"><div class="bl-head"><h1>${r.kind}</h1><span class="tag good">${status}</span></div>
            <p>${e(r.ref)} · Loreact</p>${fields.map(f=>kv(...f)).join('')}
            <div class="bl-total">${kv(...total)}</div>
            <p>Demo document · No real payment or tax invoice.</p></section>
            ${more}<div class="bl-actions">
            ${r.job?btn('results','View results',r.job):''}
            ${r.kind==='Credit note' && original?btn('document','View original invoice',original.id):''}</div></div>`;
    }
    function page(s,id,tab) {
        if (!authorized() || remote) return '';
        if (!tabs.includes(tab)) tab='Activity';
        const records=billingRecords(s);
        if (id) {
            const row=records.find(x=>x.id===id && x.kind!=='Credit');
            return row?documentPage(row,records,tab):empty('Document unavailable','Return to Billing and select an existing document.')+btn('tab','Back to billing','Activity');
        }
        const hold=pending(s);
        clearTimeout(expiryTimer);
        if (hold) {
            expiryTimer=setTimeout(()=>{
                if (current().page==='Billing' && !current().selected && !window.LoreactSystem.locked) render();
            },Math.max(1,Date.parse(hold.expires)-Date.now()+10));
        }
        const net=s.jobs.reduce((sum,j)=>sum+j.settled-(j.refunded||0),0);
        return `<div class="bl-page">${title('Billing',s.company+' · Simulated IDR credits. No real money is transferred.',
            btn('details','Billing details')+btn('add',hold?'Resume payment':'Add credits','','primary'))}
            <section class="panel bl-balances">
              ${[['Available',s.available],['Reserved',s.reserved],['Net spend',net]].map(([label,n])=>
                `<div><span>${label}</span>${amount(n)}</div>`).join('')}
            </section>
            <div class="bl-tools"><span>Total balance · ${rp(s.credits)}</span>${btn('csv','Export activity','','linkbtn')}</div>
            ${hold?`<div class="bl-hold">Pending ${hold.method} payment · ${rp(hold.amount)} · Expires ${time(hold.expires)}</div>`:''}
            <div class="bl-tabs">${tabs.map(t=>`<button type="button" data-bill="tab" data-ref="${t}" aria-pressed="${tab===t}">${t}</button>`).join('')}</div>
            <section class="panel" aria-label="${tab}">${list(s,tab,records)}</section></div>`;
    }
    document.addEventListener('click',event=>{
        const el=event.target.closest('[data-bill]');
        if (!el || el.closest('.bl-checkout') || !authorized()) return;
        const {bill:op,ref:id}=el.dataset;
        const s=D.view(), records=billingRecords(s);
        const tab=tabs.includes(current().tab)?current().tab:'Activity';
        try {
            if (op==='add') checkout();
            if (op==='payment') checkout(undefined,null,id);
            if (op==='details') editProfile(s);
            if (op==='tab') navigate('Billing','',id);
            if (op==='job') navigate('Jobs',id);
            if (op==='results') navigate('Jobs',id,'Results');
            if (op==='document') navigate('Billing',id,tab);
            if (op==='invoice') navigate('Billing',records.find(x=>x.job===id && x.kind==='Invoice')?.id,'Invoices');
            if (op==='pdf') {
                const r=records.find(x=>x.id===id);
                const {fields,total}=details(r,records);
                download(r.ref+'.pdf',billingPdf(r,fields,total),'application/pdf');
            }
            if (op==='csv') {
                const rows=records.map(r=>[r.at,r.ref,r.type,r.job,r.paymentId,r.amount].join(','));
                download('loreact-activity.csv',['Timestamp,Reference,Type,Job,Payment,Amount (IDR)',...rows].join('\r\n'),'text/csv');
            }
        } catch (error) {notify(error.message);}
    });
    return {page,checkout,invoiceLink,confirmSettlement};
}

// Render the local receipt as an A4 image so names in any installed script survive export.
function billingPdf(record,fields,total) {
    const canvas=document.createElement('canvas');
    canvas.width=1488;
    canvas.height=2105;
    const ctx=canvas.getContext('2d');
    ctx.fillStyle='#fff';
    ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.scale(2.5,2.5);
    function write(text,x,y,size=11,bold=false,right=false,muted=false) {
        ctx.fillStyle=muted?'#61615d':'#242422';
        ctx.font=(bold?'600 ':'400 ')+size+'px Arial, sans-serif';
        ctx.textAlign=right?'right':'left';
        ctx.fillText(text,x,y);
    }
    function rule(y) {
        ctx.fillStyle='#deded9';
        ctx.fillRect(44,y,507,0.65);
    }
    write('Loreact',44,63,22,true);
    write('DEMO  /  IDR',551,62,10,true,true,true);
    rule(84);
    write(record.kind,44,132,26,true);
    write(record.ref,551,132,13,true,true);
    let y=173;
    for (const [label,value] of fields) {
        write(label,44,y,11,false,false,true);
        ctx.font='400 11px Arial, sans-serif';
        let line='';
        for (const ch of String(value).replace(/\s+/g,' ')) {
            if (ctx.measureText(line+ch).width>337) {
                write(line,551,y,11,false,true);
                line='';
                y+=15;
            }
            line+=ch;
        }
        write(line,551,y,11,false,true);
        rule(y+12);
        y+=33;
    }
    write(total[0],44,y+10,14,true);
    write(total[1],551,y+10,16,true,true);
    rule(764);
    write('Simulated transaction · No real payment or tax invoice.',44,789,10,false,false,true);

    const data=atob(canvas.toDataURL('image/jpeg',0.96).split(',')[1]);
    const image=Uint8Array.from(data,ch=>ch.charCodeAt(0));
    const stream='q 595 0 0 842 0 0 cm /A Do Q\n';
    const pieces=[], offsets=[0];
    let length=0;
    function append(chunk) { pieces.push(chunk); length+=chunk.length; }
    function object(id,body) {
        offsets.push(length);
        append(id+' 0 obj\n'+body+'\n');
    }
    append('%PDF-1.4\n');
    object(1,'<< /Type /Catalog /Pages 2 0 R >>\nendobj');
    object(2,'<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj');
    object(3,'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /A 4 0 R >> >> /Contents 5 0 R >>\nendobj');
    object(4,'<< /Type /XObject /Subtype /Image /Width 1488 /Height 2105 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+image.length+' >>\nstream');
    append(image);
    append('\nendstream\nendobj\n');
    object(5,'<< /Length '+stream.length+' >>\nstream\n'+stream+'endstream\nendobj');
    const xref=length;
    append('xref\n0 6\n0000000000 65535 f \n');
    for (const offset of offsets.slice(1)) append(String(offset).padStart(10,'0')+' 00000 n \n');
    append('trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+xref+'\n%%EOF');
    return new Blob(pieces,{type:'application/pdf'});
}
if (typeof module!=='undefined') module.exports={billingRecords,paymentStatus,billingPdf};
