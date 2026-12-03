"""Independently specified behavior derived from documented teaching workflows.
Original fixtures. Not direct live-source differential testing.
"""
import pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'public'))
from engine import run_trace
class DocumentedContracts(unittest.TestCase):
 def test_input_cursor_tracks_read_events_not_print_events(self):
  r=run_trace('total=0\nfor i in range(3):\n    total+=int(input())\nprint(total)',['8','12','16'])
  self.assertIsNone(r['error'])
  self.assertEqual(r['stdout'],'36\n')
  self.assertEqual(r['steps'][0]['stdinCursor'],0)
  self.assertEqual(r['steps'][-1]['stdinCursor'],3)
  self.assertEqual(sorted({s['stdinCursor'] for s in r['steps']}),[0,1,2,3])
  self.assertEqual([s['stdinCursor'] for s in r['steps']],sorted(s['stdinCursor'] for s in r['steps']))
 def test_input_request_then_replay_with_saved_values(self):
  src='a=input("First?")\nb=input("Next?")\nprint(a+"-"+b)'
  r=run_trace(src,['north'])
  self.assertEqual(r['inputRequest'],{'prompt':'Next?','index':1})
  r=run_trace(src,['north','south'])
  self.assertIsNone(r['error']);self.assertIsNone(r['inputRequest'])
  self.assertEqual(r['stdout'],'First?Next?north-south\n')
 def test_nested_alias_vs_copy(self):
  r=run_trace('a=[5,7]\nb=a\nc=list(a)\nb.append(9)\nprint(a,c)')
  self.assertEqual(r['stdout'],'[5, 7, 9] [5, 7]\n')
  s=r['steps'][-1];v=s['frames'][0]['vars']
  self.assertEqual(v['a'],v['b']);self.assertNotEqual(v['a'],v['c'])
  self.assertEqual(s['heap'][v['c']['ref']]['items'],['5','7'])
 def test_caught_exception_has_event_and_recovery(self):
  r=run_trace('try:\n    z=1/0\nexcept ZeroDivisionError:\n    z=6\nprint(z)')
  self.assertIsNone(r['error']);self.assertEqual(r['stdout'],'6\n')
  self.assertTrue(any(s.get('exception',{}).get('type')=='ZeroDivisionError' for s in r['steps']))
