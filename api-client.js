/* Optional HTTP integration adapter. The backend contract is in docs/API_CONTRACT.md.
   This does not implement authentication, authorization, AI, or payments. */
(function (root) {
    'use strict';
    function makeApi(config, helpers) {
        let data = null, details = {}, csrf = '';
        const base = String(config.baseUrl || '/api/v1').replace(/\/$/, '');
        if (!base.startsWith('/') || base.startsWith('//') || base.includes('\\'))
            throw Error('API base must be a same-origin relative path.');
        const id = x => encodeURIComponent(String(x));
        const clone = x => JSON.parse(JSON.stringify(x));
        const messages = {
            400:'Check the information you entered.',
            401:'Your session ended. Log in again.',
            403:'You don’t have permission to do this. Ask an administrator to review your role.',
            404:'This item is no longer available. Refresh the workspace.',
            409:'Conflict. Refresh the workspace before making more changes.',
            410:'This link or quote has expired. Request a new one.',
            413:'The file is too large. Choose a smaller file.',
            415:'This file type is unsupported. Check the format.',
            422:'Check the required fields and try again.',
            429:'Too many requests. Wait before trying again.',
            503:'The service is temporarily unavailable. Try again later.'
        };
        function issue(code,message,details={}) {
            return Object.assign(new Error(message),{name:'LoreactError',code,...details});
        }
        function networkError(error) {
            if (error?.name==='LoreactError') return error;
            if (error?.name==='TimeoutError' || error?.name==='AbortError')
                return issue('TIMEOUT','The request timed out. Check your connection.');
            return issue('NETWORK','Couldn’t reach Loreact. Check your connection.');
        }
        async function send(path, options) {
            let response;
            try {
                response = await fetch(base + path, {
                    credentials:'same-origin', cache:'no-store', signal:AbortSignal.timeout(30000), ...options
                });
            } catch (error) { throw networkError(error); }
            if (response.ok) return response;
            const status = response.status;
            const wait = response.headers.get('Retry-After');
            const seconds = wait && /^\d+$/.test(wait) ? Number(wait) :
                Math.ceil((Date.parse(wait)-Date.now())/1000);
            const retryAfter = Number.isFinite(seconds) && seconds>0 ? seconds : null;
            let info;
            try { info = await response.json(); } catch { /* HTML gateway pages are never displayed. */ }
            const requestId = /^[a-zA-Z0-9._-]{1,100}$/.test(info?.requestId || '') ? info.requestId : '';
            const message = retryAfter && [429,503].includes(status) ?
                'Try again in '+retryAfter+' seconds.' : messages[status] || 'Loreact couldn’t complete the request.';
            if (status===401) {
                data = null;
                details = {};
                csrf = '';
                root.LoreactSystem?.problem('session');
            }
            throw issue('HTTP_'+status,message,{status,requestId,retryAfter});
        }

        async function request(path, { method = 'GET', body, key } = {}) {
            const headers = { Accept:'application/json' };
            if (method !== 'GET') {
                if (csrf) headers['X-CSRF-Token'] = csrf;
                headers['Idempotency-Key'] = key || crypto.randomUUID();
            }
            if (body !== undefined && !(body instanceof FormData)) {
                headers['Content-Type'] = 'application/json';
                body = JSON.stringify(body);
            }
            const response = await send(path,{method,headers,body});
            if (response.status===204) return {ok:true};
            try {
                const result = await response.json();
                if (result && typeof result==='object' && !Array.isArray(result)) return result;
            } catch (error) {
                if (error.name!=='SyntaxError') throw networkError(error);
            }
            throw issue('INVALID_RESPONSE','The service returned an unreadable response.');
        }

        let writing = false, blocked = null;
        async function refresh() {
            const result = await request('/workspace');
            if (!Array.isArray(result.workspace?.jobs) || !result.jobDetails ||
                typeof result.jobDetails !== 'object' || Array.isArray(result.jobDetails))
                throw issue('INVALID_RESPONSE','Workspace response does not match contract.');
            data = result.workspace;
            details = result.jobDetails;
            csrf = result.csrfToken || csrf;
            blocked = null;
            return clone(data);
        }
        async function mutate(path, body, method='POST', key=crypto.randomUUID()) {
            if (writing) throw issue('BUSY','Wait for the current change to finish.');
            if (blocked) throw blocked;
            writing = true;
            let accepted = false;
            try {
                const result = await request(path,{method,body,key});
                accepted = true;
                await refresh();
                return result;
            } catch (error) {
                if (error.status===401) throw error;
                if (accepted || !error.status || error.status>=500 || error.status===408) {
                    const message = accepted ? 'Action accepted. Refresh to see the saved changes.' :
                        'The outcome is unknown. Refresh and check your history before trying again.';
                    blocked = issue(accepted?'REFRESH_REQUIRED':'OUTCOME_UNKNOWN',message,
                        {key,accepted,requestId:error.requestId || ''});
                    throw blocked;
                }
                if (error.status===409) blocked = error;
                throw error;
            } finally { writing = false; }
        }
        function view() { if (!data)
            throw Error('Workspace not loaded.'); return clone(data); }
        function getJob(jobId) { let j = details[jobId]; if (!j)
            throw Error('Job detail is not available in this workspace snapshot.'); return clone(j); }
        function summary(jobId) { let j = data?.jobs.find(j => j.id === jobId); if (!j)
            throw Error('Job not found.'); return clone(j); }
        async function quoteJob({ file, name, supplier, ruleId, mapping, sheet }) {
            const form = new FormData();
            form.append('name', name);
            form.append('supplier', supplier);
            form.append('ruleId', ruleId);
            if (mapping) form.append('mapping', JSON.stringify(mapping));
            if (sheet) form.append('sheet', sheet);
            if (file) form.append('file', file);
            else form.append('sourceSample', 'true');
            return request('/jobs/quote', { method: 'POST', body: form });
        }
        async function downloadResult(jobId) {
            const response = await send('/jobs/'+id(jobId)+'/export?format=csv',{method:'GET'});
            if (!/^(text\/csv|application\/octet-stream)(;|$)/i.test(response.headers.get('Content-Type') || ''))
                throw issue('INVALID_EXPORT','The export was not a CSV file. Refresh the job.');
            try { return await response.blob(); }
            catch (error) { throw networkError(error); }
        }
        // Checkout creation does not authorize or credit a payment.
        async function createCheckout(amount,method,operationKey) {
            if (!Number.isSafeInteger(amount) || amount<=0 || !['QRIS','Bank transfer'].includes(method) ||
                typeof operationKey!=='string' || !operationKey.trim()) throw Error('Invalid checkout request.');
            const result=await mutate('/billing/checkouts',{amount,currency:'IDR',method},'POST',operationKey);
            if (!result.id) throw issue('INVALID_CHECKOUT','Check payment history before starting another checkout.');
            return result.id;
        }
        async function downloadBillingDocument(documentId) {
            const response=await send('/billing/documents/'+id(documentId)+'/pdf',{method:'GET'});
            if (!/^application\/pdf(;|$)/i.test(response.headers.get('Content-Type') || ''))
                throw issue('INVALID_DOCUMENT','The billing document was unavailable. Refresh Billing.');
            const file=await response.blob();
            if (await file.slice(0,5).text()!=='%PDF-') throw issue('INVALID_DOCUMENT','Invalid billing document.');
            return file;
        }
        const api = {
            createCheckout, downloadBillingDocument,
            paymentStatus:paymentId=>request('/billing/checkouts/'+id(paymentId)),
            cancelCheckout:paymentId=>mutate('/billing/checkouts/'+id(paymentId)+'/cancel',{}),
            updateBillingProfile:({name,email,address},expectedVersion)=>
                mutate('/billing/profile',{name,email,address,expectedVersion},'PATCH'),
            mode: 'api', sample: helpers.sample, refresh, request, view, getJob, summary, quoteJob, downloadResult, fields: helpers.fields, spec: helpers.spec, questions: [],
            addJob: async (v) => (await mutate('/jobs', { quoteId: v.quoteId }, 'POST', v.operationKey)).id,
            clarify: (j, r, values, evidence) => mutate('/jobs/' + id(j) + '/reviews/' + id(r), { values, evidence }), reviewMatch: (j, r, decision, evidence) => mutate('/jobs/' + id(j) + '/reviews/' + id(r) + '/match', { decision, evidence }), retry: j => mutate('/jobs/' + id(j) + '/retry', {}), settle: j => { const v = summary(j); if (!v.resultVersion)
                throw Error('Result version unavailable. Refresh before approving.'); return mutate('/jobs/' + id(j) + '/settle', { resultVersion: v.resultVersion, expectedAmount: v.counts.verified * v.price }); }, cancel: j => mutate('/jobs/' + id(j) + '/cancel', {}),
            dispute: (j, reason) => mutate('/jobs/' + id(j) + '/disputes', { reason }), resolve: (j, d, refund) => mutate('/jobs/' + id(j) + '/disputes/' + id(d) + '/resolve', { refund }), deposit: () => Promise.reject(Error('Real payment integration is not enabled. Configure a payment provider; never add balances from a client.')),
            workAction: (command, expectedVersion) =>
                mutate('/work/actions', { command, expectedVersion }),
            correctAnswer: (i, expectedVersion, index, answer, review) =>
                mutate('/interviews/' + id(i) + '/answers/' + id(index), { expectedVersion, answer, review }, 'PATCH'),
            saveKnowledge: (i, expectedVersion, review) =>
                mutate('/interviews/' + id(i) + '/review', { expectedVersion, review }, 'PUT'),
            createReviewedRule: async (i, expectedVersion) => {
                const result = await mutate('/interviews/' + id(i) + '/compile', { expectedVersion, confirmed: true });
                if (!result.id || result.status === 'Queued') throw Error('Compilation pending. Refresh before continuing.');
                return result.id;
            },
            draft: async (name, required, source, priorId, definition, reason) =>
                (await mutate('/rules', { name, required, source, priorId: priorId || null, definition, reason })).id,
            compileInterview: async (i) => (await mutate('/interviews/' + id(i) + '/compile', {})).id, test: r => mutate('/rules/' + id(r) + '/tests', {}), addScenario: (r, name, row, expected, index = null) => {
                const path = '/rules/' + id(r) + '/scenarios';
                if (index === null) return mutate(path, { name, row, expected });
                const scenario = data.rules.find(x => x.id === r)?.customTests?.[index];
                if (!scenario?.id) throw Error('Scenario unavailable. Refresh before editing.');
                return mutate(path + '/' + id(scenario.id), { name, row, expected, expectedVersion: scenario.version }, 'PUT');
            }, activate: r => { const v = data?.rules.find(x => x.id === r); if (!v || !v.version || !v.definitionHash || !v.scenarioHash)
                throw Error('Rule version unavailable. Refresh before approving.'); return mutate('/rules/' + id(r) + '/approve', { expectedVersion: v.version, definitionHash: v.definitionHash, scenarioHash: v.scenarioHash }); }, retire: r => mutate('/rules/' + id(r) + '/retire', {}),
            interview: async (name, goal) => (await mutate('/interviews', { name, goal })).id, answer: (i, value) => mutate('/interviews/' + id(i) + '/answers', { answer: value }),
            settings: v => mutate('/workspace/settings', v, 'PATCH'), addMember: (email, role) => mutate('/workspace/invitations', { email, role }), removeMember: memberId => mutate('/workspace/members/' + id(memberId), undefined, 'DELETE'),
            reset: () => Promise.reject(Error('Demo reset is unavailable in API mode.')) };
        return api;
    }
    root.createLoreactApi = makeApi;
    if (typeof module !== 'undefined')
        module.exports = makeApi;
})(typeof window !== 'undefined' ? window : globalThis);
