# NSR mobile sensor capture and replay V1

Additive, standard-library-only capture and detector replay. No PyTorch, NumPy,
or SWI-Prolog required for this path. This is not yet connected to the RF
substrate or modal planner. Phone operation and actual sensor format remain
unverified. Install Termux and Termux:API from compatible signing sources.

## Device setup and first capture

    pkg install python git termux-api
    termux-sensor -l

Choose the exact displayed name of one three-axis accelerometer, not all sensors.
First inspect a short finite sample (replace the value of SENSOR):

    SENSOR='exact sensor name'
    termux-sensor -s "$SENSOR" -d 100 -n 5

The parser expects a JSON object keyed by that exact name, containing a values
array of three finite numbers. It accepts concatenated and multiline objects.
Unexpected format fails closed; send the listing and five readings if it fails.
Use the official Termux API script and SensorAPI implementation as reference:
https://github.com/termux/termux-api-package/blob/master/scripts/termux-sensor.in
https://github.com/termux/termux-api/blob/master/app/src/main/java/com/termux/api/apis/SensorAPI.java

    python test_onset_detectors.py
    python test_step2_filter.py
    python mobile/test_sensor_replay.py
    mkdir -p mobile_runs
    set -o pipefail
    termux-wake-lock
    termux-sensor -s "$SENSOR" -d 100 -n 600 | python mobile/sensor_replay.py capture mobile_runs/quiet_01.jsonl --sensor "$SENSOR" --delay-ms 100 --expect 600 --label quiet
    termux-wake-unlock
    python mobile/sensor_replay.py replay mobile_runs/quiet_01.jsonl mobile_runs/quiet_01_replay.json --quiet

Check pipeline exit status before proceeding; a failed producer must not be
interpreted as a successful experiment even if it printed the expected count.
Release the wake lock even if capture fails. Use fresh output paths. Captures
retain each raw decoded object, vector, sequence index and monotonic reader
receipt time (not sensor hardware timestamps or unique physical samples).
Requested delay is not actual sampling interval. Buffered delivery can distort
receipt gaps; do not infer device sampling jitter or Hz from them. Incomplete
captures retain an incomplete footer or lack a footer and replay refuses them.
Capture digest binds the replay to exact bytes, not execution attestation.

## Protocol

First 100 quiet samples fix the mean magnitude reference; next 100 quiet samples
warm up the existing detectors on absolute magnitude deviations. These phases
are disjoint; the detectors' internal running statistics still adapt as defined
in onset_detectors.py. Report alarm-positive samples separately from rising-edge
alarm events. For genuinely stationary recordings use --quiet. For a known
externally annotated step, use --event-index N (zero-based); do not infer the
label from the same detector output. Unlabelled recordings report alarms but no
false-alarm rate. An alarm already active at the event is recorded separately;
first post-event alarm delay is not necessarily a new detection. Magnitude is
not orientation-sensitive and cannot distinguish all motion types. Units depend
on the selected sensor. Do not pool accelerometers and gyroscopes.

Run several quiet sessions, then controlled motion sessions with independent
annotations, different orientations and repeats. Freeze detector parameters
before evaluation; keep development and held-out sessions separate. Report
per-session alarm events, alarm-positive sample fractions, misses, and delay in
samples. Record actual sensor name, device model, placement, requested delay and
screen state in a separate run note. No automatic upload or continuous service.

## Verification

8 new tests pass locally, plus 4 existing onset and 3 filter tests. No phone
or real sensor evidence. The supplied report's /tmp adversarial Prolog tests
were not available as source; this package does not claim to integrate them.
