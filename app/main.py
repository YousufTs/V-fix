from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import config
from app.i18n import DEFAULT_LANG, LANGUAGES, get_translations
from app.services.search import NoResults, RateLimited, SearchError, find_solution

BASE_DIR = Path(__file__).resolve().parent
MAX_IMAGE_BYTES = 8 * 1024 * 1024
LANG_COOKIE_MAX_AGE = 365 * 24 * 3600

app = FastAPI(title="V-fix")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def resolve_lang(request: Request) -> str:
    lang = request.query_params.get("lang") or request.cookies.get("lang")
    return lang if lang in LANGUAGES else DEFAULT_LANG


def page_context(request: Request, **extra) -> dict:
    lang = resolve_lang(request)
    return {
        "lang": lang,
        "dir": LANGUAGES[lang]["dir"],
        "languages": LANGUAGES,
        "t": get_translations(lang),
        **extra,
    }


def client_ip(request: Request) -> str:
    if config.CLIENT_IP_HEADER:
        trusted = request.headers.get(config.CLIENT_IP_HEADER, "").strip()
        if trusted:
            return trusted
    hops = config.TRUSTED_PROXY_HOPS
    header = ",".join(request.headers.getlist("x-forwarded-for"))
    forwarded = [p.strip() for p in header.split(",") if p.strip()]
    if hops > 0 and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


def render_error(request: Request, ctx: dict, key: str) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "partials/error.html", {**ctx, "message": ctx["t"][key]}
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    ctx = page_context(request)
    response = templates.TemplateResponse(request, "index.html", ctx)
    if request.query_params.get("lang") == ctx["lang"]:
        response.set_cookie(
            "lang", ctx["lang"], max_age=LANG_COOKIE_MAX_AGE, samesite="lax"
        )
    return response


@app.post("/search", response_class=HTMLResponse)
async def search(
    request: Request,
    problem: str = Form(""),
    photo: UploadFile | None = File(None),
):
    ctx = page_context(request)

    image: bytes | None = None
    if photo is not None and photo.filename:
        if not (photo.content_type or "").startswith("image/"):
            return render_error(request, ctx, "error_not_image")
        image = await photo.read(MAX_IMAGE_BYTES + 1)
        if len(image) > MAX_IMAGE_BYTES:
            return render_error(request, ctx, "error_too_large")

    problem = problem.strip()
    if not image and not problem:
        return render_error(request, ctx, "error_empty")

    try:
        result = await find_solution(
            problem=problem,
            image=image,
            lang=ctx["lang"],
            image_mime=photo.content_type if image else None,
            client=client_ip(request),
        )
    except RateLimited:
        return render_error(request, ctx, "error_rate_limited")
    except NoResults:
        return render_error(request, ctx, "error_no_results")
    except SearchError:
        return render_error(request, ctx, "error_search_failed")
    return templates.TemplateResponse(
        request, "partials/result.html", {**ctx, "result": result}
    )
