import assert from 'node:assert/strict';
import {onboardingClient} from '../engineering/contracts/onboarding-client.mjs';

const api = onboardingClient((path, options) => ({path, ...options}));
assert.equal(api.resolve('004281').body.code, '004281');
for (const value of [123456, '12-345', '12345', '1234567', 'abcdef', ' 123456']) {
    assert.throws(() => api.resolve(value));
}
assert.throws(() => api.invite('org', 'a@example.com', 'Administrator'));
assert.throws(() => api.select('../other'));
assert.equal(api.invite('team1', 'a@example.com', 'Expert').body.role, 'Expert');
assert.equal(api.accept('id').path, '/invitations/id/accept');
assert.equal(api.revoke('org','id').method,'DELETE');
assert.equal(api.renew('org','id').path,'/organizations/org/invitations/id/renew');
assert.equal(api.finish('org',{role:'Administrator'}).body.role,undefined);
console.log('PASS: onboarding request shapes, code format, role and identifier checks');
