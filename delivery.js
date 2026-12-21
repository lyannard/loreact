/* Shared delivery browser. Adapters supply authorized rows only. */
(function (root) {
    const esc = (v) =>
        String(v ?? '').replace(
            /[&<>"']/g,
            (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
        );
    const keys = ['sku', 'name', 'material', 'category', 'diameter', 'length', 'pitch', 'pack', 'cost'];
    const header = [
        'SKU',
        'Component',
        'Material',
        'Category',
        'Diameter (mm)',
        'Length (mm)',
        'Pitch (mm)',
        'Pack',
        'Package price (IDR)',
        'Source',
        'Reference',
    ];
    function cell(v) {
        let text = String(v ?? '');
        if (/^[\s\u0000-\u001f]*[=+@\-＝＋－＠]/u.test(text)) text = "'" + text;
        return '"' + text.replaceAll('"', '""') + '"';
    }
    function csv(rows) {
        return (
            [header, ...rows.map((x) => [...keys.map((k) => x[k]), x.source, x.reference])]
                .map((line) => line.map(cell).join(','))
                .join('\r\n') + '\r\n'
        );
    }
    function save(file, data, type) {
        const url = URL.createObjectURL(new Blob([data], { type }));
        const link = document.createElement('a');
        link.href = url;
        link.download = file;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
    }
    function mount(el, jobs, open, authorize) {
        if (!jobs.length) {
            el.innerHTML = '<p>No accepted records available for export.</p>';
            return;
        }
        const rows = jobs.flatMap((j) =>
            j.rows.map((r, i) => ({
                ...Object.fromEntries(keys.map((k) => [k, r[k] ?? ''])),
                source: j.title,
                reference: j.sourceRows?.[i] ?? r.sourceRef ?? r.evidence ?? '',
                jobId: j.id,
            })),
        );
        el.innerHTML = `<div class="dx-tools"><input type="search" aria-label="Search records" placeholder="Search records">
            <select aria-label="Source document"><option value="">All documents</option>${jobs.map((j) => '<option value="' + esc(j.id) + '">' + esc(j.title) + '</option>').join('')}</select>
            <button data-dx="csv">Export CSV</button><button data-dx="json">Export JSON</button></div>
            <div class="dx-summary" role="status"></div><div class="dx-list"></div><div class="dx-footer"></div>`;
        const find = (s) => el.querySelector(s);
        let saving = false;
        let page = 0,
            filtered;
        function render() {
            const q = find('input').value.trim().toLowerCase(),
                id = find('select').value;
            filtered = rows.filter(
                (r) =>
                    (!id || id === r.jobId) &&
                    [r.sku, r.name, r.material, r.category, r.source, r.reference]
                        .join(' ')
                        .toLowerCase()
                        .includes(q),
            );
            find('.dx-summary').textContent =
                filtered.length === rows.length
                    ? rows.length + (rows.length === 1 ? ' record' : ' records')
                    : filtered.length + ' of ' + rows.length + (rows.length === 1 ? ' record' : ' records');
            el.querySelectorAll('[data-dx]').forEach((b) => (b.disabled = saving || !filtered.length));
            find('.dx-list').innerHTML =
                filtered
                    .slice(page * 15, page * 15 + 15)
                    .map(
                        (
                            r,
                        ) => `<details><summary><span><b>${esc(r.sku)}</b> · ${esc(r.name)}</span><small>${esc(r.source)}</small></summary>
            <dl>${keys.map((k, i) => (r[k] !== '' ? '<dt>' + header[i] + '</dt><dd>' + esc(r[k]) + '</dd>' : '')).join('')}<dt>Reference</dt><dd>${esc(r.reference) || 'Unavailable'}</dd></dl>
            <button data-source="${esc(r.jobId)}">View job</button></details>`,
                    )
                    .join('') || '<p>No matching records.</p>';
            find('.dx-footer').innerHTML =
                (page ? '<button data-move="-1">Previous</button>' : '') +
                ((page + 1) * 15 < filtered.length ? '<button data-move="1">Next</button>' : '');
        }
        el.oninput = () => {
            page = 0;
            render();
        };
        el.onclick = async (e) => {
            const b = e.target.closest('button');
            if (!b) return;
            if (b.dataset.source) return open(b.dataset.source);
            if (b.dataset.move) {
                page += Number(b.dataset.move);
                render();
                return;
            }
            if (saving || !b.dataset.dx || !filtered.length) return;
            const selection = filtered;
            try {
                saving = true;
                el.querySelectorAll('[data-dx],input,select').forEach((ctrl) => (ctrl.disabled = true));
                if (authorize) await authorize();
                if (!el.isConnected) return;
                if (b.dataset.dx === 'csv')
                    save('Loreact-records.csv', csv(selection), 'text/csv;charset=utf-8');
                else save('Loreact-records.json', JSON.stringify(selection, null, 2), 'application/json');
            } catch (error) {
                find('.dx-summary').textContent = error.message;
            } finally {
                saving = false;
                el.querySelectorAll('[data-dx],input,select').forEach((ctrl) => (ctrl.disabled = false));
            }
        };
        render();
    }
    const api = { csv, save, mount };
    if (typeof module !== 'undefined') module.exports = api;
    else root.LoreactDelivery = api;
})(typeof window === 'undefined' ? globalThis : window);
