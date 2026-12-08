# Browser Circuit Observatory

[Open the public volunteer experiment](https://nsr-circuit-observatory.politehippo32768.chatgpt.site/). Select **Contribute a batch** to check up to eight circuits. Reload to see contributions from other devices. Download verified results for offline inspection.

## Experiment

For inputs a,b,n,z, compare H(G(a OR b,n),z) with H(G(a XOR b,n),z). Each of G and H ranges over all 16 binary Boolean functions. A gate code stores its truth value at bit 2×left+right. Circuit ID is 16×G+H. Each output is a 16-bit table indexed by binary abnz, least significant bit first. Equal tables mean the context masks the rewrite for every input. The finite campaign closes at 256 distinct pairs.

The client enumerates rows and the server independently evaluates bitwise minterms. Only matching tables are recorded, using a conditional create per versioned pair in an R2 bucket bound as BUCKET. Concurrent repeats count once. The public endpoint accepts fixed-size receipts only. The application stores circuit results without volunteer identifiers. This pilot has no access to the private worker queue or native evidence ledger. It measures exact Boolean behaviour. Simulator-level equivalence and distributed speedup require separate experiments.

## Reproduce offline

From this directory with Node 22 or later, run `node build.mjs` then `node test.mjs`. The tests compare all 256 cases and check duplicate receipts, invalid input, request size limits and JSON export using an in-memory bucket. No dependencies or remote service are required. The generated Worker entry is `dist/server/index.js`.
