# NSR development plan

## Final vision in English

NSR studies how locally acting organisms and a changing environment can produce collective computational behaviour. Fire-ant biomimicry supplies roughly 90% of the design inspiration. That figure describes a research priority. Each experiment should identify the particular abstraction it tests and the real-world complexity left outside its scope.

The organism is a rigid designator across worlds. In reciprocal metacircularity by proxy, its activity can influence the environment that compiled it, and the environment mediates what comes back. The researcher can specify an abstract object by behaviour, suggest possible construction paths and ask what evidence or apparatus each requires. Over time, organisms may communicate, use the compiler as an extension through a protocol, and contribute their own transparent intent, plan and assembly processes. The environment controls developmental planning and any context-specific increase in freedom. Preserve enough history for the owner’s later volition model to reinterpret those processes.

## December reconciliation

See [current status and priorities](RESEARCH_STATUS_2026-12-03.md). The original DAG below is intentionally retained; reference completion is not physical or autonomy completion. Proxy and Authority now have a bounded reciprocal reference exchange; Extensions has a declarative grammar proposal/review reference. Assembly has exact temporal and leased collective references, but measured heterogeneous assembly, colony coordination, consolidation and native communication remain open. Preserve the distinction between the stable organism, its context-specific capability, its instantiated architecture and its observed behavior. The operational instrument and [PrismPulse](PRISMPULSE_INTERFACE_STATUS.md) are optional external observation tracks, not prerequisites. Biomedical interoperability is exploratory and subordinate. No change to the dependency graph or authority semantics is implied.

## Development DAG in English

Read each row as requiring completion of **all** the named prerequisites. Parallel branches can be developed independently. The finish is an evaluable research capability. A negative biological or autonomy result still completes the experiment.

| Stage | Requires | Deliverable and acceptance check |
|---|---|---|
| Baseline | Start | **Pin the starting point.** Inventory the existing Prolog predicates, compiler, CLI, database and overnight evidence. Preserve a replayable Windows example. Declare one fire-ant-inspired research target, the abstraction it uses and what biological complexity it leaves open. |
| Evidence | Baseline | **Give Prolog a small evidence vocabulary.** Import one archived c03 trial with its source hash, seed, amplitude, input, decoder and output. Query the observation and its provenance. Preserve unknowns explicitly. A reviewed claim cites observations and scope. A reusable Horn rule additionally records its assumptions, counterexamples and review revision. |
| Authority | Baseline | **Describe identity and contextual authority.** Give an organism a stable identifier across hypothetical worlds. Represent the environment, actor, action, recipient, contract revision and context. Dry-run the same request in two contexts. Return permission, refusal or unresolved authority with a reason. The environment governs access to developmental planning. |
| Worlds | Evidence Authority | **Represent several possible explanations.** Use typed hyperedges when an operation requires several inputs together. Distinguish accessibility, belief, observation, intervention, capability and measured transition. Apply S4 closure only to a declared accessibility relation. Use finite alternatives and explicit unknowns first. A bounded planning view orders steps by time and preserves outcome branches. |
| Proxy | Evidence Authority | **Close one organism–environment exchange.** Start with a labelled fixture of encoded neural activity. A versioned specialist DCG decodes a query, the supervisor consults the contract and returns an encodable answer. Trace signal, interpretation, query author, answer and recipient. Include an ambiguous signal. Later replace the fixture with a compiled organism and expose user-directed signals and change requests through the same protocol. |
| Planning | Worlds | **Plan a discriminating experiment.** The human declares a desired composite, success conditions and candidate routes. Prolog names the missing component, apparatus or test on each route. It records predictions and proposes a short contingent policy. For c03, distinguish endpoint agreement from a within-run switch using a matched transition and reset control. Reanalyse surprising results and preserve alternative paths. |
| Assembly | Planning | **Compile and verify one composite.** Reuse the recursive temporal compiler to assemble small learned or specified circuits. Freeze operands, schedules, resource lifetimes and interface contracts. Independently verify the symbolic result, then measure the assembled substrate. Store disagreement and its conditions. Expose the path and evidence through the existing Workbench. |
| Colony | Proxy Assembly | **Run the first fire-ant-inspired collective experiment.** Use two or more compiled organisms with local sensing, limited actions and a shared simulated environment. As a first abstraction, let each deposit or follow a local cue. Vary cue persistence and compare with a cue-disabled control. Record individual actions, environmental history and group outcomes. Determine whether coordination needs peer messaging, environmental feedback or both by varying those channels independently. Biological fidelity remains an open empirical question. |
| Extensions | Proxy Worlds | **Declare new symbolic capabilities.** Register versioned actions, definitions, domains, reasoning models and DCGs. Bind each grammar interpretation to a declared model and domain. Admit an extension through the environment’s contextual contract. Replay one recorded exchange under two grammar revisions and preserve both interpretations. Let a researcher inspect and revise the proposal through the Workbench. |
| Volition | Extensions Planning | **Make interpretations of intent revisable.** Reserve a versioned interface for the owner’s developing coherent extrapolated volition model. Retain raw signals, attributed intentions, alternatives, authorship, reasons and outcomes. Demonstrate that a second interpretation can coexist with the first. Specify substantive volition semantics with the owner when mature enough to test. |
| Evaluation | Colony Volition | **Evaluate transparent intent, planning and assembly.** In a declared world compare a supervisor-supplied route with an organism-originated route under matched conditions. Attribute each intent, planning step, assembly choice and intervention. Ask whether the organism’s process can be inspected, replayed and challenged. The environment may grant limited additional freedom under a new contextual contract. A refusal, an inconclusive result or continued dependence on the supervisor is a valid experimental outcome. |

## First increment and stopping point

Implement Baseline, Evidence and Authority predominantly in SWI-Prolog. Use the existing simulator and CLI only to read a pinned artifact or replay an existing check. Deliver three demonstrable queries. What did this trial record and under which decoder? Which broader interpretation still needs a test? What may this organism request in this context, and why? Exercise an unknown and a context change. Stop this increment once a human can inspect those answers and follow them to their sources. Budget Worlds and Proxy separately after that review.

Scientific feedback can revisit earlier hypotheses. Represent each revisit as a new revision or a later time-indexed event. The runtime can contain feedback and the scoped accessibility relation can contain cycles. The milestone graph below remains acyclic.

## The same development DAG in Attempto Controlled English

The proper names designate stages. Each “requires” sentence names one direct prerequisite. All incoming requirements apply together. This block is the proposed machine-readable milestone graph.

```text
Baseline is a stage.
Evidence is a stage.
Evidence requires Baseline.
Authority is a stage.
Authority requires Baseline.
Worlds is a stage.
Worlds requires Evidence.
Worlds requires Authority.
Proxy is a stage.
Proxy requires Evidence.
Proxy requires Authority.
Planning is a stage.
Planning requires Worlds.
Assembly is a stage.
Assembly requires Planning.
Colony is a stage.
Colony requires Proxy.
Colony requires Assembly.
Extensions is a stage.
Extensions requires Proxy.
Extensions requires Worlds.
Volition is a stage.
Volition requires Extensions.
Volition requires Planning.
Evaluation is a stage.
Evaluation requires Colony.
Evaluation requires Volition.
```

## Controlled-English statements of purpose

These small examples express the subject of each milestone. Indefinite nouns introduce example entities. They do not grant capabilities or assert that an actual trial occurred. Keep these blocks separate from observed facts and from the dependency block.

**Baseline**

```text
A researcher defines a target. The target has a scope.
```

**Evidence**

```text
An observation identifies a trial. A claim cites an observation. A reviewer reviews the claim.
```

**Authority**

```text
An organism has an identifier. An environment governs a contract. A contract specifies a context.
```

**Worlds**

```text
A world contains a hypothesis. A transition has a source. The transition has a destination. An intervention has a precondition.
```

**Proxy**

```text
A grammar interprets a signal. An interpretation identifies the grammar. A supervisor answers a query.
```

**Planning**

```text
A researcher proposes a route. A route requires a test. A test has a prediction. A result can support a hypothesis.
```

**Assembly**

```text
A compiler assembles a composite. A schedule identifies a resource. A verifier checks the composite.
```

**Colony**

```text
An organism senses a cue. An environment contains the cue. A researcher observes a group.
```

**Extensions**

```text
A domain contains a definition. A grammar identifies a model. An environment evaluates a proposal.
```

**Volition**

```text
An interpretation identifies a signal. A model produces an interpretation. A researcher compares two interpretations.
```

**Evaluation**

```text
A plan has an author. An assembly has a history. An environment evaluates a request. A grant identifies a contract.
```

## Low-workload path from ACE to Prolog

1. Begin with the dependency block. Give each stage name one proper-name entry and use a tiny project lexicon for domain terms. Review the English beside its ACE rendering. Keep examples and scientific observations in separate inputs.
2. When there is a concrete consumer, parse this block with a pinned Attempto Parsing Engine and lexicon. Inspect the paraphrase and discourse representation. Reject unknown names, ambiguous mappings, missing stages and cycles. Only the two milestone sentence patterns need a Prolog mapping initially.
3. Map “Proxy is a stage” to `stage(proxy)` and “Proxy requires Evidence” to `requires(proxy,evidence)`. Handwritten Prolog can query transitive prerequisites. Readiness additionally requires a positive completion record for every direct prerequisite. Verify the edge set against the English table and query several branches. Do not use an ACE assertion as an execution permission.
4. Later select one scoped observation template, one interpretation template and one contract-decision template. Test the mapping in both directions on known, unknown and disputed examples. Keep modalities, hypothetical extensions and revocable permissions in their declared contexts. Extend the translator only when an experiment requires another construction.

The dependency table and ACE edge list were checked for matching edges, a single start and finish, and acyclicity. The ACE text is a draft for parser and lexicon validation. No scientific or developmental authority follows from the roadmap itself.

Attempto reference: [University of Zurich, Attempto resources](https://attempto.ifi.uzh.ch/site/main.php?text=resources%2Fresources.html).
