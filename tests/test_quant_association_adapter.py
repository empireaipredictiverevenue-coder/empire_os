import unittest
from datetime import datetime, timezone
import numpy as np
from empire_os.causal_regression import Prior
from empire_os.quant_association_adapter import FrozenSpec, SyntheticEvidence, synthetic_preview, production_preview

class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.spec = FrozenSpec('design.v1','prior.v1',('intercept','treatment','control'),1,Prior([0,0,0],np.eye(3)*0.001,2,1))
        rng=np.random.default_rng(21); z=rng.normal(size=100); t=z+rng.normal(size=100); y=2*t+3*z+rng.normal(size=100)
        self.rows=[dict(tenant_id='t', observation_id=str(i), synthetic_provenance_ref='synthetic:21', schema_version='design.v1',prior_version='prior.v1', features=dict(intercept=1,treatment=t[i],control=z[i]), outcome=y[i],observed_at=datetime(2026,1,1,tzinfo=timezone.utc)) for i in range(100)]
    def run_preview(self): return synthetic_preview(tenant_id='t',spec=self.spec,evidence=SyntheticEvidence('t',self.spec,self.rows))
    def test_packet(self):
        p=self.run_preview(); self.assertLess(abs(p['estimate']-2),.5); self.assertIn('association',p['claim']); self.assertTrue(p['synthetic_only'])
    def test_replay_and_tenant_and_provenance(self):
        for key,value in [('observation_id','0'),('tenant_id','other'),('synthetic_provenance_ref',''),('schema_version','v2'),('prior_version','v2')]:
            old=self.rows[1][key]; self.rows[1][key]=value
            with self.assertRaises(ValueError): self.run_preview()
            self.rows[1][key]=old
    def test_production_fails_closed(self):
        with self.assertRaises(RuntimeError): production_preview()
    def test_weak_variation(self):
        for row in self.rows: row['features']['treatment']=row['features']['control']
        with self.assertRaises(ValueError): self.run_preview()
    def test_schema_and_time(self):
        self.rows[0]['features']['unexpected']=1
        with self.assertRaises(ValueError): self.run_preview()
        del self.rows[0]['features']['unexpected']; self.rows[0]['observed_at']=datetime(2026,1,1)
        with self.assertRaises(ValueError): self.run_preview()
