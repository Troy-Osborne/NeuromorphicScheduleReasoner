"""Torch-free capture and offline onset analysis for a single 3-axis sensor."""
import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from onset_detectors import ZGate, Cusum


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate JSON key')
    return result


def invalid_constant(value):
    raise ValueError('nonfinite JSON number: ' + value)


DECODER = json.JSONDecoder(object_pairs_hook=unique, parse_constant=invalid_constant)


def objects(chunks, max_buffer=1048576):
    """Accept concatenated/pretty JSON objects; fail on truncated or invalid EOF."""
    buf = ''
    for chunk in chunks:
        buf += chunk
        while True:
            buf = buf.lstrip(' \t\r\n')
            if not buf:
                break
            require(len(buf) <= max_buffer, 'JSON buffer limit exceeded')
            try:
                obj, end = DECODER.raw_decode(buf)
            except json.JSONDecodeError:
                break
            require(type(obj) is dict, 'expected JSON object')
            yield obj
            buf = buf[end:]
    require(not buf.strip(' \t\r\n'), 'invalid or truncated JSON at EOF')


def vector(obj, sensor):
    require(set(obj) == {sensor}, 'expected exactly the selected sensor')
    entry = obj[sensor]
    require(type(entry) is dict and 'values' in entry, 'missing sensor values')
    vals = entry['values']
    require(type(vals) is list and len(vals) == 3 and all(
        type(v) in (int, float) and math.isfinite(v) for v in vals), 'expected finite 3-axis values')
    require(math.isfinite(math.hypot(*vals)), 'nonfinite magnitude')
    return vals


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(stream, obj):
    stream.write(json.dumps(obj, allow_nan=False, separators=(',', ':')) + '\n')
    stream.flush()


def capture(chunks, output, sensor, delay_ms, expected, label):
    require(sensor and type(expected) is int and 1 <= expected <= 1000000, 'invalid sensor/count')
    require(type(delay_ms) is int and delay_ms >= 1, 'invalid requested delay')
    start = time.monotonic_ns()
    count = 0
    with output.open('x', encoding='utf-8') as stream:
        emit(stream, dict(kind='header', schema='nsr.sensor_capture/1', sensor=sensor,
                          requested_delay_ms=delay_ms, expected=expected, label=label,
                          time_basis='reader_receipt_not_hardware_timestamp',
                          started_utc_ns=time.time_ns(), python=platform.python_version(),
                          capture_source_sha256=digest(Path(__file__))))
        try:
            for obj in objects(chunks):
                vals = vector(obj, sensor)
                require(count < expected, 'more objects than expected')
                emit(stream, dict(kind='sample', index=count, receipt_ns=time.monotonic_ns()-start,
                                  values=vals, raw=obj))
                count += 1
            require(count == expected, 'fewer objects than expected')
        except (Exception, KeyboardInterrupt) as exc:
            emit(stream, dict(kind='footer', status='incomplete', count=count,
                              error=type(exc).__name__ + ': ' + str(exc)))
            raise
        emit(stream, dict(kind='footer', status='complete', count=count))


def load_capture(path):
    # Read bytes once so the digest and parsed content refer to the same data.
    raw = path.read_bytes()
    rows = [DECODER.decode(line) for line in raw.decode('utf-8').splitlines()]
    require(len(rows) >= 3 and all(type(r) is dict for r in rows), 'missing capture records')
    h, f = rows[0], rows[-1]
    require(h['kind']=='header' and h['schema']=='nsr.sensor_capture/1' and
            h['time_basis']=='reader_receipt_not_hardware_timestamp', 'unsupported capture')
    samples = rows[1:-1]
    require(f['kind']=='footer' and f['status']=='complete' and
            type(h['expected']) is int and h['expected']==f['count']==len(samples), 'incomplete capture')
    prev = -1
    for i, s in enumerate(samples):
        require(s['kind']=='sample' and type(s['index']) is int and s['index']==i and
                type(s['receipt_ns']) is int and s['receipt_ns']>=max(0,prev), 'sample order or time')
        require(s['values']==vector(s['raw'], h['sensor']), 'raw/vector mismatch')
        prev=s['receipt_ns']
    return h, samples, hashlib.sha256(raw).hexdigest()


def replay(path, reference=100, warmup=100, event_index=None, quiet=False):
    h, samples, sha = load_capture(path)
    require(type(reference) is int and reference>=2 and type(warmup) is int and warmup>=2 and
            reference+warmup<len(samples), 'insufficient calibration/evaluation samples')
    first = reference+warmup
    require(not quiet or event_index is None, 'quiet and event labels conflict')
    require(event_index is None or type(event_index) is int and first<=event_index<len(samples),
            'event outside evaluation interval')
    magnitudes = [math.hypot(*s['values']) for s in samples]
    baseline = math.fsum(magnitudes[:reference])/reference
    detectors = {'zgate':ZGate(K=4,z_on=2.5,warmup=warmup),
                 'cusum':Cusum(h=8.,k=1.,warmup=warmup)}
    traces = []
    for i in range(reference,len(samples)):
        e=abs(magnitudes[i]-baseline)
        traces.append(dict(index=i, magnitude=magnitudes[i], error=e,
                           alarms={k:d.step(e) for k,d in detectors.items()}))
    end = len(samples) if quiet else event_index
    scores = {}
    for name in detectors:
        alarms = [r['index'] for r in traces if r['index']>=first and r['alarms'][name]]
        alarm_set = set(alarms)
        transitions = [i for i in alarms if i-1 not in alarm_set]
        pre = None if end is None else [i for i in alarms if i<end]
        post = None if event_index is None else next((i for i in alarms if i>=event_index),None)
        scores[name]=dict(alarm_samples=alarms, alarm_onsets=transitions,
                          labelled_quiet_samples=None if end is None else end-first,
                          labelled_quiet_alarm_samples=None if pre is None else len(pre),
                          labelled_quiet_alarm_onsets=None if pre is None else sum(i<end for i in transitions),
                          first_post_event_alarm=post,
                          delay_samples=None if post is None else post-event_index,
                          already_alarming_at_event=None if event_index is None else event_index-1 in alarms)
    gaps=[b['receipt_ns']-a['receipt_ns'] for a,b in zip(samples,samples[1:])]
    return dict(schema='nsr.sensor_replay/1', capture_sha256=sha, capture=h,
                sources={'mobile/sensor_replay.py':digest(Path(__file__)),
                         'onset_detectors.py':digest(ROOT/'onset_detectors.py')},
                reference_samples=reference, detector_warmup=warmup, evaluation_start=first,
                frozen_magnitude_reference=baseline, event_index=event_index, quiet=quiet,
                detector_settings={'zgate':dict(K=4,z_on=2.5,alpha=.05,sigma_min=.001),
                                   'cusum':dict(h=8.,k=1.,alpha=.05,sigma_min=.001)},
                receipt_gaps_ns=dict(min=min(gaps),max=max(gaps),zero=sum(x==0 for x in gaps)),
                results=scores, trace=traces, scope='offline_detector_observations_not_substrate_growth')


def chunks(stream):
    # read1 reads available pipe bytes rather than waiting for a full buffer.
    import codecs
    decoder=codecs.getincrementaldecoder('utf-8')()
    while True:
        part=stream.read1(4096)
        if not part:
            break
        yield decoder.decode(part)
    yield decoder.decode(b'',final=True)


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('capture');c.add_argument('output',type=Path);c.add_argument('--sensor',required=True)
    c.add_argument('--delay-ms',type=int,required=True);c.add_argument('--expect',type=int,required=True)
    c.add_argument('--label',default='unlabelled')
    r=sub.add_parser('replay');r.add_argument('capture',type=Path);r.add_argument('output',type=Path)
    r.add_argument('--reference',type=int,default=100);r.add_argument('--warmup',type=int,default=100)
    g=r.add_mutually_exclusive_group();g.add_argument('--quiet',action='store_true');g.add_argument('--event-index',type=int)
    a=p.parse_args()
    if a.command=='capture':
        capture(chunks(sys.stdin.buffer),a.output,a.sensor,a.delay_ms,a.expect,a.label)
    else:
        if a.output.exists(): raise FileExistsError(a.output)
        result=replay(a.capture,a.reference,a.warmup,a.event_index,a.quiet)
        with a.output.open('x',encoding='utf-8') as stream: emit(stream,result)
        print(json.dumps(result['results'],indent=2))


if __name__=='__main__': main()
