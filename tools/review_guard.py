"""Shared fail-closed guard for tools that overwrite synthetic review data."""
import http.client
import json
from urllib.parse import urlsplit


class UnsafeReviewTarget(ValueError):
    pass


def local_origin(value):
    """Accept only an explicit HTTP loopback origin with a dedicated port."""
    if not value:
        raise UnsafeReviewTarget("必须显式给出本机测试 URL，例如 http://127.0.0.1:8896；没有默认地址。")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise UnsafeReviewTarget("测试 URL 格式无效。") from exc
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or not port or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise UnsafeReviewTarget("只允许显式 HTTP 本机回环地址和端口；禁止远程地址、认证信息、路径和查询参数。")
    if port == 8890:
        raise UnsafeReviewTarget("拒绝 8890：可能连接真实数据。请使用独立 SHOUXI_HOME 和专用端口。")
    return value.rstrip("/")


def require_sandbox(value):
    """GET only, no redirects; callers must finish this before any write."""
    origin = local_origin(value)
    parsed = urlsplit(origin)
    connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=10)
    try:
        connection.request("GET", "/api/version", headers={"Accept": "application/json"})
        response = connection.getresponse()
        payload = response.read(65537)
        if response.status != 200 or len(payload) > 65536:
            raise UnsafeReviewTarget("版本接口未返回有效的 200 JSON；未执行任何写入。")
        version = json.loads(payload)
        if not isinstance(version, dict) or version.get("sandbox") is not True:
            raise UnsafeReviewTarget("sandbox 必须严格为 true；请用独立 SHOUXI_HOME 启动。未执行任何写入。")
    except UnsafeReviewTarget:
        raise
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise UnsafeReviewTarget(f"无法确认 sandbox（{type(exc).__name__}）；未执行任何写入。") from exc
    finally:
        connection.close()
    return origin
