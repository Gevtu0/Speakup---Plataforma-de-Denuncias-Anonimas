from contextlib import asynccontextmanager
from pathlib import Path
import hmac
import secrets
import sqlite3
import time

from fastapi import FastAPI, HTTPException, Request, Response, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .config import Settings, STATIC
from .db import connect, initialize, utc_now
from .models import AccountInput, RegisterInput, ReportInput, TrackingInput, UpdateInput, CATEGORIES, STATUSES, TRANSITIONS
from .security import RateLimiter, digest, hash_password, token, verify_password

COOKIE = "speakup_session"


class SecurityMiddleware:
    """Bound JSON request bodies, enforce origin and apply response security headers."""
    def __init__(self, app, settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        settings = self.settings
        async def secure_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {key.lower() for key, _ in headers}
                required = {
                    b"cache-control": b"no-store",
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"no-referrer",
                    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
                    b"content-security-policy": b"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'",
                }
                if settings.production:
                    required[b"strict-transport-security"] = b"max-age=31536000"
                for key, value in required.items():
                    if key not in existing:
                        headers.append((key, value))
                message["headers"] = headers
            await send(message)

        headers = dict(scope.get("headers", []))
        api_write = scope["path"].startswith("/api/") and scope["method"] in ("POST", "PATCH", "PUT", "DELETE")
        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, secure_send)
        if api_write:
            origin = headers.get(b"origin")
            if origin is not None and origin.decode("latin-1") not in settings.origins:
                return await reject(403, "Origem não autorizada.")
            if headers.get(b"sec-fetch-site") == b"cross-site":
                return await reject(403, "Solicitação de outra origem bloqueada.")
            if headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower() != b"application/json":
                return await reject(415, "Envie dados em JSON.")
            try:
                size = int(headers.get(b"content-length", b"0"))
                if size < 0:
                    raise ValueError
            except ValueError:
                return await reject(400, "Solicitação inválida.")
            if size > settings.request_bytes:
                return await reject(413, "Solicitação muito grande.")
            body = bytearray()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                body.extend(event.get("body", b""))
                if len(body) > settings.request_bytes:
                    return await reject(413, "Solicitação muito grande.")
                if not event.get("more_body", False):
                    break
            delivered = False
            async def body_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()
            return await self.app(scope, body_receive, secure_send)
        return await self.app(scope, receive, secure_send)


def create_app(settings: Settings | None = None):
    settings = settings or Settings.from_env()
    limiter = RateLimiter()

    @asynccontextmanager
    async def lifespan(app):
        initialize(settings.database)
        yield

    app = FastAPI(title="SpeakUp", version="2.0.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.hosts))
    app.add_middleware(SecurityMiddleware, settings=settings)
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Never echo report text, tracking code or passwords in validation output.
        return JSONResponse({"detail": "Confira os campos e os limites informados."}, status_code=422)

    def db():
        return connect(settings.database)

    def limit(request, scope, count, window):
        # Ignore untrusted X-Forwarded-For. Production proxy setup is documented.
        address = request.client.host if request.client else "unknown"
        if not limiter.allow(scope, address, count, window):
            raise HTTPException(429, "Muitas solicitações. Aguarde e tente novamente.",
                                headers={"Retry-After": str(window)})

    def session(request, role=None, csrf=False, optional=False):
        raw = request.cookies.get(COOKIE)
        if not raw or len(raw) > 128:
            if optional:
                return None
            raise HTTPException(401, "Entre na sua conta para continuar.")
        with db() as c:
            user = c.execute(
                """SELECT u.id,u.username,u.role,s.csrf_token,s.expires_at
                   FROM sessions s JOIN users u ON u.id=s.user_id
                   WHERE s.token_hash=? AND s.expires_at>?""",
                (digest(raw), int(time.time()))
            ).fetchone()
        if not user:
            if optional:
                return None
            raise HTTPException(401, "Sessão expirada. Entre novamente.")
        if role and user["role"] != role:
            raise HTTPException(403, "Acesso não autorizado.")
        if csrf and not hmac.compare_digest(request.headers.get("x-csrf-token", "").encode("utf-8"), user["csrf_token"].encode("ascii")):
            raise HTTPException(403, "Solicitação não autorizada. Atualize a página.")
        return dict(user)

    def issue_session(c, request, response, user_id):
        # Rotate existing session; never accept a caller-supplied session ID.
        old = request.cookies.get(COOKIE)
        if old and len(old) <= 128:
            c.execute("DELETE FROM sessions WHERE token_hash=?", (digest(old),))
        c.execute("DELETE FROM sessions WHERE expires_at<=?", (int(time.time()),))
        raw, csrf_token = token(), token()
        c.execute("INSERT INTO sessions(token_hash,user_id,csrf_token,expires_at) VALUES(?,?,?,?)",
                  (digest(raw), user_id, csrf_token, int(time.time()) + settings.session_seconds))
        response.set_cookie(COOKIE, raw, max_age=settings.session_seconds,
                            httponly=True, secure=settings.production, samesite="strict", path="/")
        return csrf_token

    def identity(user, csrf_token=None):
        return {"username": user["username"], "role": user["role"],
                "csrf": csrf_token if csrf_token is not None else user["csrf_token"]}

    def public_report(c, row):
        events = c.execute("SELECT status,public_note,created_at FROM report_events WHERE report_id=? ORDER BY id",
                           (row["id"],)).fetchall()
        return {key: row[key] for key in ("reference", "category", "status", "created_at", "updated_at")} | {
            "events": [dict(e) for e in events]
        }

    @app.get("/", include_in_schema=False)
    def public_page():
        return FileResponse(STATIC / "index.html", media_type="text/html")

    @app.get("/admin", include_in_schema=False)
    def admin_page():
        return FileResponse(STATIC / "admin.html", media_type="text/html")

    @app.get("/health")
    def health():
        with db() as c:
            c.execute("SELECT 1").fetchone()
        return {"status": "ok", "version": "2.0.0"}

    @app.get("/api/meta")
    def meta():
        return {"categories": CATEGORIES, "statuses": STATUSES}

    @app.get("/api/session")
    def current_session(request: Request):
        user = session(request, optional=True)
        return {"user": identity(user) if user else None}

    @app.post("/api/auth/register", status_code=201)
    def register(data: RegisterInput, request: Request, response: Response):
        limit(request, "register", 5, 3600)
        password_hash = hash_password(data.password)
        try:
            with db() as c:
                cur = c.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,'user',?)",
                                (data.username, password_hash, utc_now()))
                csrf_token = issue_session(c, request, response, cur.lastrowid)
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Não foi possível criar essa conta. Escolha outro nome de usuário.")
        return {"user": {"username": data.username, "role": "user", "csrf": csrf_token}}

    def login(data, request, response, role):
        limit(request, "login", 8, 900)
        with db() as c:
            user = c.execute("SELECT id,username,role,password_hash FROM users WHERE username=? AND role=?",
                             (data.username, role)).fetchone()
            if not verify_password(data.password, user["password_hash"] if user else None):
                raise HTTPException(401, "Nome de usuário ou senha inválidos.")
            csrf_token = issue_session(c, request, response, user["id"])
        return {"user": identity(user, csrf_token)}

    @app.post("/api/auth/login")
    def user_login(data: AccountInput, request: Request, response: Response):
        return login(data, request, response, "user")

    @app.post("/api/admin/login")
    def admin_login(data: AccountInput, request: Request, response: Response):
        return login(data, request, response, "admin")

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response):
        session(request, csrf=True)
        with db() as c:
            c.execute("DELETE FROM sessions WHERE token_hash=?", (digest(request.cookies[COOKIE]),))
        response.delete_cookie(COOKIE, path="/", httponly=True, secure=settings.production, samesite="strict")
        return {"ok": True}

    @app.post("/api/reports", status_code=201)
    def create_report(data: ReportInput, request: Request):
        limit(request, "report", 5, 3600)
        account_id = session(request, role="user", csrf=True)["id"] if data.linked else None
        ref = "SU-" + secrets.token_hex(6).upper()
        code = "SPK-" + token(24)
        now = utc_now()
        with db() as c:
            cur = c.execute(
                """INSERT INTO reports(reference,tracking_hash,account_id,category,description,status,created_at,updated_at)
                   VALUES(?,?,?,?,?,'received',?,?)""",
                (ref, digest(code), account_id, data.category, data.description, now, now))
            c.execute("INSERT INTO report_events(report_id,status,public_note,created_at) VALUES(?,'received',?,?)",
                      (cur.lastrowid, "Relato recebido pelo sistema.", now))
        return {"reference": ref, "code": code, "status": "received", "linked": data.linked}

    @app.post("/api/reports/track")
    def track(data: TrackingInput, request: Request):
        limit(request, "track", 20, 600)
        with db() as c:
            row = c.execute("SELECT * FROM reports WHERE tracking_hash=?", (digest(data.code),)).fetchone()
            if not row:
                raise HTTPException(404, "Código não encontrado. Confira e tente novamente.")
            return public_report(c, row)

    @app.get("/api/account/reports")
    def account_reports(request: Request, page: int = Query(1, ge=1, le=10000)):
        user = session(request, role="user")
        with db() as c:
            total = c.execute("SELECT count(*) FROM reports WHERE account_id=?", (user["id"],)).fetchone()[0]
            rows = c.execute(
                """SELECT reference,category,status,created_at,updated_at FROM reports
                   WHERE account_id=? ORDER BY created_at DESC,id DESC LIMIT 30 OFFSET ?""",
                (user["id"], (page-1)*30)).fetchall()
        return {"items": [dict(r) for r in rows], "page": page, "total": total, "page_size": 30}

    @app.get("/api/account/reports/{ref}")
    def account_detail(ref: str, request: Request):
        user = session(request, role="user")
        with db() as c:
            row = c.execute("SELECT * FROM reports WHERE reference=? AND account_id=?", (ref, user["id"])).fetchone()
            if not row:
                raise HTTPException(404, "Relato não encontrado.")
            return public_report(c, row)

    @app.get("/api/admin/reports")
    def admin_reports(request: Request, status: str = "", category: str = "", search: str = Query("", max_length=40),
                      page: int = Query(1, ge=1, le=10000)):
        session(request, role="admin")
        if status and status not in STATUSES or category and category not in CATEGORIES:
            raise HTTPException(422, "Filtro inválido.")
        # Search reference only, not sensitive report text.
        conditions = []
        params = []
        if status:
            conditions.append("r.status=?"); params.append(status)
        if category:
            conditions.append("r.category=?"); params.append(category)
        if search:
            conditions.append("instr(r.reference, ?) > 0"); params.append(search.strip().upper())
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with db() as c:
            stats = {r["status"]: r["n"] for r in c.execute("SELECT status,count(*) n FROM reports GROUP BY status")}
            total = c.execute("SELECT count(*) FROM reports r"+where, tuple(params)).fetchone()[0]
            rows = c.execute(
                """SELECT r.reference,r.category,r.status,r.created_at,r.updated_at,
                          (r.account_id IS NOT NULL) linked FROM reports r"""
                + where + " ORDER BY r.created_at DESC,r.id DESC LIMIT 30 OFFSET ?",
                tuple(params + [(page-1)*30])).fetchall()
        return {"items": [dict(r) for r in rows], "stats": {s: stats.get(s, 0) for s in STATUSES},
                "total": total, "page": page, "page_size": 30}

    @app.get("/api/admin/reports/{ref}")
    def admin_detail(ref: str, request: Request):
        session(request, role="admin")
        with db() as c:
            row = c.execute("""SELECT r.*,u.username account_username FROM reports r
                               LEFT JOIN users u ON u.id=r.account_id WHERE reference=?""", (ref,)).fetchone()
            if not row:
                raise HTTPException(404, "Relato não encontrado.")
            history = c.execute(
                """SELECT e.status,e.public_note,e.internal_note,e.created_at,u.username actor
                   FROM report_events e LEFT JOIN users u ON u.id=e.actor_id
                   WHERE e.report_id=? ORDER BY e.id""", (row["id"],)).fetchall()
        return {k: row[k] for k in ("reference","category","description","status","created_at","updated_at","version","account_username")} | {
            "events": [dict(e) for e in history], "transitions": sorted(TRANSITIONS[row["status"]])
        }

    @app.patch("/api/admin/reports/{ref}")
    def admin_update(ref: str, data: UpdateInput, request: Request):
        user = session(request, role="admin", csrf=True)
        now = utc_now()
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute("SELECT id,status,version FROM reports WHERE reference=?", (ref,)).fetchone()
            if not row:
                raise HTTPException(404, "Relato não encontrado.")
            if data.version != row["version"]:
                raise HTTPException(409, "O relato foi alterado por outra sessão. Atualize a página.")
            if data.status not in TRANSITIONS[row["status"]]:
                raise HTTPException(409, "Transição de andamento não permitida.")
            c.execute("UPDATE reports SET status=?,updated_at=?,version=version+1 WHERE id=?",
                      (data.status, now, row["id"]))
            c.execute("""INSERT INTO report_events(report_id,status,public_note,internal_note,actor_id,created_at)
                         VALUES(?,?,?,?,?,?)""",
                      (row["id"], data.status, data.public_note, data.internal_note, user["id"], now))
        return {"ok": True}

    return app


app = create_app()
