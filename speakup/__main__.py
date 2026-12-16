import argparse
import getpass
import re
import sqlite3
from .config import Settings
from .db import initialize, connect, utc_now
from .security import hash_password


def main():
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description="SpeakUp 2.0")
    sub = parser.add_subparsers(dest="command", required=True)
    server = sub.add_parser("serve", help="Iniciar servidor")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8000)
    for name, help_text in [("create-admin", "Criar administrador sem senha padrão"), ("reset-admin", "Redefinir senha de administrador e revogar sessões")]:
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("username")
    args = parser.parse_args()
    if args.command == "serve":
        import uvicorn
        uvicorn.run("speakup.app:app", host=args.host, port=args.port, access_log=False,
                    proxy_headers=False, workers=1)
        return
    username = args.username.lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,32}", username):
        parser.error("Nome de usuário inválido (3 a 32 caracteres).")
    password = getpass.getpass("Senha (12 a 128 caracteres): ")
    if len(password) < 12 or len(password) > 128:
        parser.error("A senha precisa ter entre 12 e 128 caracteres.")
    if password != getpass.getpass("Confirme a senha: "):
        parser.error("Senhas não coincidem.")
    initialize(settings.database)
    with connect(settings.database) as c:
        if args.command == "create-admin":
            try:
                c.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,'admin',?)",
                          (username, hash_password(password), utc_now()))
            except sqlite3.IntegrityError:
                parser.error("Já existe uma conta com esse nome.")
        else:
            row = c.execute("SELECT id FROM users WHERE username=? AND role='admin'", (username,)).fetchone()
            if not row:
                parser.error("Administrador não encontrado.")
            c.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(password), row["id"]))
            c.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
    print("Operação concluída. A senha não foi armazenada em texto puro.")


if __name__ == "__main__":
    main()
