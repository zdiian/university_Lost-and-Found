"""临时 MySQL + 内存 SMTP 验收。先按 README 编译并生成 classpath.txt。"""
import json
import os
import re
import secrets
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib import request, error

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from verify import APP, DB, ENV, JAVA, check, http, mysqld_server, port, run, stop, wait_for


class Smtp(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(8)
        if self.server.greeting_delay:
            time.sleep(self.server.greeting_delay)
        self.wfile.write(b"220 localhost\r\n")
        for line in self.rfile:
            cmd = line.split()[0].upper()
            if cmd == b"QUIT":
                self.wfile.write(b"221 bye\r\n")
                return
            if cmd == b"DATA":
                self.wfile.write(b"354 ready\r\n")
                body = bytearray()
                for data in self.rfile:
                    if data == b".\r\n":
                        break
                    body += data
                if self.server.reject:
                    self.wfile.write(b"550 rejected\r\n")
                    continue
                self.server.received.append(BytesParser(policy=policy.default).parsebytes(body))
            self.wfile.write(b"250 OK\r\n")


def exercise(api, sql, smtp, logs, restart):
    profile = "/system/user/profile/email"
    publish = "/item/item/insertItem"
    send = "/message/message/sendMessage"
    mailbox = secrets.token_hex(10) + "@example.invalid"
    private = secrets.token_hex(10)
    item = dict(type="lost", title="test", categoryId=1, description="test",
                location="test", contact="public@example.invalid")

    def account():
        credentials = dict(userName=secrets.token_hex(8), password=secrets.token_hex(15))
        api("POST", "/register", credentials)
        auth = api("POST", "/login", credentials)["token"]
        return auth, api("GET", "/getInfo", token=auth)["data"]["userId"]

    def wait_sql(statement, value):
        for _ in range(130):
            if sql(statement) == value:
                return
            time.sleep(.1)
        raise RuntimeError("unexpected queue state")

    def dispatch(condition="due_at IS NULL"):
        sql("UPDATE email_notice SET due_at=NOW(3)")
        wait_sql("SELECT COUNT(*) FROM email_notice WHERE " + condition, "1")

    def issue(user, address):
        result = api("POST", profile + "/code", dict(email=address), user)
        assert result["data"]["retryAfterSeconds"] == 60 and result["data"]["expiresInSeconds"] == 600
        assert not result["data"]["alreadyVerified"]
        msg = smtp.received[-1]
        assert msg["To"] == address
        return re.search(r"[0-9]{6}", msg.get_content())[0]

    api("GET", profile, status=401, code=401)
    owner, uid = account()
    peer, other = account()
    api("POST", profile + "/code", dict(email="a@example.invalid\r\nBcc: b@example.invalid"), owner, code=500)
    api("POST", publish, dict(item, emailNotify=True), owner, code=500)
    check(not smtp.received and sql("SELECT COUNT(*) FROM item") == "0", "invalid email and unverified publish rollback")
    # 模拟邮件服务器慢于原有的 5 秒读取上限，仅延迟第一次发码。
    smtp.greeting_delay = 6
    started = time.monotonic()
    try:
        otp = issue(owner, mailbox)
        check(time.monotonic() - started >= smtp.greeting_delay and len(smtp.received) == 1,
              "slow SMTP greeting beyond five seconds delivers one code")
    finally:
        smtp.greeting_delay = 0
    verification = dict(email=mailbox, code=otp, userId=other)
    api("POST", profile + "/code", dict(email=mailbox), owner, code=500)
    api("POST", profile + "/code", dict(email=mailbox), peer, code=500)
    api("POST", profile + "/verify", verification, peer, code=500)
    wrong = str((int(otp) + 1) % 1000000).zfill(6)
    api("POST", profile + "/verify", dict(verification, code=wrong), owner, code=500)
    status = api("POST", profile + "/verify", verification, owner)["data"]
    default_id = status["defaultEmailId"]
    check(status["verifiedEmailId"] == default_id and status["emails"][0]["isDefault"]
          and status["emails"][0]["emailId"] == default_id and mailbox not in str(status),
          "first address is default and list is masked")
    api("POST", profile + "/verify", verification, owner, code=500)
    check(status["verified"] and status["available"] and "***" in status["maskedEmail"]
          and not api("GET", profile, token=peer)["data"]["verified"] and len(smtp.received) == 1,
          "authentication, cooldown, wrong code, single use and identity binding")

    api("POST", publish, item, owner)
    first = sql("SELECT MIN(item_id) FROM item")
    api("POST", send, dict(itemId=int(first), toUserId=uid, content=private), peer)
    check(sql("SELECT COUNT(*) FROM email_notice") == "0", "public contact does not opt in")
    api("POST", publish, dict(item, emailNotify=True), owner)
    iid = sql("SELECT MAX(item_id) FROM item")
    setting = "/item/item/" + iid + "/email-notify"
    toggle = dict(emailNotify=False, userId=uid)
    api("GET", setting, token=peer, status=403, code=403)
    api("PUT", setting, toggle, peer, 403, 403)
    api("PUT", setting, {}, owner, code=500)
    api("PUT", "/item/item/updateItem", dict(itemId=int(iid), title="updated", emailNotify=False), owner)
    public = api("GET", "/item/item/selectItemByItemId/" + iid)["data"]
    check(api("GET", setting, token=owner)["data"]["emailNotify"] and "emailNotify" not in public
          and mailbox not in str(public) and mailbox not in str(api("GET", "/getInfo", token=owner)),
          "owner-only subscription and private address redaction")

    incoming = dict(itemId=int(iid), toUserId=uid, content=private, fromUserId=uid)
    api("POST", send, dict(incoming, toUserId=other), owner)
    check(sql("SELECT COUNT(*) FROM email_notice") == "0", "owner replies excluded")
    api("POST", send, incoming, peer)
    api("POST", send, incoming, peer)
    check(sql("SELECT COUNT(*) FROM email_notice WHERE due_at > NOW() + INTERVAL 20 SECOND") == "1",
          "unread burst coalesced and delayed")
    api("GET", f"/message/message/selectConversation?itemId={iid}&peerUserId={other}", token=owner)
    dispatch()
    check(len(smtp.received) == 1, "read before dispatch cancels notification")
    api("POST", send, incoming, peer)
    dispatch()
    msg = smtp.received[-1]
    check(len(smtp.received) == 2 and msg["To"] == mailbox and "未读" in msg.get_content()
          and private not in msg.get_content() and item["contact"] not in msg.get_content(),
          "SMTP envelope and private content suppression")
    api("POST", send, incoming, peer)
    check(sql("SELECT TIMESTAMPDIFF(SECOND,sent_at,due_at) FROM email_notice") == "900", "15 minute cooldown")
    api("PUT", setting, toggle, owner)
    check(sql("SELECT COUNT(*) FROM email_notice") == "0", "opt out removes pending work")
    api("PUT", setting, dict(emailNotify=True), owner)
    smtp.reject = True
    api("POST", send, incoming, peer)
    dispatch("attempts=1 AND due_at IS NOT NULL")
    dispatch("attempts=2 AND due_at IS NOT NULL")
    dispatch("attempts=3 AND due_at IS NULL")
    check(sql("SELECT COUNT(*) FROM message WHERE item_id=" + iid) == "6" and len(smtp.received) == 2,
          "SMTP failure preserves chat and stops after three attempts")
    smtp.reject = False
    api("POST", send, incoming, peer)
    api("PUT", "/item/item/finishItem/" + iid, token=owner)
    dispatch()
    api("PUT", setting, dict(emailNotify=True), owner, code=500)
    check(len(smtp.received) == 2, "finished item skipped")
    sql("DELETE FROM email_notice WHERE due_at IS NULL")
    first_setting = "/item/item/" + first + "/email-notify"
    api("PUT", first_setting, dict(emailNotify=True), owner)
    api("POST", send, dict(incoming, itemId=int(first)), peer)
    restart()
    check(api("GET", first_setting, token=owner)["data"]["emailNotify"]
          and sql("SELECT COUNT(*) FROM email_notice WHERE due_at IS NOT NULL") == "1",
          "pending notice and binding survive restart")
    address2 = secrets.token_hex(10) + "@example.invalid"
    otp2 = issue(owner, address2)
    choices = api("POST", profile + "/verify", dict(email=address2, code=otp2, setDefault=False), owner)["data"]
    alternate = choices["verifiedEmailId"]
    reused = api("POST", profile + "/code", dict(email=address2), owner)["data"]
    check(reused["alreadyVerified"] and reused["emailId"] == alternate and len(smtp.received) == 3,
          "already verified address selected without another email")
    check(len(choices["emails"]) == 2 and alternate != default_id and choices["defaultEmailId"] == default_id
          and address2 not in str(choices) and mailbox not in str(choices),
          "alternate address verified without replacing default")
    path = profile + "/" + str(alternate)
    api("PUT", path + "/default", token=peer, status=403, code=403)
    api("DELETE", path, token=peer, status=403, code=403)
    api("POST", publish, dict(item, emailNotify=True, notifyEmailId=alternate), peer, 403, 403)
    check(sql("SELECT COUNT(*) FROM item") == "2", "foreign address rejected and publish rolled back")
    api("PUT", path + "/default", token=owner)
    check(api("GET", first_setting, token=owner)["data"]["notifyEmailId"] == default_id
          and api("GET", profile, token=owner)["data"]["defaultEmailId"] == alternate,
          "changing default keeps original post and pending delivery pinned")
    dispatch()
    check(len(smtp.received) == 4 and smtp.received[-1]["To"] == mailbox, "original destination retained")
    api("POST", send, dict(incoming, itemId=int(first)), peer)
    changed = api("PUT", first_setting, dict(emailNotify=True, notifyEmailId=alternate), owner)["data"]
    check(changed["notifyEmailId"] == alternate and "***" in changed["maskedEmail"] and address2 not in str(changed),
          "post preference response matches selected masked address")
    check(sql("SELECT COUNT(*) FROM email_notice") == "0"
          and api("GET", first_setting, token=owner)["data"]["notifyEmailId"] == alternate,
          "switching post cancels pending notice without forwarding")
    api("PUT", profile + "/" + str(default_id) + "/default", token=owner)
    api("POST", publish, dict(item, contact=mailbox, emailNotify=True, notifyEmailId=alternate), owner)
    new_item = sql("SELECT MAX(item_id) FROM item")
    new_setting = "/item/item/" + new_item + "/email-notify"
    public = api("GET", "/item/item/selectItemByItemId/" + new_item)["data"]
    check("notifyEmailId" not in public and address2 not in str(public)
          and api("GET", new_setting, token=owner)["data"]["notifyEmailId"] == alternate,
          "post selection private and independent of public contact")
    api("POST", send, dict(incoming, itemId=int(new_item)), peer)
    dispatch()
    check(len(smtp.received) == 5 and smtp.received[-1]["To"] == address2,
          "only selected inbox receives new post notice")
    api("POST", send, dict(incoming, itemId=int(new_item)), peer)
    api("PUT", first_setting, dict(emailNotify=True, notifyEmailId=default_id), owner)
    api("PUT", path + "/default", token=owner)
    api("DELETE", path, token=owner)
    api("PUT", first_setting, dict(emailNotify=True, notifyEmailId=alternate), owner, 403, 403)
    check(api("GET", profile, token=owner)["data"]["defaultEmailId"] == default_id
          and api("GET", first_setting, token=owner)["data"]["notifyEmailId"] == default_id
          and not api("GET", new_setting, token=owner)["data"]["emailNotify"]
          and sql("SELECT COUNT(*) FROM email_notice") == "0",
          "removing default only cancels posts using that address")
    for index in range(4):
        sql(f"INSERT INTO user_email(user_id,email) VALUES ({uid},'test-{index}@example.invalid')")
    api("POST", profile + "/code", dict(email="extra@example.invalid"), owner, code=500)
    existing = api("POST", profile + "/code", dict(email=mailbox), owner)["data"]
    check(existing["emailId"] == default_id and len(api("GET", profile, token=owner)["data"]["emails"]) == 5
          and len(smtp.received) == 5, "address cap keeps existing choices available")
    api("DELETE", profile, token=owner)
    check(not api("GET", profile, token=owner)["data"]["verified"]
          and sql("SELECT COUNT(*) FROM item_email") == "0" and sql("SELECT COUNT(*) FROM email_notice") == "0",
          "unbind cascades")
    address3 = secrets.token_hex(10) + "@example.invalid"
    otp3 = issue(peer, address3)
    wrong = str((int(otp3) + 1) % 1000000).zfill(6)
    for _ in range(5):
        api("POST", profile + "/verify", dict(email=address3, code=wrong), peer, code=500)
    api("POST", profile + "/verify", dict(email=address3, code=otp3), peer, code=500)
    check(not api("GET", profile, token=peer)["data"]["verified"], "five wrong attempts invalidate code")
    check(not any(s.encode() in logs for s in (otp, mailbox, otp2, address2, address3, private, owner, peer)),
          "log redaction")


def verify(tmp, smtp):
    env = {k: v for k, v in ENV.items() if not k.startswith(("MAIL_", "SMTP_"))}
    port_db, web = port(), port()
    assert port_db != web
    data = tmp / "data"
    password = secrets.token_hex(24)
    init = tmp / "bootstrap.sql"
    init.write_text("ALTER USER 'root'@'localhost' IDENTIFIED BY '" + password + "';\n")
    server = mysqld_server(data, tmp)
    check(run(server + ["--initialize-insecure"], tmp, env).returncode == 0, "temporary data directory")
    client = ["mysql", "--no-defaults", "--protocol=tcp", "--host=127.0.0.1", "--port=" + str(port_db),
              "--user=root", "--batch", "--skip-column-names", "--default-character-set=utf8mb4"]

    def sql(statement, use_db=True):
        result = run(client + ([DB] if use_db else []), tmp, dict(env, MYSQL_PWD=password), statement.encode())
        if result.returncode:
            raise RuntimeError("temporary SQL failed")
        return result.stdout.decode().strip()

    def api(method, path, body=None, token=None, status=200, code=200):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        payload = None if body is None else json.dumps(body).encode()
        req = request.Request(f"http://127.0.0.1:{web}" + path, data=payload, headers=headers, method=method)
        try:
            result = http.open(req, timeout=15)
        except error.HTTPError as e:
            result = e
        data = json.load(result)
        if (result.status, data.get("code")) != (status, code):
            raise RuntimeError(f"{method} {path} unexpected HTTP or business code")
        return data

    app = None
    logs = bytearray()
    db = subprocess.Popen(server + ["--bind-address=127.0.0.1", "--port=" + str(port_db), "--mysqlx=OFF",
                                    "--skip-log-bin", "--init-file=" + str(init)],
                          cwd=tmp, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        check(wait_for(db, port_db) and Path(sql("SELECT @@datadir", False)).resolve() == data.resolve(),
              "isolated instance identity")
        sql("CREATE DATABASE `" + DB + "` CHARACTER SET utf8mb4", False)
        sql((ROOT / "lost-items-init.sql").read_text(encoding="utf-8"))
        settings = dict(DB_HOST="127.0.0.1", DB_PORT=str(port_db), DB_NAME=DB.replace(" ", "%20"),
                        DB_USERNAME="root", DB_PASSWORD=password, DB_PARAMS="characterEncoding=utf8&useSSL=true",
                        JWT_SECRET=secrets.token_hex(24), DEEPSEEK_API_KEY=secrets.token_hex(16),
                        WX_APPID=secrets.token_hex(8), WX_SECRET=secrets.token_hex(18), FILE_UPLOAD_PATH="./file",
                        SERVER_PORT=str(web))

        def collect(stream):
            for line in stream:
                logs.extend(line)

        def restart():
            nonlocal app
            stop(app)
            (tmp / ".env").write_text("\n".join(k + "=" + v for k, v in settings.items()), encoding="utf-8")
            app = subprocess.Popen(APP, cwd=tmp, env=dict(env, SERVER_ADDRESS="127.0.0.1"),
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            threading.Thread(target=collect, args=(app.stdout,), daemon=True).start()
            check(wait_for(app, web), "Spring Boot startup")

        restart()
        credentials = dict(userName=secrets.token_hex(8), password=secrets.token_hex(15))
        api("POST", "/register", credentials)
        auth = api("POST", "/login", credentials)["token"]
        profile = "/system/user/profile/email"
        api("POST", profile + "/code", dict(email="disabled@example.invalid"), auth, code=500)
        check(not api("GET", profile, token=auth)["data"]["available"] and not smtp.received,
              "disabled by default without V002 or SMTP settings")
        stop(app)
        migration = (ROOT / "database/migrations/V002__message_email.sql").read_text(encoding="utf-8")
        sql(migration)
        sql("DROP TABLE email_notice; DROP TABLE item_email; DROP TABLE user_email;")
        sql(migration)
        check(sql("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()") == "11"
              and sql("SELECT COUNT(*) FROM information_schema.referential_constraints "
                      "WHERE constraint_schema=DATABASE() AND delete_rule='CASCADE'") == "13",
              "V002 apply, rollback, reapply and foreign keys")
        upgrade = (ROOT / "database/migrations/V003__select_notification_email.sql").read_text(encoding="utf-8")
        sql("INSERT INTO user_email(user_id,email) SELECT user_id,'seed@example.invalid' FROM user;"
            "INSERT INTO item(type,title,description,category_id,location,contact,user_id) "
            "SELECT 'lost','test','test',1,'test','test',user_id FROM user;"
            "INSERT INTO item_email(item_id,user_id) SELECT item_id,user_id FROM item;"
            "INSERT INTO email_notice(item_id,peer_id,message_id,due_at) SELECT item_id,user_id,1,NOW() FROM item;")
        sql(upgrade)
        check(sql("SELECT COUNT(*) FROM email_notice n JOIN item_email s ON s.item_id=n.item_id "
                  "JOIN user_email u ON u.email_id=s.email_id AND u.user_id=s.user_id "
                  "WHERE u.is_default=1 AND n.due_at IS NOT NULL") == "1", "V003 preserves existing pending work")
        sql("DELETE FROM user_email; DELETE FROM item;")
        sql("DROP TABLE email_notice; DROP TABLE item_email; DROP TABLE user_email;")
        sql(migration)
        sql(upgrade)
        check(sql("SELECT COUNT(*) FROM user_email") == "0", "V003 on empty V002 schema")
        settings.update(MAIL_ENABLED="true", MAIL_SECURITY="local", MAIL_HOST="127.0.0.1",
                        MAIL_PORT=str(smtp.server_address[1]), MAIL_FROM="notify@example.invalid")
        restart()
        exercise(api, sql, smtp, logs, restart)
    except Exception:
        print("Exception types only", sorted(set(x.decode() for x in re.findall(rb"\b[A-Za-z]+Exception\b", logs))))
        raise
    finally:
        stop(app)
        try:
            if db.poll() is None and Path(sql("SELECT @@datadir", False)).resolve() == data.resolve():
                sql("SHUTDOWN", False)
                db.wait(15)
        finally:
            stop(db)
            if os.name != "nt":
                for arg in server:
                    if arg.startswith("--socket="):
                        Path(arg.split("=", 1)[1]).unlink(missing_ok=True)


if __name__ == "__main__":
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Smtp) as smtp:
        smtp.received = []
        smtp.reject = False
        smtp.greeting_delay = 0
        threading.Thread(target=smtp.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory(prefix="mail-test-", dir=JAVA / "target") as folder:
                verify(Path(folder), smtp)
        finally:
            smtp.shutdown()
