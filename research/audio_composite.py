"""Music-envelope input through actual NSR spiking OR candidates, plus a symbolic scale ladder."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import time
import wave

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = (2,4,8,16,32,64,128,256,512,1024)
WINDOW_MS = 500
BAND_LIMITS = (100,3100)
THRESHOLD = .06
MIN_SPIKES = 6


def prolog_plan(width):
    if type(width) is not int or width not in WIDTHS:
        raise ValueError("unsupported width")
    data = subprocess.run(["swipl","-q","-s",str(ROOT/"research/audio_composite.pl"),
                           "-g","audio_composite:cli","-t","halt","--",str(width)],
                          capture_output=True,text=True,check=True,timeout=15)
    plan = json.loads(data.stdout)
    validate_plan(plan)
    if plan["width"] != width:
        raise ValueError("planner width mismatch")
    return plan


def validate_plan(p):
    if set(p) != {"schema","width","root","depth","nodes"} or p["schema"]!="nsr.audio_or_plan/1":
        raise ValueError("invalid plan schema")
    w=p["width"]
    if type(w) is not int or w not in WIDTHS or p["depth"]!=w.bit_length()-1:
        raise ValueError("invalid width/depth")
    if type(p["nodes"]) is not list or len(p["nodes"])!=w-1:
        raise ValueError("invalid gate inventory")
    # Independent structural proof: each gate covers disjoint leaf sets,
    # and the root covers all leaves at the declared balanced depth.
    covers={i:(1<<i,0) for i in range(w)}
    for i,n in enumerate(p["nodes"],w):
        if (set(n)!={"id","left","right"} or any(type(n[k]) is not int for k in n)
                or n["id"]!=i or n["left"] not in covers or n["right"] not in covers):
            raise ValueError("invalid gate")
        a,da=covers[n["left"]];b,db=covers[n["right"]]
        if a&b or da!=db:
            raise ValueError("overlapping or unbalanced branches")
        covers[i]=(a|b,da+1)
    if type(p["root"]) is not int or p["root"]!=2*w-2 or covers[p["root"]]!=((1<<w)-1,p["depth"]):
        raise ValueError("incorrect root coverage")
    return p


def evaluate(p, bits):
    values=list(bits)
    if len(values)!=p["width"] or any(type(b) is not int or b not in (0,1) for b in values):
        raise ValueError("invalid bits")
    for n in p["nodes"]:
        values.append(values[n["left"]]|values[n["right"]])
    return values[p["root"]]


def symbolic(width):
    import random
    start=time.perf_counter()
    p=prolog_plan(width)
    rng=random.Random(617)
    # Every single band plus quiet and seeded dense patterns.
    panels=[[0]*width]+[[int(i==j) for i in range(width)] for j in range(width)]
    panels += [[rng.randrange(2) for _ in range(width)] for _ in range(16)]
    if any(evaluate(p,b)!=int(any(b)) for b in panels):
        raise AssertionError("reference replay mismatch")
    return dict(width=width,gates=width-1,slots=2*width-1,depth=p["depth"],
                replay_cases=len(panels),seconds=time.perf_counter()-start,
                structural_proof="disjoint balanced coverage under OR semantics",
                scope="exact_boolean_reference_only")


def write_wav(path, samples, rate):
    import numpy as np
    pcm=np.clip(samples,-1,1)
    with path.open("xb") as stream, wave.open(stream,"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(rate)
        f.writeframes((pcm*32767).astype("<i2").tobytes())


def load_audio(path, max_seconds):
    import numpy as np
    if path is None:
        rate=8000
        t=np.arange(rate//2)/rate
        # Original diagnostic phrase: quiet, bass, treble, both, quiet.
        fade=np.minimum(1,np.minimum(t/.02,(.5-t)/.02))
        low=.65*np.sin(2*np.pi*500*t)*fade
        high=.65*np.sin(2*np.pi*2300*t)*fade
        x=np.concatenate([t*0,low,high,(low+high)*.7,t*0])
        return x[:int(rate*max_seconds)],rate,"generated_diagnostic_phrase"
    with wave.open(str(path),"rb") as f:
        rate=f.getframerate();channels=f.getnchannels()
        if not 8000<=rate<=48000 or channels not in (1,2) or f.getsampwidth()!=2 or f.getcomptype()!="NONE":
            raise ValueError("use 8–48 kHz mono/stereo 16-bit PCM WAV")
        raw=f.readframes(int(rate*max_seconds))
    x=np.frombuffer(raw,dtype="<i2").reshape(-1,channels).astype(float).mean(axis=1)/32768
    return x,rate,"local_pcm_excerpt"


def features(x, rate, width):
    import numpy as np
    length=rate//2
    if len(x)<length: raise ValueError("at least half a second required")
    freq=np.fft.rfftfreq(length,1/rate)
    edges=np.linspace(*BAND_LIMITS,width+1)
    window=np.hanning(length)
    frames=[]
    for start in range(0,len(x)-length+1,length):
        block=x[start:start+length]
        spec=np.abs(np.fft.rfft(block*window))*2/window.sum()
        # Band RMS-like amplitude; original waveform phase is not retained.
        bands=[float(np.sqrt(np.sum(spec[(freq>=a)&(freq<b)]**2)))
               for a,b in zip(edges,edges[1:])]
        frames.append(bands)
    return frames


def run_native(p, bands, seed, mode, cut=False):
    import random
    import numpy as np
    import torch
    from symplectic_rf import MorphogeneticSubstrate, CASTE_CON
    from research.shadow_state import ShadowSnapshot
    width=p["width"]; size=2*width-1
    torch.set_num_threads(1);random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    s=MorphogeneticSubstrate(dict(max_nodes=size,seed_nodes=size,phasor_dim=32,
        resonant_band_hz=(45,45),n_anchors=width,input_routing="anchors",
        damping_mode="bandwidth",resonance_bw_hz=3.,telemetry_mode="lazy_provenance",
        max_axonal_delay_ms=0),device="cpu")
    for i in range(size): s._init_con_node(i,45.)
    s.sensory_mask.zero_();s.sensory_mask[:width]=True
    s.W.zero_();s.G.zero_();s.elig.zero_()
    for n in p["nodes"]:
        for pre in (n["left"],n["right"]):
            if cut and n["id"]==p["root"] and pre==n["left"]: continue
            s.W[n["id"],pre]=2. if pre<width or mode=="native2" else 8.
            s.G[n["id"],pre]=.5
    if not bool((s.caste==CASTE_CON).all()): raise RuntimeError("unexpected caste")
    root=p["root"];drive=torch.zeros(size);trace=[];rows=[];pulses=[]
    snap=ShadowSnapshot(s)
    start=time.perf_counter()
    with snap.branch() as s, torch.no_grad():
        weights=s.W.clone()
        for j,frame in enumerate(bands):
            active=[int(v>=THRESHOLD) for v in frame]
            amps=torch.tensor([.85*b for b in active],dtype=drive.dtype)
            count=0; clamp=0
            for k in range(WINDOW_MS):
                tick=j*WINDOW_MS+k
                drive[:width]=amps*math.sin(2*math.pi*45*tick*s.dt)
                if mode=="fixed8":
                    s.G[width:,width:]=torch.where(s.W[width:,width:]!=0,.5,0.)
                spikes=s.step_oscillators(drive)
                bit=int(spikes[root].item());pulses.append(bit)
                if k>=200: count+=bit
                clamp+=int(((s.x.abs()>=.9*s.state_clamp)|(s.y.abs()>=.9*s.state_clamp)).sum())
                if tick%10==0:
                    trace.append(dict(tick=tick,time_s=(tick+1)*s.dt,
                        values=[float(sum(active)),float(s.x[root]),float(s.y[root]),bit]))
            # Left root subtree covers first half in the generated plan.
            expected=int(any(active[width//2:] if cut else active))
            rows.append(dict(window=j,active_bands=active,expected=expected,
                             observed=int(count>=MIN_SPIKES),root_spikes=count,clamp_node_ticks=clamp))
        if not torch.equal(weights,s.W): raise RuntimeError("unexpected weight changes")
    return dict(rows=rows,trace=trace,pulses=pulses,seconds=time.perf_counter()-start,
                initial_state_sha256=snap.state_sha256)


def native(folder,width,wav,max_seconds,seed,mode):
    import numpy as np
    import torch
    p=prolog_plan(width)
    x,rate,source=load_audio(wav,max_seconds)
    bands=features(x,rate,width)
    folder.mkdir(parents=True,exist_ok=False)
    write_wav(folder/"input.wav",x[:len(bands)*(rate//2)],rate)
    # Freeze input representation and predictions before the simulator.
    frozen=dict(plan=p,source=source,bands=bands,threshold=THRESHOLD,
                seed=seed,mode=mode,window_ms=WINDOW_MS,
                live_expected=[int(any(v>=THRESHOLD for v in b)) for b in bands],
                cut_expected=[int(any(v>=THRESHOLD for v in b[width//2:])) for b in bands],
                sources={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest()
                         for f in (Path(__file__).resolve(),ROOT/"research/audio_composite.pl",
                                   ROOT/"research/shadow_state.py",ROOT/"symplectic_rf.py")})
    (folder/"prediction.json").write_text(json.dumps(frozen,indent=2,allow_nan=False))
    arms={}
    for cut in (False,True):
        name="cut" if cut else "live"
        result=run_native(p,bands,seed,mode,cut)
        trace=result.pop("trace");pulses=result.pop("pulses")
        # Audible rendering of measured root spikes; not a reconstruction of the song.
        impulse=np.zeros(len(pulses)*8)
        impulse[::8]=pulses
        t=np.arange(160)/8000
        kernel=.35*np.exp(-t*240)*np.sin(2*np.pi*440*t)
        sound=np.convolve(impulse,kernel,mode="full")[:len(impulse)]
        write_wav(folder/(name+"-spikes.wav"),sound,8000)
        payload=dict(schema="nsr.instrument.frames/1",scope="substrate_simulation",
                     channels=["active_bands","root_x","root_y","root_spike"],frames=trace)
        (folder/(name+"-trace.json")).write_text(json.dumps(payload,allow_nan=False))
        arms[name]=result
    summary=dict(schema="nsr.audio_composite/1",scope="exploratory_substrate_simulation",
        width=width,slots=2*width-1,seed=seed,mode=mode,torch=str(torch.__version__),
        arms=arms,physical_promotion=False)
    summary["correct"]={k:sum(r["expected"]==r["observed"] for r in a["rows"]) for k,a in arms.items()}
    summary["windows"]=len(bands)
    summary["contrast_windows"]=sum(a!=b for a,b in zip(frozen["live_expected"],frozen["cut_expected"]))
    summary["all_unclamped"]=all(r["clamp_node_ticks"]==0 for a in arms.values() for r in a["rows"])
    summary["scoped_panel_passed"]=(all(v==len(bands) for v in summary["correct"].values())
                                     and summary["contrast_windows"]>0 and summary["all_unclamped"])
    (folder/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False))
    return {k:v for k,v in summary.items() if k!="arms"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--widths",nargs="+",type=int,default=[2,4,8,16,32])
    parser.add_argument("--symbolic",action="store_true")
    parser.add_argument("--wav",type=Path)
    parser.add_argument("--seconds",type=float,default=2.5)
    parser.add_argument("--seed",type=int,default=0)
    parser.add_argument("--mode",choices=["fixed8","native2"],default="fixed8")
    a=parser.parse_args()
    if (not math.isfinite(a.seconds) or not .5<=a.seconds<=30 or not 0<=a.seed<=100000
            or len(set(a.widths))!=len(a.widths) or any(w not in WIDTHS for w in a.widths)
            or not a.symbolic and max(a.widths)>64):
        parser.error("bounded widths/seconds/seed required (native max 64)")
    a.folder.mkdir(parents=True,exist_ok=False)
    results=[]
    for width in a.widths:
        result=symbolic(width) if a.symbolic else native(a.folder/f"w{width}",width,a.wav,a.seconds,a.seed,a.mode)
        results.append(result)
        (a.folder/"progress.json").write_text(json.dumps(results,indent=2,allow_nan=False))
        print(json.dumps(result,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
