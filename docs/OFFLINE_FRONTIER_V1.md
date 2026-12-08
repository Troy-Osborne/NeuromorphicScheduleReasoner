# LLM-independent research frontier V1

A first executable slice of issue #90. Reuses V2 partial Boolean episodes rather than building another scientific engine. Prolog decides which investigation policy to use, given recorded outcome, probe and CPU costs; Python provides bounded execution and durable evidence. No LLM/network calls. This is not an eight-hour validation, a general research engine, a physical claim or a distributed worker coordinator.

## Operation (Linux, SWI-Prolog and Python stdlib only)

From repo root, using a fresh writable data folder:

    python -B -m workbench.offline_frontier run /tmp/nsr-frontier-v1 --max-jobs 18 --seconds 600
    swipl -q -s workbench/frontier_http.pl -g frontier_http:cli -t halt -- /tmp/nsr-frontier-v1/status.json 8090

Open http://127.0.0.1:8090/status on the same host; this is a native Prolog JSON snapshot, not the existing browser workbench. No authentication, do not expose, reverse proxy or forward this endpoint. No public network binds and no write operations. A future private authenticated interface and public projection use different authority boundaries. Do not pass a secret-bearing snapshot.

Each size stratum first measures all three policies, then chooses lowest mean observed configured loss. Loss = probe_cost * probes + cpu_cost * measured CPU seconds + unresolved_cost * unresolved indicator. Defaults are illustrative, not calibrated. New development seeds, not a holdout, and unpaired adaptive allocation cannot prove superiority. Retain unknown outcomes. Max 36 distinct jobs, 5 probes each, at most 60 seconds per subprocess; per-invocation wall budget (up to 28800 seconds) includes policy decisions and replay. It is not a total cumulative time budget across restarts. A STOP file pauses before the next job; remove it to continue with identical args. An OS-released exclusive local lock prevents simultaneous coordinators. Intent and result records are separately committed; an orphan intent blocks rather than reruns an uncertain dispatch. Resume replays decisions from stored context and refuses changed source/configuration. Manual review of orphan intents required (start a fresh run if necessary); no automatic recovery of incomplete scientific episodes. Status is an atomic cached snapshot, not a heartbeat.

Full case and decision records remain local. The snapshot provides an LLM-independent catch-up view with explicit scope, remaining budget and summaries. No automatic deployment, physical promotion, mutation of reviewed knowledge, or source rewriting. Next: independent verifier for recorded results, append-only scoped evidence integration, varied investigation objectives, shared leasing and authenticated native HTTP. Existing mailbox remains available; no deployment is implied.
