"use strict";
const demo = window.DEMO;
const el = (s) => document.getElementById(s);
const dialog = el('dialog');
let rows = [], current = 10482, page = 'Investigations', search = '', busy = false;
const cash = (n) => (n / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' });
const active = () => rows.find(c => c.id === current) || rows[0];
const caseStatus = (c) => c.report?.action || (c.posted ? 'Posted' : 'Open');
const badge = (s) => `<span class="tag ${['Wait', 'Review'].includes(s) ? 'amber' : s === 'Open' ? 'blue' : ''}">${s}</span>`;
const button = (op, title, prime = false) => `<button data-op="${op}" class="${prime ? 'cta' : ''}">${title}</button>`;
const actions = ['Investigations', 'Approvals', 'Audit log', 'Evaluation'];
const view = (c) => c.events.filter(e => e.second <= c.second);
const line = (a, b) => `<div class="flex row"><span>${a}</span><span class="mono">${b}</span></div>`;
const stats = (pairs) => '<div class="metrics">' + pairs.map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`).join('') + '</div>';
function queue() {
    const items = rows.filter(c => (page !== 'Approvals' || caseStatus(c) === 'Approval') &&
        (c.id + ' ' + c.name + ' ' + caseStatus(c)).toLowerCase().includes(search.toLowerCase()));
    return items.map(c => `<button class="queue ${c.id === current ? 'selected' : ''}" data-op="id${c.id}"><span class="flex">#${c.id} ${badge(caseStatus(c))}</span><small>${c.name} · ${cash(c.cents)}</small></button>`).join('') || '<p class="pad">No matching cases</p>';
}
function detail(c) {
    const r = c.report, events = view(c);
    return `<article class="panel"><div class="pad"><div class="flex"><small>DEPOSIT / #${c.id} &nbsp; · &nbsp; T+${c.second}s</small>${badge(caseStatus(c))}</div>
 <div class="flex"><strong class="money">${cash(c.cents)}</strong><span class="muted">${c.name}</span></div>
 <div class="path">${[['PROVIDER', c.provider, c.provider === 'settled'], ['MESSAGES', events.length + ' received', events.length], ['LEDGER', c.posted ? 'Credited' : 'No credit', c.posted]].map(([a, b, d]) => `<div class="${d ? 'done' : ''}"><small>${a}</small><span>${b}</span></div>`).join('')}</div>
 <div class="notice"><h3>${r ? r.rule + ' · ' + r.action : c.posted ? 'Journal verified' : 'Ready to investigate'}</h3>
 <p>${r?.reason || (c.posted ? 'The credit is recorded. Investigate again to check the latest evidence.' : 'Check the provider record, visible messages and ledger before making a decision.')}</p>
 ${r && r.score !== null ? `<div class="rail"><div style="width:${r.score}%"></div></div><b>${r.score}%</b> estimated chance of confirmation by 180s<p>10 simulated checks · ${c.probe[0]} failed · ${c.probe[1]} slow</p>` : ''}</div>
 <div class="actions">${r?.action === 'Approval' ? button('confirm', 'Review credit', true) + button('decline', 'Decline') : button('investigate', r ? 'Reinvestigate' : 'Investigate', true)}
 ${c.second < 180 ? button('advance', 'Advance to ' + (c.second === 60 ? 130 : 180) + 's') : ''}</div></div>
 <section class="sub"><h3>Evidence</h3>${line('Provider record', cash(c.cents) + ' · ' + c.provider)}
 ${events.map(e => line('T+' + e.second + 's · ' + e.state, cash(e.cents))).join('') || line('Payment notification', 'Awaiting receipt')}
 ${c.posted ? line('Clearing debit', '+' + cash(c.cents)) + line('Wallet liability credit', '−' + cash(c.cents)) : ''}</section>
 ${r ? `<section class="sub"><h3>Investigation trace</h3>${r.trace.map((s, i) => line('0' + (i + 1), s)).join('')}</section>` : ''}
 <section class="sub"><h3>Activity</h3>${c.audit.slice().reverse().map(s => line(s, '#' + c.id)).join('') || '<p>No actions yet</p>'}</section></article>`;
}
function render() {
    const approvals = rows.filter(c => caseStatus(c) === 'Approval');
    if (page === 'Approvals' && approvals.length && !approvals.includes(active()))
        current = approvals[0].id;
    el('mode').textContent = demo ? 'Offline replay' : 'Local sandbox';
    el('nav').innerHTML = actions.map(a => `<button data-op="${a}" class="${page === a ? 'active' : ''}">${a}</button>`).join('');
    let content = '';
    if (page === 'Evaluation') {
        content = `<div class="grid"><section class="panel pad"><h2>10,000 deposits</h2><p>Recorded baseline · Seed 42</p>${line('First pass', '8,214') + line('Repeat credits', '0') + line('Late confirmations', '575') + line('Held at 180s', '1,211')}</section>
 <section class="panel pad"><h2>Confirmation forecast</h2><p>Recorded offline experiment · 8,000 training cases and 2,000 test cases. Lower Brier score is better.</p>
 ${[0.25, 0.20948, 0.28599].map((v, i) => line(['Constant estimate', 'Logistic regression', 'Shuffled probes'][i], v.toFixed(5)) + `<div class="rail"><div class="${i === 1 ? '' : 'gray'}" style="width:${v / 0.3 * 100}%"></div></div>`).join('')}
 <p>These are fixed synthetic benchmarks. The live queue is separate. Provider signals in the demo are illustrative.</p></section></div>`;
    }
    else if (page === 'Audit log') {
        content = '<section class="panel pad"><h2>Activity by case</h2>' + rows.map(c => c.audit.map(s => line(button('id' + c.id, '#' + c.id), s)).join('')).join('') + '</section>';
    }
    else if (page === 'Approvals' && !approvals.length)
        content = '<section class="panel pad">No pending approvals. Investigate the duplicate event to try a review.</section>';
    else
        content = `<div class="grid"><section class="panel"><div class="pad"><h3>Case queue</h3><input id="filter" aria-label="Filter cases" placeholder="Search ID, scenario or status"></div><div class="list" id="list">${queue()}</div></section>${detail(active())}</div>`;
    el('app').innerHTML = `<div class="flex title"><h1>${page}</h1>${button('new', '+ Simulate case', true)}</div>` +
        stats([['CASES', rows.length], ['TO APPROVE', approvals.length], ['IN REVIEW', rows.filter(c => caseStatus(c) === 'Review').length], ['CREDITED', cash(rows.filter(c => c.posted).reduce((a, c) => a + c.cents, 0))]]) + content;
    const filter = el('filter');
    if (filter) {
        filter.value = search;
        filter.oninput = () => { search = filter.value; el('list').innerHTML = queue(); };
    }
}
async function api(path, body) {
    const res = await fetch('/api/cases' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Resolve': 'sandbox' }, body: JSON.stringify(body) } : {});
    if (!res.ok)
        throw Error('Request failed (' + res.status + '). Refresh and investigate again.');
    return res.json();
}
const names = ['Delayed confirmation', 'Duplicate event', 'Amount mismatch', 'Missing notification', 'Stale status', 'Late conflict', 'Provider pending'];
async function act(op) {
    const c = active();
    if (actions.includes(op)) {
        page = op;
        search = '';
    }
    else if (op.startsWith('id')) {
        current = Number(op.slice(2));
        if (page === 'Audit log')
            page = 'Investigations';
    }
    else if (op === 'confirm' || op === 'new') {
        dialog.innerHTML = (op === 'confirm' ? `<h2>Approve ${cash(c.cents)}?</h2><p>One simulated credit for deposit #${c.id}. Check the amount and receipt before confirming.</p><br>${button('approve', 'Approve credit', true)}` :
            `<h2>Simulate a deposit</h2><label>Failure scenario<select id="scenario">${names.map(n => '<option>' + n + '</option>').join('')}</select></label>
 <label>Amount in USD<input id="amount" type="number" step=".01" min=".02" max="100000" value="500"></label>${button('create', 'Create case', true)}`) + ' ' + button('cancel', 'Cancel');
        dialog.showModal();
        return;
    }
    else if (op === 'cancel') {
        dialog.close();
        return;
    }
    else if (op === 'create') {
        const name = el('scenario').value, field = el('amount');
        if (!field.value || !field.reportValidity())
            return;
        const cents = Math.round(+field.value * 100);
        dialog.close();
        let next;
        if (demo) {
            const sample = demo.cases.find(i => i.name === name);
            next = { ...sample, id: Math.max(...rows.map(i => i.id)) + 1, cents, events: sample.events.map(e => ({ ...e, cents: cents + e.cents - sample.cents })), audit: [] };
        }
        else
            next = await api('', { name, cents });
        rows = [...rows, next].slice(-100);
        current = next.id;
        page = 'Investigations';
        search = '';
    }
    else {
        dialog.close();
        if (demo) {
            let label = op;
            if (op === 'advance') {
                c.second = c.second === 60 ? 130 : 180;
                c.report = null;
            }
            if (op === 'investigate') {
                c.report = demo.answers[[c.name, c.second, Number(c.posted)].join('/')];
                label = c.report.rule + ' · ' + c.report.action;
            }
            if (op === 'approve' && c.report?.action === 'Approval' && !c.posted) {
                c.posted = true;
                c.report = null;
                label = 'Simulated credit';
            }
            if (op === 'decline' && c.report)
                c.report = { ...c.report, action: 'Review', reason: 'Operator declined this proposal.' };
            c.audit.push(c.second + 's · ' + label);
        }
        else
            rows[rows.indexOf(c)] = await api('/' + c.id, { op, version: c.version });
        if (page === 'Approvals')
            page = 'Investigations';
    }
    render();
}
document.addEventListener('click', async (e) => {
    const b = e.target.closest('button');
    if (!b?.dataset.op || busy)
        return;
    busy = true;
    b.disabled = true;
    el('error').textContent = '';
    try {
        await act(b.dataset.op);
    }
    catch (err) {
        el('error').textContent = String(err);
    }
    finally {
        busy = false;
        b.disabled = false;
    }
});
async function init() { rows = demo ? structuredClone(demo.cases) : await api(''); render(); }
init().catch(() => el('error').textContent = 'Could not load cases. Check the local service and refresh.');
