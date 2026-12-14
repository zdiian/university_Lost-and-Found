"""隔离验收。仅使用临时 MySQL、回环微信模拟服务和随机测试凭据，不读取项目 .env。"""
import base64
from contextlib import contextmanager
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
import zlib
from urllib.parse import parse_qs, urlsplit
from urllib import request, error

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "springboot"
DB = "LF test " + secrets.token_hex(4)
CP = os.pathsep.join([str(JAVA / "target/classes"), (JAVA / "target/classpath.txt").read_text().strip()])
JAVA_CMD = ["java", "-Dfile.encoding=UTF-8", "-cp", CP]
APP = JAVA_CMD + ["com.fast.SpringbootApplication"]
MIGRATE = JAVA_CMD + [str(ROOT / "database/migrations/PasswordMigration.java")]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(
    ("SPRING_", "DB_", "JWT_", "WX_", "DEEPSEEK_", "MYSQL", "MIGRATION_", "SERVER_", "FILE_UPLOAD_", "TOKEN_",
     "RATE_LIMIT_", "SECURITY_RATE_LIMIT_", "MAIL_"))}
ENV.pop("JAVA_TOOL_OPTIONS", None)
ENV.pop("_JAVA_OPTIONS", None)
ENV.pop("JDK_JAVA_OPTIONS", None)
http = request.build_opener(request.ProxyHandler({}))


@contextmanager
def isolated_directory(prefix):
    # Windows 受限进程无法重新打开 tempfile 的 0700 目录，继承构建目录的 ACL。
    root = (JAVA / "target").resolve()
    folder = root / (prefix + secrets.token_hex(16))
    if folder.parent != root:
        raise ValueError("invalid test directory")
    if os.name == "nt":
        folder.mkdir()
    else:
        folder.mkdir(mode=0o700)
    try:
        yield folder
    finally:
        if folder.resolve().parent == root:
            shutil.rmtree(folder)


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


class WechatMock(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # 请求路径含测试令牌，不输出访问日志。

    def do_POST(self):
        mock = self.server
        url = urlsplit(self.path)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        status = 200
        if url.path == "/cgi-bin/stable_token":
            data = json.loads(body)
            if (data.get("grant_type"), data.get("appid"), data.get("secret")) != mock.credentials:
                mock.invalid = True
            mock.tokens.append(secrets.token_urlsafe(24))
            result = dict(access_token=mock.tokens[-1], expires_in=7200)
        elif not mock.tokens or parse_qs(url.query).get("access_token") != mock.tokens[-1:]:
            mock.invalid = True
            result = dict(errcode=40001)
        elif mock.errors:
            status, code = mock.errors.pop(0)
            if status == "timeout":
                time.sleep(3)
                return
            result = dict(errcode=code)
        elif url.path == "/wxa/msg_sec_check":
            data = json.loads(body)
            if data.get("openid") != mock.identity or data.get("version") != 2:
                mock.invalid = True
            content = data["content"]
            mock.scenes.append(data["scene"])
            suggest = "risky" if mock.risk in content else "review" if mock.review in content else "pass"
            result = dict(errcode=0, result=dict(suggest=suggest))
        elif url.path == "/wxa/img_sec_check":
            header, _, media = body.partition(b"\r\n\r\n")
            boundary = (self.headers.get_boundary() or "").encode()
            suffix = b"\r\n--" + boundary + b"--\r\n"
            if (self.headers.get_content_type() != "multipart/form-data" or b'name="media"' not in header
                    or not media.endswith(suffix) or not header.startswith(b"--" + boundary)):
                mock.invalid = True
            image = media[:-len(suffix)]
            mock.images.append((len(image), b"image/jpeg" in header and image.startswith(b"\xff\xd8")))
            result = dict(errcode=87014 if mock.reject_image else 0)
        else:
            mock.invalid = True
            result = dict(errcode=-1)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


def large_png():
    def chunk(kind, data):
        return len(data).to_bytes(4, "big") + kind + data + zlib.crc32(kind + data).to_bytes(4, "big")

    side = (600).to_bytes(4, "big")
    rows = (b"\x00" + bytes(1800)) * 600
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", side * 2 + b"\x08\x02\x00\x00\x00")
            + chunk(b"IDAT", zlib.compress(rows, 0)) + chunk(b"IEND", b""))


def verify_limits(api, item_id):
    path = "/item/item/increaseViews/" + str(item_id)
    for _ in range(2):
        api("PUT", path)
    limited = api("PUT", path, expected=429, code=429)
    check(limited == {"code": 429, "msg": "请求过于频繁，请稍后再试"}, "HTTP 429 JSON at configured limit")
    api("PUT", path, extra_headers={"X-Real-IP": "192.0.2.1"})
    api("PUT", path, extra_headers={"X-Forwarded-For": "192.0.2.1, 192.0.2.2"})
    proxy = {"X-Real-IP": "192.0.2.1", "X-Forwarded-For": "192.0.2.3"}
    check(api("PUT", path, expected=429, code=429, extra_headers=proxy) == limited,
          "loopback proxy header precedence and first address")
    api("POST", "/login", {}, code=500)
    api("POST", "/wx-login", {"code": ""}, code=500)
    api("POST", "/register", {}, expected=429, code=429)
    api("POST", "/login", {}, expected=429, code=429)
    api("POST", "/ai/chat", {"question": ""})
    api("POST", "/ai/chat", {"question": ""}, expected=429, code=429)
    api("POST", "/file/upload", expected=401, code=401, extra_headers=proxy)
    check(api("POST", "/system/user/profile/avatar", expected=429, code=429, extra_headers=proxy) == limited,
          "independent authentication, AI, upload and views groups")


def verify_security(tmp, mock, restart, api, sql, upload, sample, logs, peer, privileged):
    mock.identity, mock.risk, mock.review = [secrets.token_hex(12) for _ in range(3)]
    mock.tokens, mock.scenes, mock.images, mock.errors = [], [], [], []
    mock.invalid = mock.reject_image = False
    item_id, own = map(int, sql("SELECT item_id,user_id FROM item").split())
    other = int(sql("SELECT user_id FROM user WHERE user_name='tester'"))
    item = dict(type="lost", title="sample", description="test", categoryId=1, location="test", contact="sample")
    sql(f"UPDATE user SET wx_openid='{mock.identity}' WHERE user_id={other}")
    restart(True)
    profile, publish, update = "/system/user/profile", "/item/item/insertItem", "/item/item/updateItem"
    send = "/message/message/sendMessage"
    message = dict(itemId=item_id, toUserId=own, content="hello")
    blocked = "内容包含违规敏感信息，请修改后重试"
    unavailable = "内容安全校验服务暂不可用，请稍后重试"
    api("GET", "/getInfo", token=peer)
    api("PUT", profile, dict(userName="operator", wxOpenId=mock.identity), privileged)
    check(not mock.tokens, "password-only admin skips checks and cannot supply an identity")
    api("POST", publish, dict(item, wxOpenId="ignored"), peer)
    posted = int(sql(f"SELECT item_id FROM item WHERE user_id={other}"))
    api("PUT", update, dict(itemId=posted, title="updated"), peer)
    api("POST", send, message, peer)
    name = secrets.token_hex(8)
    api("PUT", profile, dict(nickName=name), peer)
    check(mock.scenes == [3, 3, 2, 1] and len(mock.tokens) == 1 and not mock.invalid
          and sql(f"SELECT user_name FROM user WHERE user_id={other}") == name
          and sql("SELECT COUNT(*) FROM message") == "2", "WeChat scenes, cached token and approved writes")

    def state():
        return (sql("SELECT COUNT(*) FROM item"), sql("SELECT COUNT(*) FROM message"),
                sql(f"SELECT title,description,location,contact FROM item WHERE item_id={posted}"),
                sql(f"SELECT user_name,avatar FROM user WHERE user_id={other}"))

    def rejected(method, path, body, expected=blocked):
        result = api(method, path, body, peer, code=500)
        if result.get("msg") != expected:
            raise RuntimeError("unexpected rejection at " + path)

    before = state()
    for field in ("title", "description", "location", "contact"):
        rejected("POST", publish, dict(item, **{field: mock.risk}))
    rejected("PUT", update, dict(itemId=posted, title=mock.review))
    rejected("POST", send, dict(message, content=mock.risk))
    for key in ("nickName", "userName"):
        rejected("PUT", profile, {key: mock.risk})
    check(state() == before and mock.scenes[-8:] == [3, 3, 3, 3, 3, 2, 1, 1],
          "risky and review rejected before item, message or profile changes")

    endpoints = ("/file/upload", profile + "/avatar")
    for endpoint in endpoints:
        upload(endpoint, sample, peer)
    original = large_png()
    upload(endpoints[0], original, peer)
    check(len(mock.images) == 3 and mock.images[0][0] == len(sample) and mock.images[-1][1]
          and 0 < mock.images[-1][0] <= 950_000 < len(original)
          and any(p.read_bytes() == original for p in (tmp / "file/upload").glob("*")),
          "image checks, JPEG size limit and original file preservation")
    mock.reject_image = True
    before, files = state(), set((tmp / "file").rglob("*"))
    for endpoint in endpoints:
        upload(endpoint, sample, peer, "图片包含违规敏感信息，请更换后重试")
    check(len(mock.images) == 5 and state() == before and set((tmp / "file").rglob("*")) == files,
          "blocked images leave no upload or avatar change")
    mock.errors = [(200, 40001)]
    api("PUT", update, dict(itemId=posted, title="refreshed"), peer)
    check(len(mock.tokens) == 2 and not mock.errors, "expired access token refreshed once")
    mock.errors = [(503, -1)]
    api("PUT", update, dict(itemId=posted, title="available"), peer)
    check(not mock.errors and sql(f"SELECT title FROM item WHERE item_id={posted}") == "available",
          "fail-open on upstream HTTP error")
    restart(False)
    verify_limits(api, item_id)
    before = state()
    mock.errors = [(200, 42001), (200, 42001)]
    rejected("POST", publish, item, unavailable)
    mock.errors = [(200, 87014)]
    rejected("POST", send, message)
    mock.errors = [(503, -1)]
    upload(endpoints[0], sample, peer, unavailable)
    mock.errors = [("timeout", -1)]
    started = time.monotonic()
    rejected("POST", send, message, unavailable)
    check(not mock.errors and time.monotonic() - started < 3, "strict timeout enforced before upstream returns")
    check(not mock.errors and not mock.invalid and state() == before and set((tmp / "file").rglob("*")) == files,
          "strict mode, bounded retries and legacy text rejection")
    check(not any(x.encode() in logs for x in [*mock.tokens, mock.identity, mock.risk, mock.review,
                                              mock.credentials[-1], peer]), "WeChat log redaction")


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

        def api(method, path, body=None, token=None, expected=200, code=200, extra_headers=None):
            headers = {"Content-Type": "application/json", **(extra_headers or {})}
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
            if expected == 429 and (response.headers.get_content_type() != "application/json"
                                    or response.headers.get_content_charset() != "utf-8"):
                raise RuntimeError("unexpected rate limit response type")
            if path == "/ai/chat" and expected == 200:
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
        sample = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")

        def upload(endpoint, image, token, rejection=None):
            boundary = secrets.token_hex(16)
            multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="sample.png"\r\n'
                         'Content-Type: image/png\r\n\r\n').encode() + image + f"\r\n--{boundary}--\r\n".encode()
            req = request.Request(base + endpoint, data=multipart, headers={
                "Content-Type": "multipart/form-data; boundary=" + boundary, "Authorization": "Bearer " + token})
            result = json.load(http.open(req, timeout=15))
            if rejection is None and result.get("code") != 200:
                raise RuntimeError("unexpected upload rejection")
            if rejection is not None and (result.get("code") != 500 or result.get("msg") != rejection):
                raise RuntimeError("unexpected upload result")
            return result

        for endpoint in ("/file/upload", "/system/user/profile/avatar"):
            uploaded = upload(endpoint, sample, token)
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

        with ThreadingHTTPServer(("127.0.0.1", 0), WechatMock) as mock:
            mock.credentials = ("client_credential", settings["WX_APPID"], settings["WX_SECRET"])

            def restart(fail_open):
                nonlocal app
                stop(app)
                config = dict(settings, WX_SECURITY_CHECK_ENABLED="true", WX_SECURITY_FAIL_OPEN=str(fail_open).lower())
                if not fail_open:
                    config.update(RATE_LIMIT_VIEWS_PER_MIN="2", RATE_LIMIT_AUTH_PER_MIN="2",
                                  RATE_LIMIT_UPLOAD_PER_MIN="1", RATE_LIMIT_AI_PER_MIN="1", WX_SECURITY_TIMEOUT_MS="1500")
                (tmp / ".env").write_text("\n".join(k + "=" + v for k, v in config.items()), encoding="utf-8")
                local = dict(app_env, WX_SECURITY_API_BASE="http://127.0.0.1:" + str(mock.server_port))
                app = sp.Popen(APP, cwd=tmp, env=local, stdout=sp.PIPE, stderr=sp.STDOUT)
                threading.Thread(target=collect, args=(app.stdout,), daemon=True).start()
                check(wait_for(app, web_port), "isolated WeChat startup, fail-open=" + str(fail_open))

            threading.Thread(target=mock.serve_forever, daemon=True).start()
            try:
                verify_security(tmp, mock, restart, api, sql, upload, sample, logs, peer, privileged)
            finally:
                mock.shutdown()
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
    with isolated_directory("verify-db-") as folder:
        verify(folder)
