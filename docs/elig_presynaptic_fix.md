# Presynaptic eligibility fix (elig_presynaptic)

Config: `elig_presynaptic` in {'instant' (default), 'delivered'}.

- `instant`: original rule, `elig += outer(spike_f, spike_f)`. Pairs post and presynaptic spikes from the same tick.
- `delivered`: `elig += outer(spike_f, delivered)`. Pairs post with the presynaptic spike that arrives this tick after
  the axonal delay, so delayed synapses receive temporal credit.

Identical when all delays are zero (`delivered == spike_f`), so existing results are unaffected by default.

Tests (test_axonal_delay.py):
- test_elig_delivered_zero_delay_bit_identical: eligibility and gains bit-identical across 500 ms with zero delays.
- test_elig_delivered_nonzero_delay_credits_delayed_synapse: A spikes at 10 ms, 5 ms delay, T spikes at 15 ms. The
  delivered rule credits A->T; the instant rule leaves it at zero.
- test_elig_presynaptic_rejects_unknown_mode.

Full suite passes with `--require-prolog`.

Note: this change affects learning only where delays are non-zero. The C1–C5 ablations that use delays need this flag
set to 'delivered' for the delay arms, or the delay arms cannot show a learning effect.
