import unittest
from datetime import datetime,timezone
from uuid import UUID
import importlib.util
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from hna.collectors.contracts import Platform,Device,FixtureResponse
from hna.collectors.fixture_parser import collect,PLATFORM
from hna.collectors.api import fixture_router
from hna.persistence.audit import Anchor,EventBody,make_event,verify,ZERO
from hna.workflow import Actor
N=lambda i:UUID(int=i)
NOW=datetime(2027,1,1,tzinfo=timezone.utc)
DEVICE=Device(id=N(1),environment=N(99),platform=PLATFORM)
HEAD="Headend Tunnel Tailend State Setup Hold Bandwidth(kbps)"
ROW="PE1 Tunnel1 PE2 up 7 7 20000"

def response(text,**kw):
    return FixtureResponse(**{"device":DEVICE.id,"environment":DEVICE.environment,
        "command":"tunnels_brief","transport":"FIXTURE_OK","complete":True,
        "text":text,"observed_at":NOW,**kw})

class CollectorTests(unittest.TestCase):
    def test_tunnel_ok_units(self):
        o=collect(DEVICE,response(HEAD+"\n"+ROW))
        self.assertEqual(o.parse_status,"OK")
        self.assertEqual(o.tunnels[0].requested_bps,20_000_000)
    def test_confirmed_empty(self):
        for text in (HEAD,HEAD+"\n(no head-end tunnels on this transit router)"):
            self.assertEqual(collect(DEVICE,response(text)).parse_status,"EMPTY_CONFIRMED")
    def test_error_not_empty(self):
        for text in ("Tunnel table not found","% Invalid input","garbage","",HEAD+"\ngarbage",HEAD+"\n"+ROW+"\nmalformed",HEAD+"\n"+ROW+"\n"+ROW):
            with self.subTest(text=text):
                o=collect(DEVICE,response(text))
                self.assertEqual(o.parse_status,"PARSE_ERROR")
                self.assertFalse(o.tunnels)
    def test_transport_separate(self):
        for transport in ("TIMEOUT","ERROR"):
            o=collect(DEVICE,response(HEAD,transport=transport))
            self.assertEqual((o.transport,o.parse_status),(transport,"NOT_RUN"))
    def test_truncated(self):
        self.assertEqual(collect(DEVICE,response(HEAD+"\n"+ROW,complete=False)).parse_status,"TRUNCATED")
    def test_unsupported_vendor_or_image(self):
        for platform in (Platform(vendor="Huawei",os="VRP",version="fixture-v1",image="synthetic"),
                         PLATFORM.model_copy(update={"image":"other"})):
            self.assertEqual(collect(DEVICE.model_copy(update={"platform":platform}),response(HEAD)).parse_status,"UNSUPPORTED")
    def test_scope(self):
        with self.assertRaises(ValueError):
            collect(DEVICE,response(HEAD,device=N(2)))
    def test_ted_unresolved_no_invented_capacity(self):
        o=collect(DEVICE,response("OSPF traffic-eng topology\nRouter ID: 192.0.2.1 Link ID: 192.0.2.2 Metric: 10 Reservable: 100000 kbps",command="ospf_te_topology"))
        self.assertEqual(o.parse_status,"OK")
        self.assertEqual(o.ted[0].unreserved_bps,(None,)*8)
        self.assertEqual(o.ted[0].resolution,"unresolved")
        self.assertEqual(o.ted[0].reservable_bps,100_000_000)
    def test_ted_invalid_or_incomplete(self):
        for text in ("OSPF traffic-eng topology","garbage","OSPF traffic-eng topology\nRouter ID: wrong Link ID: 192.0.2.2 Metric: 10 Reservable: 10 kbps"):
            self.assertEqual(collect(DEVICE,response(text,command="ospf_te_topology")).parse_status,"PARSE_ERROR")

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.e1=make_event(EventBody(environment=N(99),sequence=1,actor=N(2),action="SNAPSHOT_RECORDED",
             outcome="OK",subject=N(3),subject_digest="a"*64,observed_at=NOW,previous_hash=ZERO))
        self.e2=make_event(self.e1.body.model_copy(update={"sequence":2,"previous_hash":self.e1.event_hash,"subject":N(4)}))
        self.anchor=Anchor(environment=N(99),count=2,tail_hash=self.e2.event_hash)
    def test_valid_and_empty_anchor(self):
        self.assertTrue(verify([self.e1,self.e2],self.anchor))
        self.assertTrue(verify([],Anchor(environment=N(99),count=0,tail_hash=ZERO)))
    def test_missing_stale_or_wrong_scope_anchor(self):
        for anchor in (None,self.anchor.model_copy(update={"count":1}),self.anchor.model_copy(update={"environment":N(98)})):
            self.assertFalse(verify([self.e1,self.e2],anchor))
    def test_tail_deletion_reorder_duplicate(self):
        for rows in ([self.e1],[],[self.e2,self.e1],[self.e1,self.e1]):
            self.assertFalse(verify(rows,self.anchor))
    def test_content_tamper_and_rehash(self):
        modified=make_event(self.e2.body.model_copy(update={"subject_digest":"b"*64}))
        self.assertFalse(verify([self.e1,modified],self.anchor))

class ApiTests(unittest.TestCase):
    def test_scope_filter_and_no_write(self):
        a=Actor(id=N(4),environment=N(99),role="requester")
        o=collect(DEVICE,response(HEAD+"\n"+ROW))
        other=o.model_copy(update={"environment":N(98),"device":N(5)})
        app=FastAPI()
        app.include_router(fixture_router(authenticated_actor=lambda:a,observations=(o,other)))
        c=TestClient(app)
        r=c.get("/api/v1/observations")
        self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()["observations"]),1)
        self.assertEqual(c.get(f"/api/v1/observations?device={N(5)}").json()["observations"],[])
        self.assertEqual(c.post("/api/v1/observations").status_code,405)
        self.assertNotIn("text",r.json()["observations"][0])
    def test_invalid_actor(self):
        app=FastAPI()
        app.include_router(fixture_router(authenticated_actor=lambda:None,observations=()))
        self.assertEqual(TestClient(app).get("/api/v1/observations").status_code,401)

@unittest.skipUnless(importlib.util.find_spec("sqlalchemy"),"SQLAlchemy absent; isolated dependency test required")
class SchemaTests(unittest.TestCase):
    def test_postgresql_ddl_compile(self):
        from sqlalchemy.schema import CreateTable
        from sqlalchemy.dialects.postgresql import dialect
        from hna.persistence.schema import metadata
        self.assertEqual(len(metadata.tables),4)
        for table in metadata.sorted_tables:
            self.assertIn("CREATE TABLE",str(CreateTable(table).compile(dialect=dialect())))
