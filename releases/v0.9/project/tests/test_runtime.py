import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from engine import runtime

class RuntimeTests(unittest.TestCase):
 def wf(self,nodes,connections,start='t'):
  return {'start':start,'nodes':nodes,'connections':connections}
 def test_multi_input_waits_for_both_branches(self):
  w=self.wf([{'id':'t','type':'trigger'},{'id':'a','type':'set','params':{'values':{'a':1}}},{'id':'b','type':'set','params':{'values':{'b':2}}},{'id':'m','type':'merge'}],{'t':['a','b'],'a':['m'],'b':['m']})
  with tempfile.TemporaryDirectory() as d,patch.object(runtime,'HISTORY',Path(d)/'h.jsonl'):
   r=runtime.run(w)
  self.assertEqual(r['status'],'completed'); self.assertEqual(r['outputs']['m']['items'],[{'a':1},{'b':2}])
 def test_if_routes_only_matching_branch(self):
  w=self.wf([{'id':'t','type':'trigger','params':{'payload':{'ok':True}}},{'id':'i','type':'if','params':{'key':'ok','operator':'truthy'}},{'id':'yes','type':'set','params':{'values':{'result':'yes'}}},{'id':'no','type':'set','params':{'values':{'result':'no'}}}],{'t':['i'],'i':[{'to':'yes','branch':'true'},{'to':'no','branch':'false'}]})
  with tempfile.TemporaryDirectory() as d,patch.object(runtime,'HISTORY',Path(d)/'h.jsonl'): r=runtime.run(w)
  self.assertIn('yes',r['outputs']); self.assertNotIn('no',r['outputs'])
 def test_simulated_http_never_networks(self):
  w=self.wf([{'id':'t','type':'http_mock'}],{})
  with tempfile.TemporaryDirectory() as d,patch.object(runtime,'HISTORY',Path(d)/'h.jsonl'): r=runtime.run(w)
  self.assertFalse(r['outputs']['t']['network_used'])
 def test_failure_is_recorded(self):
  w=self.wf([{'id':'t','type':'fail'}],{})
  with tempfile.TemporaryDirectory() as d,patch.object(runtime,'HISTORY',Path(d)/'h.jsonl'):
   r=runtime.run(w); self.assertEqual(len(runtime.history()),1)
  self.assertEqual(r['status'],'failed')
 def test_retry_bounded(self):
  w=self.wf([{'id':'t','type':'fail','retry':{'max_attempts':2}}],{})
  with tempfile.TemporaryDirectory() as d,patch.object(runtime,'HISTORY',Path(d)/'h.jsonl'): r=runtime.run(w)
  self.assertEqual(r['trace'][0]['attempts'],2)
 def test_unknown_node_rejected(self):
  self.assertFalse(runtime.validate(self.wf([{'id':'t','type':'shell'}],{}))['valid'])
if __name__=='__main__': unittest.main()
