/* Synthetic-only local adapter. Replace with authenticated server API. Never use for real data or money. */
(function (root) {
    'use strict';
    let KEY = 'lr.studio.default';
    const  clone = x => JSON.parse(JSON.stringify(x)), uid = () => Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8), now = () => new Date().toISOString();
    const sample = [{ sku: 'BLT-001', name: 'Hex bolt M8 × 40', material: 'SS304', diameter: 8, length: 40, pitch: 1.25, pack: 100, cost: 250000, category: 'Fastener' }, { sku: 'BLT-002', name: 'Hex bolt M10 × 50', material: 'SS316', diameter: 10, length: 50, pitch: 1.5, pack: 50, cost: 210000, category: 'Fastener' }, { sku: 'BLT-003', name: 'Hex bolt M8 × 40', material: 'SS304', diameter: 8, length: 40, pitch: null, pack: 50, cost: 130000, category: 'Fastener' }, { sku: 'BLT-004', name: 'Hex bolt M12 × 60', material: 'Carbon steel', diameter: 12, length: 60, pitch: 1.75, pack: 25, cost: 150000, category: 'Fastener' }, { sku: 'BLT-005', name: 'Hex bolt M6 × 20', material: 'SS304', diameter: 6, length: 20, pitch: 1, pack: 100, cost: 90000, category: 'Fastener' }, { sku: 'BLT-006', name: 'Hex bolt M8 × 40', material: 'SS316', diameter: 8, length: 40, pitch: 1.25, pack: 100, cost: 300000, category: 'Fastener' }];
    const fields = ['material', 'diameter', 'length', 'pitch', 'pack', 'cost'];
    const spec = { material: 'Material grade', diameter: 'Diameter (mm)', length: 'Length (mm)', pitch: 'Thread pitch (mm)', pack: 'Package quantity', cost: 'Package price (IDR)' };
    const numeric = ['diameter', 'length', 'pitch', 'pack', 'cost'];
    function validate(r, rule) { let errors = []; for (const f of rule.required) {
        if (r[f] === null || r[f] === undefined || String(r[f]).trim() === '')
            errors.push('Missing ' + spec[f]);
    } for (const f of numeric) {
        if (r[f] !== null && r[f] !== '' && r[f] !== undefined && (!Number.isFinite(Number(r[f])) || Number(r[f]) < 0 || (f !== 'cost' && Number(r[f]) === 0) || (f === 'pack' && !Number.isInteger(Number(r[f])))))
            errors.push('Invalid ' + spec[f]);
    } if (!r.sku || !r.name)
        errors.push('Missing identity'); return errors; }
    function normalizeMaterial(v) { let k = String(v ?? '').trim().toLowerCase().replace(/\s+/g, ' '); return ({ 'ss304': 'SS304', 'ss 304': 'SS304', 'stainless steel 304': 'SS304', 'ss316': 'SS316', 'ss 316': 'SS316', 'stainless steel 316': 'SS316', 'carbon steel': 'Carbon steel' })[k] || String(v ?? '').trim(); }
    function evaluate(j, rule) { let seen = new Map(); for (const r of j.rows) {
        if (!r.raw)
            r.raw = Object.fromEntries(['sku', 'name', 'category', ...fields].map(f => [f, r[f] ?? null]));
        r.material = normalizeMaterial(r.material);
        r.errors = validate(r, rule);
        r.match = null;
        r.unit = r.pack > 0 && Number.isFinite(r.cost) ? Math.round(r.cost / r.pack * 100) / 100 : null;
        if (r.excluded) {
            r.status = 'Excluded';
            continue;
        }
        const match = rule.definition?.identityFields || ['material', 'diameter', 'length', 'pitch'];
        const identity = match.map(k => r[k]);
        if (!r.errors.length && identity.every(v => v !== null && v !== undefined && v !== '')) {
            let key = JSON.stringify(identity), first = seen.get(key);
            if (first) {
                r.match = { sku: first, key };
                if (r.matchDecision?.key !== key || r.matchDecision?.decision !== 'keep')
                    r.errors.push('Potential matching component: ' + first + '. Confirm whether these are distinct supplier listings.');
            }
            else
                seen.set(key, r.sku);
        }
        r.status = r.errors.length ? 'Needs review' : 'Verified';
    } j.status = j.rows.some(r => r.status === 'Needs review') ? 'Needs review' : 'Awaiting acceptance'; j.logs.push({ at: now(), name: 'Validate records', detail: 'Local deterministic requirements, material aliases, unit costs and matching candidates checked. No LLM invoked.' }); }
    function seed() { let rule = { id: 'RULE-001', name: 'Fastener requirements', version: 1, required: [...fields], status: 'Active', source: 'Synthetic expert example', tests: [], created: now() }; let j = { id: 'JOB-104', name: 'December fastener catalog', supplier: 'Demo Supplier', source: 'sample-catalog.csv', rule: clone(rule), rows: sample.map((r, i) => ({ ...r, sourceRow: i + 2, evidence: 'Synthetic catalog row ' + (i + 2) })), price: 2500, reserved: 15000, settled: 0, status: 'Processing', logs: [{ at: now(), name: 'Read sample CSV', detail: 'Six synthetic rows' }], created: now(), preview: ['BLT-001', 'BLT-002'], disputes: [] }; evaluate(j, rule); return { company: 'Mekar Teknik', industry: 'Industrial manufacturing', onboarding: 0, tourDone: false, agreement: false, credits: 2000000, jobs: [j], rules: [rule], interviews: [], ledger: [{ at: now(), type: 'Demo deposit', amount: 2000000, job: '' }], audit: [], members: [{ name: 'Jamie Santos', role: 'Administrator' }, { name: 'Rina Putri', role: 'Expert' }, { name: 'Dimas Wijaya', role: 'Employee' }], retention: 30 }; }
    const persistent = typeof window !== 'undefined' || typeof localStorage !== 'undefined';
    let baseline = persistent ? localStorage.getItem(KEY) : null;
    let state = baseline ? JSON.parse(baseline) : seed();

    function checkStorage() {
        if (persistent && localStorage.getItem(KEY) !== baseline) {
            root.LoreactSystem?.problem('stale');
            throw Error('This workspace changed. Reload before continuing.');
        }
    }

    function commit() {
        if (!persistent) return;
        checkStorage();
        const raw = JSON.stringify(state);
        if (raw === baseline) return;
        try {
            localStorage.setItem(KEY,raw);
        } catch (error) {
            root.LoreactSystem?.failure(error);
            throw Error('Save failed. Free up browser storage and try again.');
        }
        baseline = raw;
        root.LoreactSystem?.saved();
    }

    // One storage write per command, even when it creates several audit entries.
    let canBill = () => typeof window === 'undefined';
    function bindBillingRole(check) {
        if (typeof check !== 'function') throw Error('Missing role check.');
        canBill = check;
    }
    const financeOnly = new Set([startPayment,finishPayment,setBillingDetails,settle,resolve,deposit]);
    function atomic(operation) {
        return (...args) => {
            if (root.LoreactSystem && !root.LoreactSystem.check()) throw Error('Workspace unavailable.');
            checkStorage();
            if (financeOnly.has(operation) && !canBill()) throw Error('Finance access required.');
            const previous = state;
            state = clone(previous);
            try {
                const result = operation(...args);
                commit();
                return result;
            } catch (error) {
                state = previous;
                throw error;
            }
        };
    }

    function log(action, detail) { state.audit.unshift({ at: now(), action, detail }); }
    function job(id) { let j = state.jobs.find(x => x.id === id); if (!j)
        throw Error('Job not found'); return j; }
    function rule(id) { let r = state.rules.find(x => x.id === id); if (!r)
        throw Error('Rule not found'); return r; }
    function reserved() { return state.jobs.reduce((s, j) => s + j.reserved, 0); }
    function available() { return state.credits - reserved(); }
    function csv(text) { let rows = [], row = [], cell = '', quoted = false; for (let i = 0; i < text.length; i++) {
        let c = text[i];
        if (c === '"') {
            if (quoted && text[i + 1] === '"') {
                cell += '"';
                i++;
            }
            else
                quoted = !quoted;
        }
        else if (c === ',' && !quoted) {
            row.push(cell);
            cell = '';
        }
        else if ((c === '\n' || c === '\r') && !quoted) {
            if (c === '\r' && text[i + 1] === '\n')
                i++;
            row.push(cell);
            if (row.some(x => x.trim()))
                rows.push(row);
            row = [];
            cell = '';
        }
        else
            cell += c;
    } if (quoted)
        throw Error('Unclosed CSV quote'); row.push(cell); if (row.some(x => x.trim()))
        rows.push(row); let head = rows.shift()?.map(x => x.trim().toLowerCase().replace(/^\uFEFF/, '')) || []; if (!['sku', 'name', ...fields].every(f => head.includes(f)))
        throw Error('CSV requires sku,name,material,diameter,length,pitch,pack,cost.'); if (!rows.length || rows.length > 200)
        throw Error('Use 1–200 synthetic rows.'); let rs = rows.map((a, i) => { let get = f => (a[head.indexOf(f)] || '').trim(); let r = { sku: get('sku'), name: get('name'), material: get('material'), category: get('category') || 'Fastener', sourceRow: i + 2, evidence: 'CSV row ' + (i + 2) }; for (const f of numeric)
        r[f] = get(f) === '' ? null : Number(get(f)); if (!r.sku || !r.name)
        throw Error('Each row requires SKU and name.'); if (r.sku.includes('|'))
        throw Error('SKU may not contain the | separator.'); if (numeric.some(f => r[f] !== null && !Number.isFinite(r[f])))
        throw Error('Numeric field invalid on row ' + (i + 2)); return r; }); if (new Set(rs.map(r => r.sku)).size !== rs.length)
        throw Error('Duplicate source SKU. Use unique row identifiers.'); return rs; }
    function inspectRows(rows, ruleId) {
        const batch = { rows: clone(rows), logs: [] };
        evaluate(batch, rule(ruleId));
        return batch.rows.map(({ sku, sourceRef, errors }) => ({ sku, sourceRef, errors }));
    }

    function addJob({ name, supplier, source, rows, ruleId, price, mapping, sheet, sourceType }) { if (!name.trim() || !supplier.trim())
        throw Error('Job name and supplier required.'); let r = rule(ruleId); if (r.status !== 'Active')
        throw Error('Select an active rule.'); if (!Number.isSafeInteger(price) || price < 1 || price > 1000000)
        throw Error('Invalid price.'); if (!rows.length || rows.length > 200)
        throw Error('Use 1–200 records.'); let budget = rows.length * price; if (budget > available())
        throw Error('Insufficient available demo credits.');
        const j = {
            id: 'JOB-' + uid(), name: name.trim(), supplier: supplier.trim(), source,
            mapping: mapping ? clone(mapping) : null, sheet, sourceType,
            rows: clone(rows), rule: clone(r), price, reserved: budget, settled: 0, status: 'Processing',
            logs: [{ at: now(), name: 'Read source', detail: source }], created: now(),
            preview: rows.slice(0, Math.min(2, Math.max(0, rows.length - 1))).map(row => row.sku), disputes: []
        };
        if (mapping) j.logs.push({
            at: now(), name: 'Map columns', detail: Object.values(mapping).filter(Boolean).length +
                ' columns · ' + rows.length + ' records · ' + r.name + ' v' + r.version
        });
        evaluate(j, j.rule);
        state.jobs.unshift(j);
        log('Job created', j.id);
        return j.id;
    }
    function clarify(id, sku, values, evidence) { let j = job(id); if (!['Needs review', 'Awaiting acceptance'].includes(j.status))
        throw Error('Job is not editable.'); let r = j.rows.find(r => r.sku === sku && r.status === 'Needs review'); if (!r)
        throw Error('Record is not pending review.'); if (!evidence.trim())
        throw Error('Provide source evidence.'); Object.assign(r, values, { evidence: r.evidence + '; expert: ' + evidence.trim() }); evaluate(j, j.rule); log('Expert clarification', id + ' / ' + sku); }
    function reviewMatch(id, sku, decision, evidence) { let j = job(id), r = j.rows.find(r => r.sku === sku); if (j.status !== 'Needs review' || !r || !r.match || r.status !== 'Needs review' || !['keep', 'exclude'].includes(decision) || !evidence.trim())
        throw Error('Select a pending match and document the decision.'); r.matchDecision = { key: r.match.key, decision, evidence: evidence.trim() }; r.evidence += '; match decision: ' + evidence.trim(); if (decision === 'exclude')
        r.excluded = true; evaluate(j, j.rule); log('Component match reviewed', id + ' / ' + sku); }
    function settle(id) {
        const j = job(id);
        if (!['Awaiting acceptance','Needs review'].includes(j.status) || j.disputes.some(d=>d.status==='Open'))
            throw Error('Job cannot be settled.');
        const count = j.rows.filter(r=>r.status==='Verified').length;
        if (!count) throw Error('No verified records.');
        const amount = count * j.price;
        if (!Number.isSafeInteger(amount) || amount<=0 || amount>j.reserved || amount>state.credits)
            throw Error('Reservation insufficient.');
        const release = j.reserved - amount;
        j.settled = amount;
        j.reserved = 0;
        j.status = 'Settled';
        j.refunded = 0;
        post('Settlement',-amount,id,{release});
        log('Settlement',id);
        return amount;
    }
    function cancel(id) {
        const j = job(id);
        if (!['Awaiting acceptance','Needs review'].includes(j.status)) throw Error('Cannot cancel.');
        if (j.disputes.some(d=>d.status==='Open')) throw Error('Resolve the open dispute before cancelling.');
        j.reserved = 0;
        j.status = 'Cancelled';
        log('Job cancelled',id);
    }
    function dispute(id, reason) { let j = job(id);
        if (j.disputes.some(d=>d.status==='Open')) throw Error('A dispute is already open.');
        if (!['Needs review', 'Awaiting acceptance', 'Settled'].includes(j.status) || !reason.trim())
        throw Error('Invalid dispute.'); j.disputes.push({ id: uid(), reason: reason.trim(), status: 'Open', at: now() }); log('Dispute opened', id); }
    function resolve(id, did, refund = 0) { let j = job(id), d = j.disputes.find(x => x.id === did && x.status === 'Open'); if (!d)
        throw Error('Dispute not found.'); if (!Number.isSafeInteger(refund) || refund < 0 || refund > j.settled - (j.refunded || 0))
        throw Error('Refund exceeds settled amount.'); if (refund) {
        j.refunded = (j.refunded || 0) + refund;
        const invoice = state.ledger.find(entry=>entry.type==='Settlement' && entry.job===id);
        post('Demo refund',refund,id,{disputeId:did,customer:clone(invoice?.customer || billingDetails())});
        d.refund = refund;
    } d.status = 'Closed (demo)'; log('Demo dispute closed', id); }
    function billingDetails() {
        return state.billingDetails || {name:state.company,email:'',address:''};
    }
    function setBillingDetails({name,email,address}) {
        if (!name.trim() || name.length>100 || address.length>240 || email.length>160 ||
            (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)))
            throw Error('Check the billing name and email address.');
        state.billingDetails = {name:name.trim(),email:email.trim(),address:address.trim()};
        log('Billing details updated',state.company);
    }
    function post(type,amount,jobId='',extra={}) {
        if (!Number.isSafeInteger(amount) || !Number.isSafeInteger(state.credits+amount) ||
            state.credits+amount < reserved()) throw Error('Check the workspace balance.');
        state.credits += amount;
        state.ledger.unshift({
            id:crypto.randomUUID(),at:now(),type,amount,job:jobId,
            customer:clone(billingDetails()),balance:state.credits,...extra
        });
    }
    function validateAmount(amount) {
        if (!Number.isSafeInteger(amount) || amount<1000 || amount>10000000)
            throw Error('Enter Rp1.000 to Rp10.000.000 in whole rupiah.');
    }
    function deposit(n) {
        validateAmount(n);
        post('Demo deposit',n);
        log('Demo credit added',String(n));
    }
    function startPayment(amount,method) {
        validateAmount(amount);
        if (!['QRIS','Bank transfer'].includes(method)) throw Error('Choose a payment method.');
        state.payments ||= [];
        const pending = state.payments.find(p=>p.status==='Pending' && Date.parse(p.expires)>Date.now());
        if (pending) throw Error('Finish or cancel the pending payment first.');
        const payment = {
            id:'PAY-'+crypto.randomUUID().slice(0,12).toUpperCase(),
            amount,method,created:now(),expires:new Date(Date.now()+900000).toISOString(),
            status:'Pending',customer:clone(billingDetails())
        };
        state.payments.unshift(payment);
        log('Demo payment started',payment.id);
        return payment.id;
    }
    function finishPayment(id,outcome) {
        const p = state.payments?.find(p=>p.id===id);
        if (!p || p.status!=='Pending' || !['Paid','Failed','Cancelled'].includes(outcome))
            throw Error('This payment can no longer be changed.');
        p.status = Date.parse(p.expires)<=Date.now() ? 'Expired' : outcome;
        p.updated = now();
        if (p.status==='Paid') {
            validateAmount(p.amount);
            if (state.ledger.some(entry=>entry.paymentId===id)) throw Error('This payment has already been credited.');
            post('Top-up',p.amount,'',{paymentId:id,method:p.method,customer:clone(p.customer)});
        }
        log('Demo payment '+p.status.toLowerCase(),id);
        return p.status;
    }
    const knowledge = root.LoreactKnowledge || require('./knowledge.js');

    function pendingInterview(id, version) {
        const item = state.interviews.find(x => x.id === id);
        if (!item || item.ruleId || item.answers.length !== 5 || (item.reviewVersion || 0) !== version)
            throw Error('This review has changed. Reopen the interview.');
        return item;
    }

    function saveKnowledge(id, version, data) {
        const item = pendingInterview(id, version);
        if (!Number.isInteger(data.step) || data.step < 0 || data.step > 4 ||
            data.decisions.length !== 4 || data.decisions.some(d =>
                !['Pending', 'Confirmed', 'Flagged'].includes(d.state) ||
                typeof d.note !== 'string' || d.note.length > 600 ||
                (d.state === 'Flagged' && !d.note.trim())))
            throw Error('Invalid review. Check each decision.');
        item.review = clone(data);
        item.reviewVersion = version + 1;
        item.status = data.decisions.some(d => d.state === 'Flagged') ? 'Needs clarification' : 'Review in progress';
        log('Knowledge saved', id);
    }

    function createReviewedRule(id, version) {
        const item = pendingInterview(id, version);
        const data = item.review;
        if (!data || data.decisions.some(d => d.state !== 'Confirmed'))
            throw Error('Confirm every decision first.');
        const model = knowledge.definition(item.name, data.required, data.identity);
        const source = item.answers.map(a => a.question + '\n' + a.answer).join('\n');
        const origin = { interviewId: id, answers: item.answers, ...data };
        const key = draft(item.name, data.required, source, null, model, '', origin);
        item.status = 'Rule created';
        item.ruleId = key;
        log('Knowledge verified', id + ' / ' + key);
        return key;
    }

    function draft(name, required, source, priorId, model, reason = '', origin) {
        const prior = priorId ? rule(priorId) : null;
        if (prior && state.rules.some(x => x.priorId === priorId))
            throw Error('Revise the latest version instead.');
        const definition = knowledge.definition(name, required, model?.identityFields);
        const r = {
            id: 'RULE-' + uid(), name: name.trim(), version: prior ? prior.version + 1 : 1,
            priorId: priorId || null, required: [...new Set(required)], status: 'Draft',
            source, tests: [], created: now(), definition, reason,
            knowledge: clone(origin || prior?.knowledge || null),
            customTests: clone(prior?.customTests || [])
        };
        state.rules.unshift(r);
        log('Rule drafted', r.id);
        return r.id;
    }

    function compareRules(id) {
        const current = rule(id);
        const run = candidate => {
            const rows = [clone(sample[0]), { ...sample[0], sku: 'OTHER', pitch: 1.5 }];
            evaluate({ rows, logs: [] }, candidate);
            return rows[1].match ? 'Possible match. Review both listings.' : 'Distinct listings. No match flagged.';
        };
        return { current: run(current), previous: current.priorId ? run(rule(current.priorId)) : null };
    }

    function correctAnswer(id, version, index, value, review) {
        const item = state.interviews.find(x => x.id === id);
        if (!item || item.ruleId || !item.answers[index] || (item.reviewVersion || 0) !== version)
            throw Error('This answer changed. Reopen the interview.');
        if (!value.trim() || value.length > 1500) throw Error('Enter a valid correction.');
        const answer = item.answers[index];
        answer.original ??= answer.answer;
        answer.answer = value.trim();
        item.reviewVersion = version + 1;
        if (index === 1) delete item.fields;
        delete item.suggestions;
        if (review) {
            item.review = clone(review);
            if (index > 0) {
                item.review.step = index - 1;
                item.review.decisions[index - 1].state = 'Pending';
            }
            item.status = item.review.decisions.some(d => d.state === 'Flagged') ? 'Needs clarification' : 'Review in progress';
        }
        log('Answer corrected', id + ' / ' + (index + 1));
    }

    function test(id) {
        const r = rule(id);
        if (r.status === 'Retired') throw Error('Retired rule.');
        const cases = [
            { name: 'Complete record', row: sample[0], expected: 'Verified' },
            ...r.required.map(f => ({ name: 'Missing ' + spec[f], row: { ...sample[0], [f]: null }, expected: 'Needs review' })),
            { name: 'Invalid package quantity', row: { ...sample[0], pack: 0 }, expected: 'Needs review' },
            { name: 'Matching listing', row: { ...sample[0], sku: 'BLT-OTHER' }, compare: true, expected: 'Needs review' },
            ...(r.customTests || [])
        ];
        r.tests = cases.map(c => {
            const row = clone(c.row);
            evaluate({ rows: c.compare ? [clone(sample[0]), row] : [row], logs: [] }, r);
            return { ...c, actual: row.status, reasons: row.errors };
        });
        if (r.status !== 'Active')
            r.status = r.tests.every(t => t.actual === t.expected) ? 'Tested' : 'Draft';
        log('Rule tests executed', id);
    }

    function addScenario(id, name, row, expected, index = null) {
        const r = rule(id);
        if (!['Draft', 'Tested'].includes(r.status) || !name.trim() || !['Verified', 'Needs review'].includes(expected))
            throw Error('Add a valid test to a draft rule.');
        const tests = r.customTests ||= [];
        if (index !== null && (!Number.isInteger(index) || !tests[index])) throw Error('Scenario unavailable.');
        if (index === null && tests.length >= 20) throw Error('Maximum 20 custom tests in this demo.');
        tests[index ?? tests.length] = { name: name.trim(), row: clone(row), expected };
        r.tests = [];
        r.status = 'Draft';
        log(index === null ? 'Custom test added' : 'Custom test edited', id);
    }
    function activate(id) {
        const r = rule(id);
        if (state.rules.some(x => x.priorId === id)) throw Error('Approve the newest version.');
        if (r.status !== 'Tested' || !r.tests.length || r.tests.some(t => t.actual !== t.expected))
            throw Error('Pass tests before approval.');
        r.status = 'Active';
        let parent = r.priorId;
        while (parent) {
            const prior = rule(parent);
            prior.status = 'Retired';
            parent = prior.priorId;
        }
        log('Rule approved', id);
    }
    function retire(id) { let r = rule(id); if (r.status !== 'Active')
        throw Error('Rule is not active.'); r.status = 'Retired'; log('Rule retired', id); }
    function interview(name, goal) { if (!name.trim() || !goal.trim())
        throw Error('Name and objective required.'); let i = { id: 'INT-' + uid(), name: name.trim(), goal: goal.trim(), answers: [], status: 'In progress', created: now() }; state.interviews.unshift(i); log('Interview created', i.id); return i.id; }
    const questions = ['Which component attributes are mandatory before a record is accepted?', 'What should happen when one of those attributes is missing?', 'What source evidence is required before an expert can correct a record?'];
    function answer(id, value) { let i = state.interviews.find(x => x.id === id); if (!i || i.status !== 'In progress' || !value.trim())
        throw Error('Invalid interview answer.'); i.answers.push({ question: questions[i.answers.length], answer: value.trim() }); if (i.answers.length === questions.length)
        i.status = 'Ready for review'; log('Interview answer saved', id); }
    function snapshot() { return clone(state); }
    function getJob(id) { let j = clone(job(id)); if (j.status !== 'Settled') {
        j.rows = j.rows.filter(r => j.preview.includes(r.sku) && r.status === 'Verified' || r.status === 'Needs review' && j.status !== 'Cancelled');
    } return j; }
    function summary(j) { return { ...j, rows: undefined, preview: undefined, counts: { total: j.rows.length, verified: j.rows.filter(r => r.status === 'Verified').length, review: j.rows.filter(r => r.status === 'Needs review').length, excluded: j.rows.filter(r => r.status === 'Excluded').length } }; }
    function view() {
        const s = snapshot();
        s.jobs = s.jobs.map(summary);
        s.available = available();
        s.reserved = reserved();
        if (!canBill()) {
            delete s.ledger;
            delete s.billingDetails;
            delete s.payments;
        }
        return s;
    }
    function exportRows(id) { let j = job(id); if (j.status !== 'Settled')
        throw Error('Settle before export.');
        if(j.disputes.some(d=>d.status==='Open')) throw Error('Resolve the dispute before exporting.');
        return clone(j.rows.filter(r => r.status === 'Verified')); }
    function settings(v) { Object.assign(state, v); log('Workspace preferences updated', 'Local demo'); }
    function addMember(name, role) { if (!name.trim() || !['Administrator', 'Expert', 'Employee', 'Finance reviewer'].includes(role))
        throw Error('Invalid sample member.'); state.members.push({ name: name.trim(), role }); log('Sample member added', name); }
    function removeMember(index) { if (index === 0 || !state.members[index])
        throw Error('The demo administrator cannot be removed.'); state.members.splice(index, 1); log('Sample member removed', String(index)); }
    function reset() { state = seed(); }
    function switchOrg(key, initial) {
        const nextKey = 'lr.studio.space.' + key;
        const raw = persistent ? localStorage.getItem(nextKey) : null;
        const next = initial || (raw && JSON.parse(raw));
        if (!next || typeof next.company !== 'string' ||
            !['jobs','rules','interviews','audit','ledger'].every(k=>Array.isArray(next[k]))) {
            throw new SyntaxError('Workspace data is missing or unreadable.');
        }
        if (initial && raw !== null) throw Error('Workspace already exists.');
        if (initial && persistent) localStorage.setItem(nextKey,JSON.stringify(next));
        KEY = nextKey;
        baseline = initial && persistent ? JSON.stringify(next) : raw;
        state = next;
        // Preserve the displayed recipient for statements created before billing profiles.
        for (const entry of state.ledger) {
            if (entry.job && !entry.customer) entry.customer = {name:state.company,email:'',address:''};
        }
    }
    function createInterview(data) {
        const id = interview(data.name,data.goal);
        const item = state.interviews.find(row=>row.id === id);
        Object.assign(item,data,{id});
        return clone(item);
    }
    function updateInterview(item) {
        const index = state.interviews.findIndex(row => row.id === item.id);
        if(index < 0) throw Error('Interview unavailable.');
        state.interviews[index] = clone(item);
        log('Interview updated',item.name+' / '+item.status);
    }
    function saveWork(next) {
        if (next.version !== (state.work?.version || 0))
            throw Error('Tasks have changed. Reopen this workspace.');
        const updated = { ...clone(next), version:next.version + 1 };
        state.work = updated;
    }
    const api = { bindBillingRole, startPayment, finishPayment, setBillingDetails, createInterview, saveWork, inspectRows, compareRules, correctAnswer, saveKnowledge, createReviewedRule, switchOrg, seed, updateInterview, view, getJob, summary: id => summary(job(id)), csv, sample: () => clone(sample), fields, spec, questions, addJob, clarify, reviewMatch, settle, cancel, dispute, resolve, deposit, draft, test, addScenario, activate, retire, interview, answer, exportRows, settings, addMember, removeMember, reset };
    for (const name of [
        'startPayment','finishPayment','setBillingDetails','saveWork','correctAnswer','saveKnowledge','createReviewedRule','updateInterview',
        'createInterview','addJob','clarify','reviewMatch','settle','cancel','dispute',
        'resolve','deposit','draft','test','addScenario','activate','retire','interview',
        'answer','settings','addMember','removeMember','reset'
    ]) api[name] = atomic(api[name]);
    root.LoreactDemo = api;
    if (typeof module !== 'undefined')
        module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
