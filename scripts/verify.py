"""隔离验收。只启动临时 MySQL，使用随机凭据与测试数据，不读取本地 .env。"""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess as sp
import tempfile
import threading
import time
from urllib import request, error

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "springboot"
DB = "LF test " + secrets.token_hex(4)
CP = os.pathsep.join([str(JAVA / "target/classes"), (JAVA / "target/classpath.txt").read_text().strip()])
JAVA_CMD = ["java", "-Dfile.encoding=UTF-8", "-cp", CP]
APP = JAVA_CMD + ["com.fast.SpringbootApplication"]
MIGRATE = JAVA_CMD + [str(ROOT / "database/migrations/PasswordMigration.java")]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(
    ("SPRING_", "DB_", "JWT_", "WX_", "DEEPSEEK_", "MYSQL", "MIGRATION_", "SERVER_", "FILE_UPLOAD_", "TOKEN_"))}
ENV.pop("JAVA_TOOL_OPTIONS", None)
ENV.pop("_JAVA_OPTIONS", None)
ENV.pop("JDK_JAVA_OPTIONS", None)
http = request.build_opener(request.ProxyHandler({}))


def check(ok, label):
    if not ok:
        raise RuntimeError(label)
    print("PASS", label, flush=True)


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(10)
        except sp.TimeoutExpired:
            process.kill()
            process.wait()


def run(args, cwd, env, data=None, timeout=100):
    return sp.run(args, cwd=cwd, env=env, input=data, capture_output=True, timeout=timeout)


def wait_for(process, tcp_port):
    for _ in range(240):
        if process.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", tcp_port), timeout=0.25):
                return True
        except OSError:
            time.sleep(0.25)
    return False


def find_mysqld():
    mysqld = shutil.which("mysqld")
    if not mysqld and os.name != "nt":
        mysqld = shutil.which("mysqld", path="/usr/sbin:/usr/local/sbin")
    if not mysqld:
        raise RuntimeError("mysqld not found in PATH")
    return mysqld


def mysqld_server(data, tmp):
    mysqld = find_mysqld()
    server = [mysqld, "--no-defaults", "--datadir=" + str(data)]
    if os.name == "nt":
        server.extend(["--console", "--basedir=" + str(Path(mysqld).parents[1])])
    else:
        sock = tmp / "mysql.sock"
        if len(str(sock).encode("utf-8")) > 95:
            sock = Path(tempfile.gettempdir()) / ("lf-my-" + secrets.token_hex(6) + ".sock")
        server.extend([
            "--socket=" + str(sock),
            "--pid-file=" + str(tmp / "mysqld.pid"),
            "--secure-file-priv=NULL",
        ])
    return server


def verify(tmp):
    db_port, web_port = port(), port()
    assert db_port != web_port
    data = tmp / "data"
    module = tmp / "springboot"
    module.mkdir()
    shutil.copyfile(JAVA / "pom.xml", module / "pom.xml")
    password = secrets.token_hex(24)
    server = mysqld_server(data, tmp)
    init = run(server + ["--initialize-insecure"], tmp, ENV)
    check(init.returncode == 0, "temporary MySQL data directory")
    init_file = tmp / "bootstrap.sql"
    init_file.write_text("ALTER USER 'root'@'localhost' IDENTIFIED BY '" + password + "';\n")
    mysql = ["mysql", "--no-defaults", "--protocol=tcp", "--host=127.0.0.1", "--port=" + str(db_port),
             "--user=root", "--batch", "--skip-column-names", "--default-character-set=utf8mb4"]
    db_env = dict(ENV, MYSQL_PWD=password)
    proc = app = None
    logs = bytearray()

    def collect(stream):
        for line in stream:
            logs.extend(line)

    def sql(statement, use_db=True):
        result = run(mysql + ([DB] if use_db else []), tmp, db_env, statement.encode())
        if result.returncode:
            code = re.search(rb"ERROR \d+", result.stderr)
            raise RuntimeError("SQL failed " + (code[0].decode() if code else "client error"))
        return result.stdout.decode().strip()

    try:
        proc = sp.Popen(server + ["--bind-address=127.0.0.1", "--port=" + str(db_port), "--mysqlx=OFF",
                                  "--skip-log-bin", "--init-file=" + str(init_file)],
                        cwd=tmp, env=ENV, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        check(wait_for(proc, db_port), "isolated MySQL listening")
        check(Path(sql("SELECT @@datadir", False)).resolve() == data.resolve(), "MySQL instance identity")
        sql("CREATE DATABASE " + chr(96) + DB + chr(96) + " CHARACTER SET utf8mb4", False)
        sql((ROOT / "lost-items-init.sql").read_text(encoding="utf-8"))
        counts = [int(sql("SELECT COUNT(*) FROM " + table)) for table in
                  ("user", "item", "message", "notice", "role", "category", "menu", "role_menu")]
        check(counts == [0, 0, 0, 0, 2, 9, 11, 0], "empty private tables and public seed data")
        check(sql("SELECT COUNT(*) FROM information_schema.referential_constraints WHERE constraint_schema=DATABASE()") == "8",
              "foreign keys")
        login = secrets.token_hex(10)
        old, new, admin, reset = [secrets.token_urlsafe(16) for _ in range(4)]
        sql("INSERT INTO user(user_name,password,role_id) VALUES ('operator','" + admin + "',1)")
        migr_env = dict(ENV, MIGRATION_DB_NAME=DB, MIGRATION_DB_PORT=str(db_port),
                        MIGRATION_DB_USERNAME="root", MIGRATION_DB_PASSWORD=password)
        dry = run(MIGRATE, tmp, migr_env)
        check(dry.returncode == 0 and b"legacy=1" in dry.stdout and
              sql("SELECT password FROM user") == admin, "migration default read-only")
        apply = MIGRATE + ["--apply=" + DB]
        sql("INSERT INTO user(user_name,password) VALUES ('ambiguous','$invalid')")
        check(run(apply, tmp, migr_env).returncode != 0 and
              sql("SELECT password FROM user WHERE user_id=1") == admin, "migration rollback")
        sql("DELETE FROM user WHERE user_name='ambiguous'")
        check(run(apply, tmp, migr_env).returncode == 0, "one-time migration")
        hash1 = sql("SELECT password FROM user")
        again = run(apply, tmp, migr_env)
        check(again.returncode == 0 and b"legacy=0" in again.stdout and
              hash1.startswith("$2") and sql("SELECT password FROM user") == hash1, "migration idempotence")
        missing = run(APP, tmp, ENV)
        check(missing.returncode != 0 and b"JWT_SECRET" in missing.stdout + missing.stderr, "missing settings fail closed")
        settings = dict(DB_HOST="127.0.0.1", DB_PORT=str(db_port), DB_NAME=DB.replace(" ", "%20"), DB_USERNAME="root", DB_PASSWORD=password,
                        DB_PARAMS="characterEncoding=utf8&useSSL=true", JWT_SECRET=secrets.token_hex(24),
                        DEEPSEEK_API_KEY=secrets.token_hex(16), WX_APPID=secrets.token_hex(8),
                        WX_SECRET=secrets.token_hex(18), FILE_UPLOAD_PATH="./file", SERVER_PORT="0")
        (tmp / ".env").write_text("\n".join(k + "=" + v for k, v in settings.items()), encoding="utf-8")
        app_env = dict(ENV, SERVER_PORT=str(web_port), SERVER_ADDRESS="127.0.0.1")
        app = sp.Popen(APP, cwd=module, env=app_env, stdout=sp.PIPE, stderr=sp.STDOUT)
        threading.Thread(target=collect, args=(app.stdout,), daemon=True).start()
        check(wait_for(app, web_port), "Spring Boot loads root .env from module and honors system port")
        base = "http://127.0.0.1:" + str(web_port)

        def api(method, path, body=None, token=None, expected=200, code=200):
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            payload = None if body is None else json.dumps(body).encode()
            req = request.Request(base + path, data=payload, headers=headers, method=method)
            try:
                response = http.open(req, timeout=20)
            except error.HTTPError as ex:
                response = ex
            raw = response.read()
            if response.status != expected:
                raise RuntimeError(method + " " + path + " HTTP " + str(response.status))
            if path == "/ai/chat":
                return raw
            data = json.loads(raw) if raw else {}
            if code is not None and data.get("code") != code:
                raise RuntimeError(path + " unexpected code " + str(data.get("code")))
            assert not re.search(rb'(?i)"(password|wxOpenId|secret)"\s*:|\$2[aby]\$', raw)
            return data

        def sign_in(name, secret):
            return api("POST", "/login", {"userName": name, "password": secret})["token"]

        api("GET", "/getInfo", expected=401, code=401)
        api("POST", "/register", {"userName": login, "password": old, "roleId": 1})
        token = sign_in(login, old)
        check(sql("SELECT password FROM user WHERE role_id=2").startswith("$2"), "registration, BCrypt and login")
        def unpack(part):
            return base64.urlsafe_b64decode(part + "===")
        header, payload, signature = token.split(".")
        digest = getattr(hashlib, "sha" + json.loads(unpack(header))["alg"][2:])
        check(hmac.compare_digest(unpack(signature), hmac.digest(settings["JWT_SECRET"].encode(),
              (header + "." + payload).encode(), digest)), "signature uses .env key")
        claims = json.loads(unpack(payload))
        check(set(claims) == {"sub", "iat", "exp", "jti", "issuedMs"}, "JWT claim allowlist")
        me = api("GET", "/getInfo", token=token)["data"]
        own = me["userId"]
        check(me["roleId"] == 2, "registration cannot choose admin")
        api("PUT", "/system/user/profile", {"userId": 1, "userName": login, "roleId": 1, "password": new}, token)
        api("GET", "/system/user/selectUserList", token=token, expected=403, code=403)
        api("GET", "/system/user/selectUserByUserId/1", token=token, expected=403, code=403)
        api("GET", "/message/message/selectConversationDetail", token=token, expected=403, code=403)
        print("PASS profile allowlist and admin access checks", flush=True)
        pwd_path = "/system/user/profile/updatePwd"
        api("PUT", pwd_path, {"oldPassword": new, "newPassword": old}, token, code=500)
        api("PUT", pwd_path, {"oldPassword": old, "newPassword": new}, token)
        api("GET", "/getInfo", token=token, expected=401, code=401)
        api("POST", "/login", {"userName": login, "password": old}, code=500)
        token = sign_in(login, new)
        print("PASS change password, old password and token rejected", flush=True)
        privileged = sign_in("operator", admin)
        prefix = "/system/user/"
        api("POST", prefix + "insertUser", {"userName": "tester", "password": old, "roleId": 2}, privileged)
        tester = sign_in("tester", old)
        other = api("GET", "/getInfo", token=tester)["data"]["userId"]
        stored = sql("SELECT password FROM user WHERE user_name='tester'")
        api("PUT", prefix + "updateUser", {"userId": other, "sex": 1, "password": ""}, privileged)
        api("PUT", prefix + "updateUser", {"userId": other, "password": stored}, privileged, code=500)
        check(stored.startswith("$2") and sql("SELECT password FROM user WHERE user_name='tester'") == stored,
              "no hash re-encoding on admin edit")
        api("PUT", prefix + "updateUser", {"userId": other, "password": new}, privileged)
        sign_in("tester", new)
        api("PUT", prefix + "resetPwd", {"userId": other, "password": reset}, privileged)
        sign_in("tester", reset)
        api("GET", prefix + "selectUserList?pageNum=1&pageSize=10", token=privileged)
        api("GET", prefix + "selectUserByUserId/" + str(own), token=privileged)
        print("PASS admin edit, reset, list and detail redaction", flush=True)
        item = dict(type="lost", title="sample", description="test", categoryId=1, location="test", contact="sample", userId=1)
        api("POST", "/item/item/insertItem", item, token)
        check(sql("SELECT user_id FROM item") == str(own), "item owner bound to principal")
        item_id = sql("SELECT item_id FROM item")
        peer = sign_in("tester", reset)
        api("PUT", "/item/item/updateItem", dict(itemId=int(item_id), title="other"), peer, 403, 403)
        api("DELETE", "/item/item/deleteItemByItemIds/" + item_id, token=peer, expected=403, code=403)
        api("POST", "/message/message/sendMessage", dict(itemId=int(item_id), toUserId=1, content="sample"), peer, 403, 403)
        api("POST", "/message/message/sendMessage", dict(itemId=int(item_id), toUserId=own, content="sample"), peer)
        api("GET", "/message/message/selectConversation?itemId=" + item_id + "&peerUserId=" + str(other), token=token)
        print("PASS item ownership and conversation checks", flush=True)
        boundary = secrets.token_hex(16)
        sample = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="sample.png"\r\n'
                     'Content-Type: image/png\r\n\r\n').encode() + sample + f"\r\n--{boundary}--\r\n".encode()
        for endpoint in ("/file/upload", "/system/user/profile/avatar"):
            req = request.Request(base + endpoint, data=multipart, headers={
                "Content-Type": "multipart/form-data; boundary=" + boundary, "Authorization": "Bearer " + token})
            uploaded = json.load(http.open(req, timeout=10))
            location = uploaded["data"]["url"] if endpoint == "/file/upload" else uploaded["imgUrl"]
            check(location.startswith("/profile/") and http.open(base + location, timeout=10).read() == sample,
                  "upload and read " + endpoint)
        api("POST", "/wx-login", {"code": ""}, code=500)
        stream = api("POST", "/ai/chat", {"question": ""})
        check(b'"delta"' in stream and b'"done"' in stream, "SSE local branch")
        api("POST", "/logout", token=token, code=None)
        api("GET", "/getInfo", token=token, expected=401, code=401)
        check(not any(x.encode() in logs for x in [old, new, admin, reset, stored, hash1, token, password,
                  settings["JWT_SECRET"], settings["DEEPSEEK_API_KEY"], settings["WX_SECRET"]]), "logout and log redaction")
        stop(app)
        (tmp / ".env").unlink()
        app = sp.Popen(APP, cwd=tmp, env={**app_env, **settings, "SERVER_PORT": str(web_port)},
                       stdout=sp.PIPE, stderr=sp.STDOUT)
        threading.Thread(target=collect, args=(app.stdout,), daemon=True).start()
        check(wait_for(app, web_port) and bool(sign_in(login, new)), "environment-only root startup and persistent login")
    except Exception:
        print("Exception types only", sorted(set(x.decode() for x in re.findall(rb"\b[A-Za-z]+Exception\b", logs))))
        raise
    finally:
        stop(app)
        if proc and proc.poll() is None:
            try:
                if Path(sql("SELECT @@datadir", False)).resolve() == data.resolve():
                    sql("SHUTDOWN", False)
                    proc.wait(15)
            finally:
                stop(proc)
        if os.name != "nt":
            for arg in server:
                if arg.startswith("--socket="):
                    Path(arg.split("=", 1)[1]).unlink(missing_ok=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix=".verify-db-", dir=ROOT) as folder:
        verify(Path(folder))
