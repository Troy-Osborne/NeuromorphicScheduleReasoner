"""Run trusted local commands in a contained process tree.

Windows: a gated wrapper is assigned to a kill-on-close Job Object before it
can launch any child. Failure to assign means no command is started.
POSIX: a new session/process group is terminated on timeout or normal exit.
This is lifecycle containment, not a sandbox for untrusted programs.
"""
from __future__ import annotations
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


class WindowsJob:
    def __init__(self,process):
        import ctypes as C
        from ctypes import wintypes as W
        class Basic(C.Structure):
            _fields_=[("PerProcessUserTimeLimit",C.c_longlong),("PerJobUserTimeLimit",C.c_longlong),
                      ("LimitFlags",W.DWORD),("MinimumWorkingSetSize",C.c_size_t),
                      ("MaximumWorkingSetSize",C.c_size_t),("ActiveProcessLimit",W.DWORD),
                      ("Affinity",C.c_size_t),("PriorityClass",W.DWORD),("SchedulingClass",W.DWORD)]
        class IO(C.Structure):
            _fields_=[(n,C.c_ulonglong) for n in ("ReadOperationCount","WriteOperationCount",
                      "OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]
        class Extended(C.Structure):
            _fields_=[("BasicLimitInformation",Basic),("IoInfo",IO),("ProcessMemoryLimit",C.c_size_t),
                      ("JobMemoryLimit",C.c_size_t),("PeakProcessMemoryUsed",C.c_size_t),("PeakJobMemoryUsed",C.c_size_t)]
        k=C.WinDLL("kernel32",use_last_error=True)
        k.CreateJobObjectW.argtypes=[C.c_void_p,W.LPCWSTR];k.CreateJobObjectW.restype=W.HANDLE
        k.SetInformationJobObject.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD];k.SetInformationJobObject.restype=W.BOOL
        k.AssignProcessToJobObject.argtypes=[W.HANDLE,W.HANDLE];k.AssignProcessToJobObject.restype=W.BOOL
        k.CloseHandle.argtypes=[W.HANDLE];k.CloseHandle.restype=W.BOOL
        self.k=k;self.handle=k.CreateJobObjectW(None,None)
        if not self.handle:raise C.WinError(C.get_last_error())
        try:
            info=Extended();info.BasicLimitInformation.LimitFlags=0x2000 # KILL_ON_JOB_CLOSE
            if not k.SetInformationJobObject(self.handle,9,C.byref(info),C.sizeof(info)):
                raise C.WinError(C.get_last_error())
            # CPython Popen owns a PROCESS_ALL_ACCESS handle until it exits.
            if not k.AssignProcessToJobObject(self.handle,W.HANDLE(int(process._handle))):
                raise C.WinError(C.get_last_error())
        except BaseException:
            self.close();raise

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle);self.handle=None


def run(argv,root,log,timeout,env=None):
    start=time.monotonic()
    proc=None;job=None;status="error";code=None
    options={} if os.name=="nt" else {"start_new_session":True}
    with Path(log).open("xb") as stream:
        try:
            proc=subprocess.Popen([sys.executable,"-m","workbench.campaign_process","--",*map(str,argv)],
                cwd=root,env=env,stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,**options)
            if os.name=="nt":job=WindowsJob(proc)
            proc.stdin.write(b"1");proc.stdin.flush();proc.stdin.close()
            try:
                code=proc.wait(timeout=timeout);status="complete" if code==0 else "failed"
            except subprocess.TimeoutExpired:status="timeout"
        finally:
            if proc is not None:
                if job is not None:job.close()
                elif os.name!="nt":
                    try:os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                elif proc.poll() is None:proc.kill()
                if proc.stdin and not proc.stdin.closed:proc.stdin.close()
                proc.wait(timeout=15)
    return dict(status=status,exit=code,elapsed_seconds=time.monotonic()-start)


def main():
    if len(sys.argv)<3 or sys.argv[1]!="--":return 2
    if sys.stdin.buffer.read(1)!=b"1":return 2
    return subprocess.call(sys.argv[2:],stdin=subprocess.DEVNULL)


if __name__=="__main__":
    raise SystemExit(main())
