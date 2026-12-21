/* Local preview readers. Never evaluate formulas or embedded document code. */
(function (root) {
    'use strict';
    const labels = {
        sku: 'SKU', name: 'Component name', material: 'Material grade',
        diameter: 'Diameter (mm)', length: 'Length (mm)', pitch: 'Thread pitch (mm)',
        pack: 'Package quantity', cost: 'Package price (IDR)', category: 'Category'
    };
    const aliases = {
        sku: ['part number','part no','item code','product code','kode barang','kode'],
        name: ['product name','description','item name','component','nama barang','nama'],
        material: ['grade','material type','bahan'], diameter: ['dia','dia mm'],
        length: ['panjang','panjang mm'], pitch: ['thread pitch','pitch mm'],
        pack: ['quantity','pack size','qty','units per pack','isi'],
        cost: ['price','price idr','package price','harga','harga idr','cost idr'],
        category: ['type','kategori']
    };
    const fields = Object.keys(labels);
    const numeric = ['diameter','length','pitch','pack','cost'];
    const normalize = s => s.trim().toLowerCase().replace(/[_().\s-]+/g, ' ').trim();
    const check = (ok, message) => { if (!ok) throw Error(message); };
    const decoder = new TextDecoder('utf-8', { fatal: true });

    function suggest(headers) {
        const mapping = {};
        for (const key of fields) {
            const names = [key, labels[key], ...aliases[key]].map(normalize);
            const matches = headers.filter(h => names.includes(normalize(h)));
            mapping[key] = matches.length === 1 ? matches[0] : '';
        }
        return mapping;
    }

    function grid(rows, kind, name = '', refs = []) {
        check(rows.length > 1 && rows.length <= 201, 'Use a header and 1–200 data rows.');
        const headers = rows[0].map(x => String(x).trim());
        check(headers.length >= 2 && headers.length <= 50 && rows.length * headers.length <= 10000,
            'Use 2–50 columns and no more than 10,000 cells.');
        check(headers.every(h => h && h.length <= 100) && new Set(headers.map(normalize)).size === headers.length,
            'Give every column a unique heading of 1–100 characters.');
        const records = rows.slice(1).map((cells, i) => {
            const row = refs[i + 1] || i + 2;
            check(cells.length === headers.length, 'Row ' + row + ' does not match the header. Check separators or missing cells.');
            check(cells.every(v => String(v).length <= 500), 'Shorten values on row ' + row + ' to 500 characters or fewer.');
            return { row, values: cells.map(x => String(x).trim()) };
        });
        return { headers, records, kind, name };
    }

    function csv(text, delimiter) {
        text = text.replace(/^\uFEFF/, '');
        check(!text.includes('\0'), 'Save the file as UTF-8 CSV.');
        const first = text.split(/\r?\n/,1)[0].replace(/"(?:[^"]|"")*"/g, '');
        delimiter ||= [',',';','\t'].sort((a,b) => first.split(b).length - first.split(a).length)[0];
        let row = [], value = '', quoted = false, closed = false, number = 1;
        const rows = [], refs = [];
        for (let i = 0; i <= text.length; i++) {
            const ch = text[i] ?? '\n';
            if (quoted) {
                if (ch !== '"') value += ch;
                else if (text[i + 1] === '"') { value += '"'; i++; }
                else { quoted = false; closed = true; }
            } else if (ch === delimiter || ch === '\n' || ch === '\r') {
                row.push(value);
                check(row.length <= 50, 'Use no more than 50 columns.');
                value = ''; closed = false;
                if (ch !== delimiter) {
                    if (row.some(v => v.trim())) { rows.push(row); refs.push(number); }
                    check(rows.length <= 201, 'Split the catalog into files of up to 200 records.');
                    row = []; number++;
                    if (ch === '\r' && text[i + 1] === '\n') i++;
                }
            } else if (ch === '"' && !value && !closed) quoted = true;
            else {
                check(!closed && ch !== '"', 'Check the quotation marks in CSV record ' + number + '.');
                value += ch;
            }
        }
        check(!quoted, 'Close the quoted value in the last CSV record.');
        return grid(rows, 'CSV', '', refs);
    }

    // Only ZIP32 stored/deflated OOXML entries, never extracted to disk.
    async function workbook(bytes) {
        const view = new DataView(bytes.buffer);
        const u16 = n => view.getUint16(n,true), u32 = n => view.getUint32(n,true);
        const invalid = 'Use a standard, unprotected .xlsx workbook with plain values.';
        let end = bytes.length - 22;
        check(end > 0 && u32(0) === 0x04034b50, invalid);
        while (end > 0 && u32(end) !== 0x06054b50) end--;
        check(end && u16(end+10) <= 300 && !u16(end+4), invalid);
        const entries = new Map();
        let size = 0, pos = u32(end+16);
        for (let i=0; i<u16(end+10); i++) {
            check(u32(pos) === 0x02014b50 && !(u16(pos+8)&1), invalid);
            const len = u16(pos+28);
            const path = decoder.decode(bytes.slice(pos+46,pos+46+len));
            check(!entries.has(path) && !/\.\.|^\/|\\|vbaproject|externallinks|embeddings|activex/i.test(path), invalid);
            const offset = u32(pos+42);
            check(u32(offset) === 0x04034b50, invalid);
            const start = offset + 30 + u16(offset+26) + u16(offset+28);
            const length = u32(pos+24), compressed = u32(pos+20);
            size += length;
            check(size <= 50*1024*1024 && start+compressed <= end, invalid);
            entries.set(path, { start, length, compressed, method: u16(pos+10) });
            pos += 46 + len + u16(pos+30) + u16(pos+32);
        }
        const all = (node, tag) => Array.from(node.getElementsByTagNameNS('*',tag));
        async function xml(path) {
            const entry = entries.get(path);
            check(entry && [0,8].includes(entry.method), invalid);
            const {start,length,compressed,method} = entry;
            let block = bytes.subarray(start,start+compressed);
            if (method) {
                check(typeof DecompressionStream !== 'undefined', 'Use a recent browser or export your sheet as CSV.');
                const reader = new Blob([block]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
                block = new Uint8Array(length);
                let at = 0;
                for (;;) {
                    const {value,done} = await reader.read();
                    if (done) break;
                    check(at+value.length <= length, invalid);
                    block.set(value,at); at += value.length;
                }
                check(at === length,invalid);
            }
            const text = decoder.decode(block);
            check(!/<!DOCTYPE|<!ENTITY/i.test(text), invalid);
            const doc = new DOMParser().parseFromString(text,'application/xml');
            check(!all(doc,'parsererror').length,invalid);
            return doc;
        }
        const book = await xml('xl/workbook.xml');
        const rels = all(await xml('xl/_rels/workbook.xml.rels'),'Relationship');
        check(rels.every(r => r.getAttribute('TargetMode') !== 'External'),invalid);
        const sheets = all(book,'sheet');
        check(sheets.length <= 5, 'Use a workbook with up to five sheets.');
        const strings = entries.has('xl/sharedStrings.xml')
            ? all(await xml('xl/sharedStrings.xml'),'si').map(x => x.textContent) : [];
        const output = [];
        let cells = 0;
        for (const sheet of sheets) {
            if (['hidden','veryHidden'].includes(sheet.getAttribute('state'))) continue;
            const name = sheet.getAttribute('name');
            const rel = rels.find(r => r.getAttribute('Id') === sheet.getAttribute('r:id'));
            const target = rel?.getAttribute('Target') || '';
            check(/^(?:\/xl\/)?worksheets\/[\w.-]+\.xml$/.test(target),invalid);
            const doc = await xml(target.startsWith('/') ? target.slice(1) : 'xl/'+target);
            check(!all(doc,'f').length && !all(doc,'mergeCell').length,
                'Sheet “'+name+'” contains formulas or merged cells. Export a flat sheet with values only.');
            const rows = [], refs = [];
            for (const row of all(doc,'row')) {
                const values = [];
                for (const c of all(row,'c')) {
                    const addr = /^([A-Z]+)\d+$/.exec(c.getAttribute('r'));
                    check(addr && ++cells <= 10000, 'Use up to 10,000 cells with standard Excel addresses.');
                    const col = [...addr[1]].reduce((n,ch) => n*26 + ch.charCodeAt(0)-64,0);
                    check(col <= 50, 'Use only the first 50 columns.');
                    const type = c.getAttribute('t');
                    check(!['e','b','d'].includes(type), 'Replace errors, dates and booleans with plain text or numbers.');
                    const value = all(c,'v')[0]?.textContent ?? '';
                    values[col-1] = type === 'inlineStr' ? c.textContent : type === 's' ? strings[Number(value)] : value;
                    check(values[col-1] !== undefined,invalid);
                }
                if (!values.some(v => v.trim())) continue;
                const count = rows[0]?.length ?? values.length;
                check(values.length <= count, 'A row contains values beyond the last heading.');
                rows.push(Array.from({length:count},(_,i) => values[i] ?? ''));
                refs.push(Number(row.getAttribute('r')));
            }
            if (rows.length) output.push(grid(rows,'XLSX',name,refs));
        }
        check(output.length, 'No visible data sheets found.');
        return output;
    }

    async function pdf(bytes) {
        const help = 'Use a selectable PDF table with a header on every page, or export it as CSV.';
        check(decoder.decode(bytes.slice(0,5)) === '%PDF-', help);
        const lib = await import('./assets/pdf.js');
        lib.GlobalWorkerOptions.workerSrc = new URL('assets/pdf.worker.js',document.baseURI).href;
        const task = lib.getDocument({data:bytes, isEvalSupported:false, useWorkerFetch:false, stopAtErrors:true});
        try {
            const doc = await task.promise;
            check(doc.numPages <= 30, 'Use a PDF of up to 30 pages.');
            const rows = [], refs = [];
            for (let p = 1; p <= doc.numPages; p++) {
                const page = await doc.getPage(p);
                const content = await page.getTextContent();
                check(content.items.length < 20000,help);
                const items = content.items.filter(i => i.str?.trim()).sort((a,b)=>b.transform[5]-a.transform[5]);
                const lines = [];
                for (const item of items) {
                    const [,b,c,,,y] = item.transform;
                    check(Math.abs(b)+Math.abs(c)<0.01 && !item.str.includes('\uFFFD'),help);
                    if (!lines.length || Math.abs(lines.at(-1)[0].transform[5]-y)>2) lines.push([]);
                    lines.at(-1).push(item);
                }
                check(lines.length > 1 && lines.length <= 201,help);
                const cells = lines.map(line => {
                    const result = [];
                    for (const part of line.sort((a,b)=>a.transform[4]-b.transform[4])) {
                        const x = part.transform[4], prev = result.at(-1);
                        if (prev && x-prev.end < 6) {
                            prev.text += ' '+part.str.trim();
                            prev.end = x+part.width;
                        } else result.push({ x, end:x+part.width, text:part.str.trim() });
                    }
                    return result;
                });
                const head = cells.shift();
                check(head.length >= 2 && head.length <= 50,help);
                if (p === 1) { rows.push(head.map(h=>h.text)); refs.push(0); }
                else check(JSON.stringify(rows[0]) === JSON.stringify(head.map(h=>h.text)),help);
                for (const [index,line] of cells.entries()) {
                    const values = head.map(()=>'');
                    for (const cell of line) {
                        const col = head.findLastIndex(h=>cell.x >= h.x-4);
                        check(col >= 0 && !values[col] && (!head[col+1] || cell.end < head[col+1].x),help);
                        values[col] = cell.text;
                    }
                    check(line.length >= 2,help);
                    rows.push(values); refs.push('Page '+p+' · row '+(index+2));
                }
            }
            return grid(rows,'PDF','',refs);
        } finally { await task.destroy(); }
    }

    async function read(file) {
        const ext = file.name.split('.').pop().toLowerCase();
        check(['csv','xlsx','pdf'].includes(ext), 'Choose a CSV, XLSX or text-based PDF.');
        check(file.size > 0, 'This file is empty. Choose another document.');
        check(file.size <= (ext === 'csv' ? 1 : 10)*1048576, ext === 'csv' ? 'CSV files must be 1 MB or smaller.' : 'Use a file of 10 MB or less.');
        const bytes = new Uint8Array(await file.arrayBuffer());
        try {
            if (ext === 'xlsx') return await workbook(bytes);
            if (ext === 'pdf') return [await pdf(bytes)];
            return [csv(decoder.decode(bytes))];
        } catch (error) {
            if (error.name === 'PasswordException') throw Error('Remove the PDF password before importing.');
            if (error.constructor === Error) throw error;
            throw Error('Could not read the file. Export a plain UTF-8 CSV and try again.');
        }
    }

    function mapRows(sheet, mapping, rule) {
        const used = new Set();
        for (const k of fields) {
            const header = mapping[k];
            check(header || !['sku','name',...rule.required].includes(k), 'Choose a column for '+labels[k]+'.');
            if (!header) continue;
            check(sheet.headers.includes(header) && !used.has(header), 'Map “'+header+'” to only one field.');
            used.add(header);
            if (['diameter','length','pitch'].includes(k))
                check(!/\b(cm|centimeters?|centimetres?|in|inch|inches|m|ft|meters?|metres?)\b/i.test(normalize(header)), 'Convert '+header+' to millimeters first.');
            if (k === 'cost') check(!/\b(usd|eur|gbp|sgd|cny)\b|[$€£]/i.test(header), 'Convert prices to IDR before importing.');
        }
        const ids = new Set(), issues = [], rows = [];
        for (const {row,values} of sheet.records) {
            const ref = sheet.kind === 'PDF' ? row : (sheet.name ? sheet.name+' · ' : '') + 'Row '+row;
            const entry = { sourceRef:ref, sourceRow:row, evidence:ref, fieldEvidence:{} };
            for (const k of fields) {
                const index = sheet.headers.indexOf(mapping[k]);
                const raw = index === -1 ? '' : values[index];
                if (index >= 0) entry.fieldEvidence[k] = { column: mapping[k], value:raw };
                if (numeric.includes(k) && raw) {
                    const n = Number(raw);
                    if (!/^-?(?:\d+\.?\d*|\.\d+)$/.test(raw) || !Number.isFinite(n) || Math.abs(n)>Number.MAX_SAFE_INTEGER)
                        issues.push({ref, message:labels[k]+' needs a plain number. Check “'+raw+'”.'});
                    entry[k] = n;
                } else entry[k] = raw || null;
            }
            if (!entry.sku || !entry.name) issues.push({ref,message:'SKU and component name are required.'});
            if (entry.sku?.includes('|')) issues.push({ref,message:'Remove the | character from the SKU.'});
            if (ids.has(entry.sku) && entry.sku) issues.push({ref,message:'Duplicate SKU “'+entry.sku+'”. Use a unique identifier.'});
            ids.add(entry.sku);
            rows.push(entry);
        }
        return { rows, issues };
    }
    const api = { labels, fields, suggest, grid, csv, read, mapRows };
    root.LoreactDocuments = api;
    if (typeof module !== 'undefined') module.exports = api;
})(typeof window === 'undefined' ? globalThis : window);
