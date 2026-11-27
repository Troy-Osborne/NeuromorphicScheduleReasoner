# First gate result: trained damped oscillator versus trained linear

Status: FAILED under the validation-selected protocol. An earlier "pass" is superseded (see section 3).

## 1. Protocol (final)

- Tempo-class task, −10 dB, 333 ms window, 200 training and 100 test trials, three paired seeds.
- Identical architecture for both models: 64 damped oscillators, learnable frequency, damping and coupling, readout
  on per-oscillator quadrature power at each oscillator's own carrier. The only difference is the nonlinearity (tanh
  versus identity).
- Learning rate chosen per model on a validation split carved from the training trials (50 of 200 trials, so the
  final models are trained on 200 trials).
- Learning rate grid {0.003, 0.01}, 150 epochs, full-batch Adam, cross-entropy.
- Test trials were used once, after selection.
- Gate criterion (approved): specialist accuracy at least the linear model's on every seed, and higher on average.

## 2. Result

| Seed | Trained oscillator (test) | Trained linear (test) | Train accuracy (both) |
|---:|---:|---:|---:|
| 0 | 0.850 | 0.930 | 1.00 |
| 1 | 0.870 | 0.900 | 1.00 |
| 2 | 0.880 | 0.930 | 1.00 |
| Mean | 0.867 | 0.920 | |

Gate: FAIL. The linear model is higher on every seed and on average.

Reference: the untrained linear ridge readout on the same dynamics reaches 0.970 on identical trials
(`docs/substrate_decision.md`). Both trained models are below it.

## 3. What changed, and why the earlier pass is void

The first run used a fixed learning rate and no selection. The oscillator passed the criterion (0.52 mean against 0.26),
but the linear baseline sat at chance, so the comparison measured nothing about nonlinearity. The second protocol
selects the learning rate for each model on validation, which removes that asymmetry. The criterion is unchanged; the
selection step is an added protocol requirement and is recorded here.

## 4. What this establishes

- Under fair tuning, a trained nonlinear oscillator does not beat a trained linear model of the same architecture on
  this task at −10 dB. The nonlinearity gives no advantage here.
- Both trained models overfit: training accuracy is 1.00, test accuracy 0.85–0.93. The limit is the training regime
  (200 trials, end-to-end training), not the architecture.
- The untrained linear ridge readout (0.970) beats both trained models, so the best result so far comes from the
  simplest method.

## 5. What this does not establish

- It does not rule out trained oscillators on other tasks, longer sequences, or with more data.
- It does not test composition or binding, which the recommendation's other parts depend on.
- The gate criterion itself (mean and per-seed comparison) is a single task and SNR, three seeds.

## 6. Decision needed

The approved first gate has failed. Options, for you to choose:

1. Stop the trained-specialist path, and keep the linear-readout route as the baseline to beat (the simplest result so far).
2. Revise the training regime (more trials, data augmentation, regularisation) and re-run the same gate. This would be a
   new versioned gate, not a repeat of this one.
3. Move to a different task where the nonlinearity might matter (for example, binding or sequence tasks with
   interactions), and gate the trained oscillator there.
