let pos = 0;
const sort = (v) =>
    JSON.stringify(v, (_, val) =>
        val && typeof val === 'object' && !Array.isArray(val)
            ? Object.fromEntries(Object.entries(val).sort())
            : val,
    );
window.fetch = async (url, options) => {
    const org = snapshots[pos];
    if (url.includes('/results?')) return {ok:true, json:async()=>({items:[],more:false})};
    if (url.includes('/reviews?')) return {ok:true, json:async()=>({items:[],unread:0})};
    if (url.includes('/budget?')) return {ok:true, json:async()=>({items:[],enabled:false,balance:null})};
    if (url.endsWith('/knowledge') || url.includes('/documents?')) {
        return {ok:true, json:async()=>({items:[],more:false})};
    }
    if (options.body) {
        let payload = JSON.parse(options.body);
        if (sort(payload) !== sort(org.expected)) throw Error('Payload mismatch at step ' + pos);
        pos++;
    }
    const data = url.endsWith('/account')
        ? {
              profile: {
                  name: 'Reviewer',
                  id: org.members[0].id,
                  email: 'owner@example.com',
                  theme: parent.location.search.includes('dark') ? 'dark' : 'light',
              },
          }
        : url.endsWith('workspaces')
          ? directoryData
          : url.includes('/support')
            ? { cases: [], serverTime: directoryData.serverTime }
            : org;
    return { ok: true, json: async () => structuredClone(data) };
};
window.addEventListener('error', (e) => parent.report('Error ' + e.message));
window.addEventListener('unhandledrejection', (e) => parent.report('Error ' + e.reason));
