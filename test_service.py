import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from investigation import CASES, fixture, investigate
from service import initialise, read, apply, app
from resolve import connect


class AgentTests(unittest.TestCase):
    @patch.dict(os.environ, RESOLVE_API_KEY="")
    def test_routes(self):
        expected = {
            "Delayed confirmation": ["Wait","Approval","Approval"],
            "Missing notification": ["Wait","Wait","Review"],
            "Late conflict": ["Approval","Approval","Review"],
            "Duplicate event": ["Approval"]*3,
            "Stale status": ["Approval"]*3,
            "Amount mismatch": ["Review"]*3,
            "Provider pending": ["Review"]*3,
        }
        for name in CASES:
            for t, label in zip((60,130,180),expected[name]):
                c = fixture(name,10482)
                c["second"] = t
                self.assertEqual(investigate(c)["action"],label)

    @patch.dict(os.environ, RESOLVE_API_KEY="mock")
    def test_model_cannot_override(self):
        with patch("investigation.consult",return_value="P6"):
            self.assertEqual(investigate(fixture("Amount mismatch",1))["action"],"Review")
        with patch("investigation.consult",side_effect=httpx.ReadTimeout("timeout")):
            self.assertEqual(investigate(fixture("Duplicate event",2))["action"],"Review")


class ServiceTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, RESOLVE_API_KEY="")
        env.start()
        self.addCleanup(env.stop)
        self.schema = "lab_" + uuid4().hex
        self.db = connect()
        self.addCleanup(self.db.close)
        self.db.execute(f"CREATE SCHEMA {self.schema}")
        self.addCleanup(self.db.execute,f"DROP SCHEMA {self.schema} CASCADE")
        self.db.execute(f"SET search_path TO {self.schema}")
        initialise(self.db)

    def test_changed_evidence(self):
        apply(self.db,10483,0,"investigate")
        self.db.execute("""UPDATE deliveries SET cents=cents+1 WHERE deposit_id=10483""")
        with self.assertRaises(HTTPException):
            apply(self.db,10483,1,"approve")
        self.assertFalse(read(self.db,10483)["posted"])

    def test_decline(self):
        apply(self.db,10483,0,"investigate")
        apply(self.db,10483,1,"decline")
        with self.assertRaises(HTTPException):
            apply(self.db,10483,2,"approve")

    def test_api(self):
        with patch.dict(os.environ,PGOPTIONS=f"-c search_path={self.schema}"), TestClient(app) as client:
            client.headers["X-Resolve"]="sandbox"
            self.assertEqual(len(client.get("/api/cases").json()),7)
            result = client.post("/api/cases",json={"name":"Delayed confirmation","cents":50000})
            path = "/api/cases/" + str(result.json()["id"])
            def run(op,v):
                return client.post(path,json={"op":op,"version":v})
            self.assertEqual(run("approve",0).status_code,409)
            self.assertEqual(run("investigate",0).json()["report"]["action"],"Wait")
            self.assertEqual(run("advance",1).json()["second"],130)
            self.assertEqual(run("investigate",2).json()["report"]["action"],"Approval")
            self.assertTrue(run("approve",3).json()["posted"])
            self.assertEqual(run("approve",3).status_code,409)
            self.assertEqual(run("approve",4).status_code,409)
            self.assertEqual(run("investigate",4).json()["report"]["action"],"Posted")
