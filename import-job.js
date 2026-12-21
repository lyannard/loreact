'use strict';
/* One transient dialog per import. Closing it releases the file and preview. */
function openCatalogImport({ D, active, preferred, esc: e, rp, remote, done, topUp }) {
    const docs = window.LoreactDocuments;
    const dialog = document.createElement('dialog');
    dialog.className = 'catalog';
    dialog.setAttribute('aria-labelledby','catalog-title');
    document.body.append(dialog);
    const $ = selector => dialog.querySelector(selector);
    const money = n => e(rp(n));
    const option = (value, label, chosen) =>
        `<option value="${e(value)}" ${value === chosen ? 'selected' : ''}>${e(label)}</option>`;
    const action = (id, label, style = 'secondary') =>
        `<button type="button" class="${style}" data-import="${id}">${label}</button>`;
    const steps = ['Document','Map columns','Review'];
    let rule = active.find(x => x.id === preferred) || active[0];
    let step = 0, selection = 0, sheets = [], mapping = {}, file, sample = false;
    let name = '', supplier = '', price = 1250, quote, batch, busy = false, committing = false;
    let generation = 0;
    const sheet = () => sheets[selection];
    const required = k => ['sku', 'name', ...rule.required].includes(k);
    const fileName = () => sample ? 'sample-catalog.csv' : file?.name;
    const close = () => {
        if (committing) return;
        generation++;
        dialog.close();
        dialog.remove();
    };
    const requestClose = () => {
        if (committing) return;
        if (!busy && (sheet() || name.trim() || supplier.trim())) {
            window.LoreactSystem.discard(close,true);
        } else close();
    };
    dialog.oncancel = event => { event.preventDefault(); requestClose(); };
    const reset = () => {
        file = null; sheets = []; selection = 0; mapping = {}; sample = false;
        quote = batch = null;
    };
    const symbol = '<svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V3m-5 5 5-5 5 5M3 15v4a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-4"/></svg>';

    function table(headers, rows, label) {
        return `<div class="imp-table ${label.includes('issues') ? 'imp-issues' : ''}" tabindex="0" role="region" aria-label="${e(label)}">
            <table><thead><tr>${headers.map(h=>`<th scope="col">${e(h)}</th>`).join('')}</tr></thead>
            <tbody>${rows.map(values=>`<tr>${values.map(v=>`<td>${e(v || '—')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }

    function source() {
        const s = sheet();
        return `<p class="imp-hint">${remote ? 'Choose a supplier catalog to check before uploading.' : 'Local preview · Use synthetic files only. Nothing is uploaded.'}</p>
            <input id="imp-file" type="file" accept=".csv,.xlsx,.pdf" hidden>
            ${s ? `<div class="imp-line imp-file"><div><strong>${e(fileName())}</strong>
                <small>${s.kind} · ${s.records.length} records · ${s.headers.length} columns</small></div>
                ${action('remove','Remove')}</div>
                ${sheets.length > 1 ? `<label>Worksheet<select id="imp-sheet">${sheets.map((x,i)=>option(i,x.name,selection)).join('')}</select></label>` : ''}
                <details open><summary>Source preview · First ${Math.min(3,s.records.length)} rows</summary>
                ${table(s.headers,s.records.slice(0,3).map(r=>r.values),'Source columns')}</details>` :
                `<button type="button" class="imp-drop" data-import="browse">${symbol}
                 <strong>Choose a file <span class="imp-desktop">or drop it here</span></strong>
                 <span>CSV up to 1 MB · XLSX or text PDF up to 10 MB</span>
                 <span>One table, up to 200 rows</span></button>
                 <div class="imp-line imp-links">${action('sample','Use sample catalog','linkbtn')}
                 <a href="sample-catalog.csv" download>Download CSV template</a></div>`}
            <div class="imp-pair"><label>Job name<input id="imp-name" value="${e(name)}" required maxlength="100" placeholder="Fastener catalog"></label>
            <label>Supplier<input id="imp-supplier" value="${e(supplier)}" required maxlength="100" placeholder="Supplier name"></label></div>
            <label>Approved rule<select id="imp-rule">${active.map(r=>option(r.id,r.name+' · v'+r.version,rule.id)).join('')}</select></label>
            <small>Use one header row, plain values, millimeters and IDR. Scans and Excel formulas aren’t supported.</small>`;
    }

    function columnView() {
        const s = sheet();
        return `<p class="imp-hint">Check each suggestion against the source. Use each column once.</p>
            <div class="imp-line imp-stats"><strong id="imp-count"></strong>${action('reset','Reset suggestions','linkbtn')}</div>
            <div class="imp-map-head"><span>Loreact field</span><span>Source column</span><span>First value</span></div>
            ${docs.fields.map(k=>`<div class="imp-map">
                <label for="col-${k}">${e(docs.labels[k])}<small>${required(k) ? 'Required' : 'Optional'}</small></label>
                <select id="col-${k}" data-col="${k}">${option('',required(k)?'Choose column':'Skip field',mapping[k])}
                ${s.headers.map(h=>option(h,h,mapping[k])).join('')}</select>
                <span class="imp-example"></span></div>`).join('')}
            <small id="imp-unused"></small>`;
    }

    function refreshMapping() {
        const s = sheet();
        const used = Object.values(mapping);
        const missing = docs.fields.filter(k=>required(k) && !mapping[k]);
        const duplicates = new Set(used.filter((h,i)=>h && used.indexOf(h)!==i));
        for (const k of docs.fields) {
            const select = $('#col-'+k);
            const value = s.records[0].values[s.headers.indexOf(mapping[k])];
            const duplicate = duplicates.has(mapping[k]);
            select.setAttribute('aria-invalid', String(duplicate || missing.includes(k)));
            select.nextElementSibling.textContent = duplicate ? 'Already used' : value || '—';
        }
        const unused = s.headers.filter(h=>!used.includes(h));
        $('#imp-unused').textContent = unused.length ? 'Ignored columns · '+unused.join(', ') : 'All source columns mapped.';
        $('#imp-count').textContent = duplicates.size ? 'Resolve repeated columns' :
            missing.length ? missing.length+(missing.length === 1 ? ' required field left' : ' required fields left') : 'All required fields mapped';
    }

    function review() {
        const { issues, rows, checks } = batch;
        const held = checks.filter(r=>r.errors.length);
        const insufficient = quote && quote.maxReservation > D.view().available;
        return `<p class="imp-hint">${e(name)} · ${e(supplier)} · ${e(rule.name)} v${rule.version}</p>
            ${issues.length ? `<h3>Fix ${issues.length} source ${issues.length === 1 ? 'issue' : 'issues'} to continue</h3>
                <p>Check the mapping or replace the file. No records have been imported.</p>
                ${table(['Location','Problem'],issues.map(x=>[x.ref,x.message]),'Import issues')}` :
                `<div class="imp-summary"><div><strong>${rows.length}</strong><small>Source rows</small></div>
                <div><strong>${rows.length-held.length}</strong><small>Ready</small></div>
                <div><strong>${held.length}</strong><small>Need review</small></div></div>
                ${held.length ? `<details open><summary>Rows for expert review</summary>
                    ${table(['Source','SKU','Reason'],held.map(x=>[x.sourceRef,x.sku,x.errors.join(' · ')]),'Review issues')}
                    <small>These rows go to the review inbox. Unresolved records incur no fee.</small></details>` : ''}
                <details><summary>Preview mapped values</summary>
                    ${table(['Source',...docs.fields.map(k=>docs.labels[k])],rows.map(r=>[r.sourceRef,...docs.fields.map(k=>String(r[k] ?? ''))]),'Mapped rows')}</details>
                <div class="imp-fees">
                    <div class="imp-line"><span>Fee per accepted record (IDR)</span>${remote ? money(quote.price) :
                        `<input type="number" aria-label="Demo fee in IDR" id="imp-price" value="${price}" min="1" max="1000000" required>`}</div>
                    <div class="imp-line"><span>Available ${remote?'balance':'demo credits'}</span><span>${money(D.view().available)}</span></div>
                    <div class="imp-line"><strong>Maximum reservation</strong><strong id="imp-total">${money(quote.maxReservation)}</strong></div>
                </div>
                <p class="imp-hint" id="imp-funds" ${insufficient?'':'hidden'}>Insufficient credits. ${topUp?action('fund','Add credits','secondary'):'Ask a finance reviewer to add credits.'}</p>
                <label class="imp-consent"><input type="checkbox" id="budgetAgree" required ${insufficient?'disabled':''}>
                    <span>I authorize this reservation${remote?'':' in demo credits'}. Only accepted records are charged.</span></label>`}`;
    }

    function draw() {
        const blocked = step === 2 && batch.issues.length;
        const next = ['Map columns','Check records','Start processing'][step];
        dialog.innerHTML = `<form id="catalog-form">
            <header><div class="imp-line"><h2 tabindex="-1" id="catalog-title">New processing job</h2>
                <button type="button" class="imp-close" data-import="close" aria-label="Close import">×</button></div>
                <ol>${steps.map((s,i)=>`<li ${step===i?'aria-current="step"':''}><span>${i<step?'✓':i+1}</span>${s}</li>`).join('')}</ol>
            </header>
            <div class="imp-body">${[source,columnView,review][step]()}</div>
            <footer><div class="imp-alert" role="alert"></div><div class="imp-line">
            ${action(step?'back':'close',step?'Back':'Cancel')}
            ${blocked ? action('replace','Replace file','primary') : `<button type="submit" class="primary" ${step===2?'disabled':''}>${next}</button>`}
            </div></footer></form>`;
        if (step === 1) refreshMapping();
        if (step === 0 && !sheet()) $('[type=submit]').disabled = true;
        if (step === 2 && !batch.issues.length && !remote && !$('#imp-price').validity.valid) {
            $('#budgetAgree').disabled = true;
        }
        if (dialog.open) $('#catalog-title').focus({preventScroll:true});
    }

    function fail(error) {
        const alert = $('.imp-alert');
        const invalid = $('select[aria-invalid=true]');
        if (invalid) invalid.focus();
        if (alert) alert.textContent = error.message || 'Check your file and try again.';
    }
    function progress(label) {
        dialog.innerHTML = `<div class="imp-working"><h2 id="catalog-title" role="status">${e(label)}</h2>
            <progress aria-label="${e(label)}"></progress>
            <p>${e(fileName() || 'Supplier catalog')}</p>${committing?'':action('close','Cancel import')}</div>`;
    }
    const paint = () => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));

    async function load(list) {
        if (busy) return;
        if (list.length !== 1) return fail(Error('Choose one catalog at a time.'));
        busy = true;
        const token = ++generation;
        reset();
        file = list[0];
        progress('Reading document');
        try {
            const parsed = await docs.read(file);
            if (generation !== token) return;
            sheets = parsed;
            mapping = docs.suggest(sheet().headers);
            name ||= file.name.replace(/\.[^.]+$/, '').slice(0,100);
            draw();
        } catch (error) {
            if (generation !== token) return;
            reset(); draw(); fail(error);
        } finally { busy = false; }
    }

    function config() {
        return { name, supplier, ruleId:rule.id, price, mapping:{...mapping}, sheet:sheet().name, source:fileName() };
    }

    dialog.oninput = event => {
        const {id,value} = event.target;
        if (id === 'imp-name') name = value;
        if (id === 'imp-supplier') supplier = value;
        if (id === 'imp-price') {
            price = Number(value);
            quote.maxReservation = price * batch.rows.length;
            const valid = event.target.validity.valid;
            const poor = quote.maxReservation > D.view().available;
            $('#imp-total').textContent = valid ? rp(quote.maxReservation) : '—';
            $('#imp-funds').hidden = !poor;
            $('#budgetAgree').checked = false;
            $('#budgetAgree').disabled = poor || !valid;
        }
        if (step === 2 && $('#budgetAgree')) $('[type=submit]').disabled = !$('#budgetAgree').checked;
        if ($('.imp-alert')) $('.imp-alert').textContent = '';
    };

    dialog.onchange = event => {
        const el = event.target;
        if (el.id === 'imp-file' && el.files.length) load(el.files);
        if (el.id === 'imp-rule') rule = active.find(r=>r.id===el.value);
        if (el.id === 'imp-sheet') {
            selection = Number(el.value);
            mapping = docs.suggest(sheet().headers);
            draw();
        }
        if (el.dataset.col) {
            mapping[el.dataset.col] = el.value;
            refreshMapping();
        }
    };
    dialog.ondragover = event => {
        event.preventDefault();
        if ($('.imp-drop')) $('.imp-drop').classList.add('over');
    };
    dialog.ondragleave = () => $('.imp-drop')?.classList.remove('over');
    dialog.ondrop = event => {
        event.preventDefault();
        $('.imp-drop')?.classList.remove('over');
        if (step === 0 && !sheet()) load(event.dataTransfer.files);
    };
    dialog.onclick = event => {
        const op = event.target.closest('[data-import]')?.dataset.import;
        if (op === 'close') return requestClose();
        if (busy || !op) return;
        if (op === 'fund' && topUp) {
            return topUp(quote.maxReservation-D.view().available,()=>{
                if (dialog.open) draw();
            });
        }
        if (op === 'browse') return $('#imp-file').click();
        if (op === 'remove' || op === 'replace') {
            if (sample) { supplier = ''; name = ''; }
            reset(); step = 0;
        }
        if (op === 'sample') {
            reset(); sample = true;
            const rows = D.sample();
            sheets = [docs.grid([docs.fields,...rows.map(row=>docs.fields.map(k=>row[k] ?? ''))], 'CSV')];
            mapping = docs.suggest(sheet().headers);
            name ||= 'Supplier fastener catalog'; supplier ||= 'Demo Supplier';
        }
        if (op === 'reset') mapping = docs.suggest(sheet().headers);
        if (op === 'back') { step--; batch = quote = null; if (!Number.isSafeInteger(price) || price < 1 || price > 1000000) price = 1250; }
        draw();
    };

    dialog.onsubmit = async event => {
        event.preventDefault();
        if (busy) return;
        busy = true;
        const token = ++generation;
        try {
            if (step === 0) {
                if (!sheet()) throw Error('Choose a file or use the sample catalog.');
                name = name.trim(); supplier = supplier.trim();
                if (!name || !supplier) throw Error('Enter a job name and supplier.');
                step = 1; draw();
            } else if (step === 1) {
                batch = docs.mapRows(sheet(), mapping, rule);
                progress('Checking '+batch.rows.length+' records');
                await paint();
                if (token !== generation) return;
                if (!batch.issues.length) {
                    if (remote) {
                        quote = await D.quoteJob({...config(),file});
                        if (token !== generation) return;
                        if (!quote.quoteId || quote.estimatedRows !== batch.rows.length ||
                            !Number.isSafeInteger(quote.maxReservation) || !Number.isSafeInteger(quote.price) ||
                            quote.price < 1 || quote.maxReservation !== quote.price*quote.estimatedRows ||
                            !Array.isArray(quote.checks) || quote.checks.length !== batch.rows.length ||
                            quote.checks.some((c,i) => !Array.isArray(c.errors) || c.sku !== batch.rows[i].sku))
                            throw Error('The server could not confirm these rows. Check the source and retry.');
                        quote.operationKey = crypto.randomUUID();
                        batch.checks = quote.checks;
                    } else {
                        batch.checks = D.inspectRows(batch.rows, rule.id);
                        quote = { maxReservation:price*batch.rows.length };
                    }
                } else batch.checks = [];
                step = 2; draw();
            } else {
                if (!$('#budgetAgree')?.checked || !quote || batch.issues.length) return;
                committing = true;
                progress(remote?'Submitting job':'Processing '+batch.rows.length+' records');
                await paint();
                const id = await D.addJob(remote ? {quoteId:quote.quoteId, operationKey:quote.operationKey} :
                    {...config(), rows:batch.rows, sourceType:sheet().kind});
                if (!id) throw Error('The job ID is missing. Refresh Jobs before retrying.');
                committing = false;
                close();
                done(id);
            }
        } catch (error) {
            committing = false;
            if (token === generation) {
                if (!$('#catalog-form')) draw();
                fail(error);
            }
        } finally { busy = false; }
    };
    draw();
    dialog.showModal();
    $('#catalog-title').focus();
}
