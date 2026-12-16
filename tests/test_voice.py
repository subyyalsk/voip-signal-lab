import csv
import io
import os
import tempfile
import unittest
from fastapi.testclient import TestClient
scratch = tempfile.TemporaryDirectory()
os.environ.update(APP_ENV="demo", DATA_DIR=scratch.name, APP_TOKEN="test-operator")
from app import app
from analyze import analyze, FIXTURES, stream_analysis, diagnosis
from scripts.asterisk import convert


def demo(kind):
    return analyze(kind,(FIXTURES/(kind+".csv")).read_text())


class Metrics(unittest.TestCase):
    def test_cdr(self):
        result=demo("cdr")["summary"]
        self.assertEqual(result["answer_pct"],70)
        self.assertEqual(result["acd_s"],89)
        self.assertEqual(result["wait_p95_s"],19)

    def test_zero_answers(self):
        raw="call_id,trunk,duration,billsec,disposition\nA,SIP,13,0,BUSY"
        self.assertIsNone(analyze("cdr",raw)["summary"]["acd_s"])

    def test_inconsistent_duration(self):
        with self.assertRaises(ValueError):
            analyze("cdr","call_id,trunk,duration,billsec,disposition\nA,SIP,1,20,ANSWERED")

    def test_cdr_collision(self):
        with self.assertRaises(ValueError):
            analyze("cdr","call_id,trunk,duration,billsec,disposition\nK,T,2,1,ANSWERED\nK,T,2,1,ANSWERED")

    def test_asterisk(self):
        out=io.StringIO()
        with (FIXTURES/"master-synthetic.csv").open() as src:
            convert(src,out)
        self.assertNotIn("demo1",out.getvalue())
        self.assertEqual(analyze("cdr",out.getvalue())["summary"]["acd_s"],60)

    def test_sip(self):
        result=demo("sip")
        self.assertEqual(result["summary"]["answered"],1)
        self.assertEqual(result["summary"]["incomplete"],1)
        self.assertEqual(result["dialogs"][1]["final"],486)
        self.assertEqual(result["dialogs"][0]["setup_ms"],890)

    def test_sip_bad_time(self):
        with self.assertRaises(ValueError):
            analyze("sip","call_id,ms,source,target,message\nid,nan,A,B,INVITE")

    def test_rtp_known(self):
        r=demo("rtp")["streams"]
        self.assertEqual(r[0]["missing"],0)
        self.assertEqual(r[1]["missing"],5)
        self.assertEqual(r[1]["reordered"],10)

    def test_wrap(self):
        v=stream_analysis("a",[(0,65535,2**32-160,8000),(20,0,0,8000)])
        self.assertEqual(v["missing"],0)
        self.assertEqual(v["jitter_ms"],0)

    def test_order_duplicate(self):
        v=stream_analysis("a",[(0,1,160,8000),(22,3,480,8000),(42,2,320,8000),(45,2,320,8000)])
        self.assertEqual([v["missing"],v["duplicate"],v["reordered"]],[0,1,1])

    def test_jitter(self):
        v=stream_analysis("a",[(0,100,0,8000),(36,101,160,8000)])
        self.assertEqual(v["jitter_ms"],1)
        self.assertEqual(v["advisory"]["label"],"short sample")

    def test_large_jump(self):
        with self.assertRaises(ValueError):
            stream_analysis("a",[(0,1,0,8000),(20,9001,160,8000)])

    def test_knn(self):
        self.assertEqual(diagnosis(.1,1)["label"],"low variation")
        self.assertEqual(diagnosis(7,5)["label"],"loss dominant")

    def test_report_lifecycle(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/reports").status_code,401)
            client.headers.update({"Authorization":"Bearer test-operator"})
            for k in ("cdr","sip","rtp"):
                data=client.get("/api/examples/"+k).json()
                r=client.post("/api/reports",json={"title":"example","kind":k,"csv_text":data["csv"]})
                self.assertEqual(r.status_code,201)
                path="/api/reports/"+r.json()["id"]
                self.assertEqual(client.get(path).json()["result"]["kind"],k)
                self.assertEqual(client.delete(path).status_code,200)
                self.assertEqual(client.get(path).status_code,404)

    def test_invalid_import(self):
        with TestClient(app,headers={"Authorization":"Bearer test-operator"}) as client:
            r=client.post("/api/reports",json={"kind":"rtp","title":"test","csv_text":"call_id,x\n1,2"})
            self.assertEqual(r.status_code,422)
