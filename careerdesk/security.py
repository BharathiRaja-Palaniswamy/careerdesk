"""What keeps the local app to itself: only this computer, only CareerDesk's own page, never inside another site.

    HOSTS        the only addresses the app answers (app.py's TrustedHostMiddleware): a web page that points its
                 own name at 127.0.0.1 ("DNS rebinding") gets nothing
    same_origin  a request that changes something (anything but GET, HEAD, OPTIONS) is refused when a browser says
                 it came from another site. Browsers say where a request comes from (Sec-Fetch-Site, Origin);
                 another site's page can make your browser send a POST here, but not hide that it sent it.
                 A request with neither (the tests, curl on this computer) isn't from a web page, so it passes.
    headers      no page of the app may be shown inside another site (so it can't trick you into a click),
                 and the pages are checked for changes on every load (a reload never runs old code)
"""

from starlette.requests import Request
from starlette.responses import JSONResponse

HOSTS = ["127.0.0.1", "localhost", "testserver"]  # "testserver": the tests' address
ORIGINS = {"http://127.0.0.1:8100", "http://localhost:8100", "http://testserver"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def same_origin(request: Request) -> bool:
    """True unless the browser says a request that changes something came from another site."""
    if request.method in SAFE_METHODS:
        return True
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site in ("same-origin", "none")  # "none": you typed it or used a bookmark
    origin = request.headers.get("origin")
    return origin is None or origin in ORIGINS


async def protect(request: Request, call_next):
    if not same_origin(request):
        return JSONResponse({"detail": "Refused: this request came from another website."}, status_code=403)
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
    if request.url.path.startswith("/web/"):
        response.headers["Cache-Control"] = "no-cache"
    return response
