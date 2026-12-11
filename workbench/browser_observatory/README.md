# Browser Circuit Observatory

[Open the public volunteer experiment](https://nsr-circuit-observatory.politehippo32768.chatgpt.site/). Select **Contribute a batch** to check up to eight circuits. Reload to see contributions from other devices. Download verified results for offline inspection.

## Experiment

For inputs a,b,n,z, compare H(G(a OR b,n),z) with H(G(a XOR b,n),z). Each of G and H ranges over all 16 binary Boolean functions. A gate code stores its truth value at bit 2×left+right. Circuit ID is 16×G+H. Each output is a 16-bit table indexed by binary abnz, least significant bit first. Equal tables mean the context masks the rewrite for every input. The finite campaign closes at 256 distinct pairs.

The client enumerates rows and the server independently evaluates bitwise minterms. Only matching tables are recorded, using a conditional create per versioned pair in an R2 bucket bound as BUCKET. Concurrent repeats count once. The public endpoint accepts fixed-size receipts only. The application stores circuit results without volunteer identifiers. This pilot has no access to the private worker queue or native evidence ledger. It measures exact Boolean behaviour. Simulator-level equivalence and distributed speedup require separate experiments.

## Reproduce offline

From this directory with Node 22 or later, run `node build.mjs` then `node test.mjs`. The tests compare all 256 cases and check duplicate receipts, invalid input, request size limits and JSON export using an in-memory bucket. No dependencies or remote service are required. The generated Worker entry is `dist/server/index.js`.

## Minimum detection probes

Run `python probe_search.py --all-rewrites` in this directory for a bounded offline study with standard Python 3. Add the browser export filename as a positional argument to replay it. Run `python -m unittest -v test_probe_search` for regression checks. The runner prints a JSON report and exits. Partial exports report missing IDs. The experiments always enumerate the full reference catalogue separately.

The search selects a minimum hitting set of input rows over all nonzero before/after difference tables. An omitted probe's witness shows which circuit would then be missed. The fixed rewrite is OR to XOR. The extension compares independent downstream control inputs with feeding the same control to both gates, and optionally enumerates all 120 unordered source rewrites. A minimum set is chosen per rewrite and wiring. In shared mode the fourth input is ignored. The checked-in report records a replay of the completed volunteer export and separately generated reference results.

## Reusable controller campaign

The source now includes an opt-in second campaign for scalar control policies. See [asset import and capability injection](../../docs/REUSABLE_CAPABILITIES_V1.md). Deployment is separate from source changes.

## Three-stage composition and bounded volunteer sessions

The new /research page opens from an explicit link in a separate tab/window.
Opening it does not start research. Select 5/15/30% approximate duty-cycle
target for one worker, 8/16/32/64 shards, and 1/5/15 minutes. It stops on
hidden/pagehide, explicit stop, deadline, exhausted catalogue or error; no
auto-resume. The worker is terminated and pending fetches aborted, though
already-submitted requests may be committed. Limits are cooperative and
local, not OS CPU quotas. No arbitrary scripts, personal data or sensors.

The exact campaign tests H3(H2(H1(a OR b,n),z),q) versus the XOR source.
Shared mode uses n at all three downstream stages. Shard IDs 0..255
select first two gate codes in independent mode, 256..511 in shared mode.
Each shard contains 16 unsigned 32-bit difference masks for the final
gate codes, rows abnzq. Zero masks mean exact equivalence under this
finite wiring. A separate bitwise reference replays every submission.
512 versioned conditional creates cover 8192 cases; duplicates do not
add knowledge. This is a finite experiment, not physical composition,
proof of speedup, or an endless autonomous campaign. Existing campaigns
retain their keys. No credentials or private task access.

The optional preference lab presents six explicit pair comparisons among
four scalar control policies and updates a local win/loss ranking. The
choices stay in page memory until the user explicitly exports them; no
upload, tracking, profiling, sensor input, neural model mutation or
automatic admission. Reset clears local choices; exported files remain
under user control.

Public pages must be kept independent of private product development and
human training data. Only public, synthetic allowlisted jobs are exposed.
Future helpers are reviewed optional downloads, capability scoped and
source/hash pinned; no automatic installation, arbitrary downloaded code
or access to LAN resources. Trusted private product experiments use
separate restricted queues, credentials and artifact stores; trust does
not guarantee confidentiality. No AdSense in the research window:
do not ask contributors to watch/refresh/click ads to fund research, or
link contribution rewards to impressions. Any monetised editorial pages
require separate policy and privacy review.

## Private VPS/browser preview (Node 22)

From a fresh checkout:

    cd workbench/browser_observatory
    node build.mjs
    node preview.mjs ~/nsr-browser-ledger 8094

The preview uses the same API and separate local immutable receipt files,
replays stored receipts at startup and refuses malformed or unexpected
files. It binds only to 127.0.0.1. One process per ledger; do not remove
the .owner directory while the process is active. After a crash inspect
the state, pending files and process before explicitly recovering. No
public deployment, nginx changes or internet exposure.

On your own device use an existing SSH tunnel:

    ssh -N -L 127.0.0.1:8094:127.0.0.1:8094 OWNER@VPS

Then open http://127.0.0.1:8094/research . No research starts until you
choose Start. The file ledger is separate from the public hosted R2
campaign and private native queue; no automatic transfer. This is a
bounded private preview, not a hardened public service. Public ingress
needs reviewed HTTPS, rate limits, privacy policy and operator consent.
The unit/integration test is node preview-test.mjs after node build.mjs.
