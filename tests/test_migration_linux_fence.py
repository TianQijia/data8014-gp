"""Isolated Linux-only tests of production AST guards; no real batch paths."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import tempfile
import unittest

if not sys.platform.startswith('linux'):
    raise unittest.SkipTest('Linux-only flock and proc tests')
import fcntl

module = None
tree = None


def load_source(path):
    global module, tree
    module = runpy.run_path(str(path))
    tree = ast.parse(module['REMOTE'])

def extract_function(name, env):
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<production-guard>','exec'),env)
    return env[name]


def require(value,message):
    if not value: raise ValueError(message)


class Guards(unittest.TestCase):
    def test_pid_reuse_rejected(self):
        env={'process':lambda pid:{'uid':1019,'start_ticks':'different','argv':[]},'x':{'pid':1,'uid':1019,'start_ticks':'original','python':'/python','plan_sha':'pin'},
             'control':Path('/test/control'),'root':Path('/test'),'require':require}
        identity=extract_function('daemon_identity',env)
        with self.assertRaises(ValueError):identity()

    def test_pending_recovery_must_match_exact_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            control=Path(temp); jobs=['done']+['n'+str(i) for i in range(12)]+['resume']
            status={'plan_sha256':'pin','stop_requested':False,'jobs':{j:{'status':'queued'} for j in jobs}}
            status['jobs']['done']={'status':'completed'}
            status['jobs']['resume']={'status':'queued','attempt':1,'preemptions':[{'action':'resume','attempt':1,'checkpoint_sha256':'cp','step':10}],
                                      'recovery':{'action':'resume','checkpoint_sha256':'cp','step':10}}
            env={'json':json,'control':control,'x':{'plan_sha':'pin','resume_job':'resume','resume_sha':'cp','resume_step':10},'require':require}
            check=extract_function('checked_status',env)
            (control/'status.json').write_text(json.dumps(status))
            result=check({'jobs':jobs}); self.assertEqual(result[2][-1],'resume')
            status['jobs']['resume']['recovery']['checkpoint_sha256']='changed'
            (control/'status.json').write_text(json.dumps(status))
            with self.assertRaises(ValueError):check({'jobs':jobs})
            status['stop_requested']=True
            (control/'status.json').write_text(json.dumps(status))
            with self.assertRaises(ValueError):check({'jobs':jobs})

    def test_resume_checkpoint_byte_drift_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); control=root/'control';control.mkdir();job='resume'
            training=root/'jobs'/job/'training';training.mkdir(parents=True);(training/'last.pt').write_bytes(b'changed')
            (control/'corrected-mixture.json').write_text(json.dumps({'arms':{'arm':{'expected_tokens':{'103':{'total':192989038}}}}}))
            import hashlib
            def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
            env={'root':root,'control':control,'x':{'resume_job':job,'resume_sha':'f'*64},'sha':sha,'require':require,'json':json,'pathlib':__import__('pathlib')}
            check=extract_function('resume_evidence',env)
            with self.assertRaises(ValueError):check({'job_specs':{job:{'arm':'arm','seed':103}}},{'jobs':{}},[job])

    def test_resume_bootstrap_reapply_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'jobs').mkdir();status=root/'status.json';status.write_text('{}')
            bootstrap=ast.parse(module['BOOTSTRAP'])
            env={'Path':Path,'read':lambda p:{},'sha':lambda p:'unused'}
            exec(compile(bootstrap,'<production-bootstrap>','exec'),env)
            with self.assertRaises(ValueError):env['resource_initial_jobs'](root,{},status)

    def test_busy_production_flock_returns_without_stop(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);control=root/'control';control.mkdir();lockdir=root/'locks';lockdir.mkdir()
            lockpath=lockdir/'gpu-GPU-test.lock';fd=os.open(lockpath,os.O_CREAT|os.O_RDWR,0o600);fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:
                node=next(n for n in tree.body if isinstance(n,ast.Try) and any(isinstance(v,ast.For) for v in n.body))
                env={'os':os,'fcntl':fcntl,'stat':stat,'lockdir':lockdir,'entries':[('GPU-test','gpu','driver')],
                     'locks':[],'x':{'uid':os.getuid()},'require':require,'print':print,'json':json,'sys':sys}
                with contextlib.redirect_stdout(io.StringIO()),self.assertRaises(SystemExit):
                    exec(compile(ast.Module(body=[node],type_ignores=[]),'<production-fence>','exec'),env)
                self.assertFalse((control/'STOP').exists());self.assertFalse((control/'resource-transfer-intent.json').exists())
            finally:os.close(fd)

if __name__=='__main__':
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('CORRECTED_MIGRATION_SOURCE', Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/migrate_corrected_mixture_partition.py'))
    load_source(source)
    unittest.main(argv=[sys.argv[0]])
else:
    source = Path(os.environ.get('CORRECTED_MIGRATION_SOURCE', Path(__file__).resolve().parents[1] / 'submissions/experiments/tools/migrate_corrected_mixture_partition.py'))
    load_source(source)
