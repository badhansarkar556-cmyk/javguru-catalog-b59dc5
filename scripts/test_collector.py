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
if __name__=='__main__':unittest.main()
