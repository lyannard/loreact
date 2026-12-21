/* Local-only case simulation. No staff API or customer records. */
function demoOperations(space, jobCount, persist) {
    const clock = () => Math.floor(Date.now() / 1000);
    const tickets = space.cases || [];
    const events = space.caseEvents || [];
    const commit = (entry, action, who) => {
        const next = [entry, ...tickets.filter((t) => t.id !== entry.id)];
        const history = [{ action, ticket: entry.id, who, created: clock() }, ...events].slice(0, 30);
        space.cases = next;
        space.caseEvents = history;
        try {
            persist();
        } catch (error) {
            space.cases = tickets;
            space.caseEvents = events;
            throw error;
        }
        tickets.splice(0, tickets.length, ...next);
        events.splice(0, events.length, ...history);
    };
    function check(category) {
        if (tickets.some((t) => t.category === category && t.state !== 'Resolved'))
            throw Error('An active request already covers this issue.');
    }
    return {
        local: true,
        staff: false,
        list({ staff, page, state, reference }) {
            const current = tickets.filter((t) => t.state !== 'Resolved');
            const filtered = tickets.filter(
                (t) =>
                    !staff ||
                    ((state === 'All' ||
                        (state === 'Mine' && t.mine) ||
                        (state === 'Active' && t.state !== 'Resolved') ||
                        state === t.state) &&
                        (t.id.startsWith(reference) || t.org.startsWith(reference))),
            );
            return {
                cases: filtered.slice((page - 1) * 20, page * 20),
                more: filtered.length > page * 20,
                serverTime: clock(),
                stats: {
                    active: current.length,
                    overdue: current.filter((t) => clock() - t.created >= 86400).length,
                    escalated: current.filter((t) => t.state === 'Escalated').length,
                    jobs: jobCount,
                },
                history: events,
            };
        },
        submit(category) {
            check(category);
            commit(
                {
                    id: crypto.randomUUID(),
                    category,
                    org: space.id,
                    state: 'Open',
                    version: 1,
                    updated: clock(),
                    created: clock(),
                },
                'Request submitted',
                'Workspace',
            );
        },
        update(id, { action, outcome, version }) {
            const ticket = tickets.find((t) => t.id === id);
            if (!ticket || ticket.version !== version) throw Error('Refresh the queue before continuing.');
            if (action === 'reopen') check(ticket.category);
            const state = {
                claim: 'In review',
                escalate: 'Escalated',
                release: 'Open',
                reopen: 'Open',
                resolve: 'Resolved',
            }[action];
            commit(
                {
                    ...ticket,
                    state,
                    outcome,
                    mine: state === 'In review',
                    version: version + 1,
                    updated: clock(),
                },
                state + (outcome ? ' · ' + outcome : ''),
                'You',
            );
        },
    };
}
