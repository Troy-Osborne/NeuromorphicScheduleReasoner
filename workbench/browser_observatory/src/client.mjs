export function evaluate(id) {
  const tables = [0, 0];
  function gate(code, left, right) {
    return (code >> (left * 2 + right)) & 1;
  }
  for (let row = 0; row < 16; row++) {
    const a = row >> 3, b = (row >> 2) & 1, n = (row >> 1) & 1, z = row & 1;
    [a | b, a ^ b].forEach((signal, variant) => {
      const inner = gate(id >> 4, signal, n);
      tables[variant] |= gate(id & 15, inner, z) << row;
    });
  }
  return tables;
}
