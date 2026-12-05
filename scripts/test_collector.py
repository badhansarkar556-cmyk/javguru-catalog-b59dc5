#!/usr/bin/env python3
import os,sys,subprocess,unittest
from unittest.mock import patch
sys.path.insert(0,os.path.dirname(__file__))
import auto_catalog as m
class CollectorRecoveryTests(unittest.TestCase):
 def test_unique_fair_pool(self):
  self.assertEqual(m.round_robin_unique([['a','b'],['a','c'],['d','e']],5),['a','c','d','b','e'])
 def test_sync_after_worker_error(self):
  with patch.object(m,'cmd',side_effect=RuntimeError('worker failed')),patch.object(m,'sync') as sync:
   m.collect_and_sync(False);sync.assert_called_once_with(False)
 def test_sync_after_worker_timeout(self):
  with patch.object(m,'cmd',side_effect=subprocess.TimeoutExpired('worker',1)),patch.object(m,'sync') as sync:
   m.collect_and_sync(False);sync.assert_called_once_with(False)
 def test_sync_failure_is_not_hidden(self):
  with patch.object(m,'cmd'),patch.object(m,'sync',side_effect=RuntimeError('sync failed')):
   with self.assertRaises(RuntimeError):m.collect_and_sync(False)
class PoolStateTests(unittest.TestCase):
 def test_cooldown_and_recovery(self):
  import proxy_pool as p
  state={};ip='8.8.8.8:8080';p.update(state,[(ip,'ok')],now=10000)
  self.assertEqual(p.select_prior(state,10,10000),[ip]);p.update(state,[(ip,'network-error')],now=10001)
  self.assertEqual(p.select_prior(state,10,10002),[]);self.assertEqual(p.select_prior(state,10,10022),[ip])
  p.update(state,[(ip,'429')],now=10030);self.assertEqual(p.select_prior(state,10,10900),[])
 def test_persistence_and_private_ip_rejected(self):
  import proxy_pool as p,tempfile
  with tempfile.TemporaryDirectory() as d:
   path=d+'/state.json';state={};p.update(state,[('127.0.0.1:80','ok'),('1.1.1.1:80','ok')],now=10000);p.save(path,state,now=10000)
   self.assertEqual(list(p.load(path,10001)),['1.1.1.1:80']);self.assertEqual(p.load(path,10000+p.TTL+1),{})
if __name__=='__main__':unittest.main()
