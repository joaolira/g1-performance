"""Windows-only supervisor. Named job is the concurrency gate, not a stale file."""
import ctypes as C
from ctypes import wintypes as W
import hashlib, os, pathlib, subprocess, sys, time
from datetime import datetime

K = C.WinDLL('kernel32', use_last_error=True)
def api(name, restype, *args):
    f = getattr(K, name); f.restype = restype; f.argtypes = args; return f
H=W.HANDLE; D=W.DWORD; B=W.BOOL; P=C.c_void_p
create=api('CreateJobObjectW',H,P,W.LPCWSTR)
openjob=api('OpenJobObjectW',H,D,B,W.LPCWSTR)
close=api('CloseHandle',B,H)
setjob=api('SetInformationJobObject',B,H,C.c_int,P,D)
query=api('QueryInformationJobObject',B,H,C.c_int,P,D,P)
assign=api('AssignProcessToJobObject',B,H,H)
terminate=api('TerminateJobObject',B,H,C.c_uint)
current=api('GetCurrentProcess',H)
injob=api('IsProcessInJob',B,H,H,C.POINTER(B))
class Basic(C.Structure):
    _fields_=[('perProcess',C.c_int64),('perJob',C.c_int64),('flags',D),('minWS',C.c_size_t),('maxWS',C.c_size_t),('active',D),('affinity',C.c_size_t),('priority',D),('scheduling',D)]
class Extended(C.Structure):
    _fields_=[('basic',Basic),('io',C.c_uint64*6),('processMemory',C.c_size_t),('jobMemory',C.c_size_t),('peakProcess',C.c_size_t),('peakJob',C.c_size_t)]
class Accounting(C.Structure):
    _fields_=[('times',C.c_int64*4),('faults',D),('total',D),('active',D),('terminated',D)]
class Startup(C.Structure):
    _fields_=[('cb',D),('reserved',W.LPWSTR),('desktop',W.LPWSTR),('title',W.LPWSTR),('coords',D*8),('show',W.WORD),('reserved2',W.WORD),('ptr',P),('stdin',H),('stdout',H),('stderr',H)]
class Process(C.Structure):
    _fields_=[('process',H),('thread',H),('pid',D),('tid',D)]
spawn=api('CreateProcessW',B,W.LPCWSTR,W.LPWSTR,P,P,B,D,P,W.LPCWSTR,C.POINTER(Startup),C.POINTER(Process))
resume=api('ResumeThread',D,H)
wait=api('WaitForSingleObject',D,H,D)
exitcode=api('GetExitCodeProcess',B,H,C.POINTER(D))
kill=api('TerminateProcess',B,H,C.c_uint)
def require(ok):
    if not ok: raise C.WinError(C.get_last_error())
def git(*args):
    return subprocess.check_output(['git',*args],text=True,stderr=subprocess.DEVNULL).strip()
def main():
    root=pathlib.Path(__file__).resolve().parent; os.chdir(root)
    gitdir=os.path.normcase(os.path.realpath(git('rev-parse','--absolute-git-dir')))
    key=hashlib.sha256(gitdir.encode()).hexdigest()
    name='Global\\G1Performance_'+key
    if sys.argv[1]=='--check':
        h=openjob(4,False,name)
        if not h:return 2
        try:
            member=B(); require(injob(current(),h,C.byref(member))); return 0 if member.value else 2
        finally:close(h)
    mode=sys.argv[1]; worker={'publicador':'publicar_git_worker.bat','ffserj':'atualizar_ffserj_worker.bat','manutencao':'manutencao_worker.bat','teste':'teste_worker.bat'}[mode]
    prod={'https://github.com/joaolira/g1-performance.git','https://github.com/joaolira/g1-performance','git@github.com:joaolira/g1-performance.git'}
    try: urls=[git('remote','get-url','origin'),git('remote','get-url','--push','origin')]
    except subprocess.CalledProcessError: urls=[]
    env='producao' if urls and all(x in prod for x in urls) else 'homologacao' if urls and all(pathlib.Path(x).exists() for x in urls) else 'outro'
    logdir=pathlib.Path(os.environ['LOCALAPPDATA'])/'G1Performance'/env/key[:12]/'logs';logdir.mkdir(parents=True,exist_ok=True)
    os.environ['G1_LOGDIR']=str(logdir)
    def log(msg):
        line=f'{datetime.now().astimezone().isoformat()} [{mode}] [PID {os.getpid()}] {msg}'
        print(line,flush=True)
        try:
            with (logdir/'concorrencia.log').open('a',encoding='utf-8') as f:f.write(line+'\n')
        except OSError as e:print(f'AVISO: {e}',flush=True)
    C.set_last_error(0); h=create(None,name); err=C.get_last_error()
    if not h or err==183:
        if h:close(h)
        log('BLOQUEADO - Job ativo ou indisponivel.');return 2
    p=Process(); assigned=False
    try:
        info=Extended();info.basic.flags=0x2000
        require(setjob(h,9,C.byref(info),C.sizeof(info)))
        log('BLOQUEIO ADQUIRIDO');print('Logs:',logdir,flush=True)
        si=Startup();si.cb=C.sizeof(si)
        cmd=os.environ['ComSpec']; line=C.create_unicode_buffer(f'"{cmd}" /d /c {worker}')
        require(spawn(cmd,line,None,None,False,4,None,str(root),C.byref(si),C.byref(p)))
        require(assign(h,p.process));assigned=True
        log(f'WORKER PID {p.pid}')
        require(resume(p.thread)!=0xffffffff)
        require(wait(p.process,0xffffffff)==0)
        code=D();require(exitcode(p.process,C.byref(code)))
        return code.value
    finally:
        if p.process:
            if assigned:require(terminate(h,1))
            else:require(kill(p.process,1))
            require(wait(p.process,0xffffffff)==0)
            close(p.thread);close(p.process)
        if assigned:
            while True:
                a=Accounting();require(query(h,1,C.byref(a),C.sizeof(a),None))
                if not a.active:break
                time.sleep(.05)
        close(h);log('BLOQUEIO LIBERADO')
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('ERRO:',e,file=sys.stderr);sys.exit(1)
