"""OpenAPI documentation and CORS configuration tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_swagger_and_redoc_are_served(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/redoc").status_code == 200


def test_openapi_metadata(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    assert schema["info"]["title"] == "Tech Blog API"
    assert schema["info"]["version"] == "2.0.0"
    assert "Tech Blog digital reading platform" in schema["info"]["description"]


def test_versioned_endpoints_are_documented(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    for documented in (
        "/api/v1/auth/csrf",
        "/api/v1/auth/signup",
        "/api/v1/auth/signin",
        "/api/v1/auth/refresh",
        "/api/v1/auth/me",
        "/api/v1/auth/logout",
        "/api/v1/auth/logout-all",
        "/api/v1/auth/verify-email",
        "/api/v1/auth/resend-verification",
        "/api/v1/auth/forgot-password",
        "/api/v1/auth/verify-reset-otp",
        "/api/v1/auth/reset-password",
        "/api/v1/users/me",
        "/api/v1/users/me/sessions",
        "/api/v1/users/me/sessions/{session_id}",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
    ):
        assert documented in paths, documented

    for reader_path in (
        "/api/v1/posts",
        "/api/v1/posts/{post_id}",
        "/api/v1/newsletter/subscribe",
        "/api/v1/newsletter/unsubscribe",
        "/api/v1/contact",
    ):
        assert reader_path in paths, reader_path
    assert "/health" in paths
    assert "/health/ready" in paths


def test_legacy_paths_are_hidden_from_the_schema(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    for legacy_path in ("/posts", "/register", "/login", "/db-test"):
        assert legacy_path not in paths


def test_documented_operations_have_summaries_and_tags(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    tag_names = {tag["name"] for tag in schema["tags"]}

    assert tag_names == {
        "System",
        "Authentication",
        "Users",
        "Sessions",
        "Articles",
        "Publishing",
        "Authors",
        "Categories",
        "Tags",
        "Bookmarks",
        "Likes",
        "Reading History",
        "Topics",
        "Author Following",
        "User Dashboard",
        "Authoring Studio",
        "Recommendations",
        "AI Metadata",
        "Administration",
        "Newsletter",
        "Contact",
    }

    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if method not in {"get", "post", "put", "delete", "patch"}:
                continue
            assert operation.get("summary"), f"{method.upper()} {path} has no summary"
            assert operation.get("tags"), f"{method.upper()} {path} has no tags"


def test_login_schema_does_not_expose_secrets(client: TestClient) -> None:
    schema_text = client.get("/openapi.json").text

    assert "hashed_password" not in schema_text
    assert "secret_key" not in schema_text.lower()
    assert "refresh_token_hash" not in schema_text
    assert "otp_hash" not in schema_text


def test_cookie_and_bearer_security_schemes_are_documented(client: TestClient) -> None:
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]

    assert schemes["BearerAuth"]["type"] == "http"
    assert schemes["AccessTokenCookie"]["type"] == "apiKey"
    assert schemes["AccessTokenCookie"]["in"] == "cookie"


def test_cors_preflight_allows_the_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/posts",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_does_not_use_a_wildcard(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-origin"] != "*"


def test_unknown_origin_gets_no_cors_grant(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://evil.example.com"})

    assert "access-control-allow-origin" not in response.headers


def test_request_id_is_returned(client: TestClient) -> None:
    response = client.get("/health")

    assert response.headers["x-request-id"]
