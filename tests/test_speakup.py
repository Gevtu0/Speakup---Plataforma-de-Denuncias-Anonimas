"""Offline tests using temporary databases and synthetic reports only."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from fastapi.testclient import TestClient
from speakup.app import create_app, COOKIE
from speakup.config import Settings
from speakup.db import connect, utc_now
from speakup.security import hash_password, verify_password, RateLimiter, digest

PASSWORD = "synthetic-test-only-2026!"
DESCRIPTION = "Registro fictício de demonstração, sem pessoas ou acontecimentos reais."


class ProjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.app = create_app(Settings(self.path, ("http://testserver",)))
        self.client = TestClient(self.app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.addCleanup(self.tmp.cleanup)
        with connect(self.path) as c:
            c.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,'admin',?)",
                      ("gestor", hash_password(PASSWORD), utc_now()))

    def register(self, username="usuario", client=None):
        r = (client or self.client).post("/api/auth/register",json={"username":username,"password":PASSWORD})
        self.assertEqual(r.status_code,201,r.text)
        return r.json()["user"]

    def admin(self, client=None):
        c = client or self.client
        r=c.post("/api/admin/login",json={"username":"gestor","password":PASSWORD})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["user"]

    def report(self, client=None, linked=False, csrf=None, description=DESCRIPTION):
        headers={"X-CSRF-Token":csrf} if csrf else {}
        r=(client or self.client).post("/api/reports",headers=headers,json={"category":"ethics","description":description,"linked":linked})
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def test_pages_and_security_headers(self):
        for path in ("/","/admin","/assets/styles.css","/assets/common.js","/assets/public.js","/assets/admin.js","/health"):
            r=self.client.get(path)
            self.assertEqual(r.status_code,200,path)
            self.assertEqual(r.headers["cache-control"],"no-store")
            self.assertEqual(r.headers["x-content-type-options"],"nosniff")
            self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])
        self.assertEqual(self.client.get("/data/test.sqlite3").status_code,404)
        self.assertEqual(self.client.get("/docs").status_code,404)
        self.assertEqual(self.client.get("/",headers={"Host":"untrusted.example"}).status_code,400)

    def test_anonymous_no_account_and_hashed_tracking_code(self):
        data=self.report()
        with connect(self.path) as c:
            row=c.execute("SELECT account_id,tracking_hash,reference FROM reports").fetchone()
            self.assertIsNone(row["account_id"])
            self.assertEqual(row["tracking_hash"],digest(data["code"]))
            self.assertNotEqual(row["tracking_hash"],data["code"])
        self.assertNotEqual(data["reference"],data["code"])
        result=self.client.post("/api/reports/track",json={"code":data["code"]})
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["status"],"received")
        for forbidden in ("description","code","account_username","account_id","tracking_hash"):
            self.assertNotIn(forbidden,result.json())

    def test_invalid_tracking_code_and_reference(self):
        self.assertEqual(self.client.post("/api/reports/track",json={"code":"SU-001"}).status_code,422)
        self.assertEqual(self.client.post("/api/reports/track",json={"code":"SPK-"+"x"*32}).status_code,404)

    def test_optional_registration_and_password_hash(self):
        user=self.register()
        self.assertEqual(user["role"],"user")
        self.assertTrue(user["csrf"])
        with connect(self.path) as c:
            row=c.execute("SELECT password_hash FROM users WHERE username='usuario'").fetchone()
            self.assertNotEqual(row["password_hash"],PASSWORD)
            self.assertTrue(verify_password(PASSWORD,row["password_hash"]))
            self.assertFalse(verify_password("wrong",row["password_hash"]))
        cookie=self.client.cookies.get(COOKIE)
        with connect(self.path) as c:
            row=c.execute("SELECT token_hash FROM sessions").fetchone()
            self.assertEqual(row["token_hash"],digest(cookie))

    def test_anonymous_while_logged_in_and_linked_opt_in(self):
        user=self.register()
        anon=self.report()
        linked=self.report(linked=True,csrf=user["csrf"])
        account=self.client.get("/api/account/reports").json()
        self.assertEqual([r["reference"] for r in account["items"]],[linked["reference"]])
        with connect(self.path) as c:
            row=c.execute("SELECT account_id FROM reports WHERE reference=?",(anon["reference"],)).fetchone()
            self.assertIsNone(row["account_id"])
        self.assertEqual(self.client.get("/api/account/reports/"+anon["reference"]).status_code,404)
        self.assertEqual(self.client.get("/api/account/reports/"+linked["reference"]).status_code,200)

    def test_linked_requires_account_and_csrf(self):
        payload={"category":"ethics","description":DESCRIPTION,"linked":True}
        self.assertEqual(self.client.post("/api/reports",json=payload).status_code,401)
        self.register()
        self.assertEqual(self.client.post("/api/reports",json=payload).status_code,403)

    def test_account_isolation_and_admin_role(self):
        a=self.register("conta_a")
        linked=self.report(linked=True,csrf=a["csrf"])
        with TestClient(self.app) as other:
            self.register("conta_b",other)
            self.assertEqual(other.get("/api/account/reports").json()["total"],0)
            self.assertEqual(other.get("/api/account/reports/"+linked["reference"]).status_code,404)
            self.assertEqual(other.get("/api/admin/reports").status_code,403)
            self.assertEqual(other.patch("/api/admin/reports/"+linked["reference"],json={"status":"reviewing","public_note":"Teste interno","version":1}).status_code,403)

    def test_admin_flow_status_history_and_private_note(self):
        report=self.report(description="<b>Somente teste literal</b> "+DESCRIPTION)
        admin=self.admin();ref=report["reference"]
        detail=self.client.get("/api/admin/reports/"+ref).json()
        self.assertIn("<b>",detail["description"])
        self.assertIsNone(detail["account_username"])
        data={"status":"reviewing","public_note":"Triagem iniciada.","internal_note":"Nota interna fictícia.","version":detail["version"]}
        self.assertEqual(self.client.patch("/api/admin/reports/"+ref,json=data).status_code,403)
        r=self.client.patch("/api/admin/reports/"+ref,json=data,headers={"X-CSRF-Token":admin["csrf"]})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.patch("/api/admin/reports/"+ref,json=data,headers={"X-CSRF-Token":admin["csrf"]}).status_code,409)
        tracked=self.client.post("/api/reports/track",json={"code":report["code"]}).json()
        self.assertEqual(tracked["status"],"reviewing")
        self.assertEqual(tracked["events"][-1]["public_note"],"Triagem iniciada.")
        self.assertNotIn("internal_note",tracked["events"][-1])
        self.assertNotIn("actor",tracked["events"][-1])
        updated=self.client.get("/api/admin/reports/"+ref).json()
        self.assertEqual(updated["events"][-1]["actor"],"gestor")
        self.assertEqual(updated["events"][-1]["internal_note"],"Nota interna fictícia.")
        self.assertEqual(updated["version"],2)

    def test_illegal_status_transition_and_filter_validation(self):
        data=self.report();admin=self.admin()
        r=self.client.patch("/api/admin/reports/"+data["reference"],json={"status":"resolved","public_note":"Tentativa de resolução","version":1},headers={"X-CSRF-Token":admin["csrf"]})
        self.assertEqual(r.status_code,409)
        self.assertEqual(self.client.get("/api/admin/reports?status=not_real").status_code,422)
        self.assertEqual(self.client.get("/api/admin/reports",params={"search":"' OR 1=1 --"}).json()["total"],0)

    def test_session_rotation_logout_and_role_login(self):
        user=self.register()
        original=self.client.cookies.get(COOKIE)
        r=self.client.post("/api/auth/login",json={"username":"usuario","password":PASSWORD})
        self.assertEqual(r.status_code,200)
        replacement=self.client.cookies.get(COOKIE)
        self.assertNotEqual(original,replacement)
        with connect(self.path) as c:
            self.assertIsNone(c.execute("SELECT 1 FROM sessions WHERE token_hash=?",(digest(original),)).fetchone())
        self.assertEqual(self.client.post("/api/admin/login",json={"username":"usuario","password":PASSWORD}).status_code,401)
        self.assertEqual(self.client.post("/api/auth/logout",json={}).status_code,403)
        r=self.client.post("/api/auth/logout",json={},headers={"X-CSRF-Token":r.json()["user"]["csrf"]})
        self.assertEqual(r.status_code,200)
        self.assertIsNone(self.client.get("/api/session").json()["user"])
        self.assertEqual(self.client.get("/api/account/reports").status_code,401)

    def test_expired_sessions(self):
        self.register()
        with connect(self.path) as c:
            c.execute("UPDATE sessions SET expires_at=0")
        self.assertIsNone(self.client.get("/api/session").json()["user"])
        self.assertEqual(self.client.get("/api/account/reports").status_code,401)

    def test_input_validation_no_sensitive_echo(self):
        bad="identificador-ficticio-privado"
        r=self.client.post("/api/reports",json={"category":"unknown","description":bad,"unexpected":"abc"})
        self.assertEqual(r.status_code,422)
        self.assertNotIn(bad,r.text)
        self.assertEqual(self.client.post("/api/auth/register",json={"username":"a b","password":PASSWORD}).status_code,422)
        self.assertEqual(self.client.post("/api/auth/register",json={"username":"user","password":"curta"}).status_code,422)

    def test_origin_content_type_size(self):
        data={"category":"ethics","description":DESCRIPTION}
        self.assertEqual(self.client.post("/api/reports",json=data,headers={"Origin":"https://untrusted.example"}).status_code,403)
        self.assertEqual(self.client.post("/api/reports",json=data,headers={"Sec-Fetch-Site":"cross-site"}).status_code,403)
        self.assertEqual(self.client.post("/api/reports",data=data).status_code,415)
        self.assertEqual(self.client.post("/api/reports",json={"category":"ethics","description":"x"*40000}).status_code,413)
        self.assertEqual(self.client.post("/api/reports",json=data,headers={"Origin":"http://testserver"}).status_code,201)

    def test_rate_limit_report_and_login(self):
        for _ in range(5):self.report()
        self.assertEqual(self.client.post("/api/reports",json={"category":"ethics","description":DESCRIPTION}).status_code,429)
        for _ in range(8):
            self.assertEqual(self.client.post("/api/admin/login",json={"username":"gestor","password":"invalid"}).status_code,401)
        self.assertEqual(self.client.post("/api/admin/login",json={"username":"gestor","password":"invalid"}).status_code,429)

    def test_case_insensitive_names_prevent_duplicates_and_reserved_admin(self):
        self.register("Conta")
        r=self.client.post("/api/auth/register",json={"username":"conta","password":PASSWORD})
        self.assertEqual(r.status_code,409)
        r=self.client.post("/api/auth/register",json={"username":"gestor","password":PASSWORD})
        self.assertEqual(r.status_code,409)

    def test_public_tracking_without_admin_access(self):
        report=self.report()
        self.assertEqual(self.client.get("/api/admin/reports").status_code,401)
        self.assertEqual(self.client.get("/api/admin/reports/"+report["reference"]).status_code,401)
        self.assertEqual(self.client.get("/api/account/reports").status_code,401)


class SecurityTests(unittest.TestCase):
    def test_production_rejects_insecure_or_missing_origins(self):
        with self.assertRaises(ValueError):Settings(Path("demo.sqlite3"),("http://localhost",),True)
        with self.assertRaises(ValueError):Settings(Path("demo.sqlite3"),(),True)

    def test_production_secure_cookie(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg=Settings(Path(tmp)/"db.sqlite3",("https://example.test",),True)
            with TestClient(create_app(cfg),base_url="https://example.test") as c:
                r=c.post("/api/auth/register",json={"username":"demo","password":PASSWORD})
                self.assertEqual(r.status_code,201)
                cookie=r.headers["set-cookie"].lower()
                for part in ("secure","httponly","samesite=strict"):self.assertIn(part,cookie)
                self.assertIn("strict-transport-security",r.headers)

    def test_limiter_expiry(self):
        now=[0.0];limiter=RateLimiter(capacity=1,clock=lambda:now[0])
        self.assertTrue(limiter.allow("a","client1",1,10))
        self.assertFalse(limiter.allow("a","client1",1,10))
        self.assertFalse(limiter.allow("a","client2",1,10))
        now[0]=11
        self.assertTrue(limiter.allow("a","client2",1,10))


if __name__=="__main__":
    unittest.main()
