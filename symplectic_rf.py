"""
symplectic_rf.py — Tier 2 Sub-Symbolic Oscillatory Substrate (V2.5)
Contract target: compiled_organism.py, morpho_kernel.pl, auditor.pl.

Notes on spec deltas (flagged before M3):
  (1) b_damp sign: spec formula b_damp*y with b_damp=-15 produces *decay*.
      "Negative damping" intended as pumping -> pump = -b_damp/1000 per step.
  (2) Fork omega shift: spec says *1.25, which takes children off the
      orthogonal harmonic comb. Shift by +3 Hz (=Δω0) instead, so FDM holds.
  (3) effective_spectral_rank explicitly defined below.
  (4) err_history uses only filled entries (err_fill_count), avoiding bias
      from zero padding during the first dev ticks.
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
BAND_SHIFT_HZ = 3.0  # harmonic comb spacing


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
        # 'broadcast': external input drives every CON node (legacy, default).
        # 'anchors': external input reaches only sensory anchors; others get it via synapses.
        self.input_routing = str(config.get('input_routing', 'broadcast'))
        # Resonator damping (BRF convention: b < 0 decays, b > 0 grows; update uses pump = b*dt).
        #  'legacy'    : b = +legacy_pump (anti-damping; nodes self-oscillate, bounded only by reset/clamp)
        #  'brf'       : b = p(omega) - b_margin, p = BRF divergence boundary for explicit Euler (Higuchi 2024)
        #  'bandwidth' : b = -pi * resonance_bw_hz (half-power bandwidth). Stable for any b < 0 in THIS
        #                symplectic scheme (|lambda| = 1 + b*dt), so damping is a selectivity/latency choice.
        self.damping_mode = str(config.get('damping_mode', 'bandwidth'))
        assert self.damping_mode in ('legacy', 'brf', 'bandwidth')
        self.legacy_pump = float(config.get('legacy_pump', 15.0))
        self.b_margin = float(config.get('b_margin', 15.0))
        self.resonance_bw_hz = float(config.get('resonance_bw_hz', 3.0))
        # Forks may not climb past one octave above the band floor (avoids harmonic aliasing).
        self.fork_freq_cap_hz = float(config.get('fork_freq_cap_hz', 2.0 * self.band_lo))
        self.state_clamp = 50.0
        assert self.input_routing in ('broadcast', 'anchors')
        assert self.telemetry_mode in ('lazy_provenance', 'eager_telemetry')

        self.dt = 1e-3                 # seconds, nominal
        self.steps_per_dev_tick = 100  # 100 ms developmental tick
        self.tick_count = 0
        self.dev_tick_count = 0

        self.W_win = 10     # dev-tick rolling window for slope/r2/accel
        self.SNR_win = 100  # fast-loop window for SNR and PLV

        # --- Core state ---
        self.ports       = torch.full((n, 4), -1, dtype=torch.int32, device=self.device)
        self.caste       = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.alpha       = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.morph_coords = torch.zeros((n, 3), dtype=torch.float32, device=self.device)
        self.x           = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.y           = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.omega       = torch.zeros(n, dtype=torch.float32, device=self.device)  # rad/ms
        self.b_damp      = torch.full((n,), -15.0, dtype=torch.float32, device=self.device)
        self.thresh      = torch.ones(n, dtype=torch.float32, device=self.device)

        # --- Synaptic ---
        self.W    = torch.zeros((n, n), dtype=torch.float32, device=self.device)
        self.G    = torch.zeros((n, n), dtype=torch.float32, device=self.device)
        self.elig = torch.zeros((n, n), dtype=torch.float32, device=self.device)

        # --- Metabolism ---
        self.energy        = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.refract_ticks = torch.zeros(n, dtype=torch.int32, device=self.device)

        # --- Trajectory histories ---
        self.err_history     = torch.zeros((n, self.W_win), dtype=torch.float32, device=self.device)
        self.err_fill_count  = torch.zeros(n, dtype=torch.int32, device=self.device)
        self.x_history       = torch.zeros((n, self.SNR_win), dtype=torch.float32, device=self.device)
        self.phase_history   = torch.zeros((n, self.SNR_win), dtype=torch.float32, device=self.device)

        # --- Prevalence / confidence ---
        self.dev_tick_had_spike   = torch.zeros(n, dtype=torch.float32, device=self.device)
        self.dev_tick_spike_ring  = torch.zeros((n, 10), dtype=torch.float32, device=self.device)
        self.conf_ewma            = torch.zeros(n, dtype=torch.float32, device=self.device)

        # --- Sensory / phasor ---
        self.sensory_mask = torch.zeros(n, dtype=torch.bool, device=self.device)
        self.phi_basis    = torch.randint(0, Z32, (n, d), dtype=torch.uint8, device=self.device)
        k = torch.arange(32, dtype=torch.float32, device=self.device)
        self.cos_lut = torch.cos(2 * math.pi * k / 32.0)

        # --- Local predictive error (per node, see step_oscillators) ---
        self.eta_demod   = 0.005                                   # per ms, tau = 200 ms
        self.ref_phase   = torch.zeros(n, dtype=torch.float32, device=self.device)  # node-local carrier phase
        self.demod_c     = torch.zeros(n, dtype=torch.float32, device=self.device)  # low-passed I*cos
        self.demod_s     = torch.zeros(n, dtype=torch.float32, device=self.device)  # low-passed I*sin
        self.local_error = torch.zeros(n, dtype=torch.float32, device=self.device)
        self._err_accum  = torch.zeros(n, dtype=torch.float32, device=self.device)
        self._err_count  = 0

        # --- Equilibrium / telemetry ---
        # NaN = undefined (no solved patterns yet). Reported as 'undefined', never as a number.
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
                if idx < 3:
                    self.sensory_mask[idx] = True
            for j in range(n_police):
                self._init_police_node(base + n_con + j)

        con_idx = torch.where(self.caste == CASTE_CON)[0].tolist()
        for i in con_idx:
            for j in con_idx:
                if i != j and torch.rand(1).item() < 0.10:
                    self.W[i, j] = 0.05 * float(torch.randn(1).item())
                    self.G[i, j] = 0.5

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
            return +self.legacy_pump
        if self.damping_mode == 'brf':
            dwo = self.dt * float(omega_rad_ms) * 1000.0            # delta*omega, dimensionless
            p_w = (-1.0 + math.sqrt(max(0.0, 1.0 - dwo * dwo))) / self.dt
            return p_w - self.b_margin
        return -math.pi * self.resonance_bw_hz

    def _fork_freq_ok(self):
        new_hz = (self.omega + 2.0 * math.pi * BAND_SHIFT_HZ / 1000.0) * 1000.0 / (2.0 * math.pi)
        return new_hz < self.fork_freq_cap_hz

    def _init_con_node(self, idx, freq_hz):
        self.ports[idx, 3] = CASTE_CON
        self.caste[idx] = CASTE_CON
        self.alpha[idx] = 1.0
        self.omega[idx] = 2.0 * math.pi * freq_hz / 1000.0  # rad/ms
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
    def step_oscillators(self, ext_current, dopamine=0.0):
        alive = self.alpha > 0.1
        spikes = (self.y >= self.thresh) & alive
        spike_f = spikes.float() * self.alpha

        I_syn = (self.W * self.G) @ spike_f
        route = (self.sensory_mask.float() if self.input_routing == 'anchors'
                 else torch.ones_like(self.x))
        if torch.is_tensor(ext_current):
            I_syn = I_syn + ext_current * route
        else:
            I_syn = I_syn + float(ext_current) * route

        # Anti-phase policing (sync guardrail)
        n_alive = alive.sum().clamp(min=1)
        sync_ratio = spikes.sum().float() / n_alive.float()
        police_mask = (self.caste == CASTE_POLICE) & alive
        if sync_ratio.item() > 0.85 and police_mask.sum().item() > 0:
            con_alive = (self.caste == CASTE_CON) & alive
            police_current = torch.zeros_like(self.x)
            police_current[con_alive] = -1.5
        else:
            police_current = torch.zeros_like(self.x)
        # Only CON nodes receive drive: POLICE and unallocated slots are inert (they would otherwise
        # integrate the input undamped and unreset until they hit the clamp).
        I_total = torch.where(self.caste == CASTE_CON, I_syn + police_current, torch.zeros_like(I_syn))

        # Local predictive error eps_i via carrier-aware demodulation (Step 1).
        # The node's own phase accumulator (advances at its omega) supplies the carrier
        # reference. Predict BEFORE updating with I(t), so the error is causal.
        # An EWMA of raw input averages a 45 Hz carrier to ~0 and cannot see frequency shifts.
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

        # Symplectic Euler (semi-implicit).
        # pump = -b_damp/1000  (per-step anti-damping; see module docstring note 1)
        # Pump is applied to CON nodes only. POLICE nodes are inert by design
        # (thresh=inf, omega=0); pumping them grows y exponentially to the clamp.
        is_con = (self.caste == CASTE_CON).float()
        pump = self.b_damp * self.dt * is_con        # b>0 grows (legacy), b<0 decays
        y_new = self.y + (pump * self.y + self.omega * self.x + I_total)
        x_new = self.x + (pump * self.x - self.omega * y_new)
        y_new = torch.where(spikes, torch.zeros_like(y_new), y_new)
        self.x = torch.clamp(x_new, -self.state_clamp, self.state_clamp)
        self.y = torch.clamp(y_new, -self.state_clamp, self.state_clamp)

        # Three-factor STDP eligibility
        self.elig = 0.95 * self.elig + torch.outer(spike_f, spike_f)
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

        # Fast histories
        phase = torch.atan2(self.y, self.x)
        self.x_history     = torch.roll(self.x_history, -1, dims=1)
        self.x_history[:, -1] = self.x
        self.phase_history = torch.roll(self.phase_history, -1, dims=1)
        self.phase_history[:, -1] = phase

        self.dev_tick_had_spike = torch.maximum(self.dev_tick_had_spike, spikes.float())
        self.tick_count += 1
        return spikes

    # =====================================================================
    # 3. DEVELOPMENTAL TICK (100 ms)
    # =====================================================================
    def step_metabolism_and_rewrites(self, local_error, reward_rebate, gamma_explore=0.2):
        alive = self.alpha > 0.1
        le = local_error if torch.is_tensor(local_error) else torch.full_like(self.x, float(local_error))

        # Retrograde metabolic flow
        direct_gain = float(reward_rebate) * (1.0 - torch.tanh(le)) * alive.float()
        retro_flow  = 0.4 * ((self.elig * self.G).T @ direct_gain)
        self.energy = self.energy - 0.02 + direct_gain + retro_flow
        self.energy_spent_this_dev_tick += (0.02 * alive.float()).sum().item()

        # Metrics (also rolls err_history and dev_tick_spike_ring)
        metrics = self._compute_dev_tick_metrics(le)

        # Sub-gates (5 of the 7 components)
        pre_quality = (
            (metrics['beta1'] > 0.01) &
            (metrics['r2'] > 0.80) &
            (metrics['accel'] > 0.0) &
            (metrics['snr'] > 3.0) &
            (metrics['sensory_plv'] > 0.65)
        ).float()

        # Confidence EWMA + trend
        prev_conf = self.conf_ewma.clone()
        self.conf_ewma = 0.7 * self.conf_ewma + 0.3 * pre_quality
        conf_trend = self.conf_ewma - prev_conf
        metrics['conf_trend'] = conf_trend

        # Full gate
        pre_gate = (pre_quality > 0) & (metrics['prev'] > 0.15)
        gate_pass = pre_gate & (conf_trend >= 0.0)
        # Warm-up: the demodulation predictor settles in ~5*tau = 1000 ms (10 dev ticks).
        # Gating during convergence would treat the startup transient as a regime change.
        if self.dev_tick_count < 10:
            gate_pass = torch.zeros_like(gate_pass)

        # Fork candidates
        cand = (
            alive &
            (self.refract_ticks == 0) &
            (self.energy > 1.5) &
            gate_pass &
            (self.caste == CASTE_CON)
        )
        cand = cand & self._fork_freq_ok()
        cand_idx = torch.where(cand)[0]

        n_forks = 0
        if len(cand_idx) > 0:
            W_bin = (self.W != 0).float()
            candW = W_bin[cand_idx]
            # Hamming to every other node's W row; self-match -> large
            self_match = (candW.unsqueeze(1) == W_bin.unsqueeze(0)).all(dim=2)
            ham = (candW.unsqueeze(1) != W_bin.unsqueeze(0)).sum(dim=2).float()
            ham = torch.where(self_match, torch.full_like(ham, 1e6), ham)
            edit_dist = ham.min(dim=1).values
            rand_u = torch.rand(len(cand_idx), device=self.device)
            exploit = torch.exp(-0.5 * edit_dist)
            score   = (1 - gamma_explore) * exploit + gamma_explore * rand_u
            order   = torch.argsort(score, descending=True)
            ranked  = cand_idx[order]

            free_slots = torch.where(self.alpha <= 0.05)[0]
            n_forks = min(len(ranked), len(free_slots), 4)
            for src, tgt in zip(ranked[:n_forks].tolist(), free_slots[:n_forks].tolist()):
                self._fork_node(src, tgt)

        # Apoptosis
        dead = (self.energy <= 0.05) & (self.refract_ticks == 0) & alive
        self.alpha = torch.where(dead, self.alpha * 0.5, self.alpha)
        fully_dead = (self.alpha <= 0.05) & (self.caste != CASTE_UNALLOCATED)
        for idx in torch.where(fully_dead)[0].tolist():
            self._kill_node(idx)

        self.refract_ticks = torch.clamp(self.refract_ticks - 1, min=0)

        # Equilibrium (explicit denominator via _effective_spectral_rank)
        spectral_rank = self._effective_spectral_rank()
        self.solved_patterns += float(gate_pass.sum().item())
        self.prev_eq_ratio = self.eq_ratio
        if self.solved_patterns > 0:
            self.eq_ratio = (self.energy_spent_this_dev_tick /
                             self.solved_patterns) / max(spectral_rank, 1e-6)
        else:
            # Undefined, not zero and not huge: dividing by 1e-6 produced 1.2e5 and a false 'stable'.
            self.eq_ratio = float('nan')
        self.energy_spent_this_dev_tick = 0.0

        self.dev_tick_count += 1

        # Cache metrics (cloned) for lazy telemetry export
        self._last_metrics = {k: (v.clone() if torch.is_tensor(v) else v)
                              for k, v in metrics.items()}

        if self.telemetry_mode == 'eager_telemetry':
            self._write_telemetry('telemetry_facts.pl', self._last_metrics)

        return metrics, int(gate_pass.sum().item()), n_forks

    def _compute_dev_tick_metrics(self, local_error_t):
        # Roll fast-spike ring (Prevalence)
        self.dev_tick_spike_ring = torch.roll(self.dev_tick_spike_ring, -1, dims=1)
        self.dev_tick_spike_ring[:, -1] = self.dev_tick_had_spike
        self.dev_tick_had_spike = torch.zeros_like(self.dev_tick_had_spike)
        prev = self.dev_tick_spike_ring.mean(dim=1)

        # Roll err_history
        self.err_history = torch.roll(self.err_history, -1, dims=1)
        self.err_history[:, -1] = local_error_t.detach()
        self.err_fill_count = (self.err_fill_count + 1).clamp(max=self.W_win)

        n_fill = int(self.err_fill_count.min().item())
        zeros = torch.zeros(self.N, device=self.device)
        if n_fill < 3:
            return {'beta1': zeros, 'r2': zeros, 'accel': zeros,
                    'snr': zeros, 'sensory_plv': zeros, 'prev': prev,
                    'conf_trend': zeros}

        err = self.err_history[:, -n_fill:]
        T = n_fill
        t = torch.arange(T, dtype=torch.float32, device=self.device)
        t_mean = t.mean()
        t_var = ((t - t_mean) ** 2).sum().clamp(min=1e-8)

        em = err.mean(dim=1, keepdim=True)
        beta1 = ((t - t_mean) * (err - em)).sum(dim=1) / t_var
        pred = em + beta1.unsqueeze(1) * (t - t_mean).unsqueeze(0)
        ss_res = ((err - pred) ** 2).sum(dim=1)
        ss_tot = ((err - em) ** 2).sum(dim=1).clamp(min=1e-8)
        r2 = 1.0 - ss_res / ss_tot

        half = T // 2
        def seg_slope(seg, tt):
            tm = tt.mean()
            tv = ((tt - tm) ** 2).sum().clamp(min=1e-8)
            sm = seg.mean(dim=1, keepdim=True)
            return ((tt - tm) * (seg - sm)).sum(dim=1) / tv
        s1 = seg_slope(err[:, :half], t[:half])
        s2 = seg_slope(err[:, half:], t[half:])
        accel = s2 - s1

        # SNR from fast x_history (carrier-projected power / off-band)
        xh_d = self.x_history - self.x_history.mean(dim=1, keepdim=True)
        # omega is rad/ms, so the time axis must be in ms (one fast step = 1 ms).
        t_fast = torch.arange(self.SNR_win, dtype=torch.float32, device=self.device) * (self.dt * 1000.0)
        om = self.omega.unsqueeze(1)
        cos_c = torch.cos(om * t_fast.unsqueeze(0))
        sin_c = torch.sin(om * t_fast.unsqueeze(0))
        in_p  = (xh_d * cos_c).sum(dim=1)
        quad  = (xh_d * sin_c).sum(dim=1)
        power_in    = in_p ** 2 + quad ** 2
        power_total = (xh_d ** 2).sum(dim=1).clamp(min=1e-8)
        power_off   = (power_total - power_in).clamp(min=1e-8)
        snr = torch.clamp(power_in / power_off, max=100.0)

        # Sensory PLV (windowed over phase_history)
        anchor_mask = self.sensory_mask & (self.alpha > 0.1)
        if anchor_mask.any():
            ap = self.phase_history[anchor_mask]
            a_mean = torch.atan2(torch.sin(ap).mean(dim=0),
                                 torch.cos(ap).mean(dim=0))
            diff = self.phase_history - a_mean.unsqueeze(0)
            sensory_plv = torch.sqrt(
                torch.cos(diff).mean(dim=1) ** 2 +
                torch.sin(diff).mean(dim=1) ** 2
            )
        else:
            sensory_plv = zeros.clone()

        return {'beta1': beta1, 'r2': r2, 'accel': accel,
                'snr': snr, 'sensory_plv': sensory_plv, 'prev': prev,
                'conf_trend': zeros.clone()}

    # =====================================================================
    # 4. FORK / KILL / SPECTRAL RANK
    # =====================================================================
    def _fork_node(self, src, tgt):
        self.caste[tgt] = self.caste[src]
        self.ports[tgt] = self.ports[src]
        self.alpha[tgt] = 0.6
        # +Δω0 (next harmonic slot); spec said *1.25 which goes off-comb
        self.omega[tgt] = self.omega[src] + 2.0 * math.pi * BAND_SHIFT_HZ / 1000.0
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
        self.phi_basis[tgt] = self.phi_basis[src]
        self.refract_ticks[src] = 5
        self.refract_ticks[tgt] = 5
        print(f"[FORK] {src} -> {tgt}  (+3 Hz harmonic shift)")

    def _kill_node(self, idx):
        self.caste[idx] = CASTE_ERA
        self.alpha[idx] = 0.0
        self.x[idx] = 0.0
        self.y[idx] = 0.0
        self.W[idx, :] = 0.0
        self.W[:, idx] = 0.0
        self.G[idx, :] = 0.0
        self.G[:, idx] = 0.0

    def _effective_spectral_rank(self):
        alive = self.alpha > 0.1
        if not alive.any():
            return 1.0
        band = 2.0 * math.pi * BAND_SHIFT_HZ / 1000.0
        ids = torch.round(self.omega[alive] / band).long()
        return float(max(len(torch.unique(ids)), 1))

    # =====================================================================
    # 5. qFHRR (uint8, Z_32)
    # =====================================================================
    def compute_docking_phasor(self, spikes):
        mask = spikes.bool()
        if mask.sum() == 0:
            return torch.zeros(self.D, dtype=torch.uint8, device=self.device)
        angles = self.phi_basis[mask].float() * (2 * math.pi / 32.0)
        c = torch.cos(angles).mean(dim=0)
        s = torch.sin(angles).mean(dim=0)
        mean_angle = torch.atan2(s, c)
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
                self._last_metrics = {'beta1': zeros.clone(), 'r2': zeros.clone(),
                                      'accel': zeros.clone(), 'snr': zeros.clone(),
                                      'sensory_plv': zeros.clone(), 'prev': zeros.clone(),
                                      'conf_trend': zeros.clone()}
            self._write_telemetry(path, self._last_metrics)

    def _write_telemetry(self, path, m):
        lines = [f"%% morpho telemetry @ tick={self.tick_count}, dev_tick={self.dev_tick_count}\n"]
        for i in range(self.N):
            if int(self.caste[i]) == CASTE_UNALLOCATED:
                continue
            lines.append(
                f"traj_report({i}, traj("
                f"{float(m['beta1'][i]):.6f}, {float(m['r2'][i]):.6f}, "
                f"{float(m['accel'][i]):.6f}, {float(m['snr'][i]):.6f}, "
                f"{float(m['sensory_plv'][i]):.6f}, {float(m['prev'][i]):.6f}, "
                f"{float(m['conf_trend'][i]):.6f})).\n"
            )
        for i in torch.where(self.sensory_mask)[0].tolist():
            lines.append(f"sensory_anchor({i}).\n")
        W_cpu = self.W.detach().cpu()
        rows, cols = torch.where(W_cpu != 0)
        # W[r, c] -> causal_edge(Source=c, Destination=r)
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
    def run_smoke_test(self, steps_ms=500):
        print(f"\n=== SMOKE TEST ({steps_ms} ms) ===")

        # [1] Initialisation
        alive = (self.alpha > 0.1)
        alive_count = alive.sum().item()
        print(f"[1] Init: seed_nodes={self.seed_nodes}, alive={alive_count}")
        assert alive_count == self.seed_nodes, \
            f"Expected {self.seed_nodes} alive, got {alive_count}"
        con_alpha = self.alpha[self.caste == CASTE_CON]
        assert torch.allclose(con_alpha, torch.ones_like(con_alpha)), \
            "CON nodes should have alpha=1.0"

        sync_ratios = []
        fork_counts = []

        # [2] Run 500 ms @ 45 Hz
        for step in range(steps_ms):
            t = step * self.dt
            ext = 0.2 * math.sin(2 * math.pi * 45.0 * t)
            spikes = self.step_oscillators(ext, dopamine=0.0)
            alive_now = self.alpha > 0.1
            if alive_now.sum().item() > 0:
                sync_ratios.append((spikes.sum().float() / alive_now.sum().float()).item())
            if (step + 1) % self.steps_per_dev_tick == 0:
                dt_idx = (step + 1) // self.steps_per_dev_tick
                le = self._err_accum / max(1, self._err_count)
                self._err_accum = torch.zeros_like(self._err_accum)
                self._err_count = 0
                _, _, nf = self.step_metabolism_and_rewrites(le, reward_rebate=0.5)
                fork_counts.append(nf)

        # [2] Stability
        assert not torch.isnan(self.x).any(), "NaN in x"
        assert not torch.isnan(self.y).any(), "NaN in y"
        xa = self.x.abs().max().item()
        ya = self.y.abs().max().item()
        print(f"[2] Bounded states: |x|max={xa:.3f}, |y|max={ya:.3f}")
        sat = ((self.x.abs() >= 0.9 * self.state_clamp) | (self.y.abs() >= 0.9 * self.state_clamp)).sum().item()
        print(f"    saturation (>=90% of clamp): {sat} nodes")
        assert sat == 0 and xa < 0.9 * self.state_clamp and ya < 0.9 * self.state_clamp, \
            "Nodes at the clamp: dynamics are clipped, not bounded"

        mean_sync = sum(sync_ratios) / max(1, len(sync_ratios))
        max_sync = max(sync_ratios) if sync_ratios else 0.0
        print(f"    sync: mean={mean_sync:.3f}, max={max_sync:.3f}")
        assert mean_sync < 0.85, f"Mean sync {mean_sync:.3f} too high"

        # [3] Fork activity
        total_forks = sum(fork_counts)
        con_count = (self.caste == CASTE_CON).sum().item()
        # Informational only: forks need a real, monotone prediction-error ramp.
        # Stationary input should NOT fork; asserting forks here would reward tuning.
        print(f"[3] Forks: {total_forks} total (CON now {con_count}, started 21) [info only]")

        # [3c] Per-node discrimination: local error must differ across CON nodes,
        # otherwise the epistemic gate cannot separate grounded from ungrounded nodes.
        m = self._last_metrics
        con = (self.caste == CASTE_CON)
        std_r2 = m['r2'][con].std().item()
        std_beta = m['beta1'][con].std().item()
        print(f"[3c] Per-node discrimination: std(r2)={std_r2:.4f}, std(beta1)={std_beta:.6f}")
        assert std_r2 > 0 and std_beta > 0, "Per-node metrics are identical across nodes"

        # [3b] Noise rejection (isolated check on err_history shape)
        noise = torch.randn(self.W_win, device=self.device).unsqueeze(0).expand(self.N, -1)
        tv = torch.arange(self.W_win, device=self.device).float()
        tm = tv.mean()
        tvar = ((tv - tm) ** 2).sum().clamp(min=1e-8)
        nm = noise.mean(dim=1, keepdim=True)
        b1 = ((tv - tm) * (noise - nm)).sum(dim=1) / tvar
        pred = nm + b1.unsqueeze(1) * (tv - tm).unsqueeze(0)
        r2n = 1 - ((noise - pred) ** 2).sum(dim=1) / ((noise - nm) ** 2).sum(dim=1).clamp(min=1e-8)
        r2n_mean = r2n.mean().item()
        print(f"[3b] Noise r2 mean={r2n_mean:.3f} (should be < 0.80)")
        assert r2n_mean < 0.80, f"Noise failed to fail R2: {r2n_mean:.3f}"

        # [4] qFHRR round-trip
        z = torch.randint(0, 32, (self.D,), dtype=torch.uint8, device=self.device)
        rt = self.qfhrr_unbind(self.qfhrr_bind(z, z), z)
        sim = self.qfhrr_similarity(rt, z)
        print(f"[4] qFHRR round-trip similarity: {sim:.4f}")
        assert abs(sim - 1.0) < 1e-3, f"Round-trip failed: {sim}"

        # [5] Telemetry
        self.export_telemetry_to_prolog('telemetry_facts.pl', force=True)
        assert os.path.exists('telemetry_facts.pl'), "telemetry_facts.pl not written"
        size = os.path.getsize('telemetry_facts.pl')
        print(f"[5] telemetry_facts.pl written ({size} bytes)")

        print("=== SMOKE TEST PASSED ===\n")