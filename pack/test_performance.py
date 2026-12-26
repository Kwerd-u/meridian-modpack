import json,tempfile,sys,unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import performance as p

class PerfTests(unittest.TestCase):
    def test_spark_parse(self):
        rows=['[12:00:00] [Server thread/INFO]: Tick durations (min/med/95%ile/max ms) from last 10s, 1m:', '[12:00:00] [Server thread/INFO]: 0.4/1.1/26.5/80.2; 0.2/1.0/12.3/80.2']
        self.assertEqual(p.parse_tps(rows),{'min_ms':0.4,'median_ms':1.1,'p95_ms':26.5,'max_ms':80.2});self.assertIsNone(p.parse_tps(['TPS 20.0']))
    def test_jfr_attribution_window(self):
        now='2026-12-26T13:00:00Z';later='2026-12-26T13:00:09Z';events=[{'type':'jdk.CPULoad','values':{'startTime':now,'jvmUser':.2,'jvmSystem':.1}}, {'type':'jdk.GarbageCollection','values':{'startTime':now,'duration':'PT0.015S'}},{'type':'jdk.GCHeapSummary','values':{'startTime':now,'heapUsed':1000}}, {'type':'jdk.ExecutionSample','values':{'startTime':now,'sampledThread':{'javaName':'Server thread'},'stackTrace':{'frames':[{'method':{'type':{'name':'java/lang/Object'}}},{'method':{'type':{'name':'mekanism/common/tile/foo'}}}]}}},{'type':'jdk.ExecutionSample','values':{'startTime':later,'sampledThread':{'javaName':'Server thread'},'stackTrace':{'frames':[]}}}]
        v=p.jfr_metrics(events,p.instant(now),p.instant('2026-12-26T13:00:01Z'));self.assertEqual(v['stack_attribution'],{'Mekanism':1});self.assertEqual(v['gc_total_ms'],15);self.assertEqual(v['cpu_mean_pct'],30);self.assertEqual(v['heap_peak_observed_bytes'],1000)
    def test_workload_counts(self):
        self.assertEqual(len(p.commands('baseline')),0);self.assertEqual(len(p.commands('chunkgen')),1);self.assertEqual(len(p.commands('mobs')),51);self.assertEqual(len(p.commands('create')),34);self.assertEqual(len(p.commands('mixed_idle')),258)
    def test_clone_isolated(self):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/'template';base.mkdir();a=p.argsfile(base);a.parent.mkdir(parents=True);a.write_text('fixture');(base/'eula.txt').write_text('eula=true\n');(base/'world').mkdir();(base/'world/secret').write_text('world');(base/'server.properties').write_text('server-ip=0.0.0.0\nrcon.password=secret');(base/'ops.json').write_text('secret');(base/'mods').mkdir();(base/'mods/x.jar').write_text('fake');dest=Path(t)/'test';p.clone(base,dest);self.assertTrue((dest/'mods/x.jar').is_file());self.assertFalse((dest/'world').exists());self.assertFalse((dest/'ops.json').exists());s=(dest/'server.properties').read_text();self.assertIn('server-ip=127.0.0.1',s);self.assertIn('enable-rcon=false',s);self.assertNotIn('secret',s)
    def test_console_real_subprocess(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);stub=root/'fake.py';stub.write_text('import sys\nprint("Done (1.0s)!",flush=True)\nfor line in sys.stdin:\n line=line.strip()\n if line=="stop":break\n if line=="time query gametime":print("The time is 123",flush=True)\n elif line.startswith("say "):print(line,flush=True)\n else:print("OK",flush=True)\n')
            c=p.Console([sys.executable,'-u',str(stub)],root)
            try:c.wait(r'Done',timeout=3);self.assertEqual(p.tick_number(c),123);self.assertTrue(any('OK' in s for s in c.capture('spark tps',3)))
            finally:c.close()
    def test_failure_not_measured(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'fake';root.mkdir()
            with patch.object(p,'clone'),patch.object(p,'Console',side_effect=OSError('start failed')):
                r=p.scenario(root,root,'baseline','java','1G',30)
            self.assertEqual(r['status'],'INCOMPLETE');self.assertIn('start failed',r['reason'])
    def test_report_does_not_claim_active(self):
        text=p.report_body({'run':'MeridianPERF-test','status':'MEASURED','heap':'6G','scenarios':[{'scenario':'create','status':'MEASURED','worst_p95_ms':7,'observed_tps':20}]});self.assertIn('незапитанные',text);self.assertIn('7 | 20',text)
    def test_slow_chunkgen_samples_before_confirmation_and_extends_window(self):
        class Clock:
            now=0
            def sleep(self,delay):self.now+=delay
        clock=Clock()
        class Stub:
            def execute(self,*a):return 'Marked 64 chunks'
            def capture(self,cmd,timeout=30):
                clock.sleep(.2)
                if cmd=='spark tps':return ['Tick durations (min/med/95%ile/max ms): 1/2/3/4']
                return ['Test passed'] if clock.now>=75 else ['Test failed']
        result={}
        with patch.object(p.time,'monotonic',side_effect=lambda:clock.now),patch.object(p.time,'sleep',side_effect=clock.sleep):
            rows=p.measure(Stub(),'chunkgen',0,60,result)
        self.assertEqual(result['chunks_confirmed'],64)
        self.assertGreater(result['load_confirmation_s'],60)
        self.assertTrue(any(x['phase']=='loading_or_verifying' and x['elapsed_s']<60 for x in rows))
        self.assertEqual(rows[-1]['phase'],'after_load_confirmation')
        self.assertGreaterEqual(rows[-1]['elapsed_s'],result['load_confirmation_s'])
    def test_chunkgen_readiness_timeout_fails_closed(self):
        class Clock:
            now=0
            def sleep(self,delay):self.now+=delay
        clock=Clock()
        class Stub:
            def execute(self,*a):return 'Marked 64 chunks'
            def capture(self,cmd,timeout=30):
                clock.sleep(.2)
                return ['Tick durations (min/med/95%ile/max ms): 1/2/3/4'] if cmd=='spark tps' else ['Test failed']
        result={}
        with patch.object(p.time,'monotonic',side_effect=lambda:clock.now),patch.object(p.time,'sleep',side_effect=clock.sleep):
            with self.assertRaises(TimeoutError):p.measure(Stub(),'chunkgen',0,60,result)
        self.assertEqual(result['chunks_confirmed'],0)
        self.assertNotIn('load_confirmation_s',result)
