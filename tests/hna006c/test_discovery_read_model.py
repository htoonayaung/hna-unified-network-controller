import json
from copy import deepcopy
from pathlib import Path
from uuid import UUID
import unittest
from hna.discovery_read_model import project_fixture

SAMPLE = json.loads((Path(__file__).parent/'fixtures/cisco_sample.json').read_text())

def project(data=None):
    return project_fixture(deepcopy(SAMPLE) if data is None else data,
                           expected_device_id='R1', device_uuid=UUID(int=1))

def link():
    return dict(src='R1',dst='R2',interface='e0/0',metric=10,provenance='headend',
                reservable_mbps=100,unreserved_mbps_by_priority=[100]*8,stale=False,affinity=0,srlg=[])

class DiscoveryContractTests(unittest.TestCase):
    def test_sample_offline_only(self):
        p = project()
        assert p['mode']=='SYNTHETIC' and not p['operational'] and not p['router_access']
        assert not p['planner_eligible'] and p['freshness']=='UNVERIFIED'
        assert p['collected_at'] is None and p['id']==str(UUID(int=1))
        assert p['sections']['interfaces']['data'][0]['reserved_mbps']==0

    def test_sample_empty_not_confirmed(self):
        p=project()
        assert p['sections']['tunnels']['status']=='EMPTY_UNVERIFIED'
        assert p['sections']['ted_link']['status']=='EMPTY_UNVERIFIED'
        assert not p['empty_tables_confirmed']

    def test_missing_vs_empty(self):
        d=deepcopy(SAMPLE); del d['data']['tunnels']
        assert project(d)['sections']['tunnels']=={'status':'NOT_OBSERVED','data':None}

    def test_partial_and_raw_secret_not_exposed(self):
        d=deepcopy(SAMPLE); d['status']='partial'; d['errors']=[{'raw':'SECRET-RAW'}]
        d['capability']['commands']={'tunnels':'show SECRET-COMMAND'}
        p=project(d)
        assert p['error_count']==1 and 'SECRET-' not in json.dumps(p)
        assert all(s['status']=='UNVERIFIED_COLLECTION' for s in p['sections'].values())

    def test_failure_not_verified(self):
        for status in ['unreachable','auth_failed','timeout','parse_error','unsupported','stale']:
            with self.subTest(status=status):
                d=deepcopy(SAMPLE); d['status']=status
                p=project(d)
                assert not p['planner_eligible'] and all(s['status']=='UNVERIFIED_COLLECTION' for s in p['sections'].values())

    def test_reject_bad_contract(self):
        mutators=[
        lambda d:d.update(device_id='R2'),
        lambda d:d['data']['device'].update(device_id='R2'),
        lambda d:d['data']['device'].update(vendor='huawei_vrp'),
        lambda d:d.update(schema_version='2.0'),
        lambda d:d.update(collected_at='2027-01-01T12:00:00'),
        lambda d:d.update(errors=['error']),
        lambda d:d['data']['interfaces'][0].update(reserved_mbps=-1),
        lambda d:d['data']['interfaces'][0].update(reserved_mbps=751),
        lambda d:d['data']['interfaces'][0].update(oper_up='true'),
        lambda d:d['data']['interfaces'][0].update(reserved_mbps=True),
        lambda d:d['data']['interfaces'][0].update(reserved_mbps=float('nan')),
        lambda d:d['data']['interfaces'].append(deepcopy(d['data']['interfaces'][0])),
        lambda d:d['data'].update(raw='secret'),
    ]
        for i,mutator in enumerate(mutators):
            with self.subTest(case=i):
                d=deepcopy(SAMPLE); mutator(d)
                with self.assertRaises(ValueError): project(d)

    def test_timestamp_preserved_not_freshness(self):
        d=deepcopy(SAMPLE); d['collected_at']='2027-01-01T12:00:00+06:30'
        p=project(d)
        assert p['collected_at']=='2027-01-01T05:30:00+00:00'
        assert p['freshness']=='UNVERIFIED' and not p['planner_eligible']


    def test_ted_never_live_even_headend_labeled(self):
        d=deepcopy(SAMPLE); d['data']['ted_link']=[link()]
        p=project(d)
        assert p['sections']['ted_link']['data'][0]['unreserved_mbps_by_priority']==[100]*8
        assert not p['planner_eligible'] and p['mode']=='SYNTHETIC'

    def test_bad_ted(self):
        for change in [{'unreserved_mbps_by_priority':[100]*7}, {'unreserved_mbps_by_priority':[101]*8}, {'dst':'R1'}, {'metric':True}]:
            with self.subTest(change=change):
                d=deepcopy(SAMPLE); t=link(); t.update(change); d['data']['ted_link']=[t]
                with self.assertRaises(ValueError): project(d)

    def test_tunnel_fixture_is_not_observed_operational_state(self):
        d=deepcopy(SAMPLE)
        d['data']['tunnels']=[dict(device_id='R1',dst='10.255.0.2',src='10.255.0.1',
            name='Tunnel1',tunnel_id=1,bandwidth_mbps=20,setup_priority=7,hold_priority=7,
            affinity_exclude=None,affinity_include=None,path_option='explicit',
            explicit_path=['10.255.0.2'],resolved_hops=[{'hop':'10.255.0.2','resolution':'resolved'}],state='up')]
        p=project(d)
        assert p['sections']['tunnels']['status']=='FIXTURE_DATA'
        assert not p['operational'] and not p['planner_eligible']
        d['data']['tunnels'][0]['hold_priority']=8
        with self.assertRaises(ValueError): project(d)
