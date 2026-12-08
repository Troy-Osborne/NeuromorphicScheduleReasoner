const test = require("node:test");
const assert = require("node:assert/strict");
const {grow,train,predict,validate} = require("./learning_core.js");
const rows = [-1,1].flatMap(x => [-1,1].map(y => ({x,y,label:Number(x!==y),split:"teach"})));
const session = {version:1,seed:7,size:8,rows};
test("learn XOR, including hidden weights, and replay exactly", () => {
  const nodes = train(session);
  assert.notDeepEqual(nodes[0].weights,grow(7,8)[0].weights);
  assert.deepEqual(train(JSON.parse(JSON.stringify(session))),nodes);
  for (const r of rows) assert.equal(Number(predict(nodes,r.x,r.y)>=.5),r.label);
});
test("check labels cannot affect the learned model", () => {
  const check = {x:.5,y:.5,label:0,split:"check"};
  assert.deepEqual(train({...session,rows:[check,...rows]}),train(session));
  assert.throws(() => validate({...session,rows:[...rows,{...rows[0],split:"check"}]}));
});
test("invalid coordinates, seed, and insufficient labels are rejected", () => {
  assert.throws(() => validate({...session,seed:-1}));
  assert.throws(() => validate({...session,rows:[{...rows[0],x:Infinity}]}));
  assert.throws(() => train({...session,rows:[rows[0]]}));
});
