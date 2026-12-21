const assert = require('node:assert/strict');
const { csv } = require('../delivery.js');
const result = csv([{sku:' =3+1',name:'A "bolt", M8',source:'@bad',cost:0}]);
assert.ok(result.includes('"\' =3+1","A ""bolt"", M8"'));
assert.ok(result.includes('"0","\'@bad"'));
assert.equal(result.split('\r\n').length,3);
console.log('CSV delivery checks passed');
