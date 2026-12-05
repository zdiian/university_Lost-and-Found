import logging
from time import perf_counter
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mysql.connector import Error as MySQLError
from mysql.connector.abstracts import MySQLConnectionAbstract

from .auth import create_token, jwt_secret, password_hash, read_token, unauthorized, unknown_user_hash
from .cache import invalidate_default_page, read_default_page
from .db import connect, get_db
from .matching import enqueue_match
from .schemas import Category, CreatePost, Login, Notification, Post, PostPage, PostStatus, PostType, Token, User


jwt_secret()
app = FastAPI(title="校园失物招领")
logger = logging.getLogger("uvicorn.error")
bearer = HTTPBearer(auto_error=False)
Database = Annotated[MySQLConnectionAbstract, Depends(get_db)]
PAGE_SIZE = 20

POST_FIELDS = """
    SELECT p.id, p.type, p.title, p.category, p.campus, p.building, p.location_detail,
           p.occurred_on, p.description, p.status, p.created_at,
           p.publisher_id, u.display_name AS publisher_name
    FROM posts AS p JOIN users AS u ON u.id = p.publisher_id
"""


@app.middleware("http")
async def trace_request(request: Request, call_next):
    request.state.request_id = uuid4().hex
    started_at = perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    logger.info(
        "request_id=%s method=%s path=%s status=%d duration_ms=%.1f outcome=%s post_id=%s cache=%s match=%s",
        request.state.request_id,
        request.method,
        request.url.path,
        response.status_code,
        (perf_counter() - started_at) * 1000,
        "created" if hasattr(request.state, "post_id") else "handled",
        getattr(request.state, "post_id", "-"),
        response.headers.get("X-Cache", "-"),
        getattr(request.state, "match_status", "-"),
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, error: RequestValidationError):
    details = [{key: issue[key] for key in ("loc", "msg", "type")} for issue in error.errors()]
    return JSONResponse(status_code=422, content={"detail": details})


@app.exception_handler(MySQLError)
async def database_error(request: Request, error: MySQLError):
    logger.error("request_id=%s mysql_errno=%s", request.state.request_id, error.errno)
    return JSONResponse(status_code=503, content={"detail": "数据库暂时不可用，请稍后再试"})


def authenticated_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> int:
    if credentials is None:
        raise unauthorized("请先登录")
    return read_token(credentials.credentials)


def current_user(user_id: Annotated[int, Depends(authenticated_id)], db: Database) -> User:
    with db.cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute("SELECT id, username, display_name FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
    if row is None:
        raise unauthorized("账号已失效，请重新登录")
    return User.model_validate(row)


SignedInUser = Annotated[User, Depends(current_user)]


@app.post("/api/auth/login", response_model=Token)
def login(data: Login, db: Database):
    with db.cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute("SELECT id, password_hash FROM users WHERE username = %s", (data.username,))
        row = cursor.fetchone()
    valid = password_hash.verify(data.password, row["password_hash"] if row else unknown_user_hash)
    if row is None or not valid:
        raise unauthorized("账号或密码错误")
    return Token(access_token=create_token(row["id"]))


@app.get("/api/me", response_model=User)
def me(user: SignedInUser):
    return user


@app.post("/api/posts", response_model=Post, status_code=201)
def create_post(data: CreatePost, request: Request, user: SignedInUser, db: Database):
    initial_status = "pending_claim" if data.type == "found" else "searching"
    with db.cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute(
            """
            INSERT INTO posts (publisher_id, type, title, category, campus, building,
                               location_detail, occurred_on, description, status, request_id)
            VALUES (%(publisher_id)s, %(type)s, %(title)s, %(category)s, %(campus)s, %(building)s,
                    %(location_detail)s, %(occurred_on)s, %(description)s, %(status)s, %(request_id)s)
            """,
            {**data.model_dump(), "publisher_id": user.id, "status": initial_status, "request_id": request.state.request_id},
        )
        cursor.execute(POST_FIELDS + " WHERE p.id = %s", (cursor.lastrowid,))
        post = Post.model_validate(cursor.fetchone())
    db.commit()
    request.state.post_id = post.id
    if post.type == "found":
        invalidate_default_page(request.state.request_id)
    request.state.match_status = enqueue_match(post.id, request.state.request_id)
    return post


@app.get("/api/posts", response_model=list[Post])
def list_posts(
    request: Request,
    response: Response,
    type: PostType = "found",
    status: PostStatus | None = None,
    category: Category | None = None,
    page: Annotated[int | None, Query(ge=1, le=100_000)] = None,
):
    default_page = type == "found" and status == "pending_claim" and category is None and page == 1

    if default_page:
        result, cache_status = read_default_page(
            lambda: query_posts(type, status, category, page), request.state.request_id,
        )
    else:
        result = query_posts(type, status, category, page)
        cache_status = "BYPASS"

    response.headers["X-Cache"] = cache_status
    if page is not None:
        response.headers["X-Has-More"] = str(result.has_more).lower()
    return result.items


def query_posts(post_type: PostType, status: PostStatus | None, category: Category | None, page: int | None) -> PostPage:
    query = POST_FIELDS + " WHERE p.type = %s"
    params = [post_type]
    if status is not None:
        query += " AND p.status = %s"
        params.append(status)
    if category is not None:
        query += " AND p.category = %s"
        params.append(category)
    query += " ORDER BY p.created_at DESC, p.id DESC"
    if page is not None:
        query += " LIMIT %s OFFSET %s"
        params.extend((PAGE_SIZE + 1, (page - 1) * PAGE_SIZE))

    with connect() as db, db.cursor(dictionary=True) as cursor:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
    if page is None:
        return PostPage(items=rows, has_more=False)
    return PostPage(items=rows[:PAGE_SIZE], has_more=len(rows) > PAGE_SIZE)


@app.get("/api/posts/{post_id}", response_model=Post)
def post_detail(post_id: int, db: Database):
    with db.cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute(POST_FIELDS + " WHERE p.id = %s", (post_id,))
        post = cursor.fetchone()
    if post is None:
        raise HTTPException(404, "这条帖子不存在")
    return post


@app.get("/api/me/notifications", response_model=list[Notification])
def list_notifications(user: SignedInUser, db: Database):
    with db.cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute(
            """
            SELECT n.id, n.lost_post_id, lost.title AS lost_title, n.found_post_id,
                   found.title AS found_title, n.is_read, n.created_at
            FROM notifications AS n
            JOIN posts AS lost ON lost.id = n.lost_post_id
            JOIN posts AS found ON found.id = n.found_post_id
            WHERE n.recipient_id = %s
            ORDER BY n.created_at DESC, n.id DESC
            """,
            (user.id,),
        )
        return cursor.fetchall()
