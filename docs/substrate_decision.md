# Matched linear control and substrate recommendation

Status: the matched test is complete. The recommendation is a judgement, labelled as one, with the parts that cannot
be measured stated separately.

## 1. Matched linear control (decisive test)

Harness: `experiments/linear_matched_control.py`. Same fixed reservoir carriers and per-node damping as the substrate,
same trials, same quadrature features, same ridge readout. The only difference: the dynamics are purely linear,
uncoupled resonators. Window 333 ms, drive 0.05, 200 train and 100 test trials, three seeds.

| SNR | Substrate (quadrature readout) | Linear matched control | Paired difference (linear minus substrate), per seed |
|---:|---:|---:|---|
| 0 dB | 1.000 (1.00, 1.00, 1.00) | 1.000 (1.00, 1.00, 1.00) | 0.00, 0.00, 0.00 |
| −10 dB | 0.907 (0.93, 0.87, 0.92) | 0.970 (0.97, 0.97, 0.97) | +0.04, +0.10, +0.05 |

Reading: on this task the substrate's nonlinearity and coupling contribute nothing. At −10 dB the linear control is
better in every seed. The substrate does not contribute to the tempo-class task, and it costs accuracy at low SNR.

Limits of this test:
- One task, one window length (333 ms), one drive amplitude (0.05), three seeds, 100 test trials per seed.
- The control uses exact exponential resonator updates. The substrate uses its own integrator. Some of the gap could
  be integrator difference rather than nonlinearity. This is a limitation to close, not a reason to discount the result.
- The control is untrained, like the substrate. A trained linear model would be the stronger baseline (see section 3).

## 2. What the test rules out

- Claiming that the current growth-based oscillator substrate adds computation on this task.
- Using the tempo-class task as evidence for the substrate. Any future substrate must beat the linear matched control
  on the same trials, or it is not contributing.

It does not rule out the substrate on tasks where nonlinear saturation or coupling is needed (for example, binding or
composition). Those have not been tested.

## 3. Recommendation

**Shortest path to a substrate that can carry the long-term vision: a gradient-trained, damped oscillatory specialist
inside a fixed topology, composed by binding, with the existing epistemic gates applied to promotion.**

Concretely:

1. Specialist = a small damped oscillator layer (coRNN-style), parameterised with the damping constraint we already
   use (b < 0), trained by gradient descent on its own task only.
2. Freeze each specialist after training. Composition happens at a rendezvous by binding (the existing
   quadrature/QFHRR code), not by merging weights. This keeps the zero-interference property.
3. Keep the promotion gates (epistemic, MDL, shadow twin) as evaluation of specialists, not as training signals.
4. Keep growth out of the critical path. Growth becomes a topology search over specialist architectures later,
   after a trained specialist beats the linear baseline.

Why this path, compared with the alternatives:

| Option | Evidence it works on sequences | Fit with our invariants | Mechanisms still unproven | Cost to reach a test |
|---|---|---|---|---|
| Keep growth-based substrate | None on our tasks; growth blocked at 45 Hz | Full | Growth trigger, starvation, pool readout, carrier climb | High, open-ended |
| Trained oscillatory specialists (this recommendation) | Yes, in the coRNN and LinOSS literature (from memory, to verify) | Needs one reinterpretation (see 4) | Binding fidelity, training stability, composition | Low: a few days to a first gate |
| Hypergraph oscillators | None for our tasks | Full | Whether group coupling helps at all | Medium, research |
| Resonator networks alone | Strong for binding, not for sequence processing | Full | Sequence processing | Medium |

The recommendation keeps most of the work already done. The damping constraint, the quadrature readout, the controls,
the gates, the protocol discipline and the registry all carry over. What it drops for now is the growth-driven
carrier mechanism, which has not produced a carrier above 45 Hz in any configuration measured.

First gate for this path: a trained damped oscillator specialist must beat the trained linear baseline on paired seeds
at −10 dB on the tempo task. If it does not, the oscillatory choice itself is in question, and the next step is the
resonator-network route.

## 4. One invariant needs your decision

Invariant 2 forbids cross-network backprop, which is what keeps specialists composable. It does not clearly forbid
gradient training inside a single specialist. The recommendation depends on that reading. Recommended wording: "no
gradient flows between specialists; each specialist may be trained locally on its own task, then frozen." This is a
change to a non-negotiable, so it needs your sign-off.

## 5. What cannot be compared

These parts have no comparable working system that we know of, so no recommendation can be backed by a benchmark:

- **Self-assembly and polymorphic competition.** The growth mechanism has no published analogue that we can use as
  a reference. The fire-ant rafts are a biological inspiration (Mlot, Tovey and Hu, 2011, from memory), not a
  computational precedent.
- **The epistemic and sovereignty layer.** Shadow twins, leased contracts and human sign-off have no baseline in the
  literature we know. They are design commitments, and their value is not measurable yet.
- **Long-horizon behaviour.** Nothing here tests recursive self-improvement. The gates can be tested for correctness,
  but not for whether the resulting system is aligned in the sense the vision intends.
- **Compute and energy.** The oscillator advantages in the vision (sparse, local, asynchronous) are not measured here.
  A dense trained oscillator layer on a GPU may be far cheaper to run than a growing spiking substrate, and we have not
  compared them.
- **Literature transfer.** Results from coRNN and LinOSS (from memory) are on benchmark sequence tasks, not on
  rendezvous or composition. Their success does not predict ours.

## 6. Simplicity

"Simplest" here means the fewest unproven mechanisms, not the least code. The recommended path has two unproven
mechanisms (binding fidelity and training stability) against at least five in the current path. It also reuses the
measurement and gating discipline, which is the part we most want to keep.

## 7. Decisions needed

1. Approve the reinterpretation of invariant 2 in section 4.
2. Approve growth being moved off the critical path, and kept as a later topology search.
3. Approve the first gate in section 3 as the next step.
