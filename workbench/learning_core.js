// Two continuous inputs, randomly connected tanh units, one logistic readout.
"use strict";
const Learning = (() => {
  function random(seed) {
    let state = seed >>> 0;
    return () => {
      state = (Math.imul(1664525, state) + 1013904223) >>> 0;
      return state / 4294967296;
    };
  }

  function validate(session) {
    const {version, seed, size, rows} = session;
    if (version !== 1 || !Number.isInteger(seed) || seed < 0 || seed > 4294967295 ||
        !Number.isInteger(size) || size < 2 || size > 32 ||
        !Array.isArray(rows) || rows.length > 1000) throw Error("Invalid session settings.");
    const splits = new Map();
    for (const {x, y, label, split} of rows) {
      if (![x,y].every(n => Number.isFinite(n) && Math.abs(n) <= 1) ||
          ![0,1].includes(label) || !["teach","check"].includes(split))
        throw Error("Invalid example. Coordinates must be between −1 and 1.");
      const key = JSON.stringify([x,y]);
      if (splits.has(key) && splits.get(key) !== split)
        throw Error("A location must stay in one split. Choose a different point.");
      splits.set(key, split);
    }
    return session;
  }

  function grow(seed, size) {
    const rng = random(seed);
    const nodes = [];
    function node(parents) {
      return {parents, weights: parents.map(() => 2*rng()-1), bias: rng()-0.5};
    }
    for (let i = 0; i < size; i++) {
      const parents = [0,1];
      for (let j = 0; j < i; j++) if (rng() < 0.25) parents.push(j+2);
      nodes.push(node(parents));
    }
    nodes.push(node(Array.from({length:size}, (_,i) => i+2)));
    return nodes;
  }

  function forward(nodes, x, y) {
    const values = [x,y];
    for (const [i,n] of nodes.entries()) {
      let z = n.bias;
      n.parents.forEach((p,j) => { z += values[p]*n.weights[j]; });
      values.push(i === nodes.length-1 ? 1/(1+Math.exp(-z)) : Math.tanh(z));
    }
    return values;
  }

  function train(session) {
    validate(session);
    const rows = session.rows.filter(r => r.split === "teach");
    if (new Set(rows.map(r => r.label)).size !== 2) throw Error("Teach at least one A and one B.");
    const nodes = grow(session.seed, session.size);
    const rng = random(session.seed);
    // Bound interaction latency for large imported datasets.
    const epochs = Math.min(80, Math.max(1, Math.floor(8000 / rows.length)));
    for (let epoch = 0; epoch < epochs; epoch++) {
      for (let i = rows.length-1; i > 0; i--) {
        const j = Math.floor(rng()*(i+1));
        [rows[i],rows[j]] = [rows[j],rows[i]];
      }
      for (const {x,y,label} of rows) {
        const v = forward(nodes,x,y);
        const grad = Array(v.length).fill(0);
        grad[v.length-1] = v.at(-1)-label;
        for (let i = nodes.length-1; i >= 0; i--) {
          const n = nodes[i];
          const d = grad[i+2] * (i === nodes.length-1 ? 1 : 1-v[i+2]**2);
          n.parents.forEach((p,j) => {
            grad[p] += d*n.weights[j];
            n.weights[j] -= 0.04*d*v[p];
          });
          n.bias -= 0.04*d;
        }
      }
    }
    return nodes;
  }
  function predict(nodes,x,y) { return forward(nodes,x,y).at(-1); }
  return {grow,train,predict,validate};
})();
if (typeof module !== "undefined") module.exports = Learning;
