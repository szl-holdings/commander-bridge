import importlib.util
from pathlib import Path
import json
import unittest
from unittest.mock import patch, Mock

spec = importlib.util.spec_from_file_location('producer', Path(__file__).resolve().parents[1]/'scripts/heartbeat_push.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class TestProducer(unittest.TestCase):
    def rows(self):
        return [
            {'CommandLine':'remote synthetic secret path', 'CreationDate':'2026-01-01T00:00:00Z', 'ProcessId':123},
            {'CommandLine':'synthetic worker secret path', 'CreationDate':'2026-01-01T00:00:01Z', 'ProcessId':456, 'ParentProcessId':123},
        ]
    def build(self, rows, ops):
        return p.build_heartbeat(rows, ops, now=p.parse_when('2026-01-01T00:20:00Z'))
    def test_timestamps(self):
        self.assertEqual(p.parse_when('2026-01-01T01:00:00+01:00'), p.parse_when('2026-01-01T00:00:00Z'))
        self.assertEqual(p.parse_when('20260101010000.000000+060'), p.parse_when('2026-01-01T00:00:00Z'))
        self.assertEqual(p.parse_when('/Date(1000+0100)/'), 1)
        for bad in ('2026-01-01T00:00:00','20260101000000','bad', None):
            self.assertIsNone(p.parse_when(bad))
    def test_healthy_minimal_schema(self):
        beat=self.build(self.rows(), {'verdict':'GREEN','roundtrip_ms':42,'error':'secret'})
        self.assertEqual(beat['status'], 'LIVE')
        self.assertEqual(set(beat), {'schema','status','utc','rail_ops_test'})
        self.assertEqual(set(beat['rail_ops_test']), {'verdict','roundtrip_ms'})
        self.assertNotIn('secret',json.dumps(beat))
    def test_rail_and_creation_fail_closed(self):
        for ops in ({'verdict':'RED','roundtrip_ms':1},{'verdict':'GREEN','roundtrip_ms':True},{'verdict':'GREEN','roundtrip_ms':-1},{'verdict':'unknown','roundtrip_ms':42}):
            self.assertEqual(self.build(self.rows(), ops)['status'],'DEGRADED')
        for when in ('2026-01-01T00:30:00Z','2026-01-01T00:19:59Z','bad'):
            rows=self.rows();rows[0]['CreationDate']=when
            self.assertEqual(self.build(rows,{'verdict':'GREEN','roundtrip_ms':42})['status'],'DEGRADED')
        rows=self.rows(); rows[1]['ParentProcessId']=456
        self.assertEqual(self.build(rows,{'verdict':'GREEN','roundtrip_ms':42})['status'],'DEGRADED')
        self.assertEqual(self.build(self.rows()[:1],{'verdict':'GREEN','roundtrip_ms':42})['status'],'DEGRADED')
    def test_pid_reuse_and_ambiguous_chain(self):
        ops={'verdict':'GREEN','roundtrip_ms':42}
        rows=self.rows()
        rows[0]['CreationDate']='2026-01-01T00:10:00Z'
        rows[1]['CreationDate']='2026-01-01T00:00:01Z'
        self.assertEqual(self.build(rows,ops)['status'],'DEGRADED')
        for bad in (None,0,True,123):
            rows=self.rows();rows[1]['ProcessId']=bad
            self.assertEqual(self.build(rows,ops)['status'],'DEGRADED')
        rows=self.rows(); rows[1]['CreationDate']=rows[0]['CreationDate']
        self.assertEqual(self.build(rows,ops)['status'],'DEGRADED')
        rows=self.rows(); rows.append(dict(rows[1],ProcessId=333))
        self.assertEqual(self.build(rows,ops)['status'],'DEGRADED')
        self.assertEqual(self.build(self.rows(),ops)['status'],'LIVE')
    def test_monotonic_roundtrip(self):
        with patch.object(p.time,'monotonic', side_effect=[10.0,10.25]), patch.object(p.subprocess,'run',return_value=Mock(returncode=0,stdout=b'1')):
            ops=p.rail_ops_test()
        self.assertEqual(ops['verdict'],'GREEN')
        self.assertEqual(ops['roundtrip_ms'],250)
    def test_main_no_unvalidated_push(self):
        with patch.object(p,'service_procs',return_value=[]),patch.object(p,'rail_ops_test',return_value={'verdict':'RED','roundtrip_ms':5}),patch.object(p,'pick_token',return_value=('synthetic',0,False)),patch.object(p,'push') as push,patch.object(p,'log'),patch('builtins.print'):
            self.assertEqual(p.main(),1)
            push.assert_not_called()
    def test_main_mocked_push_minimal(self):
        with patch.object(p,'service_procs',return_value=[]),patch.object(p,'rail_ops_test',return_value={'verdict':'RED','roundtrip_ms':5}),patch.object(p,'pick_token',return_value=('synthetic',0,True)),patch.object(p,'push',return_value={'success':True}) as push,patch.object(p,'log'),patch('builtins.print'):
            self.assertEqual(p.main(),0)
            beat=json.loads(push.call_args.args[1])
            self.assertEqual(beat['status'],'DEGRADED')
            self.assertEqual(set(beat),{'schema','utc','rail_ops_test','status'})

if __name__=='__main__': unittest.main()
