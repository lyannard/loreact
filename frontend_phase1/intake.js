'use strict';

const Sources = (() => {
    const block = 1048576;
    const fields = {
        sku: 'SKU',
        name: 'Item name',
        material: 'Material',
        diameter: 'Diameter',
        length: 'Length',
        pitch: 'Pitch',
        pack: 'Units per pack',
        cost: 'Price per pack',
        category: 'Category',
        stock: 'Digital stock (units)',
    };
    const labels = {
        initiated: 'Waiting for file',
        receiving: 'Incomplete',
        quarantined: 'Waiting for inspection',
        scanning: 'Scanning',
        parsing: 'Reading table',
        ready: 'Ready to map',
        approved: 'Approved',
        expired: 'Expired',
        cancelled: 'Discarded',
        rejected: 'Rejected',
    };
    const path = () => base + '/' + org.id + '/documents';
    const routing = (id) => path() + '/' + id;
    const processing = (doc) => ['quarantined', 'scanning', 'parsing'].includes(doc.status);
    const size = (n) => (n < 1024 ? n + ' bytes' : Math.ceil(n / 1024).toLocaleString() + ' KB');
    const hash = async (bytes) =>
        Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (b) =>
            b.toString(16).padStart(2, '0'),
        ).join('');
    let offset = 0;
    let refresh;

    function view() {
        offset = 0;
        return (
            title(
                'Documents',
                'Inspect supplier files and approve column mappings.',
                primary('source-new', 'Upload file'),
            ) + section('', '<div id="sourceList" aria-live="polite">Loading documents…</div>')
        );
    }

    async function list() {
        clearTimeout(refresh);
        const host = $('sourceList');
        if (!host) return;
        const start = offset;
        try {
            const data = await api(path() + '?offset=' + start);
            if (!host.isConnected || start !== offset) return;
            host.innerHTML =
                data.items
                    .map((d) => {
                        const done = ['cancelled', 'expired', 'rejected'].includes(d.status);
                        const resume = ['initiated', 'receiving'].includes(d.status);
                        const controls = [tag(labels[d.status])];
                        if (resume && d.mine) controls.push(btn('source-resume', 'Resume', d.id));
                        if (d.status === 'ready' || d.status === 'approved')
                            controls.push(
                                btn('source-map', d.version ? 'View mapping' : 'Map columns', d.id),
                            );
                        if (!done && !d.version) controls.push(btn('source-cancel', 'Discard', d.id));
                        if (done) controls.push(btn('source-new', 'Upload again'));
                        return row(
                            d.name,
                            d.reason ||
                                [size(d.size), time(d.created), d.version ? 'Version ' + d.version : '']
                                    .filter(Boolean)
                                    .join(' · '),
                            controls.join(''),
                        );
                    })
                    .join('') || '<p>No files here yet. Upload a CSV, XLSX or selectable-text PDF.</p>';
            if (start || data.more)
                host.innerHTML +=
                    '<div class="actions">' +
                    (start ? btn('source-prev', 'Previous') : '') +
                    (data.more ? btn('source-next', 'Next') : '') +
                    '</div>';
            if (data.items.some(processing)) refresh = setTimeout(list, 1800);
        } catch (error) {
            if (host.isConnected)
                host.innerHTML = '<p>' + esc(error.message) + '</p>' + btn('source-refresh', 'Retry');
        }
    }

    function upload(existing) {
        const picker = input('source', 'Supplier file', '', 'type="file" accept=".csv,.xlsx,.pdf"');
        const separator = select(
            'sep',
            'CSV or PDF separator',
            [
                ['comma', 'Comma'],
                ['semicolon', 'Semicolon'],
                ['tab', 'Tab'],
            ],
            'comma',
        );
        ask(
            existing ? 'Resume upload' : 'Upload supplier file',
            (existing
                ? '<p>Select the original file to resume ' + esc(existing.name) + '.</p>'
                : '<p>CSV up to 1 MiB. XLSX or text PDF up to 10 MiB. Maximum 200 records.</p>') +
                picker +
                (existing ? '' : separator) +
                '<p>Only you and organization managers can review this file. Mapping does not start a paid job.</p>' +
                '<div id="sourceProgress" role="status"></div>',
            'Upload',
            async ({ source, sep }) => {
                const kind = source.name.split('.').pop().toLowerCase();
                const limit = kind === 'csv' ? block : block * 10;
                if (!['csv', 'xlsx', 'pdf'].includes(kind) || !source.size || source.size > limit)
                    throw Error('Choose a supported, nonempty file within the size limit.');
                const host = $('sourceProgress');
                const cancel = pop.querySelector('[data-do=close]');
                let stopped = false;
                const controller = new AbortController();
                cancel.textContent = 'Pause';
                cancel.onclick = () => {
                    stopped = true;
                    controller.abort();
                };
                try {
                    host.textContent = 'Checking the file…';
                    const sha256 = await hash(await source.arrayBuffer());
                    if (existing && sha256 !== existing.sha256)
                        throw Error('The file changed. Select the original or start a new upload.');
                    if (stopped) return;
                    const doc =
                        existing ||
                        (await api(path(), {
                            sha256,
                            size: source.size,
                            name: source.name,
                            mime: source.type,
                            separator: { comma: ',', semicolon: ';', tab: '\t' }[sep],
                        }));
                    const endpoint = routing(doc.id);
                    for (let sent = doc.received; sent < source.size; sent += block) {
                        if (stopped) return;
                        host.textContent = 'Uploading ' + Math.round((sent / source.size) * 100) + '%';
                        const response = await fetch('/api/v1' + endpoint + '/content?offset=' + sent, {
                            method: 'PUT',
                            credentials: 'same-origin',
                            cache: 'no-store',
                            signal: controller.signal,
                            headers: { 'Content-Type': 'application/octet-stream', 'X-CSRF-Token': csrf },
                            body: source.slice(sent, sent + block),
                        });
                        if (!response.ok) throw Error((await response.json()).message);
                    }
                    if (stopped) return;
                    cancel.disabled = true;
                    host.textContent = 'Checking the upload…';
                    const sealed = await api(endpoint + '/complete', {});
                    offset = 0;
                    pop.close();
                    tell(sealed.reason || 'Uploaded. Inspection continues in Documents.');
                } catch (error) {
                    if (!stopped) {
                        cancel.disabled = false;
                        cancel.textContent = 'Close';
                        cancel.onclick = null;
                        host.textContent = '';
                        throw Error(error.message + ' Check Documents before retrying.');
                    }
                } finally {
                    if (stopped) pop.close();
                    await list();
                }
            },
        );
    }

    function column(n) {
        return n < 26 ? String.fromCharCode(65 + n) : column(Math.floor(n / 26) - 1) + column(n % 26);
    }

    function locationOf(ref, index) {
        if (ref.sheet) return ref.sheet + ' · ' + column(index) + ref.row;
        if (ref.page)
            return 'Page ' + ref.page + ' · characters ' + ref.start + '–' + ref.end + ' · ' + column(index);
        return (
            'Line ' + ref.line + (ref.endLine !== ref.line ? '–' + ref.endLine : '') + ' · ' + column(index)
        );
    }

    function map(doc) {
        const saved = doc.mapping;
        const sheetChoices = doc.sheets.map((s, i) => [i, s.name + ' · ' + s.rows.length + ' rows']);
        ask(
            saved ? 'Review mapping' : 'Map columns',
            '<p>' +
                esc(doc.name) +
                (saved ? ' · Version ' + saved.version : '') +
                '</p>' +
                '<div id="sourceEditor">' +
                select('sheet', 'Table', sheetChoices, saved?.sheet ?? 0) +
                '<div id="sourceFields" class="source-fields"></div>' +
                '<div class="source-fields">' +
                select(
                    'unit',
                    'Dimension unit',
                    [
                        ['', 'Choose a unit'],
                        ['mm', 'Millimetres'],
                        ['cm', 'Centimetres'],
                        ['in', 'Inches'],
                    ],
                    saved?.unit || '',
                ) +
                select(
                    'currency',
                    'Price currency',
                    [
                        ['', 'Confirm currency'],
                        ['IDR', 'IDR · Indonesian rupiah'],
                    ],
                    saved?.currency || '',
                ) +
                '</div><section><h3>Source preview</h3><label>Data row<input id="sourceRow" type="number" value="1" min="1" required></label>' +
                '<div id="sourceEvidence"></div></section>' +
                '<label class="check"><input type="checkbox" name="confirmed" required>I checked the table, units and mapping.</label></div>',
            saved ? 'Approve new version' : 'Approve mapping',
            async (v) => {
                const columns = {};
                for (const key of Object.keys(fields)) if (v[key] !== '') columns[key] = Number(v[key]);
                const result = await api(routing(doc.id) + '/approve', {
                    columns,
                    sheet: Number(v.sheet),
                    unit: v.unit,
                    currency: v.currency,
                    confirmed: true,
                    version: doc.version,
                });
                pop.close();
                await list();
                tell('Mapping version ' + result.version + ' approved.');
            },
        );
        const form = pop.querySelector('form');
        const table = form.elements.sheet;
        const number = $('sourceRow');
        function preview() {
            const sheet = doc.sheets[table.value];
            const rowData = sheet.rows[Number(number.value) - 1];
            $('sourceEvidence').innerHTML = !rowData
                ? '<p>Choose a row between 1 and ' + sheet.rows.length + '.</p>'
                : Object.entries(fields)
                      .map(([k, label]) => {
                          const choice = form.elements.namedItem(k).value;
                          if (choice === '') return '';
                          const index = Number(choice);
                          return row(
                              label,
                              locationOf(rowData.ref, index),
                              esc(rowData.values[index] || 'Missing'),
                          );
                      })
                      .join('') || '<p>Choose columns above to inspect their source values.</p>';
        }
        function choose() {
            const sheet = doc.sheets[table.value];
            const selected = saved?.sheet === Number(table.value) ? saved.columns : sheet.suggested;
            const choices = [['', 'Unmapped'], ...sheet.headers.map((h, i) => [i, column(i) + ' · ' + h])];
            $('sourceFields').innerHTML = Object.entries(fields)
                .map(([key, label]) => {
                    const required = key === 'sku' || key === 'name';
                    return select(
                        key,
                        label + (required ? ' (required)' : ''),
                        choices,
                        selected[key] ?? '',
                        required,
                    );
                })
                .join('');
            number.max = sheet.rows.length;
            number.value = 1;
            preview();
        }
        table.onchange = choose;
        form.onchange = (event) => {
            if (event.target.tagName === 'SELECT') form.elements.confirmed.checked = false;
            preview();
        };
        number.oninput = preview;
        choose();
    }

    async function act(action, id) {
        switch (action) {
            case 'source-new':
                return upload();
            case 'source-resume':
                return upload(await api(routing(id)));
            case 'source-map':
                return map(await api(routing(id)));
            case 'source-next':
                offset += 25;
                return list();
            case 'source-prev':
                offset = Math.max(0, offset - 25);
                return list();
            case 'source-refresh':
                return list();
            case 'source-cancel':
                return ask(
                    'Discard file?',
                    '<p>This removes the file and releases its storage reservation.</p>',
                    'Discard',
                    async () => {
                        await api(routing(id) + '/cancel', {});
                        pop.close();
                        await list();
                    },
                );
        }
    }
    return { view, list, act };
})();
