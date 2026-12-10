# Audio composite ladder V1

A practical exploration of real NSR resonate-and-fire dynamics, not an audio
codec, learned music recognizer or physical hardware experiment. Use an original
diagnostic phrase (quiet, low, high, both, quiet) or your own local PCM WAV.
The encoder takes half-second FFT band magnitudes (100–3100 Hz), thresholds
them, then drives each active input slot with a 45 Hz carrier. This is feature
encoding, not direct waveform playback. All internal communication uses
simulator spikes. No decoder/reinjection between internal stages.

SWI-Prolog constructs a balanced OR tree, preserving each unique input band.
Python checks disjoint leaf coverage and depth independently: under exact OR
semantics this proves the root is the disjunction of all leaves. It additionally
replays quiet, every single active input, and 16 seeded mixed inputs. The
symbolic ladder goes to 1024 bands/1023 OR gates; this says nothing about
the capacity of a neural implementation. Native topology is capped at 64 input
bands/127 slots and uses the existing RF simulator, with fixed8 or native2
coupling. Every width runs continuous windows in two separately seeded initial
states: intact and root-left edge cut. No state reset between audio windows.
Readouts are counts from the final 300 ms of each 500 ms window, threshold 6.
The input feature threshold, predicted bits, source hashes, seed and topology
are frozen before measurement. A useful scoped pass requires all live/cut
window predictions, at least one discriminating cut window, and no near-clamp
node ticks. This is an exploratory screen, not independent holdout or
general compositional certification; arbitrary songs can lack cut contrast.
There is no training, automatic promotion, or claim of reconstructing audio.
Each width saves input.wav, two measured spike sonifications, two Workbench
trace files and raw window receipts. A root spike is rendered as a short 440 Hz
decaying pulse; listen to the contrast rather than expect the original melody.

## Run

From repository root, install existing Python numpy/torch requirements and
SWI-Prolog on PATH. Use a fresh output folder every time.

    python -m unittest research.test_audio_composite -v
    python -m research.audio_composite ../audio-symbolic --symbolic --widths 2 8 32 128 512 1024
    python -m research.audio_composite ../audio-native --widths 2 4 8 16 32
    python -m research.audio_composite ../my-song --wav song.wav --seconds 10 --widths 4 8

Input file must be mono/stereo 16-bit PCM WAV, 8–48 kHz. First 30 seconds max,
half-second windows only. Native max 64 bands. For low-RAM systems start
with 2 or 4, 2.5 seconds, one process. Dense RF matrix costs scale quadratically.
The standalone Prolog CLI is also useful:

    swipl -q -s research/audio_composite.pl -g audio_composite:cli -t halt -- 16

Open `python -m workbench launch` then Signal instrument; import live-trace.json.
Route root_x to lattice intensity or harmonic frequency; compare cut-trace.
This is an import/replay interface, not live audio streaming.

Future: onset/tempo detection, prediction error and contextual adaptation,
time-frequency features at multiple windows, independent readout training,
held-out songs, and measured compartment-specific handover. Test useful
behaviour rather than maximizing node count. A counterexample is a result.
