"""
symplectic_rf.py — Tier 2 Sub-Symbolic Oscillatory Substrate (V2.5)
Contract target: compiled_organism.py, morpho_kernel.pl, auditor.pl.

Design notes / spec deltas
  (1) Resonator damping, config 'damping_mode' (BRF convention: b<0 decays; update uses pump = b*dt):
        'bandwidth' (default) b = -pi * resonance_bw_hz [1/s]. Sets comb selectivity AND latency:
                    tau = 1/(pi*BW)  (3 Hz -> 106 ms, 1 Hz -> 318 ms).
        'brf'       b = p(omega) - b_margin (Higuchi 2024 boundary for EXPLICIT Euler). This code is a symplectic
                    split with |lambda| = 1 + b*dt, so 'brf' is far more damped than needed.
        'legacy'    b = +legacy_pump (anti-damping; nodes self-oscillate from tiny seeds).
      This scheme is stable for -2 < b*dt < 0 (enforced).
  (2) Fork omega shift: +BAND_SHIFT_HZ (next comb slot), capped below 2x band floor (one octave).
  (3) effective_spectral_rank excludes POLICE / zero-omega nodes.
  (4) Trajectory metrics are fitted PER NODE over each node's own valid history, and a node cannot pass the gate
      until it is node_warmup_ticks dev ticks old. (A shared window length made one fork blind the whole network.)
  (5) Energy has a proportional drain and a cap. Sensory anchors are immune to apoptosis.
  (6) Sensory anchors, config 'anchor_layout': 'first_n' (default; nodes 0..n_anchors-1, one per comb frequency)
      or 'per_clone' (one per clone, at comb slot 'anchor_slot'; slot 1 = 45 Hz).
  (7) SNR, config 'snr_mode': 'legacy' (historical invalid energy ratio; reproduction only), 'x_analytic' (in-band/total on the
      node state x), 'input' (in-band/total on the node's INPUT current). Analytic forms are ~1 for white noise
      (exponentially distributed per draw) and ~N/2 for a coherent tone. A resonator narrows any input, so only
      'input' can tell coherent drive from noise.
  (8) PLV ignores low-amplitude nodes (constant phase would otherwise give PLV = 1).
  (9) Onset detection, config 'onset_mode': 'ols' (default; windowed trend shape gate), 'zgate' (z > z_on for
      onset_k consecutive ticks) or 'cusum' (clipped one-sided CUSUM > onset_h). Both run per node on the
      tick-averaged prediction error against a baseline that freezes under strong evidence; they replace the
      shape conjunct (beta1, r2, accel) of the 4D gate. Detection telemetry: onset_mode/1, onset_report/3.
      A detector cannot separate a blip from a step before its own delay: K / h encode the longest blip to reject.
  (10) Axonal delays (per source). Each node owns one axon: node_delay[j] (integer ms = ticks, dt = 1 ms) is applied to
      the spikes j sends. spike_ring[N, L] with L = max_axonal_delay_ms + 1 holds the last L ticks of spike_f per source;
      the current synaptic input is (W*G) @ delivered, where delivered[j] = spike_ring[j, head - node_delay[j]].
      Default max_axonal_delay_ms = 0 gives L = 1 and delay 0, which is bit-identical to instantaneous propagation.
      Config 'axonal_delay_init': 'zero' (default, no RNG consumed) or 'uniform' (fixed random per-source delay in
      [0, max], the control for polychronous motifs). A DUP fork inherits the parent's delay, mutated by a uniform
      integer in [-delay_mutation_ms, +delay_mutation_ms] and clamped to [0, max]. Kill and fork clear the ring row.
      Eligibility / STDP still use undelayed spike coincidence (learning timing is a separate, open decision).
"""
import torch
import math
import os

CASTE_UNALLOCATED = 0
CASTE_CON        = 1
CASTE_DUP        = 2
CASTE_ERA        = 3
CASTE_POLICE     = 4

Z32 = 32
BAND_SHIFT_HZ = 3.0


def carrier_projection_ratio(samples, omega_rad_ms, dt):
    """Centred least-squares sinusoidal energy / residual energy per node.

    The pseudoinverse handles non-integer cycles and rank-deficient carriers.
    The ratio is capped at 100, with silence reported as zero.
    """
    x = samples.to(torch.float64)
    x = x - x.mean(dim=1, keepdim=True)
    time_ms = torch.arange(x.shape[1], device=x.device, dtype=x.dtype) * (dt * 1000.0)
    phase = omega_rad_ms.to(x.dtype).unsqueeze(1) * time_ms
    basis = torch.stack((torch.cos(phase), torch.sin(phase)), dim=-1)
    basis = basis - basis.mean(dim=1, keepdim=True)
    coef = torch.linalg.pinv(basis) @ x.unsqueeze(-1)
    fitted = (basis @ coef).squeeze(-1)
    total = x.square().sum(dim=1)
    residual = (x - fitted).square().sum(dim=1)
    projected = fitted.square().sum(dim=1)
    ratio = projected / torch.maximum(residual, total * 1e-8).clamp_min(1e-30)
    return torch.where(total > 1e-20, ratio.clamp(0, 100), 0.0).to(samples.dtype)


class MorphogeneticSubstrate:
    def __init__(self, config, device='cpu'):
        self.device = torch.device(device)
        self.cfg = dict(config)
        n = int(config['max_nodes'])
        d = int(config['phasor_dim'])
        self.N = n
        self.D = d
        self.seed_nodes = int(config['seed_nodes'])
        self.band_lo, self.band_hi = config['resonant_band_hz']
        self.max_bridge_latency_ms = int(config.get('max_bridge_latency_ms', 35))
        self.macro_clones = int(config.get('macro_clones', 3))
        self.initial_energy_budget = float(config.get('initial_energy_budget', 19.0))
        self.verified_test_set = str(config.get('verified_test_set', 'temporal_hold_suite_v1'))
        self.verification_tolerance = float(config.get('verification_tolerance', 0.05))
        self.telemetry_mode = str(config.get('telemetry_mode', 'lazy_provenance'))
        self.input_routing = str(config.get('input_routing', 'broadcast'))
        assert self.input_routing in ('broadcast', 'anchors')
        # Fork wiring rule. 'inherit' (default) copies the parent's incoming W/G unchanged.
        # 'carrier_tuned' replaces the child's incoming edges with its k nearest-carrier live CON nodes.
        self.fork_wiring = str(config.get('fork_wiring', 'inherit'))
        assert self.fork_wiring in ('inherit', 'carrier_tuned', 'sibling_coupled')
        self.carrier_tuned_k = int(config.get('carrier_tuned_k', 3))
        assert self.carrier_tuned_k >= 1
        assert self.telemetry_mode in ('lazy_provenance', 'eager_telemetry')

        self.damping_mode = str(config.get('damping_mode', 'bandwidth'))
        assert self.damping_mode in ('legacy', 'brf', 'bandwidth')
        self.legacy_pump = float(config.get('legacy_pump', 15.0))
        self.b_margin = float(config.get('b_margin', 15.0))
        self.resonance_bw_hz = float(config.get('resonance_bw_hz', 3.0))
        self.fork_freq_cap_hz = float(config.get('fork_freq_cap_hz', 2.0 * self.band_lo))
        self.state_clamp = 50.0

        self.anchor_layout = str(config.get('anchor_layout', 'first_n'))
        assert self.anchor_layout in ('first_n', 'per_clone')
        self.n_anchors = int(config.get('n_anchors', 3))
        self.anchor_slot = int(config.get('anchor_slot', 1))

        self.snr_mode = str(config.get('snr_mode', 'legacy'))
        assert self.snr_mode in ('legacy', 'x_analytic', 'input', 'projection', 'projection_input')
        # Historical threshold is retained unless a new protocol sets it explicitly.
        self.growth_snr_threshold = float(config.get('growth_snr_threshold', 3.0))
        if not math.isfinite(self.growth_snr_threshold) or self.growth_snr_threshold < 0:
            raise ValueError('growth_snr_threshold must be finite and nonnegative')
        self.capture_fork_gate = False
        self._last_fork_gate = None

        self.onset_mode = str(config.get('onset_mode', 'ols'))
        assert self.onset_mode in ('ols', 'zgate', 'cusum')
        self.onset_k = int(config.get('onset_k', 6))
        self.onset_z_on = float(config.get('onset_z_on', 3.0))
        self.onset_h = float(config.get('onset_h', 12.0))
        self.onset_cusum_k = float(config.get('onset_cusum_k', 1.0))
        self.onset_z_clip = float(config.get('onset_z_clip', 5.0))
        self.onset_alpha = float(config.get('onset_alpha', 0.05))
        self.onset_baseline_ticks = int(config.get('onset_baseline_ticks', 10))
        self.onset_sigma_abs = float(config.get('onset_sigma_abs', 1e-3))
        self.onset_sigma_rel = float(config.get('onset_sigma_rel', 0.10))
        # Fork fan: one fork event spawns one child per offset (default: a single +3 Hz child, as before).
        self.fork_offsets_hz = tuple(float(v) for v in config.get('fork_offsets_hz', (BAND_SHIFT_HZ,)))
        self.max_forks_per_tick = int(config.get('max_forks_per_tick', 4))
        # If True a child inherits its parent's frozen onset baseline, so a child whose error is still elevated
        # versus the lineage baseline keeps climbing and a child whose error collapses (matched) stops.
        self.onset_inherit_baseline = bool(config.get('onset_inherit_baseline', False))
        self.energy_drain_frac = float(config.get('energy_drain_frac', 0.01))
        self.energy_cap = float(config.get('energy_cap', 50.0))
        self.node_warmup_ticks = int(config.get('node_warmup_ticks', 10))
        self.min_fit_ticks = 4
        self.max_axonal_delay_ms = int(config.get('max_axonal_delay_ms', 0))
        assert self.max_axonal_delay_ms >= 0, "max_axonal_delay_ms must be >= 0"
        self.axonal_delay_init = str(config.get('axonal_delay_init', 'zero'))
        assert self.axonal_delay_init in ('zero', 'uniform')
        self.delay_mutation_ms = int(config.get('delay_mutation_ms', 0))
        # Presynaptic factor of the eligibility trace. 'instant' (default) pairs post with the presynaptic node's
        # spike this tick (original rule). 'delivered' pairs post with the spike that arrives this tick after the
        # axonal delay, so delayed synapses receive temporal credit. Identical when all delays are zero.
        self.elig_presynaptic = str(config.get('elig_presynaptic', 'instant'))
        assert self.elig_presynaptic in ('instant', 'delivered')
        assert self.delay_mutation_ms >= 0, "delay_mutation_ms must be >= 0"

        self.dt = 1e-3
        self.steps_per_dev_tick = 100
        self.tick_count = 0
        self.dev_tick_count = 0
        self.W_win = 10
        self.SNR_win = 100

        # --- Core state ---
        self.ports        = torch.full((n, 4), -1, dtype=torch.int32, device=self.device)
        self.caste        = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.alpha        = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.morph_coords = torch.zeros((n, 3), dtype=torch.float32, device=self.device)
        self.x            = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.y            = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.omega        = torch.zeros(n, dtype=torch.float32, device=self.device)   # rad/ms
        self.b_damp       = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.thresh       = torch.ones(n, dtype=torch.float32, device=self.device)
        self.node_age     = torch.zeros(n, dtype=torch.int32, device=self.device)     # dev ticks lived

        # --- Synaptic ---
        self.W    = torch.zeros((n, n), dtype=torch.float32, device=self.device)
        self.G    = torch.zeros((n, n), dtype=torch.float32, device=self.device)
        self.elig = torch.zeros((n, n), dtype=torch.float32, device=self.device)

        # --- Axonal delays (per source node; see module note 10) ---
        self.delay_len = self.max_axonal_delay_ms + 1
        self.node_delay = torch.zeros(n, dtype=torch.int64, device=self.device)
        self.spike_ring = torch.zeros((n, self.delay_len), dtype=torch.float32, device=self.device)
        self.ring_head = 0
        self._ring_rows = torch.arange(n, device=self.device)
        self.delivered_spikes = torch.zeros(n, dtype=torch.float32, device=self.device)

        # --- Metabolism ---
        self.energy        = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.refract_ticks = torch.zeros(n, dtype=torch.int32, device=self.device)

        # --- Trajectory histories ---
        self.err_history    = torch.zeros((n, self.W_win), dtype=torch.float32, device=self.device)
        self.err_fill_count = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.x_history      = torch.zeros((n, self.SNR_win), dtype=torch.float32, device=self.device)
        self.I_history      = torch.zeros((n, self.SNR_win), dtype=torch.float32, device=self.device)
        self.phase_history  = torch.zeros((n, self.SNR_win), dtype=torch.float32, device=self.device)

        # --- Prevalence / confidence ---
        self.dev_tick_had_spike  = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.dev_tick_spike_ring = torch.zeros((n, 10), dtype=torch.float32, device=self.device)
        self.conf_ewma           = torch.zeros(n, dtype=torch.float32, device=self.device)

        # --- Onset detector state (per node; used when onset_mode != 'ols') ---
        self.onset_mu        = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.onset_var       = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.onset_n         = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.onset_run       = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.onset_S         = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.onset_z         = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.onset_confirmed = torch.zeros(n, dtype=torch.bool, device=self.device)

        # --- Sensory / phasor ---
        self.sensory_mask = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.phi_basis    = torch.randint(0, Z32, (n, d), dtype=torch.uint8, device=self.device)
        k = torch.arange(32, dtype=torch.float32, device=self.device)
        self.cos_lut = torch.cos(2 * math.pi * k / 32.0)

        # --- Local predictive error (carrier-aware demodulation) ---
        self.eta_demod   = 0.005
        self.ref_phase   = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.demod_c     = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.demod_s     = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.local_error = torch.zeros(n, dtype=torch.float32, device=self.device)
        self._err_accum  = torch.zeros(n, dtype=torch.float32, device=self.device)
        self._err_count  = 0

        # --- Equilibrium / telemetry (NaN = undefined: no solved patterns yet) ---
        self.prev_eq_ratio = float('nan')
        self.eq_ratio = float('nan')
        self.energy_spent_this_dev_tick = 0.0
        self.solved_patterns = 0.0
        self._last_metrics = None

    # =====================================================================
    # 1. INITIALISATION
    # =====================================================================
    def instantiate_macro_clones(self, num_clones=3, nodes_per_clone=8):
        total = num_clones * nodes_per_clone
        assert total <= self.N
        freqs_hz = self._harmonic_comb_freqs()
        n_police = 1 if nodes_per_clone >= 2 else 0
        n_con    = nodes_per_clone - n_police

        for c in range(num_clones):
            base = c * nodes_per_clone
            for i in range(n_con):
                idx = base + i
                self._init_con_node(idx, freqs_hz[i % len(freqs_hz)])
                if self.anchor_layout == 'first_n' and idx < self.n_anchors:
                    self.sensory_mask[idx] = True
                elif self.anchor_layout == 'per_clone' and i == self.anchor_slot:
                    self.sensory_mask[idx] = True
            for j in range(n_police):
                self._init_police_node(base + n_con + j)

        con_idx = torch.where(self.caste == CASTE_CON)[0].tolist()
        for i in con_idx:
            for j in con_idx:
                if i != j and torch.rand(1).item() < 0.10:
                    self.W[i, j] = 0.05 * float(torch.randn(1).item())
                    self.G[i, j] = 0.5

        if self.axonal_delay_init == 'uniform' and self.delay_len > 1:
            for i in con_idx:
                self.node_delay[i] = int(torch.randint(0, self.delay_len, (1,)).item())

        print(f"[SUBSTRATE] Instantiated {total} nodes: "
              f"{(self.caste==CASTE_CON).sum().item()} CON, "
              f"{(self.caste==CASTE_POLICE).sum().item()} POLICE")
        print(f"[SUBSTRATE] Sensory anchors: {torch.where(self.sensory_mask)[0].tolist()}")

    def _harmonic_comb_freqs(self):
        lo, hi = int(self.band_lo), int(self.band_hi)
        return [float(f) for f in range(lo, hi + 1, int(BAND_SHIFT_HZ))]

    def _damping_rate(self, omega_rad_ms):
        """b in 1/s for a node with carrier omega (rad/ms), per self.damping_mode."""
        if self.damping_mode == 'legacy':
            b = +self.legacy_pump
        elif self.damping_mode == 'brf':
            dwo = self.dt * float(omega_rad_ms) * 1000.0
            p_w = (-1.0 + math.sqrt(max(0.0, 1.0 - dwo * dwo))) / self.dt
            b = p_w - self.b_margin
        else:
            b = -math.pi * self.resonance_bw_hz
        if b * self.dt <= -2.0:
            raise ValueError(f"b*dt={b*self.dt:.3f} <= -2: unstable for this integrator")
        return b

    def _fork_freq_ok(self, shift_hz=BAND_SHIFT_HZ):
        new_hz = (self.omega + 2.0 * math.pi * shift_hz / 1000.0) * 1000.0 / (2.0 * math.pi)
        return new_hz < self.fork_freq_cap_hz

    def _init_con_node(self, idx, freq_hz):
        self.ports[idx, 3] = CASTE_CON
        self.caste[idx] = CASTE_CON
        self.alpha[idx] = 1.0
        self.omega[idx] = 2.0 * math.pi * freq_hz / 1000.0
        self.thresh[idx] = 1.0
        self.b_damp[idx] = self._damping_rate(self.omega[idx])
        self.energy[idx] = self.initial_energy_budget / max(1, self.seed_nodes)
        self.morph_coords[idx, 0] = float(idx % 4)
        self.morph_coords[idx, 1] = float(idx // 4)

    def _init_police_node(self, idx):
        self.ports[idx, 3] = CASTE_POLICE
        self.caste[idx] = CASTE_POLICE
        self.alpha[idx] = 1.0
        self.omega[idx] = 0.0
        self.thresh[idx] = float('inf')
        self.energy[idx] = self.initial_energy_budget / max(1, self.seed_nodes)

    # =====================================================================
    # 2. FAST LOOP (1 ms)
    # =====================================================================
    def step_oscillators(self, ext_current, dopamine=0.0, drive_mask=None):
        alive = self.alpha > 0.1
        spikes = (self.y >= self.thresh) & alive
        spike_f = spikes.float() * self.alpha

        # Axonal delay line: write this tick's spikes, read each source's spikes from node_delay ticks ago.
        self.spike_ring[:, self.ring_head] = spike_f
        read_idx = torch.remainder(self.ring_head - self.node_delay, self.delay_len)
        delivered = self.spike_ring[self._ring_rows, read_idx]
        self.delivered_spikes = delivered
        I_syn = (self.W * self.G) @ delivered
        if drive_mask is not None:
            route = drive_mask.to(dtype=self.x.dtype)     # explicit per-call routing (probe protocols)
        else:
            route = (self.sensory_mask.float() if self.input_routing == 'anchors'
                     else torch.ones_like(self.x))
        if torch.is_tensor(ext_current):
            I_syn = I_syn + ext_current * route
        else:
            I_syn = I_syn + float(ext_current) * route

        # Anti-phase policing (sync guardrail)
        n_alive = alive.sum().clamp(min=1)
        sync_ratio = spikes.sum().float() / n_alive.float()
        police_current = torch.zeros_like(self.x)
        police_mask = (self.caste == CASTE_POLICE) & alive
        if sync_ratio.item() > 0.85 and police_mask.sum().item() > 0:
            police_current[(self.caste == CASTE_CON) & alive] = -1.5

        # Only CON nodes receive drive: POLICE / unallocated slots are inert.
        I_total = torch.where(self.caste == CASTE_CON, I_syn + police_current, torch.zeros_like(I_syn))
        self.I_history = torch.roll(self.I_history, -1, dims=1)
        self.I_history[:, -1] = I_total

        # Local predictive error: carrier-aware demodulation (predict BEFORE updating)
        is_con_f = (self.caste == CASTE_CON).float() * alive.float()
        cos_r = torch.cos(self.ref_phase)
        sin_r = torch.sin(self.ref_phase)
        pred = 2.0 * (self.demod_c * cos_r + self.demod_s * sin_r)
        self.local_error = (I_total - pred).abs() * is_con_f
        self.demod_c = self.demod_c + self.eta_demod * (I_total * cos_r - self.demod_c)
        self.demod_s = self.demod_s + self.eta_demod * (I_total * sin_r - self.demod_s)
        self.ref_phase = torch.remainder(self.ref_phase + self.omega, 2.0 * math.pi)
        self._err_accum += self.local_error
        self._err_count += 1

        # Symplectic split; pump = b*dt (b<0 decays, b>0 grows), CON nodes only
        is_con = (self.caste == CASTE_CON).float()
        pump = self.b_damp * self.dt * is_con
        y_new = self.y + (pump * self.y + self.omega * self.x + I_total)
        x_new = self.x + (pump * self.x - self.omega * y_new)
        y_new = torch.where(spikes, torch.zeros_like(y_new), y_new)
        self.x = torch.clamp(x_new, -self.state_clamp, self.state_clamp)
        self.y = torch.clamp(y_new, -self.state_clamp, self.state_clamp)

        # Three-factor STDP eligibility
        pre_spikes = delivered if self.elig_presynaptic == 'delivered' else spike_f
        self.elig = 0.95 * self.elig + torch.outer(spike_f, pre_spikes)
        edge_mask = self.W != 0
        G_target = torch.sigmoid(8.0 * (self.elig - 0.15))
        self.G = torch.where(edge_mask, G_target, torch.zeros_like(self.G))

        if torch.is_tensor(dopamine):
            if (dopamine != 0).any():
                delta = 0.01 * dopamine.unsqueeze(1) * self.elig
                self.W = torch.where(edge_mask, self.W + delta, self.W)
        elif float(dopamine) != 0.0:
            delta = 0.01 * float(dopamine) * self.elig
            self.W = torch.where(edge_mask, self.W + delta, self.W)

        phase = torch.atan2(self.y, self.x)
        self.x_history = torch.roll(self.x_history, -1, dims=1)
        self.x_history[:, -1] = self.x
        self.phase_history = torch.roll(self.phase_history, -1, dims=1)
        self.phase_history[:, -1] = phase

        self.dev_tick_had_spike = torch.maximum(self.dev_tick_had_spike, spikes.float())
        self.ring_head = (self.ring_head + 1) % self.delay_len
        self.tick_count += 1
        return spikes

    # =====================================================================
    # 3. DEVELOPMENTAL TICK (100 ms)
    # =====================================================================
    def step_metabolism_and_rewrites(self, local_error, reward_rebate, gamma_explore=0.2):
        alive = self.alpha > 0.1
        le = local_error if torch.is_tensor(local_error) else torch.full_like(self.x, float(local_error))

        # Retrograde metabolic flow, proportional drain, cap. Only live nodes have metabolism.
        direct_gain = float(reward_rebate) * (1.0 - torch.tanh(le)) * alive.float()
        retro_flow = 0.4 * ((self.elig * self.G).T @ direct_gain)
        drain = self.energy_drain_frac * self.energy.clamp(min=0)
        new_energy = (self.energy - 0.02 - drain + direct_gain + retro_flow).clamp(max=self.energy_cap)
        self.energy = torch.where(alive, new_energy, self.energy)
        self.energy_spent_this_dev_tick += ((0.02 + drain) * alive.float()).sum().item()

        # 4D trajectory and spectral metrics (per-node fits)
        metrics = self._compute_dev_tick_metrics(le)
        if self.onset_mode == 'ols':
            shape_ok = (metrics['beta1'] > 0.01) & (metrics['r2'] > 0.80) & (metrics['accel'] > 0.0)
        else:
            shape_ok = self.onset_confirmed
        snr_ok = metrics['snr'] > self.growth_snr_threshold
        plv_ok = metrics['sensory_plv'] > 0.65
        pre_quality = (shape_ok & snr_ok & plv_ok).float()

        prev_conf = self.conf_ewma.clone()
        self.conf_ewma = 0.7 * self.conf_ewma + 0.3 * pre_quality
        conf_trend = self.conf_ewma - prev_conf
        metrics['conf_trend'] = conf_trend

        prev_ok = metrics['prev'] > 0.15
        conf_ok = conf_trend >= 0.0
        pre_gate = (pre_quality > 0) & prev_ok
        gate_pass = pre_gate & conf_ok
        # Per-node warm-up: a newborn node's demodulator needs ~5*tau (1000 ms) to settle.
        age_ok = self.node_age >= self.node_warmup_ticks
        gate_pass = gate_pass & age_ok

        # Low-Hamming vs stochastic fork ranking
        refractory_ok = self.refract_ticks == 0
        energy_ok = self.energy > 1.5
        con = self.caste == CASTE_CON
        freq_ok = self._fork_freq_ok(min(self.fork_offsets_hz))
        cand = alive & refractory_ok & energy_ok & gate_pass & con & freq_ok
        cand_idx = torch.where(cand)[0]

        # Record the actual decision before slot reuse, pruning, or energy splitting.
        # No RNG draws or writes to dynamics are performed by this opt-in trace.
        trace = None
        if self.capture_fork_gate:
            tensors = dict(caste=self.caste, omega=self.omega, alive=alive,
                           refractory_ticks=self.refract_ticks, age=self.node_age,
                           energy=self.energy, onset_confirmed=self.onset_confirmed,
                           shape_ok=shape_ok, snr_pass=snr_ok, sensory_plv_pass=plv_ok,
                           previous_activity_pass=prev_ok, confidence_trend_pass=conf_ok,
                           age_pass=age_ok, refractory_ok=refractory_ok, energy_pass=energy_ok,
                           frequency_cap_pass=freq_ok, gate_pass=gate_pass, fork_candidate=cand)
            trace = dict(state={k:v.detach().clone() for k,v in tensors.items()},
                         metrics={k:v.detach().clone() if torch.is_tensor(v) else v for k,v in metrics.items()},
                         developmental_tick=self.dev_tick_count+1,
                         free_slots=int((self.alpha <= .05).sum().item()),
                         max_forks=self.max_forks_per_tick, ranked=[], events=[], killed=[],
                         snr_threshold=self.growth_snr_threshold)
        self._last_fork_gate = trace

        n_forks = 0
        if len(cand_idx) > 0:
            W_bin = (self.W != 0).float()
            candW = W_bin[cand_idx]
            self_match = (candW.unsqueeze(1) == W_bin.unsqueeze(0)).all(dim=2)
            ham = (candW.unsqueeze(1) != W_bin.unsqueeze(0)).sum(dim=2).float()
            ham = torch.where(self_match, torch.full_like(ham, 1e6), ham)
            edit_dist = ham.min(dim=1).values
            rand_u = torch.rand(len(cand_idx), device=self.device)
            score = (1 - gamma_explore) * torch.exp(-0.5 * edit_dist) + gamma_explore * rand_u
            ranked = cand_idx[torch.argsort(score, descending=True)]
            if trace is not None:
                trace['ranked'] = ranked.tolist()
            free_slots = torch.where(self.alpha <= 0.05)[0].tolist()
            for src in ranked.tolist():
                for off in self.fork_offsets_hz:
                    if n_forks >= self.max_forks_per_tick or not free_slots:
                        break
                    src_hz = float(self.omega[src]) * 1000.0 / (2.0 * math.pi)
                    if src_hz + off >= self.fork_freq_cap_hz:
                        continue
                    tgt = free_slots.pop(0)
                    self._fork_node(src, tgt, shift_hz=off)
                    n_forks += 1
                    if trace is not None:
                        trace['events'].append(dict(source=int(src), target=int(tgt), shift_hz=float(off)))

        # Smooth NCA apoptosis. Sensory anchors are immune: they are the grounding of the whole system.
        # Occupied (not just 'alive'): a node halved to alpha<=0.1 leaves 'alive' but must keep dying to alpha<=0.05,
        # otherwise it stalls as a zombie that is neither active nor freed for reuse.
        occupied = (self.caste != CASTE_UNALLOCATED) & (self.caste != CASTE_ERA)
        dead = ((self.energy <= 0.05) & (self.refract_ticks == 0) & occupied
                & (self.alpha > 0.05) & (~self.sensory_mask))
        self.alpha = torch.where(dead, self.alpha * 0.5, self.alpha)
        fully_dead = (self.alpha <= 0.05) & (self.caste != CASTE_UNALLOCATED) & (self.caste != CASTE_ERA)
        for idx in torch.where(fully_dead)[0].tolist():
            self._kill_node(idx)
            if trace is not None:
                trace['killed'].append(int(idx))

        self.refract_ticks = torch.clamp(self.refract_ticks - 1, min=0)
        self.node_age = torch.where(alive, self.node_age + 1, torch.zeros_like(self.node_age))

        # Domain-relative equilibrium (NaN until a pattern has been solved)
        spectral_rank = self._effective_spectral_rank()
        self.solved_patterns += float(gate_pass.sum().item())
        self.prev_eq_ratio = self.eq_ratio
        if self.solved_patterns > 0:
            self.eq_ratio = (self.energy_spent_this_dev_tick / self.solved_patterns) / max(spectral_rank, 1e-6)
        else:
            self.eq_ratio = float('nan')
        self.energy_spent_this_dev_tick = 0.0
        self.dev_tick_count += 1

        self._last_metrics = {k: (v.clone() if torch.is_tensor(v) else v) for k, v in metrics.items()}
        if self.telemetry_mode == 'eager_telemetry':
            self._write_telemetry('telemetry_facts.pl', self._last_metrics)
        return metrics, int(gate_pass.sum().item()), n_forks

    def _update_onset(self, e):
        """Per-node onset detection on the tick-averaged prediction error e [N].
        Baseline = EWMA mean/variance (cumulative mean at start), updated only on active nodes and frozen while
        evidence is strong. Detection starts after node_warmup_ticks + onset_baseline_ticks of the node's life."""
        e = e.detach()
        active = (self.caste == CASTE_CON) & (self.alpha > 0.1) & (self.node_age >= self.node_warmup_ticks)
        n = self.onset_n.float()
        mu = torch.where(self.onset_n == 0, e, self.onset_mu)
        var = self.onset_var
        floor = torch.maximum(self.onset_sigma_rel * mu.abs(), torch.full_like(mu, self.onset_sigma_abs))
        sd = torch.maximum(torch.sqrt(var), floor)
        z = (e - mu) / sd
        learning = self.onset_n < self.onset_baseline_ticks
        if self.onset_mode == 'zgate':
            flagged = (z > self.onset_z_on) & ~learning
            run = torch.where(flagged, self.onset_run + 1, torch.zeros_like(self.onset_run))
            confirmed = run >= self.onset_k
            freeze = flagged
            S = self.onset_S
        else:
            inc = torch.clamp(z, max=self.onset_z_clip) - self.onset_cusum_k
            S = torch.where(learning, torch.zeros_like(self.onset_S), torch.clamp(self.onset_S + inc, min=0.0))
            confirmed = S > self.onset_h
            freeze = S > 0.5 * self.onset_h
            run = self.onset_run
        a = torch.clamp(1.0 / (n + 1.0), min=self.onset_alpha)
        d = e - mu
        upd = active & ~freeze
        self.onset_mu = torch.where(upd, mu + a * d, torch.where(active, mu, self.onset_mu))
        self.onset_var = torch.where(upd, (1.0 - a) * (var + a * d * d), var)
        self.onset_n = torch.where(active, self.onset_n + 1, self.onset_n)
        self.onset_run = torch.where(active, run, torch.zeros_like(self.onset_run))
        self.onset_S = torch.where(active, S, torch.zeros_like(self.onset_S))
        self.onset_z = torch.where(active, z, torch.zeros_like(z))
        self.onset_confirmed = confirmed & active

    def _snr(self):
        """Carrier metric. Legacy is retained only for historical reproduction.

        Projection is a corrected carrier/residual ratio on x, not physical
        input SNR. Its developmental threshold requires calibration.
        """
        if self.snr_mode in ('projection', 'projection_input'):
            history = self.I_history if self.snr_mode == 'projection_input' else self.x_history
            return carrier_projection_ratio(history, self.omega, self.dt)
        src = self.I_history if self.snr_mode == 'input' else self.x_history
        xh = src - src.mean(dim=1, keepdim=True)
        t_fast = torch.arange(self.SNR_win, dtype=torch.float32, device=self.device) * (self.dt * 1000.0)
        om = self.omega.unsqueeze(1)
        in_p = (xh * torch.cos(om * t_fast.unsqueeze(0))).sum(dim=1)
        quad = (xh * torch.sin(om * t_fast.unsqueeze(0))).sum(dim=1)
        power_in = in_p ** 2 + quad ** 2
        power_total = (xh ** 2).sum(dim=1).clamp(min=1e-8)
        if self.snr_mode == 'legacy':
            power_off = (power_total - power_in).clamp(min=1e-8)
            return torch.clamp(power_in / power_off, max=100.0)
        return power_in / power_total       # E = 1 for white noise; = SNR_win/2 for a coherent tone

    def _compute_dev_tick_metrics(self, local_error_t):
        self.dev_tick_spike_ring = torch.roll(self.dev_tick_spike_ring, -1, dims=1)
        self.dev_tick_spike_ring[:, -1] = self.dev_tick_had_spike
        self.dev_tick_had_spike = torch.zeros_like(self.dev_tick_had_spike)
        prev = self.dev_tick_spike_ring.mean(dim=1)

        self.err_history = torch.roll(self.err_history, -1, dims=1)
        self.err_history[:, -1] = local_error_t.detach()
        self.err_fill_count = (self.err_fill_count + 1).clamp(max=self.W_win)

        zeros = torch.zeros(self.N, device=self.device)
        T = self.W_win
        fill = self.err_fill_count.clamp(min=0, max=T)
        ready = fill >= self.min_fit_ticks
        if not bool(ready.any()):
            return {'beta1': zeros, 'r2': zeros, 'accel': zeros, 'snr': zeros,
                    'sensory_plv': zeros, 'prev': prev, 'conf_trend': zeros,
                    'onset_z': zeros.clone(), 'onset_confirmed': zeros.clone()}

        # Per-node weighted OLS over each node's own valid samples (the last `fill` entries).
        idx = torch.arange(T, dtype=torch.float32, device=self.device).unsqueeze(0)       # [1, T]
        start = (T - fill).unsqueeze(1).float()                                            # [N, 1]
        v = (idx >= start).float()                                                         # [N, T]
        err = self.err_history

        def wfit(m):
            cnt = m.sum(dim=1, keepdim=True).clamp(min=1.0)
            tm = (idx * m).sum(dim=1, keepdim=True) / cnt
            em = (err * m).sum(dim=1, keepdim=True) / cnt
            tv = (((idx - tm) ** 2) * m).sum(dim=1, keepdim=True).clamp(min=1e-8)
            b = ((idx - tm) * (err - em) * m).sum(dim=1, keepdim=True) / tv
            return b, tm, em

        b1, tm, em = wfit(v)
        pred = em + b1 * (idx - tm)
        ss_res = (((err - pred) ** 2) * v).sum(dim=1)
        ss_tot = (((err - em) ** 2) * v).sum(dim=1).clamp(min=1e-8)
        r2 = 1.0 - ss_res / ss_tot
        mid = start + (fill.unsqueeze(1) // 2).float()
        s1, _, _ = wfit(v * (idx < mid).float())
        s2, _, _ = wfit(v * (idx >= mid).float())
        beta1 = torch.where(ready, b1.squeeze(1), zeros)
        r2 = torch.where(ready, r2, zeros)
        accel = torch.where(ready, (s2 - s1).squeeze(1), zeros)

        if self.onset_mode != 'ols':
            self._update_onset(local_error_t)
        snr = self._snr()

        # Internal sensory-anchor PLV (not an independent exogenous reference).
        amp = torch.sqrt(self.x ** 2 + self.y ** 2)
        anchor_mask = self.sensory_mask & (self.alpha > 0.1) & (amp > 0.05)
        if anchor_mask.any():
            ap = self.phase_history[anchor_mask]
            a_mean = torch.atan2(torch.sin(ap).mean(dim=0), torch.cos(ap).mean(dim=0))
            diff = self.phase_history - a_mean.unsqueeze(0)
            sensory_plv = torch.sqrt(torch.cos(diff).mean(dim=1) ** 2 + torch.sin(diff).mean(dim=1) ** 2)
            sensory_plv = torch.where(amp > 0.05, sensory_plv, zeros)
        else:
            sensory_plv = zeros.clone()

        return {'beta1': beta1, 'r2': r2, 'accel': accel, 'snr': snr,
                'sensory_plv': sensory_plv, 'prev': prev, 'conf_trend': zeros.clone(),
                'onset_z': self.onset_z.clone(), 'onset_confirmed': self.onset_confirmed.float()}

    # =====================================================================
    # 4. FORK / KILL / SPECTRAL RANK
    # =====================================================================
    def _reset_node_state(self, idx, keep_caste=False, keep_alpha=False):
        """Wipe per-node histories so a reused slot cannot inherit stale gate state."""
        self.err_history[idx].zero_()
        self.err_fill_count[idx] = 0
        self.x_history[idx].zero_()
        self.I_history[idx].zero_()
        self.phase_history[idx].zero_()
        self.demod_c[idx] = 0.0
        self.demod_s[idx] = 0.0
        self.ref_phase[idx] = 0.0
        self.local_error[idx] = 0.0
        self._err_accum[idx] = 0.0
        self.elig[idx, :].zero_()
        self.elig[:, idx].zero_()
        self.spike_ring[idx].zero_()
        self.conf_ewma[idx] = 0.0
        self.dev_tick_had_spike[idx] = 0.0
        self.dev_tick_spike_ring[idx].zero_()
        self.node_age[idx] = 0
        self.onset_mu[idx] = 0.0; self.onset_var[idx] = 0.0; self.onset_S[idx] = 0.0; self.onset_z[idx] = 0.0
        self.onset_n[idx] = 0; self.onset_run[idx] = 0; self.onset_confirmed[idx] = False
        if not keep_alpha:
            self.alpha[idx] = 0.0
        if not keep_caste:
            self.caste[idx] = CASTE_UNALLOCATED

    def _fork_node(self, src, tgt, shift_hz=BAND_SHIFT_HZ):
        parent_onset = (float(self.onset_mu[src]), float(self.onset_var[src]), int(self.onset_n[src]))
        self._reset_node_state(tgt)
        self.caste[tgt] = self.caste[src]
        self.ports[tgt] = self.ports[src]
        self.alpha[tgt] = 0.6
        self.omega[tgt] = self.omega[src] + 2.0 * math.pi * shift_hz / 1000.0
        self.thresh[tgt] = self.thresh[src]
        self.b_damp[tgt] = self._damping_rate(self.omega[tgt])   # recompute for the child's own omega
        half = self.energy[src] * 0.5
        self.energy[src] = half
        self.energy[tgt] = half
        self.morph_coords[tgt] = self.morph_coords[src] + torch.randn(3, device=self.device) * 0.1
        self.x[tgt] = self.x[src]
        self.y[tgt] = 0.0
        self.W[tgt, :] = self.W[src, :]
        self.W[:, tgt] = self.W[:, src]
        self.G[tgt, :] = self.G[src, :]
        self.G[:, tgt] = self.G[:, src]
        self.W[tgt, tgt] = 0.0
        self.G[tgt, tgt] = 0.0
        if self.fork_wiring == 'carrier_tuned':
            self._rewire_incoming_carrier_tuned(src, tgt)
        elif self.fork_wiring == 'sibling_coupled':
            self._couple_siblings(src, tgt)
        self.node_delay[tgt] = self._mutate_delay(int(self.node_delay[src]))
        self.phi_basis[tgt] = self.phi_basis[src]
        self.refract_ticks[src] = 5
        self.refract_ticks[tgt] = 5
        if self.onset_inherit_baseline:
            self.onset_mu[tgt], self.onset_var[tgt] = parent_onset[0], parent_onset[1]
            self.onset_n[tgt] = max(parent_onset[2], self.onset_baseline_ticks)
        print(f"[FORK] {src} -> {tgt}  (+{shift_hz:g} Hz harmonic shift)")

    def _couple_siblings(self, src, tgt, tol_hz=0.5):
        """Sibling-coupled fork wiring (opt-in via fork_wiring='sibling_coupled').

        Keeps the original inherit rule and adds recurrent edges between the child and every other live CON node
        whose carrier is within tol_hz of the child's carrier (its same-carrier siblings), in both directions.
        Edge weight is the parent's mean nonzero incoming weight, as in the inherit rule. A child with no
        same-carrier sibling gets no extra edges, so the first node at a new carrier is unchanged."""
        row = self.W[src]
        nz = row != 0
        mag = float(row[nz].mean()) if bool(nz.any()) else 0.0
        g_mag = float(self.G[src][nz].mean()) if bool(nz.any()) else 0.5
        cand = (self.caste == CASTE_CON) & (self.alpha > 0.1)
        cand[tgt] = False
        hz = self.omega * 1000.0 / (2.0 * math.pi)
        sib = torch.where(cand & ((hz - hz[tgt]).abs() <= tol_hz))[0]
        if sib.numel() == 0:
            return
        self.W[tgt, sib] = mag
        self.W[sib, tgt] = mag
        self.G[tgt, sib] = g_mag
        self.G[sib, tgt] = g_mag

    def _rewire_incoming_carrier_tuned(self, src, tgt):
        """Option 2 fork rule (opt-in via fork_wiring='carrier_tuned').

        The child's incoming row W[tgt,:] / G[tgt,:] is replaced. Its k nearest-carrier live CON nodes (excluding the
        child) become the presynaptic set. Each new edge carries the parent's mean nonzero incoming weight and mean
        nonzero gain (gain fallback 0.5, the initial value). Outgoing edges W[:,tgt] are unchanged."""
        row = self.W[src]
        nz = row != 0
        mag = float(row[nz].mean()) if bool(nz.any()) else 0.0
        gmag = float(self.G[src][nz].mean()) if bool(nz.any()) else 0.5
        self.W[tgt, :] = 0.0
        self.G[tgt, :] = 0.0
        cand = (self.caste == CASTE_CON) & (self.alpha > 0.1)
        cand[tgt] = False
        if not bool(cand.any()):
            return
        hz = self.omega * 1000.0 / (2.0 * math.pi)
        idx = torch.where(cand)[0]
        d = (hz[idx] - hz[tgt]).abs()
        order = torch.argsort(d, stable=True)[: self.carrier_tuned_k]
        chosen = idx[order]
        self.W[tgt, chosen] = mag
        self.G[tgt, chosen] = gmag

    def _mutate_delay(self, d):
        """Child axonal delay: inherited value plus a bounded uniform integer mutation, clamped to [0, max]."""
        if self.delay_mutation_ms > 0:
            d += int(torch.randint(-self.delay_mutation_ms, self.delay_mutation_ms + 1, (1,)).item())
        return min(max(d, 0), self.max_axonal_delay_ms)

    def _kill_node(self, idx):
        self.W[idx, :].zero_()
        self.W[:, idx].zero_()
        self.G[idx, :].zero_()
        self.G[:, idx].zero_()
        self.x[idx] = 0.0
        self.y[idx] = 0.0
        self.energy[idx] = 0.0
        self._reset_node_state(idx)
        self.caste[idx] = CASTE_ERA
        self.ports[idx] = -1
        self.node_delay[idx] = 0

    def _effective_spectral_rank(self):
        alive = self.alpha > 0.1
        con_omega = self.omega[alive & (self.caste == CASTE_CON) & (self.omega > 0.0)]
        if con_omega.numel() == 0:
            return 1.0
        band = 2.0 * math.pi * BAND_SHIFT_HZ / 1000.0
        return float(max(len(torch.unique(torch.round(con_omega / band).long())), 1))

    # =====================================================================
    # 5. qFHRR (uint8, Z_32)
    # =====================================================================
    def compute_docking_phasor(self, spikes):
        mask = spikes.bool()
        if mask.sum() == 0:
            return torch.zeros(self.D, dtype=torch.uint8, device=self.device)
        angles = self.phi_basis[mask].float() * (2 * math.pi / 32.0)
        mean_angle = torch.atan2(torch.sin(angles).mean(dim=0), torch.cos(angles).mean(dim=0))
        q = torch.round(mean_angle / (2 * math.pi) * 32.0).long() % 32
        return q.to(torch.uint8)

    def qfhrr_bind(self, z_a, z_b):
        return ((z_a.long() + z_b.long()) % 32).to(torch.uint8)

    def qfhrr_unbind(self, z_goal, z_a):
        return ((z_goal.long() - z_a.long()) % 32).to(torch.uint8)

    def qfhrr_similarity(self, z1, z2):
        diff = (z1.long() - z2.long()) % 32
        return float(self.cos_lut[diff].mean().item())

    # =====================================================================
    # 6. TELEMETRY EXPORT
    # =====================================================================
    def export_telemetry_to_prolog(self, path='telemetry_facts.pl', force=False):
        if self.telemetry_mode == 'eager_telemetry' or force:
            if self._last_metrics is None:
                zeros = torch.zeros(self.N, device=self.device)
                self._last_metrics = {k: zeros.clone() for k in
                                      ('beta1', 'r2', 'accel', 'snr', 'sensory_plv', 'prev', 'conf_trend')}
            self._write_telemetry(path, self._last_metrics)

    def _write_telemetry(self, path, m):
        lines = [f"%% morpho telemetry @ tick={self.tick_count}, dev_tick={self.dev_tick_count}\n"]
        for i in range(self.N):
            if int(self.caste[i]) in (CASTE_UNALLOCATED, CASTE_ERA):
                continue
            lines.append(
                f"traj_report({i}, traj("
                f"{float(m['beta1'][i]):.6f}, {float(m['r2'][i]):.6f}, "
                f"{float(m['accel'][i]):.6f}, {float(m['snr'][i]):.6f}, "
                f"{float(m['sensory_plv'][i]):.6f}, {float(m['prev'][i]):.6f}, "
                f"{float(m['conf_trend'][i]):.6f})).\n"
            )
        if self.onset_mode != 'ols' and 'onset_z' in m:
            lines.append(f"onset_mode({self.onset_mode}).\n")
            for i in range(self.N):
                if int(self.caste[i]) != CASTE_CON:
                    continue
                z = float(m['onset_z'][i])
                status = 'confirmed' if float(m['onset_confirmed'][i]) > 0 else ('onset' if z > self.onset_z_on else 'none')
                lines.append(f"onset_report({i}, {status}, {z:.6f}).\n")
        # Axonal delays are emitted only when the delay line is enabled, so default telemetry is unchanged.
        if self.delay_len > 1:
            for i in range(self.N):
                if int(self.caste[i]) in (CASTE_UNALLOCATED, CASTE_ERA):
                    continue
                lines.append(f"axonal_delay({i}, {int(self.node_delay[i])}).\n")
        for i in torch.where(self.sensory_mask)[0].tolist():
            lines.append(f"sensory_anchor({i}).\n")
        rows, cols = torch.where(self.W.detach().cpu() != 0)
        for r, c in zip(rows.tolist(), cols.tolist()):
            lines.append(f"causal_edge({c}, {r}).\n")

        def _fmt_eq(v):
            return "undefined" if math.isnan(v) else f"{v:.6f}"
        lines.append(f"equilibrium_report({_fmt_eq(self.prev_eq_ratio)}, {_fmt_eq(self.eq_ratio)}).\n")
        with open(path, 'w') as f:
            f.writelines(lines)

    # =====================================================================
    # 7. SMOKE TEST
    # =====================================================================
    def run_smoke_test(self, steps_ms=1500, input_amp=0.85):
        print(f"\n=== SMOKE TEST ({steps_ms} ms, input_amp={input_amp}) ===")
        alive = (self.alpha > 0.1)
        alive_count = alive.sum().item()
        print(f"[1] Init: seed_nodes={self.seed_nodes}, alive={alive_count}")
        assert alive_count == self.seed_nodes, f"Expected {self.seed_nodes} alive, got {alive_count}"
        con_alpha = self.alpha[self.caste == CASTE_CON]
        assert torch.allclose(con_alpha, torch.ones_like(con_alpha)), "CON nodes should have alpha=1.0"

        sync_ratios = []
        fork_counts = []
        con_spikes = 0.0
        for step in range(steps_ms):
            t = step * self.dt
            spikes = self.step_oscillators(input_amp * math.sin(2 * math.pi * 45.0 * t), dopamine=0.0)
            con_spikes += spikes[self.caste == CASTE_CON].sum().item()
            alive_now = self.alpha > 0.1
            if alive_now.sum().item() > 0:
                sync_ratios.append((spikes.sum().float() / alive_now.sum().float()).item())
            if (step + 1) % self.steps_per_dev_tick == 0:
                le = self._err_accum / max(1, self._err_count)
                self._err_accum = torch.zeros_like(self._err_accum)
                self._err_count = 0
                _, _, nf = self.step_metabolism_and_rewrites(le, reward_rebate=0.5)
                fork_counts.append(nf)

        assert not torch.isnan(self.x).any(), "NaN in x"
        assert not torch.isnan(self.y).any(), "NaN in y"
        xa = self.x.abs().max().item()
        ya = self.y.abs().max().item()
        print(f"[2] Bounded states: |x|max={xa:.3f}, |y|max={ya:.3f}")
        sat = ((self.x.abs() >= 0.9 * self.state_clamp) | (self.y.abs() >= 0.9 * self.state_clamp)).sum().item()
        print(f"    saturation (>=90% of clamp): {sat} nodes")
        assert sat == 0 and xa < 0.9 * self.state_clamp and ya < 0.9 * self.state_clamp, \
            "Nodes at the clamp: dynamics are clipped, not bounded"

        print(f"[2b] CON spikes: {int(con_spikes)}")
        assert con_spikes > 0, "Substrate is silent: damping, input amplitude and threshold are inconsistent"

        mean_sync = sum(sync_ratios) / max(1, len(sync_ratios))
        max_sync = max(sync_ratios) if sync_ratios else 0.0
        print(f"    sync: mean={mean_sync:.3f}, max={max_sync:.3f}")
        assert mean_sync < 0.85, f"Mean sync {mean_sync:.3f} too high"

        total_forks = sum(fork_counts)
        con_count = (self.caste == CASTE_CON).sum().item()
        print(f"[3] Forks: {total_forks} total (CON now {con_count}, started 21) [info only]")

        m = self._last_metrics
        assert m is not None, "No developmental tick ran: steps_ms must exceed steps_per_dev_tick"
        con = (self.caste == CASTE_CON)
        std_r2 = m['r2'][con].std().item()
        std_beta = m['beta1'][con].std().item()
        print(f"[3c] Per-node discrimination: std(r2)={std_r2:.4f}, std(beta1)={std_beta:.6f}")
        assert std_r2 > 0 and std_beta > 0, "Per-node metrics are identical across nodes"

        noise = torch.randn(self.W_win, device=self.device).unsqueeze(0).expand(self.N, -1)
        tv = torch.arange(self.W_win, device=self.device).float()
        tm = tv.mean()
        tvar = ((tv - tm) ** 2).sum().clamp(min=1e-8)
        nm = noise.mean(dim=1, keepdim=True)
        b1 = ((tv - tm) * (noise - nm)).sum(dim=1) / tvar
        pred = nm + b1.unsqueeze(1) * (tv - tm).unsqueeze(0)
        r2n = 1 - ((noise - pred) ** 2).sum(dim=1) / ((noise - nm) ** 2).sum(dim=1).clamp(min=1e-8)
        r2n_mean = r2n.mean().item()
        print(f"[3b] OLS on a standalone noise array: r2 mean={r2n_mean:.3f} (should be < 0.80)")
        assert r2n_mean < 0.80, f"Noise failed to fail R2: {r2n_mean:.3f}"

        z = torch.randint(0, 32, (self.D,), dtype=torch.uint8, device=self.device)
        rt = self.qfhrr_unbind(self.qfhrr_bind(z, z), z)
        sim = self.qfhrr_similarity(rt, z)
        print(f"[4] qFHRR round-trip similarity: {sim:.4f}")
        assert abs(sim - 1.0) < 1e-3, f"Round-trip failed: {sim}"

        # Write to a scratch directory: the tracked telemetry_facts.pl in the
        # repository is an input to the Prolog inducer tests and must not be
        # overwritten by a smoke run.
        import tempfile
        with tempfile.TemporaryDirectory() as scratch:
            smoke_path = os.path.join(scratch, 'telemetry_facts.pl')
            self.export_telemetry_to_prolog(smoke_path, force=True)
            assert os.path.exists(smoke_path), "telemetry_facts.pl not written"
            print(f"[5] smoke telemetry written to scratch ({os.path.getsize(smoke_path)} bytes)")
        print("=== SMOKE TEST PASSED ===\n")
