#!/usr/bin/env python3
"""task.py - dieu phoi dev cho library-system.

Thay cho Makefile. Chay giong nhau o PowerShell va Git Bash, chi can Python
3.12 va Docker - khong can make, uv hay openssl.

    python task.py setup        # tao .venv va cai dependency
    python task.py keys         # sinh cap RSA cho JWT
    python task.py dev          # chay 5 service tren host + rabbitmq/gateway
    python task.py dev --no-docker   # 5 service + gateway Python, khong can Docker
    python task.py --help

MySQL KHONG chay trong Docker: dung ban cai san tren may (127.0.0.1:3306).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
IS_WIN = os.name == "nt"

# Ten service -> cong khi chay tren host. Prefix gateway suy ra tu ten.
SERVICES: dict[str, int] = {
    "auth-service": 8001,
    "catalog-service": 8002,
    "reader-service": 8003,
    "circulation-service": 8004,
    "billing-service": 8005,
}

# Prefix duoi gateway, dung cho lenh smoke.
PREFIXES = {
    "auth-service": "auth",
    "catalog-service": "catalog",
    "reader-service": "readers",
    "circulation-service": "circulation",
    "billing-service": "billing",
}

# Thu tu nap schema. 05_verify.sql co y chay cac cau lenh vi pham rang buoc
# de kiem tra, nen khong nam trong danh sach nay.
SCHEMA_FILES = [
    "01_schema_mysql.sql",
    "02_triggers.sql",
    "03_views.sql",
    "04_seed.sql",
]

# File db/NN_*.sql voi NN >= 6 la migration: chay mot lan tren database da co,
# ghi nhan trong bang schema_migrations. 01-04 la nen ban dau.
MIGRATION_MIN = 6
MIGRATIONS_DDL = (
    "CREATE TABLE IF NOT EXISTS schema_migrations ("
    " filename VARCHAR(200) NOT NULL PRIMARY KEY,"
    " applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"
    ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci"
)

MYSQL_FALLBACK = Path(r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe")
BACKUP_DIR = ROOT / "backups"



def fail(msg: str) -> NoReturn:  # type: ignore[name-defined]  # noqa: F821
    print(f"LOI: {msg}", file=sys.stderr)
    sys.exit(1)


def venv_python() -> Path:
    p = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
    if not p.exists():
        fail("Chua co .venv. Chay truoc: python task.py setup")
    return p


def load_env() -> dict[str, str]:
    """Doc .env; neu chua co thi tao tu .env.example."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        example = ROOT / ".env.example"
        if not example.exists():
            fail("Thieu ca .env va .env.example")
        shutil.copyfile(example, env_file)
        print("Da tao .env tu .env.example")

    values: dict[str, str] = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        values[key.strip()] = val.strip()
    return values


def database_url(env: dict[str, str], db_name: str | None = None) -> str:
    return (
        f"mysql+aiomysql://{env['MYSQL_USER']}:{quote(env['MYSQL_PASSWORD'])}"
        f"@{env['MYSQL_HOST']}:{env['MYSQL_PORT']}"
        f"/{db_name or env['MYSQL_DB']}?charset=utf8mb4"
    )


def service_env(svc: str, env: dict[str, str]) -> dict[str, str]:
    """Bien moi truong cho mot service chay tren host.

    Truyen ca .env (TTL, SEED_*...) roi ghi de nhung gia tri phai tinh lai.
    """
    merged = dict(os.environ)
    merged.update(env)
    merged.update(
        {
            "SERVICE_NAME": svc,
            "DATABASE_URL": database_url(env),
            "RABBITMQ_URL": (
                f"amqp://{env['RABBITMQ_USER']}:{quote(env['RABBITMQ_PASSWORD'])}"
                f"@127.0.0.1:{env['RABBITMQ_PORT']}/"
            ),
            "LOG_LEVEL": env.get("LOG_LEVEL", "INFO"),
            # Duong dan tuyet doi: service chay voi cwd la thu muc cua no.
            "JWT_PUBLIC_KEY_PATH": str(ROOT / "keys" / "jwt_public.pem"),
        }
    )
    if svc == "auth-service":
        merged["JWT_PRIVATE_KEY_PATH"] = str(ROOT / "keys" / "jwt_private.pem")
    return merged


def compose(*args: str, check: bool = True, env: dict[str, str] | None = None) -> int:
    cmd = ["docker", "compose", *args]
    print("$", " ".join(cmd))
    rc = subprocess.call(cmd, cwd=ROOT, env=env)
    if check and rc != 0:
        fail(f"docker compose that bai (ma {rc})")
    return rc


def mysql_tool(name: str) -> str:
    """Tim mysql / mysqldump: trong PATH, hoac canh ban cai mac dinh."""
    found = shutil.which(name)
    if found:
        return found
    fallback = MYSQL_FALLBACK.with_name(f"{name}.exe")
    if fallback.exists():
        return str(fallback)
    fail(f"Khong tim thay '{name}'. Them thu muc bin cua MySQL vao PATH.")


def mysql_client() -> str:
    return mysql_tool("mysql")


def mysql_auth(env: dict[str, str]) -> list[str]:
    return [
        f"-h{env['MYSQL_HOST']}",
        f"-P{env['MYSQL_PORT']}",
        f"-u{env['MYSQL_USER']}",
        f"-p{env['MYSQL_PASSWORD']}",
        "--default-character-set=utf8mb4",
    ]


def run_sql_file(path: Path, env: dict[str, str], db: str | None = None) -> None:
    cmd = [mysql_client(), *mysql_auth(env)]
    if db:
        cmd.append(db)
    print(f">>> {path.name}")
    with path.open("rb") as fh:
        rc = subprocess.call(cmd, stdin=fh, cwd=ROOT)
    if rc != 0:
        fail(f"Chay {path.name} that bai (ma {rc})")


def mysql_query(env: dict[str, str], sql: str, db: str) -> list[str]:
    """Chay mot cau SQL, tra ve cac dong ket qua (khong header)."""
    proc = subprocess.run(
        [mysql_client(), *mysql_auth(env), "-N", "-B", "-e", sql, db],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        err = "\n".join(line for line in proc.stderr.splitlines() if "Using a password" not in line)
        fail(f"Truy van that bai: {err}")
    return [line for line in proc.stdout.splitlines() if line.strip()]


def migration_files() -> list[Path]:
    files = []
    for path in sorted((ROOT / "db").glob("*.sql")):
        match = re.match(r"^(\d+)_", path.name)
        if match and int(match.group(1)) >= MIGRATION_MIN:
            files.append(path)
    return files


def backup_database(env: dict[str, str]) -> Path:
    """mysqldump library_db ra backups/. Tra ve duong dan file."""
    BACKUP_DIR.mkdir(exist_ok=True)
    db = env["MYSQL_DB"]
    target = BACKUP_DIR / f"{db}_{datetime.now():%Y%m%d_%H%M%S}.sql"
    cmd = [
        mysql_tool("mysqldump"),
        *mysql_auth(env),
        "--single-transaction",
        "--routines",
        "--triggers",
        "--no-tablespaces",
        f"--result-file={target}",
        "--databases",
        db,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0 or not target.exists() or target.stat().st_size == 0:
        err = "\n".join(line for line in proc.stderr.splitlines() if "Using a password" not in line)
        fail(f"Backup that bai, dung lai de khong dung vao du lieu: {err}")
    print(f"Da backup {db} -> {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")
    return target


def apply_migrations(env: dict[str, str]) -> int:
    """Chay cac migration chua ap dung. Tra ve so file da chay."""
    db = env["MYSQL_DB"]
    mysql_query(env, MIGRATIONS_DDL, db)
    applied = set(mysql_query(env, "SELECT filename FROM schema_migrations", db))
    pending = [p for p in migration_files() if p.name not in applied]
    if not pending:
        print("Khong co migration moi.")
        return 0
    for path in pending:
        run_sql_file(path, env, db)
        mysql_query(env, f"INSERT INTO schema_migrations (filename) VALUES ('{path.name}')", db)
    print(f"Da ap dung {len(pending)} migration: {', '.join(p.name for p in pending)}")
    return len(pending)


def keys_exist() -> bool:
    return (ROOT / "keys" / "jwt_public.pem").exists()


# --------------------------------------------------------------------------
# Lenh
# --------------------------------------------------------------------------


def cmd_setup(args: argparse.Namespace) -> int:
    if not VENV.exists():
        print("Tao .venv ...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
    py = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python")
    subprocess.check_call([str(py), "-m", "pip", "install", "--upgrade", "pip"])
    subprocess.check_call(
        [str(py), "-m", "pip", "install", "-r", str(ROOT / "requirements-dev.txt")]
    )
    load_env()
    print("\nXong. Tiep theo: python task.py keys")
    return 0


def cmd_keys(args: argparse.Namespace) -> int:
    cmd = [str(venv_python()), str(ROOT / "scripts" / "gen_keys.py")]
    if args.force:
        cmd.append("--force")
    return subprocess.call(cmd, cwd=ROOT)


def cmd_infra(args: argparse.Namespace) -> int:
    load_env()
    compose("up", "-d", "--wait", "rabbitmq", "gateway")
    return 0


def stop_tree(p: subprocess.Popen[bytes]) -> None:
    """Dung process va ca process con.

    `uvicorn --reload` = reloader + worker con (giu socket). Tren Windows,
    terminate() chi giet reloader, worker mo coi van giu cong -> lan `dev` sau
    loi WinError 10013.
    """
    if os.name == "nt":
        subprocess.call(
            ["taskkill", "/T", "/F", "/PID", str(p.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        p.terminate()


def cmd_dev(args: argparse.Namespace) -> int:
    """Chay 5 service tren host bang uvicorn, rabbitmq/gateway trong Docker."""
    env = load_env()
    if not keys_exist():
        fail("Chua co JWT key. Chay: python task.py keys")

    py = venv_python()
    if not args.no_docker:
        # --wait: cho healthcheck rabbitmq xanh roi moi bat service, neu khong
        # service ket noi luc broker chua mo cong -> mat event den khi restart.
        compose("up", "-d", "--wait", "rabbitmq", "gateway")

    procs: list[tuple[str, subprocess.Popen[bytes]]] = []
    for svc, port in SERVICES.items():
        svc_dir = ROOT / "services" / svc
        if not (svc_dir / "app" / "main.py").exists():
            print(f"-- bo qua {svc}: chua co app/main.py")
            continue
        cmd = [
            str(py),
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--reload",
            # Mac dinh uvicorn chi theo doi cwd; sua libs/common cung phai reload.
            "--reload-dir",
            str(svc_dir),
            "--reload-dir",
            str(ROOT / "libs" / "common"),
        ]
        print(f"$ [{svc}] cong {port}")
        procs.append((svc, subprocess.Popen(cmd, cwd=svc_dir, env=service_env(svc, env))))

    if not procs:
        fail("Khong co service nao de chay")

    gw = env.get("GATEWAY_PORT", "8000")
    if args.no_docker:
        # Thay nginx bang gateway/dev_gateway.py: cung cong, cung trang /docs.
        gw_env = dict(os.environ)
        gw_env.update(
            {
                f"UPSTREAM_{svc.removesuffix('-service').upper()}": f"127.0.0.1:{port}"
                for svc, port in SERVICES.items()
            }
        )
        cmd = [
            str(py),
            "-m",
            "uvicorn",
            "dev_gateway:app",
            "--app-dir",
            str(ROOT / "gateway"),
            "--host",
            "127.0.0.1",
            "--port",
            gw,
        ]
        print(f"$ [gateway] cong {gw}")
        procs.append(("gateway", subprocess.Popen(cmd, cwd=ROOT, env=gw_env)))
        print("\nKhong dung Docker: gateway chay bang Python, khong co RabbitMQ.")

    print(f"\nGateway:        http://localhost:{gw}")
    print(f"Danh sach API:  http://localhost:{gw}/docs   (Ctrl+C de dung tat ca)\n")

    try:
        while True:
            for svc, p in procs:
                if p.poll() is not None:
                    print(f"\n{svc} da thoat (ma {p.returncode}), dung phan con lai.")
                    raise KeyboardInterrupt
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nDang dung ...")
        for _, p in procs:
            if p.poll() is None:
                stop_tree(p)
        for _, p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        if not args.no_docker:
            compose("stop", "rabbitmq", "gateway", check=False)
    return 0


def cmd_up(args: argparse.Namespace) -> int:
    """Chay ca 5 service trong container (duong phu, dung khi ban giao)."""
    load_env()
    if not keys_exist():
        fail("Chua co JWT key. Chay: python task.py keys")
    print(
        "Luu y: service trong container noi toi MySQL host qua host.docker.internal.\n"
        "Can user MySQL host '%' - xem: python task.py db-grant\n"
    )
    # Doi upstream cua gateway tu host sang ten container.
    compose_env = dict(os.environ)
    compose_env.update(
        {
            "UPSTREAM_AUTH": "auth-service:8000",
            "UPSTREAM_CATALOG": "catalog-service:8000",
            "UPSTREAM_READER": "reader-service:8000",
            "UPSTREAM_CIRCULATION": "circulation-service:8000",
            "UPSTREAM_BILLING": "billing-service:8000",
        }
    )
    compose("--profile", "full", "up", "-d", "--build", env=compose_env)
    return 0


def cmd_down(args: argparse.Namespace) -> int:
    compose("--profile", "full", "down")
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    ans = input("Xoa volume RabbitMQ (khong dung toi MySQL)? [y/N] ").strip().lower()
    if ans != "y":
        print("Bo qua.")
        return 0
    compose("--profile", "full", "down", "-v")
    return 0


def cmd_ps(args: argparse.Namespace) -> int:
    compose("ps", check=False)
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    target = [args.service] if args.service else []
    compose("logs", "-f", "--tail=100", *target, check=False)
    return 0


def _targets(svc: str | None) -> list[Path]:
    if svc:
        name = svc if svc.endswith("-service") or svc == "common" else f"{svc}-service"
        if name == "common":
            return [ROOT / "libs" / "common"]
        if name not in SERVICES:
            fail(f"Khong biet service '{svc}'. Chon: common, {', '.join(SERVICES)}")
        return [ROOT / "services" / name]
    return [ROOT / "libs" / "common"] + [ROOT / "services" / s for s in SERVICES]


def cmd_test(args: argparse.Namespace) -> int:
    env = load_env()
    py = venv_python()
    base = dict(os.environ)
    base.update(
        {
            "DATABASE_URL": database_url(env, env["MYSQL_TEST_DB"]),
            "MYSQL_TEST_DB": env["MYSQL_TEST_DB"],
            "SCHEMA_DIR": str(ROOT / "db"),
            "LOG_LEVEL": "WARNING",
        }
    )
    failed: list[str] = []
    for path in _targets(args.service):
        if not (path / "tests").exists():
            print(f"-- bo qua {path.name}: chua co tests/")
            continue
        print(f"\n=== {path.relative_to(ROOT)}")
        rc = subprocess.call([str(py), "-m", "pytest", "-q"], cwd=path, env=base)
        if rc != 0:
            failed.append(path.name)
    if failed:
        fail(f"Test that bai: {', '.join(failed)}")
    print("\nTat ca test xanh.")
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    py = venv_python()
    rc = subprocess.call([str(py), "-m", "ruff", "check", "."], cwd=ROOT)
    rc |= subprocess.call([str(py), "-m", "ruff", "format", "--check", "."], cwd=ROOT)
    return rc


def cmd_fmt(args: argparse.Namespace) -> int:
    py = venv_python()
    subprocess.call([str(py), "-m", "ruff", "check", "--fix", "."], cwd=ROOT)
    return subprocess.call([str(py), "-m", "ruff", "format", "."], cwd=ROOT)


def cmd_smoke(args: argparse.Namespace) -> int:
    env = load_env()
    gw = env.get("GATEWAY_PORT", "8000")
    bad = 0
    for prefix in PREFIXES.values():
        url = f"http://localhost:{gw}/api/{prefix}/health"
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                body = resp.read().decode().strip()
            print(f"{prefix:<13} {resp.status} {body}")
        except (urllib.error.URLError, OSError) as exc:
            print(f"{prefix:<13} LOI  {exc}")
            bad += 1
    return 1 if bad else 0


def cmd_db_verify(args: argparse.Namespace) -> int:
    env = load_env()
    run_sql_file(ROOT / "db" / "05_verify.sql", env)
    return 0


def cmd_db_cli(args: argparse.Namespace) -> int:
    env = load_env()
    return subprocess.call(
        [
            mysql_client(),
            f"-h{env['MYSQL_HOST']}",
            f"-P{env['MYSQL_PORT']}",
            f"-u{env['MYSQL_USER']}",
            f"-p{env['MYSQL_PASSWORD']}",
            "--default-character-set=utf8mb4",
            env["MYSQL_DB"],
        ]
    )


def cmd_db_reset(args: argparse.Namespace) -> int:
    env = load_env()
    db = env["MYSQL_DB"]
    if not args.yes_wipe_library_db:
        print(
            f"CHAN: lenh nay chay db/01_schema_mysql.sql, bat dau bang\n"
            f"  DROP DATABASE IF EXISTS {db};\n"
            f"Toan bo du lieu hien co trong {db} se mat.\n\n"
            f"Neu that su muon, chay lai voi: --yes-wipe-library-db"
        )
        return 1
    backup_database(env)
    for name in SCHEMA_FILES:
        run_sql_file(ROOT / "db" / name, env)
    apply_migrations(env)
    run_seed(env)
    print(f"\nDa dung lai {db} tu db/*.sql (nen + migration + seed).")
    return 0


def cmd_db_backup(args: argparse.Namespace) -> int:
    backup_database(load_env())
    return 0


def cmd_db_migrate(args: argparse.Namespace) -> int:
    """Ap dung migration db/06+ chua chay. Luon backup truoc."""
    env = load_env()
    db = env["MYSQL_DB"]
    mysql_query(env, MIGRATIONS_DDL, db)
    applied = set(mysql_query(env, "SELECT filename FROM schema_migrations", db))
    if all(p.name in applied for p in migration_files()):
        print("Khong co migration moi.")
        return 0
    if not args.no_backup:
        backup_database(env)
    apply_migrations(env)
    return 0


def run_seed(env: dict[str, str]) -> None:
    svc_dir = ROOT / "services" / "auth-service"
    rc = subprocess.call(
        [str(venv_python()), "-m", "app.seed"],
        cwd=svc_dir,
        env=service_env("auth-service", env),
    )
    if rc != 0:
        fail(f"Seed that bai (ma {rc})")


def cmd_seed(args: argparse.Namespace) -> int:
    """Dat mat khau dev cho user mau va dam bao co mot ADMIN."""
    run_seed(load_env())
    return 0


def cmd_db_grant(args: argparse.Namespace) -> int:
    """In SQL tao user cho duong Docker. Khong tu chay."""
    env = load_env()
    print(
        "Service chay trong container noi vao MySQL host tu IP bridge (172.x),\n"
        "khong phai localhost, nen cac user '@localhost' hien co khong dung duoc.\n"
        "Chay cac cau sau bang tai khoan root (vd: python task.py db-cli):\n\n"
        f"  CREATE USER IF NOT EXISTS 'library'@'%' IDENTIFIED BY 'doi_mat_khau_nay';\n"
        f"  GRANT ALL PRIVILEGES ON {env['MYSQL_DB']}.* TO 'library'@'%';\n"
        f"  GRANT ALL PRIVILEGES ON {env['MYSQL_TEST_DB']}.* TO 'library'@'%';\n"
        "  FLUSH PRIVILEGES;\n\n"
        "Roi doi MYSQL_USER / MYSQL_PASSWORD trong .env cho khop.\n"
        "Chi can buoc nay khi dung 'task.py up'. Duong 'task.py dev' khong can."
    )
    return 0


# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python task.py",
        description="Dieu phoi dev cho library-system.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True, metavar="<lenh>")

    def add(name: str, func, help_: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_)
        p.set_defaults(func=func)
        return p

    add("setup", cmd_setup, "Tao .venv va cai dependency")
    add("keys", cmd_keys, "Sinh cap RSA cho JWT").add_argument(
        "--force", action="store_true", help="Ghi de key da co"
    )
    add("dev", cmd_dev, "Chay 5 service tren host + rabbitmq/gateway trong Docker").add_argument(
        "--no-docker",
        action="store_true",
        help="Khong can Docker: gateway Python o cong 8000, khong co RabbitMQ",
    )
    add("infra", cmd_infra, "Chi chay rabbitmq + gateway")
    add("up", cmd_up, "Chay ca 5 service trong container (can db-grant)")
    add("down", cmd_down, "Dung container")
    add("reset", cmd_reset, "Xoa volume Docker (hoi xac nhan)")
    add("ps", cmd_ps, "Trang thai container")
    add("logs", cmd_logs, "Xem log container").add_argument(
        "service", nargs="?", help="Ten service, bo trong de xem tat ca"
    )
    add("test", cmd_test, "Chay pytest").add_argument(
        "service", nargs="?", help="common hoac ten service, bo trong de chay het"
    )
    add("lint", cmd_lint, "ruff check + format --check")
    add("fmt", cmd_fmt, "ruff format")
    add("smoke", cmd_smoke, "Goi /health cua 5 service qua gateway")
    add("db-verify", cmd_db_verify, "Chay db/05_verify.sql tren MySQL local")
    add("db-cli", cmd_db_cli, "Mo mysql client vao library_db")
    add("db-backup", cmd_db_backup, "mysqldump library_db ra backups/")
    add("db-migrate", cmd_db_migrate, "Ap dung migration db/06+ (tu backup truoc)").add_argument(
        "--no-backup", action="store_true", help="Bo qua buoc backup"
    )
    add("seed", cmd_seed, "Dat mat khau dev cho user mau, dam bao co ADMIN")
    add("db-reset", cmd_db_reset, "NAP LAI schema - XOA du lieu hien co").add_argument(
        "--yes-wipe-library-db", action="store_true", help="Xac nhan xoa du lieu"
    )
    add("db-grant", cmd_db_grant, "In SQL tao user MySQL cho duong Docker")
    return parser


def main() -> int:
    if IS_WIN:
        signal.signal(signal.SIGINT, signal.default_int_handler)
    args = build_parser().parse_args()
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
