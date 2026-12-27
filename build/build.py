#!/usr/bin/env python3
"""AK Premium build script (Global shell: registry-based).
Reads data/tools.json (the single source of truth for every tool),
data/hubs.json (category hub intros + FAQs) and locales/en.json (UI
strings), and OUT/config.js (SITE_URL, SITE_NAME, CONTACT_EMAIL),
extracts tool workspaces from the vendored v3 index (v3-index.html),
applies workspace overrides, and generates:
  index.html, tools/<slug>.html, tools/index.html, ur/ pages,
  about/privacy/terms/disclaimer/contact/cookies/dmca/licenses, whats-new,
  category hubs (/pdf-tools, /image-tools, ...), country/pakistan,
  sitemap.xml (real per-page lastmod from git), robots.txt, 404.html,
  sw.js, data/search-index.json, data/tools.json, locales/en.json,
  build/ (generator copy).
Run: python3 build.py   (output: OUT, see BUILD/OUT below)
To add a tool: edit data/tools.json (see README.md), add its workspace
HTML + app.js handlers, then run this script.
"""
import json, pathlib, re, html, sys, hashlib, datetime, os, shutil, subprocess
# Portable paths (Foundation): the generator runs from wherever it sits.
# BUILD = the folder holding this script. OUT = the site root: $AK_OUT wins,
# else the repo layout (build/ is a child of the site root), else the
# workspace layout (output dir next to the build dir).
BUILD = pathlib.Path(__file__).resolve().parent
_ENV_OUT = os.environ.get("AK_OUT")
if _ENV_OUT:
    OUT = pathlib.Path(_ENV_OUT)
elif (BUILD.parent / "config.js").exists():
    OUT = BUILD.parent
else:
    OUT = pathlib.Path.home() / "workspace" / "ak-premium-v4"

cfg_text = (OUT / "config.js").read_text()
def cfg_val(key):
    m = re.search(key + r':\s*"([^"]*)"', cfg_text)
    return m.group(1) if m else ""
SITE_NAME = cfg_val("SITE_NAME") or "AK Premium"
SITE_URL = cfg_val("SITE_URL").rstrip("/")
if not SITE_URL:
    raise SystemExit("config.js must set SITE_URL - it is the single source for the site base URL; refusing to build with a hardcoded fallback")
CONTACT_EMAIL = cfg_val("CONTACT_EMAIL") or "nomanalicgr@gmail.com"
FORM_EMBED = "https://docs.google.com/forms/d/e/1FAIpQLSc5viJP-VM__kJulxw6IqmYzJucTUMukVHDzSe-9ffoHO2gvg/viewform?embedded=true"
FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSc5viJP-VM__kJulxw6IqmYzJucTUMukVHDzSe-9ffoHO2gvg/viewform"
ASSET_V = "51"  # v51 (2026-12-24): AI modes on 5 document tools (Batch 2).
BUILD_DATE = datetime.date.today().isoformat()  # sitemap lastmod = build date (Phase 4.1)

# Content hashing (Phase 4.3): hashed filenames + immutable caching in
# vercel.json. The unhashed file is the build source; the hashed copy is
# what pages reference. Stale hashed copies from an earlier build are
# removed, so the output dir never ships two versions of one asset.
def hashed_asset(rel, transform=None):
    src = OUT / rel
    data = src.read_bytes()
    if transform:
        data = transform(data.decode("utf-8")).encode("utf-8")
    h = hashlib.sha256(data).hexdigest()[:10]
    dst = src.with_name(src.stem + "." + h + src.suffix)
    for old in src.parent.glob(src.stem + ".*" + src.suffix):
        if old != dst:
            old.unlink()
    if not dst.exists() or dst.read_bytes() != data:
        dst.write_bytes(data)
    return "/" + str(dst.relative_to(OUT))

# Fonts (Phase 4.3, v12): content-hashed like CSS/JS, so they can be cached
# immutable (see vercel.json). The @font-face URLs in styles.css and the
# preload links use these hashed names.
FONT_NAMES = ["inter-var", "plus-jakarta-var", "noto-nastaliq-urdu"]
FONT_HASHED = {n: hashed_asset("assets/fonts/" + n + ".woff2") for n in FONT_NAMES}
def _css_font_urls(css):
    for n in FONT_NAMES:
        css = css.replace("/assets/fonts/" + n + ".woff2", FONT_HASHED[n])
    return css

HASHED = {
    "styles": hashed_asset("assets/css/styles.css", transform=_css_font_urls),
    "common": hashed_asset("assets/js/common.js"),
    "core": hashed_asset("assets/js/core.js"),
    "jsonpath-bridge": hashed_asset("assets/js/jsonpath-bridge.js"),
    "diff-match-patch": hashed_asset("assets/js/diff-match-patch.js"),
}
# Per-tool JS hashes are added after ALL_TOOLS is built (below): one
# tools/<slug>.js per tool, written by split-app.py. The 10 category
# bundles from v9-v11 are gone.

# SRI hashes (Phase 4.2) for the 10 pinned CDN libraries, computed 2026-11-11
# by downloading each file and hashing it with SHA-384. The docx URL was
# corrected at the same time: docx@8.5.0 publishes /build/index.umd.js,
# not /build/index.js (which is a 404, so PDF to Word could not load docx).
SRI = {
 "pdf-lib": "sha384-weMABwrltA6jWR8DDe9Jp5blk+tZQh7ugpCsF3JwSA53WZM9/14PjS5LAJNHNjAI",
 "pdfjs": "sha384-/1qUCSGwTur9vjf/z9lmu/eCUYbpOTgSjmpbMQZ1/CtX2v/WcAIKqRv+U1DUCG6e",
 "jsonrepair": "sha384-2I3jTKkZ/Kqabhjo6l7hVZMJ7CBTAC/T52HC0PCG9iEry5vIS5qUckwnfztzkn/I",
 "ajv2020": "sha384-vsMiC2R9fcX/SqeA9xJ+Lpbbe1fRi7RDpgHenZH7A8yXAoX+9T4m8MfuwrafZAAL",
 "jsonpath-plus": "sha384-WRNZdkoNW+1xEvqdyoIRVG67lUx2bnGU+UCK7h6NoxSegyWY6t75F/9c7c4h/Tvp",
 "marked": "sha384-948ahk4ZmxYVYOc+rxN1H2gM1EJ2Duhp7uHtZ4WSLkV4Vtx5MUqnV+l7u9B+jFv+",
 "marked-footnote": "sha384-eMG0oh50tjGAfa6zAmiAlwrgAO4MmBKb5wosyU0mpQx80qj0fUYCBt1KwO9e8qxp",
 "forge": "sha384-xE6n3RBMZWgwAhyzoIMfY7HN3oDBa/+HBwFFNyxsdY8kseup7C4Blx1yDzprEESV",
 "xlsx": "sha384-vtjasyidUo0kW94K5MXDXntzOJpQgBKXmE7e2Ga4LG0skTTLeBi97eFAXsqewJjw",
 "jszip": "sha384-+mbV2IY1Zk/X1p/nWllGySJSUN8uMs+gUAN10Or95UBH0fpj6GfKgPmgC5EXieXG",
 "mammoth": "sha384-nFoSjZIoH3CCp8W639jJyQkuPHinJ2NHe7on1xvlUA7SuGfJAfvMldrsoAVm6ECz",
 "docx": "sha384-4xaIisuLEy2lo2HkB2C4rEf7v8jbTb2kuogX6TkuEt9feTWKBSFSOzsqNNbV+sKh",
 "pptxgenjs": "sha384-Cck14aA9cifjYolcnjebXRfWGkz5ltHMBiG4px/j8GS+xQcb7OhNQWZYyWjQ+UwQ",
 "tesseract": "sha384-GJqSu7vueQ9qN0E9yLPb3Wtpd7OrgK8KmYzC8T1IysG1bcvxvIO4qtYR/D3A991F",
 "qrcode": "sha384-8FWZA6BGMXhsfO+BLtrJK0We6gg5o1JyO8xQm6peWDEUs17ACA5ziE/NIAkl9z2k",
 "jspdf": "sha384-JcnsjUPPylna1s1fvi1u12X5qjY5OL56iySh75FdtrwhO/SWXgMjoVqcKyIIWOLk",
 "jspdf-autotable": "sha384-btaaVGtvWi0Q6xlr74cOkIWG+SCaiZ9Tfno8uuHjzoekIVV+y5K3dGPEGqqS3ZN0",
 "html2canvas": "sha384-ZZ1pncU3bQe8y31yfZdMFdSpttDoPmOZg2wguVK9almUodir1PghgT0eY7Mrty8H",
 "js-yaml": "sha384-+pxiN6T7yvpryuJmE1gM9PX7yQit15auDb+ZwwvJOd/4be2Cie5/IuVXgQb/S9du",
 "md5": "sha384-WAahC3S+69Co45zyyuhCjvdMwo7a42Yn0mM0IgZIUlYNebG24AVkPUltj3BQnM85",
 "chartjs": "sha384-zYPBGXwO4633CABX/5Spf6emCKUJCfoOkhOMYyxMsatqQZPnDblmmOewfjsIVWCM",
 # PapaParse 5.5.3 (MIT) + fast-formula-parser 1.0.19 (MIT), both pinned
 # files byte-identical to their npm tarballs (verified 2026-11-24).
 "papaparse": "sha384-Jd2/X5FXVKahwaY2nivvw4LfSTg9idSj8yNXWtT4qef0fHSYr6M7M8bJAfbFYoMc",
 "formula-parser": "sha384-qbZbp83iiop9pehvHB2JuzaTMs+iuThw09hlU9pq3v4stgbnqXl/FNaPGkG6+PWg",
 # UTIF.js 3.1.0 (MIT) + exifr 7.1.3 full (MIT) + Cropper.js 1.6.2 (MIT) +
 # pako 2.1.0 (MIT AND Zlib), all pinned files byte-identical to their npm
 # tarballs (verified 2026-11-24). pako inflates deflate TIFF strips only.
 "utif": "sha384-RyBmXHdfZ/Uon+ud+/AqSyWpUWnKYt2tkRG/P4gWoRUGDU+qIAV3tGBPNlYTBZEF",
 "exifr": "sha384-KrOocIA+lZcNUz2MDavnT/FuX+CbTREJihUi0bp8QUSwhE2AkGTNpv2b7yMbBkx5",
 "cropperjs": "sha384-jrOgQzBlDeUNdmQn3rUt/PZD+pdcRBdWd/HWRqRo+n2OR2QtGyjSaJC0GiCeH+ir",
 "pako": "sha384-rNlaE5fs9dGIjmxWDALQh/RBAaGRYT5ChrzHo6tRfgrZ36iRFAiquP5g41Jsv+0j",
 # UPNG.js 2.1.0 (MIT) + color-thief 2.4.0 (MIT) + jsQR 1.4.0 (Apache-2.0) +
 # zxcvbn 4.4.2 (MIT), all pinned files byte-identical to their npm
 # tarballs (verified 2026-11-24). UPNG needs pako, loaded before it.
 "upng": "sha384-5zRBkJ6IHy9ezWHX/cBuwC0SnrK23Cfx6G6kIjwR5no9khaSv2md2ZHMXphI3UCB",
 "colorthief": "sha384-ZkLR4RZXZ2JWJPEflQmS8WA93TozFLyxZwFHAny12Of6jNKBDWeEx8OF7r1Hg51r",
 "jsqr": "sha384-b5Ya4Bq3qCyz39m2ISh+4DxjAIljdeFwK/BsXLuj9gugaNwAcj/ia15fxNZL9Nlx",
 "zxcvbn": "sha384-LXuP8lknSGBOLVn4fwVOl+rWR+zOEtZx6CF9ZLaN6gKBgLByU4D79VWWjV4/gefq",
 # DOMPurify 3.5.0 (MPL-2.0 OR Apache-2.0) + highlight.js 11.12.0
 # (BSD-3-Clause), both for Markdown Previewer (v35). DOMPurify is
 # byte-identical to its npm tarball; highlight.js ships no browser
 # bundle in npm, so the cdnjs-published build is pinned (verified
 # 2026-11-25).
 "dompurify": "sha384-DOUwTXbuiiQxlONuue5N42674XXDfjIJ/LTPtJMZ2ZV1Ir4NRQ3OnM/yM505YQAc",
 "highlight": "sha384-wjfDDhOPPdjtva8vWBhWeVprSpmxisEu5aYT3q1JyACqXpdKpo3PWZTMVq24MBix",
 # hash-wasm 4.13.0 (MIT) for BLAKE2b, BLAKE3 and Keccak-256 in Hash
 # Generator (v40); pinned UMD file byte-identical to its npm tarball,
 # SRI computed from the fetched file (verified 2026-12-18).
 "hashwasm": "sha384-WhGN/+/ryxZv/uL0o2LzefmqhzOUXhmKsvy+fqvSTAXn8BFXX8ERozHe9Kk4/Ssp",
}

# Valid schema.org applicationCategory values (Phase 4.1). The old code put
# the display label ("PDF Tools") here, which is not a valid category.
CAT_APP = {
    "ai": "UtilitiesApplication",
    "pdf": "UtilitiesApplication", "convert": "UtilitiesApplication",
    "image": "UtilitiesApplication", "excel": "BusinessApplication",
    "calculators": "BusinessApplication", "pakistan": "UtilitiesApplication",
    "text": "UtilitiesApplication",
    "everyday": "UtilitiesApplication", "developer": "UtilitiesApplication",
    "business": "BusinessApplication", "design": "UtilitiesApplication",
}

# Registry (Foundation, expansion brief 3.1): data/tools.json is the single
# source of truth for every tool. inventory.json is superseded (kept in this
# folder as a backup) and is no longer read.
REG = json.loads((BUILD / "data" / "tools.json").read_text())
REGISTRY = REG["tools"]
assert len({e["slug"] for e in REGISTRY}) == len(REGISTRY), "duplicate slugs in registry"
# OLD meta descriptions, kept under the old name so tool_page() is unchanged.
OLD = {e["slug"]: {"description": e["meta_description"]} for e in REGISTRY if "meta_description" in e}

CAT_LABELS = {
    "ai": "AI Tools", "pdf": "PDF Tools", "convert": "Convert", "text": "Text Tools", "excel": "Excel Tools",
    "image": "Image Tools", "everyday": "Everyday Tools", "developer": "Developer Tools",
    "calculators": "Calculators", "business": "Business Tools", "design": "Design Tools",
    "pakistan": "Pakistan Tools",
}
# Category hubs (Global shell, expansion brief 4.2 / design brief 2.3):
# data/hubs.json holds each hub's intro (80-150 words) and 3-5 FAQs.
HUBS = json.loads((BUILD / "data" / "hubs.json").read_text())["hubs"]
HUB_BY_CAT = {h["category"]: h for h in HUBS}
HUB_URLS = {h["category"]: h["url"] for h in HUBS}
# UI strings (Global shell, expansion brief 6A): locales/en.json is the
# single source for the shell's UI copy. build.py renders static strings
# from it and injects the JS strings as window.AK_STRINGS (see page_scripts).
STRINGS = json.loads((BUILD / "locales" / "en.json").read_text())
# Homepage section order (Global shell, design brief 2.3): hero, then
# Recently used / Favourites (only when they exist), Popular, the category
# sections, Country tools, Islamic tools, FAQ. Pakistan lives in the
# Country tools band, not as a category section.
# Homepage section order (design brief 2.3, max 8 cards per section): every
# category gets its own section. The old "More tools" group (12 cards) was
# split into Everyday, Developer, Business and Design (v12).
CAT_ORDER = ["ai", "pdf", "convert", "text", "image", "excel", "calculators", "everyday", "developer", "business", "design"]
CAT_ORDER_ALL = ["ai", "pdf", "convert", "text", "excel", "image", "everyday", "developer", "calculators", "business", "design", "pakistan"]  # /tools index order

# SVG sprite: Lucide icons (ISC license, https://lucide.dev) + sun/moon for
# the theme toggle. One symbol per tool, referenced as <use href="#i-<name>">.
# Only the icons actually used are shipped (~60 symbols, a few KB).
# It is injected right after <body> on every generated page (see page_head).
SPRITE = """<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <symbol id="i-archive" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="5" x="2" y="3" rx="1" />
  <path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" />
  <path d="M10 12h4" /></symbol>
    <symbol id="i-arrow-right-left" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m16 3 4 4-4 4" />
  <path d="M20 7H4" />
  <path d="m8 21-4-4 4-4" />
  <path d="M4 17h16" /></symbol>
    <symbol id="i-award" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m15.477 12.89 1.515 8.526a.5.5 0 0 1-.81.47l-3.58-2.687a1 1 0 0 0-1.197 0l-3.586 2.686a.5.5 0 0 1-.81-.469l1.514-8.526" />
  <circle cx="12" cy="8" r="6" /></symbol>
    <symbol id="i-binary" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="14" y="14" width="4" height="6" rx="2" />
  <rect x="6" y="4" width="4" height="6" rx="2" />
  <path d="M6 20h4" />
  <path d="M14 10h4" />
  <path d="M6 14h2v6" />
  <path d="M14 4h2v6" /></symbol>
    <symbol id="i-braces" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3H7a2 2 0 0 0-2 2v5a2 2 0 0 1-2 2 2 2 0 0 1 2 2v5c0 1.1.9 2 2 2h1" />
  <path d="M16 21h1a2 2 0 0 0 2-2v-5c0-1.1.9-2 2-2a2 2 0 0 1-2-2V5a2 2 0 0 0-2-2h-1" /></symbol>
    <symbol id="i-cake" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-8a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8" />
  <path d="M4 16s.5-1 2-1 2.5 2 4 2 2.5-2 4-2 2.5 2 4 2 2-1 2-1" />
  <path d="M2 21h20" />
  <path d="M7 8v3" />
  <path d="M12 8v3" />
  <path d="M17 8v3" />
  <path d="M7 4h.01" />
  <path d="M12 4h.01" />
  <path d="M17 4h.01" /></symbol>
    <symbol id="i-case-sensitive" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m2 16 4.039-9.69a.5.5 0 0 1 .923 0L11 16" />
  <path d="M22 9v7" />
  <path d="M3.304 13h6.392" />
  <circle cx="18.5" cy="12.5" r="3.5" /></symbol>
    <symbol id="i-chart-column" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v16a2 2 0 0 0 2 2h16" />
  <path d="M18 17V9" />
  <path d="M13 17V5" />
  <path d="M8 17v-3" /></symbol>
    <symbol id="i-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5" /></symbol>
    <symbol id="i-columns-2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" />
  <path d="M12 3v18" /></symbol>
    <symbol id="i-crop" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2v14a2 2 0 0 0 2 2h14" />
  <path d="M18 22V8a2 2 0 0 0-2-2H2" /></symbol>
    <symbol id="i-diff" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v14" />
  <path d="M5 10h14" />
  <path d="M5 21h14" /></symbol>
    <symbol id="i-droplet" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z" /></symbol>
    <symbol id="i-eye-off" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49" />
  <path d="M14.084 14.158a3 3 0 0 1-4.242-4.242" />
  <path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143" />
  <path d="m2 2 20 20" /></symbol>
    <symbol id="i-file-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M10 12.5 8 15l2 2.5" />
  <path d="m14 12.5 2 2.5-2 2.5" /></symbol>
    <symbol id="i-file-image" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <circle cx="10" cy="12" r="2" />
  <path d="m20 17-1.296-1.296a2.41 2.41 0 0 0-3.408 0L9 22" /></symbol>
    <symbol id="i-file-minus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M9 15h6" /></symbol>
    <symbol id="i-file-pen" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12.659 22H18a2 2 0 0 0 2-2V8a2.4 2.4 0 0 0-.706-1.706l-3.588-3.588A2.4 2.4 0 0 0 14 2H6a2 2 0 0 0-2 2v9.34" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M10.378 12.622a1 1 0 0 1 3 3.003L8.36 20.637a2 2 0 0 1-.854.506l-2.867.837a.5.5 0 0 1-.62-.62l.836-2.869a2 2 0 0 1 .506-.853z" /></symbol>
    <symbol id="i-file-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M9 15h6" />
  <path d="M12 18v-6" /></symbol>
    <symbol id="i-file-spreadsheet" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M8 13h2" />
  <path d="M14 13h2" />
  <path d="M8 17h2" />
  <path d="M14 17h2" /></symbol>
    <symbol id="i-file-text" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M10 9H8" />
  <path d="M16 13H8" />
  <path d="M16 17H8" /></symbol>
    <symbol id="i-file-user" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />
  <path d="M14 2v5a1 1 0 0 0 1 1h5" />
  <path d="M16 22a4 4 0 0 0-8 0" />
  <circle cx="12" cy="15" r="3" /></symbol>
    <symbol id="i-fingerprint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4" />
  <path d="M14 13.12c0 2.38 0 6.38-1 8.88" />
  <path d="M17.29 21.02c.12-.6.43-2.3.5-3.02" />
  <path d="M2 12a10 10 0 0 1 18-6" />
  <path d="M2 16h.01" />
  <path d="M21.8 16c.2-2 .131-5.354 0-6" />
  <path d="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2" />
  <path d="M8.65 22c.21-.66.45-1.32.57-2" />
  <path d="M9 6.8a6 6 0 0 1 9 5.2v2" /></symbol>
    <symbol id="i-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10" />
  <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" />
  <path d="M2 12h20" /></symbol>
    <symbol id="i-graduation-cap" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z" />
  <path d="M22 10v6" />
  <path d="M6 12.5V16a6 3 0 0 0 12 0v-3.5" /></symbol>
    <symbol id="i-hand-coins" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M11 15h2a2 2 0 1 0 0-4h-3c-.6 0-1.1.2-1.4.6L3 17" />
  <path d="m7 21 1.6-1.4c.3-.4.8-.6 1.4-.6h4c1.1 0 2.1-.4 2.8-1.2l4.6-4.4a2 2 0 0 0-2.75-2.91l-4.2 3.9" />
  <path d="m2 16 6 6" />
  <circle cx="16" cy="9" r="2.9" />
  <circle cx="6" cy="5" r="3" /></symbol>
    <symbol id="i-hash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><line x1="4" x2="20" y1="9" y2="9" />
  <line x1="4" x2="20" y1="15" y2="15" />
  <line x1="10" x2="8" y1="3" y2="21" />
  <line x1="16" x2="14" y1="3" y2="21" /></symbol>
    <symbol id="i-image-down" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10l-3.1-3.1a2 2 0 0 0-2.814.014L6 21" />
  <path d="m14 19 3 3v-5.5" />
  <path d="m17 22 3-3" />
  <circle cx="9" cy="9" r="2" /></symbol>
    <symbol id="i-images" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m22 11-1.296-1.296a2.4 2.4 0 0 0-3.408 0L11 16" />
  <path d="M4 8a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2" />
  <circle cx="13" cy="7" r="1" fill="currentColor" />
  <rect x="8" y="2" width="14" height="14" rx="2" /></symbol>
    <symbol id="i-key" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m2 21 9.6-9.6" />
  <path d="m7.5 15.5 2.3 2.3a1 1 0 0 1 0 1.4l-2.1 2.1a1 1 0 0 1-1.4 0L4 19" />
  <circle cx="15.5" cy="7.5" r="5.5" /></symbol>
    <symbol id="i-key-round" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z" />
  <circle cx="16.5" cy="7.5" r=".5" fill="currentColor" /></symbol>
    <symbol id="i-landmark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 18v-7" />
  <path d="M11.119 2.205a2 2 0 0 1 1.762 0l7.84 3.846A.5.5 0 0 1 20.5 7h-17a.5.5 0 0 1-.22-.949z" />
  <path d="M14 18v-7" />
  <path d="M18 18v-7" />
  <path d="M3 22h18" />
  <path d="M6 18v-7" /></symbol>
    <symbol id="i-languages" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m5 8 6 6" />
  <path d="m4 14 6-6 2-3" />
  <path d="M2 5h12" />
  <path d="M7 2h1" />
  <path d="m22 22-5-10-5 10" />
  <path d="M14 18h6" /></symbol>
    <symbol id="i-layout-grid" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="7" height="7" x="3" y="3" rx="1" />
  <rect width="7" height="7" x="14" y="3" rx="1" />
  <rect width="7" height="7" x="14" y="14" rx="1" />
  <rect width="7" height="7" x="3" y="14" rx="1" /></symbol>
    <symbol id="i-letter-text" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5h6" />
  <path d="M15 12h6" />
  <path d="M3 19h18" />
  <path d="m3 12 3.553-7.724a.5.5 0 0 1 .894 0L11 12" />
  <path d="M3.92 10h6.16" /></symbol>
    <symbol id="i-lightbulb" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5" />
  <path d="M9 18h6" />
  <path d="M10 22h4" /></symbol>
    <symbol id="i-link" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
  <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" /></symbol>
    <symbol id="i-link-2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M9 17H7A5 5 0 0 1 7 7h2" />
  <path d="M15 7h2a5 5 0 1 1 0 10h-2" />
  <line x1="8" x2="16" y1="12" y2="12" /></symbol>
    <symbol id="i-list-ordered" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5h10" />
  <path d="M11 12h10" />
  <path d="M11 19h10" />
  <path d="M4 4h1v5" />
  <path d="M4 9h2" />
  <path d="M6.5 20H3.4c0-1 2.6-1.925 2.6-3.5a1.5 1.5 0 0 0-2.6-1.02" /></symbol>
    <symbol id="i-lock" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
  <path d="M7 11V7a5 5 0 0 1 10 0v4" /></symbol>
    <symbol id="i-lock-open" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
  <path d="M7 11V7a5 5 0 0 1 9.9-1" /></symbol>
    <symbol id="i-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m8 6 4-4 4 4" />
  <path d="M12 2v10.3a4 4 0 0 1-1.172 2.872L4 22" />
  <path d="m20 22-5-5" /></symbol>
    <symbol id="i-mic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19v3" />
  <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
  <rect x="9" y="2" width="6" height="13" rx="3" /></symbol>
    <symbol id="i-minimize-2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m14 10 7-7" />
  <path d="M20 10h-6V4" />
  <path d="m3 21 7-7" />
  <path d="M4 14h6v6" /></symbol>
    <symbol id="i-palette" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22a1 1 0 0 1 0-20 10 9 0 0 1 10 9 5 5 0 0 1-5 5h-2.25a1.75 1.75 0 0 0-1.4 2.8l.3.4a1.75 1.75 0 0 1-1.4 2.8z" />
  <circle cx="13.5" cy="6.5" r=".5" fill="currentColor" />
  <circle cx="17.5" cy="10.5" r=".5" fill="currentColor" />
  <circle cx="6.5" cy="12.5" r=".5" fill="currentColor" />
  <circle cx="8.5" cy="7.5" r=".5" fill="currentColor" /></symbol>
    <symbol id="i-pen-tool" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m18 13-.654-4.736a4 4 0 00-2.756-3.266l-9.163-2.9a2 2 0 00-2.017.493l-.82.819a2 2 0 00-.492 2.017l2.9 9.163a4 4 0 003.266 2.756L13 18" />
  <path d="M18.648 12.352a1.205 1.205 0 011.704 0l1.296 1.296a1.205 1.205 0 010 1.704l-6.296 6.296a1.205 1.205 0 01-1.704 0l-1.296-1.296a1.205 1.205 0 010-1.704z" />
  <path d="m3 3 6.586 6.586" />
  <circle cx="11" cy="11" r="2" /></symbol>
    <symbol id="i-percent" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><line x1="19" x2="5" y1="5" y2="19" />
  <circle cx="6.5" cy="6.5" r="2.5" />
  <circle cx="17.5" cy="17.5" r="2.5" /></symbol>
    <symbol id="i-presentation" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h20" />
  <path d="M21 3v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V3" />
  <path d="m7 21 5-5 5 5" /></symbol>
    <symbol id="i-qr-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect width="5" height="5" x="3" y="3" rx="1" />
  <rect width="5" height="5" x="16" y="3" rx="1" />
  <rect width="5" height="5" x="3" y="16" rx="1" />
  <path d="M21 16h-3a2 2 0 0 0-2 2v3" />
  <path d="M21 21v.01" />
  <path d="M12 7v3a2 2 0 0 1-2 2H7" />
  <path d="M3 12h.01" />
  <path d="M12 3h.01" />
  <path d="M12 16v.01" />
  <path d="M16 12h1" />
  <path d="M21 12v.01" />
  <path d="M12 21v-1" /></symbol>
    <symbol id="i-receipt" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 17V7" />
  <path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8" />
  <path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z" /></symbol>
    <symbol id="i-receipt-text" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M13 16H8" />
  <path d="M14 8H8" />
  <path d="M16 12H8" />
  <path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z" /></symbol>
    <symbol id="i-regex" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3v10" />
  <path d="m12.67 5.5 8.66 5" />
  <path d="m12.67 10.5 8.66-5" />
  <path d="M9 17a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v2a2 2 0 0 0 2 2h2a2 2 0 0 0 2-2v-2z" /></symbol>
    <symbol id="i-replace" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4a1 1 0 0 1 1-1" />
  <path d="M15 10a1 1 0 0 1-1-1" />
  <path d="M21 4a1 1 0 0 0-1-1" />
  <path d="M21 9a1 1 0 0 1-1 1" />
  <path d="m3 7 3 3 3-3" />
  <path d="M6 10V5a2 2 0 0 1 2-2h2" />
  <rect x="3" y="14" width="7" height="7" rx="1" /></symbol>
    <symbol id="i-rotate-cw" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
  <path d="M21 3v5h-5" /></symbol>
    <symbol id="i-ruler" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21.3 15.3a2.4 2.4 0 0 1 0 3.4l-2.6 2.6a2.4 2.4 0 0 1-3.4 0L2.7 8.7a2.41 2.41 0 0 1 0-3.4l2.6-2.6a2.41 2.41 0 0 1 3.4 0Z" />
  <path d="m14.5 12.5 2-2" />
  <path d="m11.5 9.5 2-2" />
  <path d="m8.5 6.5 2-2" />
  <path d="m17.5 15.5 2-2" /></symbol>
    <symbol id="i-scale" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18" />
  <path d="m19 8 3 8a5 5 0 0 1-6 0zV7" />
  <path d="M3 7h1a17 17 0 0 0 8-2 17 17 0 0 0 8 2h1" />
  <path d="m5 8 3 8a5 5 0 0 1-6 0zV7" />
  <path d="M7 21h10" /></symbol>
    <symbol id="i-scaling" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
  <path d="M14 15H9v-5" />
  <path d="M16 3h5v5" />
  <path d="M21 3 9 15" /></symbol>
    <symbol id="i-scan-line" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7V5a2 2 0 0 1 2-2h2" />
  <path d="M17 3h2a2 2 0 0 1 2 2v2" />
  <path d="M21 17v2a2 2 0 0 1-2 2h-2" />
  <path d="M7 21H5a2 2 0 0 1-2-2v-2" />
  <path d="M7 12h10" /></symbol>
    <symbol id="i-scan-text" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7V5a2 2 0 0 1 2-2h2" />
  <path d="M17 3h2a2 2 0 0 1 2 2v2" />
  <path d="M21 17v2a2 2 0 0 1-2 2h-2" />
  <path d="M7 21H5a2 2 0 0 1-2-2v-2" />
  <path d="M7 8h8" />
  <path d="M7 12h10" />
  <path d="M7 16h6" /></symbol>
    <symbol id="i-sigma" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M18 7V5a1 1 0 0 0-1-1H6.5a.5.5 0 0 0-.4.8l4.5 6a2 2 0 0 1 0 2.4l-4.5 6a.5.5 0 0 0 .4.8H17a1 1 0 0 0 1-1v-2" /></symbol>
    <symbol id="i-split" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M16 3h5v5" />
  <path d="M8 3H3v5" />
  <path d="M12 22v-8.3a4 4 0 0 0-1.172-2.872L3 3" />
  <path d="m15 9 6-6" /></symbol>
    <symbol id="i-square-pen" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
  <path d="M18.375 2.625a1 1 0 0 1 3 3l-9.013 9.014a2 2 0 0 1-.853.505l-2.873.84a.5.5 0 0 1-.62-.62l.84-2.873a2 2 0 0 1 .506-.852z" /></symbol>
    <symbol id="i-table" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v18" />
  <rect width="18" height="18" x="3" y="3" rx="2" />
  <path d="M3 9h18" />
  <path d="M3 15h18" /></symbol>
    <symbol id="i-table-properties" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3v18" />
  <rect width="18" height="18" x="3" y="3" rx="2" />
  <path d="M21 9H3" />
  <path d="M21 15H3" /></symbol>
    <symbol id="i-terminal-square" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m7 11 2-2-2-2" />
  <path d="M11 13h4" />
  <rect width="18" height="18" x="3" y="3" rx="2" ry="2" /></symbol>
    <symbol id="i-text-quote" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M17 5H3" />
  <path d="M21 12H8" />
  <path d="M21 19H8" />
  <path d="M3 12v7" /></symbol>
    <symbol id="i-type" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v16" />
  <path d="M4 7V5a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v2" />
  <path d="M9 20h6" /></symbol>
    <symbol id="i-whole-word" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="12" r="3" />
  <path d="M10 9v6" />
  <circle cx="17" cy="12" r="3" />
  <path d="M14 7v8" />
  <path d="M22 17v1c0 .5-.5 1-1 1H3c-.5 0-1-.5-1-1v-1" /></symbol>
    <symbol id="i-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z" /></symbol>
    <symbol id="i-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></symbol>
    <symbol id="i-moon" viewBox="0 0 24 24"><path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></symbol>
    <symbol id="i-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m21 21-4.34-4.34" />
  <circle cx="11" cy="11" r="8" /></symbol>
    <symbol id="i-menu" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16" />
  <path d="M4 12h16" />
  <path d="M4 19h16" /></symbol>
    <symbol id="i-x" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18" />
  <path d="m6 6 12 12" /></symbol>
  </defs>
</svg>"""

# ---- Per-tool content (use_case, tip, limit, example, faq_extra) ----
# Each entry is written for that tool only. Where a tool has no entry here,
# content is generated from its own name and description plus its category.
# Per-tool content now lives in data/tools.json ("content").
CONTENT = {e["slug"]: {"use": e["content"]["use"], "tip": e["content"]["tip"], "limit": e["content"]["limit"], "example": e["content"]["example"], "faq": [tuple(f) for f in e["content"]["faq"]]} for e in REGISTRY if "content" in e}

# ---- Workspace HTML: extract from v3 index, then apply v4 overrides ----
# v3 workspace index, vendored as BUILD/v3-index.html (copy of the old
# ~/workspace/ak-premium/index.html) so the generator is self-contained.
INDEX_HTML = (BUILD / "v3-index.html").read_text()
def extract_workspace(wid):
    start = INDEX_HTML.find('<div class="workspace-tool" id="' + wid + '">')
    assert start != -1, "workspace not found: " + wid
    # end at the next workspace div, or at the FAQ section, whichever comes first
    nxt = INDEX_HTML.find('<div class="workspace-tool" id="', start + 10)
    faq = INDEX_HTML.find('<section id="section-faq"', start + 10)
    ends = [e for e in (nxt, faq) if e != -1]
    end = min(ends) if ends else len(INDEX_HTML)
    return INDEX_HTML[start:end].rstrip()
# Workspaces whose HTML is a literal in this file (Excel wizards,
# Pakistan tools), not extracted from the v3 index. Kept in sync by the
# assert after PAKISTAN_WS: add a workspace here when you add a literal one.
LITERAL_WS = {"tool-excel-formula", "tool-excel-explainer", "tool-excel-vba",
              "tool-excel-regex", "tool-excel-dax",
              "tool-land", "tool-tax", "tool-zakat", "tool-amountwords",
              "tool-urducount", "tool-merit"}
WORKSPACES = {}
for _e in REGISTRY:
    _wid = _e["workspace"]
    if _wid in LITERAL_WS or _wid in WORKSPACES:
        continue
    WORKSPACES[_wid] = extract_workspace(_wid)

# Phase 3.3: calculator numeric inputs use a text keyboard with decimal
# inputmode (mobile keyboards show a decimal point; type=number spinners
# and locale quirks go away). Handlers already parseFloat the value.
for _wid in ("tool-percent", "tool-bmi", "tool-cgpa", "tool-emi", "tool-unit", "tool-discount", "tool-compound", "tool-mortgage", "tool-tip", "tool-timezone", "tool-datediff", "tool-tdee", "tool-scientific", "tool-fraction"):
    WORKSPACES[_wid] = WORKSPACES[_wid].replace('type="number"', 'type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"')
WORKSPACES["tool-emi"] = WORKSPACES["tool-emi"].replace(
    '<pre id="emiOutput" class="terminal">EMI result will appear here.</pre>',
    '<pre id="emiOutput" class="terminal">EMI result will appear here.</pre>\n<div id="emiBreakdown"></div>')

# v4 workspace overrides (new controls, honest labels)
def ws_replace(wid, new_html):
    WORKSPACES[wid] = new_html

ws_replace("tool-compress", '''<div class="workspace-tool" id="tool-compress">
<h2>Compress PDF</h2>
<input id="compressInput" type="file" accept="application/pdf">
<label>Level <select id="compressLevel"><option value="lossless">Lossless — shrink the file structure, zero quality loss</option><option value="balanced" selected>Balanced — shrink photos to 150 DPI, text stays selectable</option><option value="small">Small — shrink photos to 96 DPI, text stays selectable</option></select></label>
<label>Quality <input id="compressQuality" type="range" min="10" max="100" value="70"> <span id="compressQualityLabel">70%</span></label>
<p class="file-limit-note">Files up to 50 MB. Text always stays selectable — pages are never turned into images. Photos already at or below the target size are left alone.</p>
<button id="compressPdfBtn" type="button" class="btn-primary">Compress PDF</button>
<p class="status" id="compressPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-split", '''<div class="workspace-tool" id="tool-split">
<h2>Split PDF</h2>
<input id="splitInput" type="file" accept="application/pdf">
<label>Mode <select id="splitMode"><option value="range">Page ranges</option><option value="every">Extract every page (ZIP)</option><option value="bookmarks">Split by bookmarks (ZIP)</option><option value="everyn">Every N pages (ZIP)</option><option value="chunks">Split into equal parts (ZIP)</option><option value="size">Split by file size (ZIP)</option></select></label>
<label id="splitRowRanges">Page ranges <input id="splitRanges" type="text" placeholder="Example: 1-3, 5, 8-10"></label>
<label id="splitRowEveryN" style="display:none">Pages per part <input id="splitEveryN" type="number" min="1" value="5"></label>
<label id="splitRowChunks" style="display:none">Number of parts <input id="splitChunks" type="number" min="2" value="2"></label>
<label id="splitRowSize" style="display:none">Max size per part (MB) <input id="splitMaxMB" type="number" min="0.5" step="0.5" value="5"></label>
<p id="splitRowBookmarks" class="file-limit-note" style="display:none">Splits at each top-level bookmark, so each chapter becomes its own PDF, named after the bookmark.</p>
<p class="file-limit-note">Files up to 50 MB. Ranges are checked against the real page count.</p>
<button id="splitPdfBtn" type="button" class="btn-primary">Split PDF</button>
<p class="status" id="splitPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-merge", '''<div class="workspace-tool" id="tool-merge">
<h2>Merge PDF</h2>
<input id="mergeInput" type="file" accept="application/pdf" multiple>
<div id="mergeList" class="thumb-list" aria-label="Files to merge, drag to reorder"></div>
<label>Blank pages between files <input id="mergeBlanks" type="number" min="0" max="5" value="0"></label>
<p class="file-limit-note">Files up to 50 MB each. Drag the thumbnails to change the order. For each file you can pick which pages to take and rotate them. Bookmarks from your files are kept in the merged PDF when the files have them.</p>
<button id="mergePdfBtn" type="button" class="btn-primary" disabled>Merge PDFs</button>
<p class="status" id="mergePdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-organize", '''<div class="workspace-tool" id="tool-organize">
<h2>Organize PDF</h2>
<input id="organizeInput" type="file" accept="application/pdf">
<div id="organizeList" class="thumb-list" aria-label="Pages, drag to reorder"></div>
<label>Or type a page order <input id="organizeOrder" type="text" placeholder="Example: 3,1,2"></label>
<button id="organizeBtn" type="button" class="btn-primary">Reorder PDF</button>
<p class="status" id="organizeStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-protect", '''<div class="workspace-tool" id="tool-protect">
<h2>Protect PDF</h2>
<p>Real standard PDF password encryption (AES-256, qpdf). The file stays a normal .pdf and opens in Acrobat and Chrome with the password you set. Keep the password safe, it cannot be recovered.</p>
<input id="protectInput" type="file" accept="application/pdf">
<label>Password <input id="protectPassword" type="password" autocomplete="off" minlength="4"></label>
<label>Owner password (optional, leave blank to use the same password) <input id="protectOwnerPassword" type="password" autocomplete="off"></label>
<label>Printing <select id="protectPrint"><option value="full" selected>Allowed, full quality</option><option value="low">Allowed, low quality only</option><option value="none">Not allowed</option></select></label>
<label><input id="protectAllowCopy" type="checkbox"> Allow copying text and images</label>
<label><input id="protectAllowForms" type="checkbox"> Allow filling in forms</label>
<label><input id="protectAllowAnnotate" type="checkbox"> Allow adding comments</label>
<label><input id="protectAllowAssemble" type="checkbox"> Allow assembling pages (insert, delete, rotate)</label>
<label><input id="protectAllowModify" type="checkbox"> Allow any other changes</label>
<p class="file-limit-note">Files up to 50 MB. The password is used in your browser only and is never sent anywhere. Screen-reader access always stays on. By default only printing is allowed: copying, editing and forms are off until you tick them.</p>
<button id="protectPdfBtn" type="button" class="btn-primary">Protect PDF with Password</button>
<p class="status" id="protectPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-unlock", '''<div class="workspace-tool" id="tool-unlock">
<h2>Unlock PDF</h2>
<p>Removes the password from a standard password-protected PDF you own, keeping the original pages and layout. You must know the password. This tool does not guess or crack passwords.</p>
<input id="unlockInput" type="file" accept="application/pdf" multiple>
<label>PDF password <input id="unlockPassword" type="password" autocomplete="off"></label>
<button id="unlockCheckBtn" type="button" class="btn-secondary">Check Protection</button>
<pre id="unlockInfo" class="terminal">Protection details will appear here. Choose a file and press Check Protection to see whether it is locked, which password it needs and what is locked.</pre>
<p class="file-limit-note">Files up to 50 MB each. You can choose several files at once — the same password is tried for each, and the unlocked ones download as one ZIP.</p>
<button id="unlockPdfBtn" type="button" class="btn-primary">Unlock PDF</button>
<p class="status" id="unlockPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-numbers", '''<div class="workspace-tool" id="tool-numbers">
<h2>Add Page Numbers</h2>
<input id="numbersInput" type="file" accept="application/pdf">
<label>Position <select id="numbersPosition"><option value="bc" selected>Bottom centre</option><option value="bl">Bottom left</option><option value="br">Bottom right</option><option value="tc">Top centre</option><option value="tl">Top left</option><option value="tr">Top right</option></select></label>
<div class="field-row">
<label>Font <select id="numbersFont"><option value="helvetica" selected>Helvetica</option><option value="helvetica-bold">Helvetica Bold</option><option value="times">Times Roman</option><option value="times-bold">Times Roman Bold</option><option value="courier">Courier</option><option value="courier-bold">Courier Bold</option></select></label>
<label>Size <input id="numbersSize" type="number" min="8" max="36" value="11"></label>
<label>Colour <input id="numbersColor" type="color" value="#333333"></label>
</div>
<label>Number format <select id="numbersFormat"><option value="n" selected>Number only (1, 2, 3)</option><option value="page-n">Page 1, Page 2</option><option value="page-n-of-t">Page 1 of 12</option></select></label>
<div class="field-row">
<label>Start numbering at <input id="numbersStart" type="number" min="1" value="1"></label>
<label>Skip first pages <input id="numbersSkip" type="number" min="0" value="0"></label>
<label>First pages in roman numerals (0 = none) <input id="numbersRoman" type="number" min="0" value="0"></label>
</div>
<p class="file-limit-note">Files up to 50 MB. Numbers are stamped on top of the page, so they may sit over a footer that is already there.</p>
<button id="pageNumbersBtn" type="button" class="btn-primary">Add Page Numbers</button>
<p class="status" id="pageNumbersStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-watermark", '''<div class="workspace-tool" id="tool-watermark">
<h2>Add Watermark</h2>
<input id="watermarkInput" type="file" accept="application/pdf">
<label>Watermark type <select id="watermarkKind"><option value="text" selected>Text</option><option value="image">Image (logo)</option></select></label>
<label id="watermarkTextRow">Watermark text <input id="watermarkText" type="text" placeholder="Example: DRAFT" maxlength="60"></label>
<label id="watermarkImageRow" style="display:none">Logo image (PNG or JPG) <input id="watermarkImage" type="file" accept="image/png,image/jpeg"></label>
<label id="watermarkScaleRow" style="display:none">Logo size (% of page width) <input id="watermarkImageScale" type="number" min="10" max="100" value="50"></label>
<div class="field-row">
<label>Angle (degrees) <input id="watermarkAngle" type="number" min="-90" max="90" value="-45"></label>
<label>Size <input id="watermarkSize" type="number" min="12" max="200" value="48"></label>
<label>Colour <input id="watermarkColor" type="color" value="#808080"></label>
</div>
<label>Opacity <input id="watermarkOpacity" type="range" min="0.05" max="0.8" step="0.05" value="0.35"> <span id="watermarkOpacityLabel">35%</span></label>
<label><input id="watermarkTiled" type="checkbox"> Repeat the watermark across the page (text only)</label>
<label>Pages <select id="watermarkPages"><option value="all" selected>All pages</option><option value="odd">Odd pages only</option><option value="even">Even pages only</option><option value="range">Page range</option></select></label>
<label id="watermarkRangeRow" style="display:none">Page range <input id="watermarkPageRange" type="text" placeholder="Example: 1-3, 5"></label>
<p class="file-limit-note">Files up to 50 MB. A watermark is a visible mark only. It does not password-protect the file or stop someone from copying the text.</p>
<button id="watermarkBtn" type="button" class="btn-primary">Add Watermark</button>
<p class="status" id="watermarkStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-redact", '''<div class="workspace-tool" id="tool-redact">
<h2>Redact PDF</h2>
<p>True redaction. Where the text can be found in the file, it is removed from the text itself and covered with a black box, so the page keeps its text layer and the covered text is gone and cannot be selected or copied. Where that is not possible — for example text found only by OCR on a scan — that page is rebuilt as an image with the box burned in. Pages without a match are copied unchanged.</p>
<input id="redactInput" type="file" accept="application/pdf">
<label>Text to redact <input id="redactText" type="text"></label>
<button id="redactPdfBtn" type="button" class="btn-primary">Redact PDF</button>
<p class="status" id="redactPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pdfword", '''<div class="workspace-tool" id="tool-pdfword">
<h2>PDF to Word</h2>
<p>Headings become real Word heading styles, tables become real Word tables, and pictures from the PDF are placed in the document. Exact fonts and spacing are not preserved.</p>
<input id="pdfWordInput" type="file" accept="application/pdf">
<label><input id="pdfWordOcr" type="checkbox"> Use OCR if no text is found (for scanned PDFs)</label>
<button id="pdfWordBtn" type="button" class="btn-primary">Convert PDF to Word</button>
<p class="status" id="pdfWordStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pdfppt", '''<div class="workspace-tool" id="tool-pdfppt">
<h2>PDF to PPT</h2>
<p>Each PDF page becomes one widescreen slide. The largest line is the slide title, indented lines become bullet points, tables become real PowerPoint tables, and pictures are placed on the slide. Extra text that does not fit goes into the speaker notes.</p>
<input id="pdfPptInput" type="file" accept="application/pdf">
<button id="pdfPptBtn" type="button" class="btn-primary">Convert PDF to PPT</button>
<p class="status" id="pdfPptStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-imgcompress", '''<div class="workspace-tool" id="tool-imgcompress">
<h2>Image Compressor</h2>
<input id="imgCompressInput" type="file" accept="image/jpeg,image/png,image/webp,image/avif" multiple>
<label><input id="imgCompressExif" type="checkbox" checked> Fix rotation from photo data (EXIF) before compressing</label>
<p class="field-hint">Re-saving a photo never keeps its location data, whichever way the box is set.</p>
<label>Quality <input id="imgCompressQuality" type="range" min="10" max="100" value="80"> <span id="imgCompressQualityLabel">80%</span></label>
<label>Format <select id="imgCompressFormat"><option value="jpeg">JPEG (smallest for photos)</option><option value="png">PNG (keeps transparency)</option><option value="webp">WebP (small, good quality)</option><option value="avif">AVIF (smallest, Chrome and Edge only)</option></select></label>
<label>Target size in KB (optional) <input id="imgCompressTargetKB" type="number" min="10" placeholder="Example: 200"></label>
<button id="imgCompressBtn" type="button" class="btn-primary">Compress Images</button>
<div id="imgCompressOutput" class="image-output"></div>
<p class="status" id="imgCompressStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pngtojpg", '''<div class="workspace-tool" id="tool-pngtojpg">
<h2>PNG to JPG</h2>
<p>Turns a PNG image into a JPG file at the same size. Photos are turned the right way up from their photo data, and the see-through parts get the background colour you pick.</p>
<input id="pngToJpgInput" type="file" accept="image/png">
<label>Quality <input id="pngToJpgQuality" type="range" min="10" max="100" value="92"> <span id="pngToJpgQualityLabel">92%</span></label>
<label>Background for see-through parts <input id="pngToJpgBg" type="color" value="#ffffff"></label>
<button id="pngToJpgBtn" type="button" class="btn-primary">Convert PNG to JPG</button>
<p class="status" id="pngToJpgStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-jpgtopng", '''<div class="workspace-tool" id="tool-jpgtopng">
<h2>JPG to PNG</h2>
<p>Turns a JPG image into a PNG file at the same size. Photos are turned the right way up from their photo data. PNG-8 uses only 256 colours, so the file is much smaller, but a photo with smooth colour blends may show banding.</p>
<input id="jpgToPngInput" type="file" accept="image/jpeg">
<label><input id="jpgToPngPng8" type="checkbox"> Save as PNG-8 (256 colours, smaller file)</label>
<button id="jpgToPngBtn" type="button" class="btn-primary">Convert JPG to PNG</button>
<p class="status" id="jpgToPngStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-webptojpg", '''<div class="workspace-tool" id="tool-webptojpg">
<h2>WebP to JPG</h2>
<p>Turns a WebP image into a JPG file at the same size. Photos are turned the right way up from their photo data, and the see-through parts get the background colour you pick.</p>
<input id="webpToJpgInput" type="file" accept="image/webp">
<label>Quality <input id="webpToJpgQuality" type="range" min="10" max="100" value="92"> <span id="webpToJpgQualityLabel">92%</span></label>
<label>Background for see-through parts <input id="webpToJpgBg" type="color" value="#ffffff"></label>
<button id="webpToJpgBtn" type="button" class="btn-primary">Convert WebP to JPG</button>
<p class="status" id="webpToJpgStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-webptopng", '''<div class="workspace-tool" id="tool-webptopng">
<h2>WebP to PNG</h2>
<p>Turns a WebP image into a PNG file at the same size. Photos are turned the right way up from their photo data. PNG-8 uses only 256 colours, so the file is much smaller, but a photo with smooth colour blends may show banding.</p>
<input id="webpToPngInput" type="file" accept="image/webp">
<label><input id="webpToPngPng8" type="checkbox"> Save as PNG-8 (256 colours, smaller file)</label>
<button id="webpToPngBtn" type="button" class="btn-primary">Convert WebP to PNG</button>
<p class="status" id="webpToPngStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-jpgtowebp", '''<div class="workspace-tool" id="tool-jpgtowebp">
<h2>JPG to WebP</h2>
<p>Turns a JPG image into a smaller WebP file at the same size. Photos are turned the right way up from their photo data. Browsers cannot save true lossless WebP, so Best quality saves at the highest lossy quality instead.</p>
<input id="jpgToWebpInput" type="file" accept="image/jpeg">
<label>Quality <input id="jpgToWebpQuality" type="range" min="10" max="100" value="92"> <span id="jpgToWebpQualityLabel">92%</span></label>
<label><input id="jpgToWebpLossless" type="checkbox"> Best quality (lossless is not possible in the browser)</label>
<label>Target size in KB (optional) <input id="jpgToWebpTargetKB" type="number" min="10" placeholder="Example: 200"></label>
<button id="jpgToWebpBtn" type="button" class="btn-primary">Convert JPG to WebP</button>
<p class="status" id="jpgToWebpStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-passport", '''<div class="workspace-tool" id="tool-passport">
<h2>Passport Photo Maker</h2>
<p>Cuts your photo to the exact passport size for your country. The guide oval shows where your head should sit; it is a preview aid and is never saved into the photo.</p>
<input id="passportInput" type="file" accept="image/jpeg,image/png,image/webp">
<label>Country
<select id="passportCountry">
<option value="pk">Pakistan — 35 × 45 mm (413 × 531 px)</option>
<option value="nadra">Pakistan NADRA CNIC / NICOP — 35 × 45 mm, 60 KB or less</option>
<option value="dl">Pakistan driving licence (DLIMS) — 35 × 45 mm</option>
<option value="in">India — 2 × 2 in (600 × 600 px)</option>
<option value="us">USA — 2 × 2 in (600 × 600 px)</option>
<option value="uk">United Kingdom — 35 × 45 mm (413 × 531 px)</option>
<option value="eu">Europe / Schengen — 35 × 45 mm (413 × 531 px)</option>
<option value="ae">UAE — 35 × 45 mm (413 × 531 px)</option>
<option value="ca">Canada — 50 × 70 mm (591 × 827 px)</option>
</select>
</label>
<label><input id="passportGuide" type="checkbox" checked> Show the framing guide (head oval and shoulder line) on the preview</label>
<canvas id="passportPreview" style="max-width:100%;height:auto" aria-label="Passport photo preview with framing guide"></canvas>
<p class="status" id="passportSizeNote">Selected size: 35 × 45 mm (413 × 531 px).</p>
<button id="passportBtn" type="button" class="btn-primary">Make Passport Photo</button>
<label>Print sheet <select id="passportSheetCount"><option value="4">4 photos on a 4 × 6 in sheet</option><option value="6" selected>6 photos on a 4 × 6 in sheet</option><option value="8">8 photos on a 6 × 8 in sheet</option></select></label>
<p class="field-hint">8 photos do not fit on a 4 × 6 in sheet at exact size, so they go on a 6 × 8 in sheet instead.</p>
<button id="passportSheetBtn" type="button" class="btn-secondary">Download Print Sheet</button>
<p class="status" id="passportStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-palette", '''<div class="workspace-tool" id="tool-palette">
<h2>Color Palette</h2>
<p>Build a palette from one base colour, check its contrast against white and black, or read the main colours out of a photo.</p>
<label>Base color <input id="paletteBase" type="color" value="#4f46e5"></label>
<label>Type a colour (optional) <input id="paletteText" type="text" placeholder="Hex, rgb(), hsl() or a colour name, for example teal"></label>
<label>Harmony <select id="paletteHarmony"><option value="all" selected>All harmonies</option><option value="complementary">Complementary</option><option value="analogous">Analogous</option><option value="triadic">Triadic</option><option value="tetradic">Tetradic</option><option value="split">Split-complementary</option><option value="monochromatic">Monochromatic</option></select></label>
<button id="paletteBtn" type="button" class="btn-primary">Generate Palette</button>
<label>Or read colours from a photo <input id="paletteImageInput" type="file" accept="image/jpeg,image/png,image/webp"></label>
<div id="paletteOutput" class="palette-output"></div>
<p id="paletteContrast" aria-live="polite"></p>
<div class="field-row">
<button id="paletteExportCssBtn" type="button" class="btn-secondary">Download CSS Variables</button>
<button id="paletteExportTailwindBtn" type="button" class="btn-secondary">Download Tailwind Config</button>
<button id="paletteExportPngBtn" type="button" class="btn-secondary">Download Palette Image</button>
</div>
<p class="status" id="paletteStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-qr", '''<div class="workspace-tool" id="tool-qr">
<h2>QR Code Generator</h2>
<p>Make a QR code for a link, a Wi-Fi network, a contact, an email, a text message, a phone number, a place or a payment link. The code is made in your browser and never uploaded.</p>
<label>QR code type <select id="qrType"><option value="url" selected>Link or text</option><option value="wifi">Wi-Fi network</option><option value="vcard">Contact (vCard)</option><option value="email">Email</option><option value="sms">Text message (SMS)</option><option value="phone">Phone number</option><option value="location">Location</option><option value="payment">Payment link or detail</option></select></label>
<label id="qrTextRow">Link or text <input id="qrText" type="text" placeholder="https://example.com"></label>
<div id="qrFields"></div>
<div class="field-row">
<label>Size <select id="qrSize"><option value="220">220 px</option><option value="320" selected>320 px</option><option value="480">480 px</option><option value="640">640 px</option></select></label>
<label>Error correction <select id="qrEc"><option value="L">L — most data</option><option value="M" selected>M — balanced</option><option value="Q">Q — tougher</option><option value="H">H — toughest</option></select></label>
</div>
<div class="field-row">
<label>Dark colour <input id="qrDark" type="color" value="#000000"></label>
<label>Light colour <input id="qrLight" type="color" value="#ffffff"></label>
</div>
<label>Centre logo (optional) <input id="qrLogoInput" type="file" accept="image/jpeg,image/png,image/webp"></label>
<p class="field-hint">A logo in the middle can make the code harder to scan. Use a higher error-correction level with a logo, and test the code with Scan test before you print it.</p>
<button id="qrBtn" type="button" class="btn-primary">Generate QR Code</button>
<div id="qrContainer" aria-label="Generated QR code"></div>
<div class="field-row">
<button id="qrDownloadBtn" type="button" class="btn-secondary">Download QR PNG</button>
<button id="qrDownloadSvgBtn" type="button" class="btn-secondary">Download QR SVG</button>
<button id="qrScanBtn" type="button" class="btn-secondary">Scan Test</button>
</div>
<p class="status" id="qrStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-password", '''<div class="workspace-tool" id="tool-password">
<h2>Password Generator</h2>
<p>Make a strong password in your browser. Nothing is uploaded, and the strength meter runs on your device.</p>
<label>Mode <select id="pwdMode"><option value="random" selected>Random password</option><option value="passphrase">Passphrase (words)</option><option value="pronounceable">Pronounceable</option><option value="pin">PIN (digits only)</option></select></label>
<div id="pwdLengthRow"><label>Length <input id="pwdLength" type="range" min="8" max="64" value="16"> <span id="pwdLengthLabel">16</span></label></div>
<div id="pwdCharsetsRow" class="field-row">
<label><input id="pwdUpper" type="checkbox" checked> Uppercase</label>
<label><input id="pwdLower" type="checkbox" checked> Lowercase</label>
<label><input id="pwdNumbers" type="checkbox" checked> Numbers</label>
<label><input id="pwdSymbols" type="checkbox" checked> Symbols</label>
<label><input id="pwdExcludeAmbiguous" type="checkbox"> Exclude ambiguous (0, O, 1, l, I)</label>
</div>
<div id="pwdPassphraseRow" style="display:none">
<div class="field-row">
<label>Words <select id="pwdWordCount"><option value="4">4 words</option><option value="5">5 words</option><option value="6" selected>6 words</option><option value="7">7 words</option><option value="8">8 words</option></select></label>
<label>Separator <select id="pwdSeparator"><option value="-" selected>Hyphen (-)</option><option value=" ">Space</option><option value="_">Underscore (_)</option><option value=".">Dot (.)</option><option value="none">No separator</option></select></label>
</div>
<label><input id="pwdAddDigit" type="checkbox"> Add a 2-digit number at the end</label>
<p class="field-hint">Words come from a 1,296-word sample of the EFF large wordlist (Creative Commons Attribution licence). 6 words is about 62 bits of entropy.</p>
</div>
<div id="pwdPinRow" style="display:none">
<label>PIN digits <select id="pwdPinDigits"><option value="4">4 digits</option><option value="6" selected>6 digits</option><option value="8">8 digits</option></select></label>
<p class="field-hint">A PIN is only for places that ask for digits, like a phone lock. Never reuse it as a website password.</p>
</div>
<button id="pwdBtn" type="button" class="btn-primary">Generate Password</button>
<pre id="pwdOutput" class="terminal">Your password will appear here.</pre>
<p id="pwdStrength" aria-live="polite"></p>
<button id="pwdCopyBtn" type="button" class="btn-secondary">Copy Password</button>
<p class="status" id="pwdStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-ocr", '''<div class="workspace-tool" id="tool-ocr">
<h2>Image to Text</h2>
<input id="ocrInput" type="file" accept="image/jpeg,image/png,image/webp">
<label>Language <select id="ocrLang"><option value="auto">Auto-detect</option><option value="eng">English</option><option value="urd">Urdu</option><option value="ara">Arabic</option><option value="hin">Hindi</option><option value="eng+urd">English + Urdu</option></select></label>
<button id="ocrBtn" type="button" class="btn-primary">Read Text from Image</button>
<div class="progress" aria-hidden="true"><span id="ocrProgress"></span></div>
<pre id="ocrOutput" class="terminal">Recognized text will appear here.</pre>
<div id="ocrWords" class="ocr-words" aria-live="polite"></div>
<button id="ocrCopyBtn" type="button" class="btn-secondary">Copy Text</button>
<button id="ocrCopyLinesBtn" type="button" class="btn-secondary">Copy with Line Breaks</button>
<p class="status" id="ocrStatus" aria-live="polite"></p>
<h3>Clean this text with AI</h3>
<p>After the text is read above, AI can fix clear reading mistakes, restore paragraphs and add a short summary. Only the read text is sent, never your image.</p>
<button id="ocrAiBtn" type="button" class="btn-secondary">Clean Text with AI</button>
<p class="file-limit-note">AI mode sends the text read above to AI to clean it, so do not use it on private or secret text. It runs on a free limit that can run out. Reading the image above works fully in your browser and uploads nothing.</p>
<p class="status" id="ocrAiStatus" aria-live="polite"></p>
<pre id="ocrAiOutput" class="output-box"></pre>
<button id="ocrAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-wordpdf", '''<div class="workspace-tool" id="tool-wordpdf">
<h2>Word to PDF</h2>
<p>Headings, lists, tables, bold and italic text are kept, and pictures from the document are placed in the PDF. You can add a header, a footer, page numbers and a table of contents. Exact Word fonts and page layout are not preserved.</p>
<input id="wordPdfInput" type="file" accept=".docx">
<label>Header text (optional) <input id="wordPdfHeader" type="text" placeholder="Header shown on every page"></label>
<label>Footer text (optional) <input id="wordPdfFooter" type="text" placeholder="Footer shown on every page"></label>
<label><input id="wordPdfPageNums" type="checkbox" checked> Add page numbers</label>
<label><input id="wordPdfToc" type="checkbox"> Add a table of contents from the headings</label>
<button id="wordPdfBtn" type="button" class="btn-primary">Convert Word to PDF</button>
<p class="status" id="wordPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pptpdf", '''<div class="workspace-tool" id="tool-pptpdf">
<h2>PPT to PDF</h2>
<p>Each slide becomes one PDF page, with the text boxes kept at their slide positions, sizes and colours, and pictures placed where they are on the slide. Slide designs, charts, animations and transitions are not preserved.</p>
<input id="pptPdfInput" type="file" accept=".pptx">
<button id="pptPdfBtn" type="button" class="btn-primary">Convert PPT to PDF</button>
<p class="status" id="pptPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-excelpdf", '''<div class="workspace-tool" id="tool-excelpdf">
<h2>Excel to PDF</h2>
<p>Every sheet becomes pages in the PDF, with a real table grid, column widths, cell colours, bold text and number formats kept. Choose the page orientation, fit wide tables to the page, and add a bar or line chart from the first numeric column.</p>
<input id="excelPdfInput" type="file" accept=".xlsx,.xls">
<label>Orientation <select id="excelOrientation"><option value="portrait" selected>Portrait</option><option value="landscape">Landscape</option></select></label>
<label><input id="excelFitPage" type="checkbox" checked> Fit wide tables to the page width</label>
<label>Chart from the first numeric column <select id="excelChart"><option value="none" selected>No chart</option><option value="bar">Bar chart</option><option value="line">Line chart</option></select></label>
<button id="excelPdfBtn" type="button" class="btn-primary">Convert Excel to PDF</button>
<p class="status" id="excelPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-txthtml", '''<div class="workspace-tool" id="tool-txthtml">
<h2>TXT / HTML to PDF</h2>
<p>Type plain text, or write Markdown with headings, bold, lists and tables. You can add a header, a footer and page numbers to every page.</p>
<label class="sr-only" for="txtHtmlInput">Text for your PDF</label>
<textarea id="txtHtmlInput" rows="4" placeholder="Paste text or write Markdown here…"></textarea>
<label>Mode <select id="txtHtmlMode"><option value="text" selected>Plain text</option><option value="markdown">Markdown — headings, bold, lists, tables</option></select></label>
<label>Header text (optional) <input id="txtHtmlHeader" type="text" placeholder="Header shown on every page"></label>
<label>Footer text (optional) <input id="txtHtmlFooter" type="text" placeholder="Footer shown on every page"></label>
<label><input id="txtHtmlPageNums" type="checkbox" checked> Add page numbers</label>
<button id="txtHtmlPdfBtn" type="button" class="btn-primary">Convert Text to PDF</button>
<p class="status" id="txtHtmlPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-invoice", '''<div class="workspace-tool" id="tool-invoice">
<h2>Invoice Generator</h2>
<label>Template <select id="invoiceTemplate"><option value="1">Template 1 — plain and simple</option><option value="2">Template 2 — coloured header with notes</option></select></label>
<div class="field-row">
<label>Business name <input id="invoiceBusiness" type="text" placeholder="Your business name"></label>
<label>Client name <input id="invoiceClient" type="text" placeholder="Client name"></label>
</div>
<div class="field-row">
<label>Invoice number <input id="invoiceNumber" type="text" placeholder="Leave empty for an auto number"></label>
<label>PO number <input id="invoicePo" type="text" placeholder="Client PO number (optional)"></label>
</div>
<div class="field-row">
<label>Invoice date <input id="invoiceDate" type="date"></label>
<label>Due date <input id="invoiceDue" type="date"></label>
</div>
<label>Logo (PNG or JPG, optional) <input id="invoiceLogo" type="file" accept="image/png,image/jpeg"></label>
<label>Items (one per line: Item name, quantity, price, discount % optional, tax % optional)</label>
<textarea id="invoiceItems" rows="4" placeholder="Design work, 2, 5000"></textarea>
<label>Tax (%) <input id="invoiceTax" type="number" min="0" value="0"></label>
<label>Bank details (optional) <input id="invoiceBank" type="text" placeholder="Bank name, account number"></label>
<label>NTN / GST number (optional) <input id="invoiceNtn" type="text" placeholder="NTN or GST number"></label>
<label>Notes (Template 2 only) <input id="invoiceNotes" type="text" placeholder="Payment details, thank you note"></label>
<div class="field-row">
<button id="invoiceCalcBtn" type="button" class="btn-secondary">Calculate Summary</button>
<button id="invoicePdfBtn" type="button" class="btn-primary">Download Invoice PDF</button>
</div>
<div class="field-row">
<button id="invoiceXlsxBtn" type="button" class="btn-secondary">Download Excel</button>
<button id="invoiceCsvBtn" type="button" class="btn-secondary">Download CSV</button>
<button id="invoiceSaveBtn" type="button" class="btn-secondary">Save JSON</button>
<label>Load JSON <input id="invoiceLoadFile" type="file" accept="application/json,.json"></label>
</div>
<pre id="invoiceSummary" class="terminal">Invoice summary will appear here.</pre>
<p class="status" id="invoiceStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-resume", '''<div class="workspace-tool" id="tool-resume">
<h2>Resume Builder</h2>
<label>Template <select id="resumeTemplate"><option value="1">Template 1 — classic single column</option><option value="2">Template 2 — coloured header, skills as bullets</option><option value="3">Template 3 — minimal, thin rule</option></select></label>
<div class="field-row">
<label>Accent colour <input id="resumeAccent" type="color" value="#4f46e5"></label>
<label><input id="resumeTwoPage" type="checkbox"> Allow a second page</label>
</div>
<div class="field-row">
<label>Full name <input id="resumeName" type="text" placeholder="Full name"></label>
<label>Job title <input id="resumeTitle" type="text" placeholder="Job title"></label>
</div>
<div class="field-row">
<label>Email <input id="resumeEmail" type="email" placeholder="Email"></label>
<label>Phone <input id="resumePhone" type="text" placeholder="Phone"></label>
</div>
<label>Skills (comma-separated) <input id="resumeSkills" type="text" placeholder="Excel, Power BI, Reporting"></label>
<label>Experience</label>
<textarea id="resumeExperience" rows="5" placeholder="Write your experience here…"></textarea>
<h3>Write my summary with AI</h3>
<p>Fill in your job title, skills and experience above, then let AI turn them into a professional summary and strong experience bullet points.</p>
<button id="resumeAiBtn" type="button" class="btn-secondary">Write My Summary with AI</button>
<p class="file-limit-note">AI mode sends your job title, skills and experience text to Google Gemini to write the summary, so do not paste private or secret details. Your name, email and phone are not sent. It runs on a free daily limit that can run out. Everything else on this page works fully in your browser and uploads nothing.</p>
<p class="status" id="resumeAiStatus" aria-live="polite"></p>
<pre id="resumeAiOutput" class="output-box"></pre>
<button id="resumeAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
<button id="resumeAiUseBtn" type="button" class="btn-secondary" style="display:none">Use in Experience Box</button>
<label>Education (one per line: Degree, school, year)</label>
<textarea id="resumeEducation" rows="3" placeholder="BSc Computer Science, GC University Faisalabad, 2024"></textarea>
<div id="resumePreview"></div>
<div class="field-row">
<button id="resumeBtn" type="button" class="btn-primary">Download Resume PDF</button>
<button id="resumeDocxBtn" type="button" class="btn-secondary">Download Word (.docx)</button>
</div>
<label>Job description (paste it to check keyword match)</label>
<textarea id="resumeJobDesc" rows="4" placeholder="Paste the job description here…"></textarea>
<button id="resumeAtsBtn" type="button" class="btn-secondary">Check Keyword Match</button>
<div id="resumeAtsOut"></div>
<div class="field-row">
<button id="resumeSaveBtn" type="button" class="btn-secondary">Save JSON</button>
<label>Load JSON <input id="resumeLoadFile" type="file" accept="application/json,.json"></label>
</div>
<p class="status" id="resumeStatus" aria-live="polite"></p>
</div>''')

# Advanced Batch 6 workspaces
ws_replace("tool-create", '''<div class="workspace-tool" id="tool-create">
<h2>Create PDF</h2>
<p>Type plain text, or write Markdown with headings, bold, lists and tables. Markdown tables are drawn with jspdf-autotable in your browser.</p>
<label class="sr-only" for="createText">Text for your PDF</label>
<textarea id="createText" rows="8" placeholder="Type the text for your PDF here, or write Markdown…"></textarea>
<label>Mode <select id="createMode"><option value="plain" selected>Plain text</option><option value="markdown">Markdown — headings, bold, lists, tables</option></select></label>
<label>Font <select id="createFont"><option value="helvetica" selected>Helvetica</option><option value="times">Times</option><option value="courier">Courier</option></select></label>
<label>Font size <select id="createFontSize"><option value="10">10 pt</option><option value="11">11 pt</option><option value="12" selected>12 pt</option><option value="14">14 pt</option><option value="16">16 pt</option></select></label>
<label>Page size <select id="createPageSize"><option value="a4" selected>A4</option><option value="letter">Letter</option></select></label>
<label>Margin (mm) <input id="createMargin" type="number" min="5" max="40" value="15"></label>
<label>Images to add at the end (optional) <input id="createImageInput" type="file" accept="image/jpeg,image/png,image/webp" multiple></label>
<button id="createPdfBtn" type="button" class="btn-primary">Create &amp; Download PDF</button>
<p class="status" id="createPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-images", '''<div class="workspace-tool" id="tool-images">
<h2>Images to PDF</h2>
<p>Turns JPG, PNG or WebP images into one PDF. Phone photos are rotated upright from their EXIF data when that option is on.</p>
<input id="imagesInput" type="file" accept="image/jpeg,image/png,image/webp" multiple>
<label>Images per page <select id="imagesLayout"><option value="1" selected>1 — one image per page</option><option value="2">2 — two side by side</option><option value="4">4 — two by two grid</option></select></label>
<label>Page size <select id="imagesPageSize"><option value="a4" selected>A4</option><option value="letter">Letter</option></select></label>
<label>Margin (mm) <input id="imagesMargin" type="number" min="0" max="30" value="10"></label>
<label>Fit <select id="imagesFit"><option value="fit" selected>Fit — whole image, no cropping</option><option value="fill">Fill — crop to fill the whole cell</option></select></label>
<label><input id="imagesRotate" type="checkbox" checked> Auto-rotate photos from EXIF data</label>
<label>Photo metadata (EXIF) <select id="imagesMeta"><option value="strip" selected>Remove it (images are re-encoded)</option><option value="keep">Keep the original file (no rotation fix)</option></select></label>
<label>JPEG quality <input id="imagesQuality" type="range" min="50" max="100" value="92"> <span id="imagesQualityLabel">92%</span></label>
<label>Print DPI <select id="imagesDpi"><option value="72">72 — screen</option><option value="150" selected>150 — good print</option><option value="300">300 — high-quality print</option></select></label>
<button id="imagesPdfBtn" type="button" class="btn-primary">Convert Images to PDF</button>
<p class="status" id="imagesPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pdfimages", '''<div class="workspace-tool" id="tool-pdfimages">
<h2>PDF to Images</h2>
<p>Renders each page as an image. Higher DPI means sharper images and bigger files.</p>
<input id="pdfImagesInput" type="file" accept="application/pdf">
<label>Resolution <select id="pdfImagesDpi"><option value="72">72 DPI — quick preview</option><option value="96">96 DPI</option><option value="150" selected>150 DPI — good quality</option><option value="200">200 DPI</option><option value="300">300 DPI — print quality</option></select></label>
<label>Output format <select id="pdfImagesFormat"><option value="png" selected>PNG</option><option value="jpg">JPEG</option><option value="webp">WebP</option></select></label>
<label>Pages <input id="pdfImagesPages" type="text" placeholder="all, or for example 1-3, 5" value="all"></label>
<label><input id="pdfImagesGray" type="checkbox"> Grayscale</label>
<label><input id="pdfImagesTransparent" type="checkbox"> Transparent background (PNG only, where the page has none)</label>
<button id="pdfImagesBtn" type="button" class="btn-primary">Convert Pages to Images</button>
<div id="pdfImagesOutput" class="image-output"></div>
<p class="status" id="pdfImagesStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-forms", '''<div class="workspace-tool" id="tool-forms">
<h2>PDF Forms</h2>
<p>Build your own fillable PDF form, or fill in the fields of a PDF form you already have. Everything runs in your browser.</p>
<h2>Build a form</h2>
<label>Form title <input id="formsTitle" type="text" value="Application Form"></label>
<label>Field type <select id="formsFieldType"><option value="text" selected>Text</option><option value="checkbox">Checkbox</option><option value="radio">Radio (one choice)</option><option value="dropdown">Dropdown</option><option value="date">Date</option></select></label>
<label>Field label <input id="formsFieldLabel" type="text" placeholder="For example: Full name"></label>
<div id="formsFieldOptionsRow" style="display:none"><label>Options (comma-separated) <input id="formsFieldOptions" type="text" placeholder="Yes, No, Maybe"></label></div>
<label>Check <select id="formsFieldValidation"><option value="none" selected>No check</option><option value="required">Required</option><option value="email">Must be an email</option><option value="number">Must be a number</option></select></label>
<div id="formsFieldMinMaxRow" style="display:none"><label>Minimum <input id="formsFieldMin" type="number"></label><label>Maximum <input id="formsFieldMax" type="number"></label></div>
<button id="formsAddFieldBtn" type="button" class="btn-secondary">Add Field</button>
<div id="formsFieldList" aria-live="polite"></div>
<button id="formsPdfBtn" type="button" class="btn-primary">Create Fillable PDF</button>
<p class="status" id="formsPdfStatus" aria-live="polite"></p>
<h2>Fill an existing form</h2>
<p>Choose a fillable PDF, list its fields, fill them in and download the filled copy. Required, email and number checks are applied in this tool before saving; email and number rules are also written next to the field in forms you build here.</p>
<input id="formsFillInput" type="file" accept="application/pdf">
<button id="formsListBtn" type="button" class="btn-secondary">List Fields</button>
<div id="formsFillList" aria-live="polite"></div>
<button id="formsFillBtn" type="button" class="btn-primary">Download Filled PDF</button>
<p class="status" id="formsFillStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-summary", '''<div class="workspace-tool" id="tool-summary">
<h2>Text Summarizer</h2>
<p>Paste text and get a short AI summary, or summarize a PDF in your browser with the offline mode below.</p>
<h3>Summarize pasted text with AI</h3>
<label>Text to summarize <textarea id="summaryAiText" rows="8" placeholder="Paste your text here"></textarea></label>
<p class="file-limit-note" id="summaryAiCount">0 / 3,000 characters</p>
<label>Summary length <select id="summaryAiLength"><option value="short">Short, 2 to 3 sentences</option><option value="medium" selected>Medium</option><option value="points">Bullet points</option></select></label>
<button id="summaryAiBtn" type="button" class="btn-primary">Summarize with AI</button>
<button id="summaryAiClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your pasted text to Google Gemini to write the summary, so do not paste private or secret text. The PDF mode below works fully in your browser and uploads nothing.</p>
<p class="status" id="summaryAiStatus" aria-live="polite"></p>
<pre id="summaryAiOutput" class="output-box"></pre>
<button id="summaryAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Summary</button>
<h3>Summarize a PDF in your browser (offline)</h3>
<p>No AI server is used in this mode. It picks the most important sentences from the extracted text with TF-IDF scoring, in your browser. It selects sentences, it does not rewrite them.</p>
<input id="summaryInput" type="file" accept="application/pdf">
<label>Sentences <input id="summaryCount" type="range" min="1" max="10" value="5"> <span id="summaryCountLabel">5</span></label>
<label>Style <select id="summaryMode"><option value="points" selected>Key points — bullet list</option><option value="paragraph">Paragraph — sentences in order</option></select></label>
<button id="summaryPdfBtn" type="button" class="btn-primary">Summarize PDF</button>
<p class="status" id="summaryPdfStatus" aria-live="polite"></p>
<pre id="summaryPdfOutput" class="output-box"></pre>
<button id="summaryDownloadBtn" type="button" class="btn-secondary" style="display:none">Download Summary (.txt)</button>
</div>''')

ws_replace("tool-translate", '''<div class="workspace-tool" id="tool-translate">
<h2>English to Urdu Translator</h2>
<p>Translate pasted text between English and Urdu with AI, or check common document words in a PDF with the offline glossary below.</p>
<h3>Translate pasted text with AI</h3>
<label>Text to translate <textarea id="translateAiText" rows="6" dir="auto" placeholder="Type or paste your text here"></textarea></label>
<p class="file-limit-note" id="translateAiCount">0 / 2,000 characters</p>
<label>Direction <select id="translateAiDir"><option value="en-ur" selected>English to Urdu</option><option value="ur-en">Urdu to English</option></select></label>
<button id="translateAiSwapBtn" type="button" class="btn-secondary">Swap direction</button>
<button id="translateAiBtn" type="button" class="btn-primary">Translate with AI</button>
<button id="translateAiClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your pasted text to Google Gemini to translate it, so do not paste private or secret text. The PDF glossary mode below works fully in your browser and uploads nothing.</p>
<p class="status" id="translateAiStatus" aria-live="polite"></p>
<pre id="translateAiOutput" class="output-box" dir="auto"></pre>
<button id="translateAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Translation</button>
<h3>Check document words in a PDF (offline)</h3>
<p>Matches common document words (invoice, total, date, payment and similar) against a fixed glossary of 77 English–Urdu terms, in your browser. This is glossary matching only, not full translation: sentences and words outside the list are left as they are, and no text is sent to a translation service.</p>
<input id="translateInput" type="file" accept="application/pdf">
<label>Direction <select id="translateDir"><option value="en-ur" selected>English to Urdu</option><option value="ur-en">Urdu to English</option></select></label>
<button id="translatePdfBtn" type="button" class="btn-primary">Find Glossary Terms</button>
<div id="translateOutput" aria-live="polite"></div>
<p class="status" id="translatePdfStatus" aria-live="polite"></p>
<button id="translateDownloadBtn" type="button" class="btn-secondary" style="display:none">Download Extracted Text (.txt)</button>
</div>''')

ws_replace("tool-paraphrase", '''<div class="workspace-tool" id="tool-paraphrase">
<h2>Paraphrasing Tool</h2>
<p>Paste text and rewrite it in fresh words with AI, or use the basic offline rephrase in your browser.</p>
<h3>Paraphrase pasted text with AI</h3>
<label>Text to paraphrase <textarea id="paraphraseText" rows="8" placeholder="Paste your text here"></textarea></label>
<p class="file-limit-note" id="paraphraseCount">0 / 2,000 characters</p>
<label>Mode <select id="paraphraseMode"><option value="standard" selected>Standard, clear and neutral</option><option value="fluent">Fluent, smooth and natural</option><option value="formal">Formal, office and academic</option><option value="simple">Simple, easy words</option><option value="creative">Creative, fresh wording</option></select></label>
<button id="paraphraseAiBtn" type="button" class="btn-primary">Paraphrase with AI</button>
<button id="paraphraseOfflineBtn" type="button" class="btn-secondary">Basic offline rephrase</button>
<button id="paraphraseClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your pasted text to Google Gemini to rewrite it, so do not paste private or secret text. The basic offline rephrase works fully in your browser and uploads nothing, but it only swaps common words for synonyms.</p>
<p class="status" id="paraphraseStatus" aria-live="polite"></p>
<pre id="paraphraseOutput" class="output-box"></pre>
<button id="paraphraseCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-grammar", '''<div class="workspace-tool" id="tool-grammar">
<h2>Grammar Checker</h2>
<p>Paste text and fix grammar, spelling and punctuation with AI, or run a basic offline check in your browser.</p>
<h3>Check pasted text with AI</h3>
<label>Text to check <textarea id="grammarText" rows="8" placeholder="Paste your text here"></textarea></label>
<p class="file-limit-note" id="grammarCount">0 / 2,000 characters</p>
<button id="grammarAiBtn" type="button" class="btn-primary">Check Grammar with AI</button>
<button id="grammarOfflineBtn" type="button" class="btn-secondary">Basic offline check</button>
<button id="grammarClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your pasted text to Google Gemini to check it, so do not paste private or secret text. It runs on a free daily limit that can run out. The basic offline check works fully in your browser and uploads nothing, but it only finds simple spacing, capital and repeated word issues.</p>
<p class="status" id="grammarStatus" aria-live="polite"></p>
<pre id="grammarOutput" class="output-box"></pre>
<button id="grammarCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-cover-letter", '''<div class="workspace-tool" id="tool-cover-letter">
<h2>Cover Letter Generator</h2>
<p>Write a cover letter for a job application with AI, or fill a basic offline template letter in your browser.</p>
<h3>Write your cover letter with AI</h3>
<div class="field-row">
<label>Your name <input id="coverName" type="text" placeholder="Your name"></label>
<label>Job title <input id="coverTitle" type="text" placeholder="Data Analyst"></label>
</div>
<label>Company name <input id="coverCompany" type="text" placeholder="Company name"></label>
<label>Your experience and key points <textarea id="coverPoints" rows="6" placeholder="Two years of daily sales reports in Excel. Tracked branch stock for 40 branches."></textarea></label>
<button id="coverAiBtn" type="button" class="btn-primary">Write Cover Letter with AI</button>
<button id="coverOfflineBtn" type="button" class="btn-secondary">Basic offline letter</button>
<button id="coverClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your name, job title, company name and experience points to Google Gemini to write the letter, so do not paste private or secret details. It runs on a free daily limit that can run out. The basic offline letter works fully in your browser and uploads nothing, but it only fills a simple template.</p>
<p class="status" id="coverStatus" aria-live="polite"></p>
<pre id="coverOutput" class="output-box"></pre>
<button id="coverCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')


ws_replace("tool-lorem", '''<div class="workspace-tool" id="tool-lorem">
<h2>Lorem Ipsum Generator</h2>
<div class="field-row">
<label>Unit <select id="loremUnit"><option value="paragraphs" selected>Paragraphs</option><option value="sentences">Sentences</option><option value="words">Words</option></select></label>
<label>Count <select id="loremCount"><option value="1">1</option><option value="2">2</option><option value="3" selected>3</option><option value="4">4</option><option value="5">5</option><option value="6">6</option><option value="7">7</option><option value="8">8</option><option value="9">9</option><option value="10">10</option></select></label>
</div>
<div class="field-row">
<label><input id="loremShuffle" type="checkbox"> Shuffle the sentences</label>
<label><input id="loremClassic" type="checkbox" checked> Start with the classic first sentence</label>
</div>
<div class="field-row">
<label>Random seed (optional) <input id="loremSeed" type="text" inputmode="decimal" placeholder="Same seed, same order" autocomplete="off"></label>
<label>Output format <select id="loremFormat"><option value="plain" selected>Plain text</option><option value="html">HTML paragraphs</option></select></label>
</div>
<div class="field-row">
<label>Word target (optional) <input id="loremTargetWords" type="text" inputmode="decimal" placeholder="Example: 100" autocomplete="off"></label>
</div>
<button id="loremBtn" type="button" class="btn-primary">Generate Lorem Ipsum</button>
<pre id="loremOutput" class="terminal">Placeholder text will appear here.</pre>
<button id="loremCopyBtn" type="button" class="btn-secondary">Copy Text</button>
<p class="status" id="loremStatus"></p>
<h3>Dummy text on a topic with AI</h3>
<p>Type a topic, such as a restaurant or a school, and AI writes dummy placeholder text about it. It is dummy text only, not real information. Leave the topic empty and the offline lorem ipsum above is used instead.</p>
<label>Topic <input id="loremAiTopic" type="text" placeholder="Example: restaurant menu page" autocomplete="off"></label>
<p class="file-limit-note" id="loremAiCount">0 / 200 characters</p>
<button id="loremAiBtn" type="button" class="btn-secondary">Write Dummy Text with AI</button>
<p class="file-limit-note">AI mode sends your topic to AI to write the dummy text, so do not paste private or secret details. It runs on a free limit that can run out. The offline generator above works fully in your browser and uploads nothing.</p>
<p class="status" id="loremAiStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-markdown", '''<div class="workspace-tool" id="tool-markdown">
<h2>Markdown Previewer</h2>
<textarea id="mdInput" rows="8" placeholder="Type or paste Markdown here…"></textarea>
<div id="mdOutput" class="md-preview" aria-live="polite"></div>
<p class="status" id="mdStats"></p>
<div class="field-row">
<button id="mdCopyBtn" type="button" class="btn-secondary">Copy HTML</button>
<button id="mdDownloadBtn" type="button" class="btn-secondary">Download HTML</button>
</div>
<p class="status" id="mdStatus"></p>
<h3>Clean this Markdown with AI</h3>
<p>AI fixes headings, lists and spacing in the Markdown above without changing the meaning. Code blocks are left exactly as they are, and the preview above is rendered again in your browser.</p>
<button id="mdAiBtn" type="button" class="btn-secondary">Clean Markdown with AI</button>
<button id="mdAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Cleaned Markdown</button>
<p class="file-limit-note">AI mode sends your Markdown to AI to clean it, so do not paste private or secret text. It runs on a free limit that can run out. The preview above works fully in your browser and uploads nothing.</p>
<p class="status" id="mdAiStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-readability", '''<div class="workspace-tool" id="tool-readability">
<h2>Readability Checker</h2>
<textarea id="readInput" rows="6" placeholder="Paste your text here…"></textarea>
<button id="readBtn" type="button" class="btn-primary">Check Readability</button>
<pre id="readOutput" class="terminal">Readability score will appear here.</pre>
<div id="readHighlight" aria-live="polite"></div>
<p class="status" id="readStatus"></p>
<h3>Explain this score with AI</h3>
<p>The score above is worked out by this page. AI only explains why the text reads that way and how to make it simpler. AI does not change the score.</p>
<button id="readAiBtn" type="button" class="btn-secondary">Explain Score with AI</button>
<p class="file-limit-note">AI mode sends your text and the score from this page to AI to explain it, so do not paste private or secret text. It runs on a free limit that can run out. The score checker above works fully in your browser and uploads nothing.</p>
<p class="status" id="readAiStatus" aria-live="polite"></p>
<pre id="readAiOutput" class="output-box"></pre>
<button id="readAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-stt", '''<div class="workspace-tool" id="tool-stt">
<h2>Speech to Text</h2>
<label>Language <select id="sttLang"><option value="en-US" selected>English (US)</option><option value="en-GB">English (UK)</option><option value="ur-PK">Urdu</option><option value="ar-SA">Arabic</option><option value="hi-IN">Hindi</option></select></label>
<button id="sttStartBtn" type="button" class="btn-primary">Start Listening</button>
<button id="sttStopBtn" type="button" class="btn-secondary" disabled>Stop</button>
<pre id="sttTranscript" class="terminal">Your transcript will appear here.</pre>
<p class="status" id="sttInterim" aria-live="polite"></p>
<button id="sttCopyBtn" type="button" class="btn-secondary">Copy Transcript</button>
<button id="sttDownloadBtn" type="button" class="btn-secondary">Download Transcript</button>
<p class="status" id="sttStatus"></p>
<h3>Clean this transcript with AI</h3>
<p>After you dictate above, AI can add punctuation and paragraphs and write a short summary. Only the transcript text is sent, never your audio.</p>
<button id="sttAiBtn" type="button" class="btn-secondary">Clean Transcript with AI</button>
<p class="file-limit-note">AI mode sends your transcript text to AI to clean it, so do not dictate private or secret words. It runs on a free limit that can run out. Copy and download above work in your browser.</p>
<p class="status" id="sttAiStatus" aria-live="polite"></p>
<pre id="sttAiOutput" class="output-box"></pre>
<button id="sttAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-ocrpdf", '''<div class="workspace-tool" id="tool-ocrpdf">
<h2>OCR PDF</h2>
<p>Renders pages to images and reads them with OCR in your browser, then downloads a searchable PDF: each page is a picture of the original with a hidden text layer. English, Urdu, Arabic and Hindi are available, or let the tool detect the script. Large PDFs take time. First run downloads OCR language data.</p>
<input id="ocrpdfInput" type="file" accept="application/pdf">
<button id="ocrpdfPdfBtn" type="button" class="btn-primary">OCR PDF</button>
<p class="status" id="ocrpdfPdfStatus"></p>
<h3>Clean the read text with AI</h3>
<p>After OCR finishes above, AI can fix clear reading mistakes in the text it read, restore paragraphs and add a short summary. Only the read text is sent, never your PDF file.</p>
<button id="ocrpdfAiBtn" type="button" class="btn-secondary">Clean Text with AI</button>
<p class="file-limit-note">AI mode sends the text read from your PDF to AI to clean it, so do not use it on a private or secret document. It runs on a free limit that can run out. OCR above works fully in your browser and uploads nothing.</p>
<p class="status" id="ocrpdfAiStatus" aria-live="polite"></p>
<pre id="ocrpdfAiOutput" class="output-box"></pre>
<button id="ocrpdfAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-pdftext", '''<div class="workspace-tool" id="tool-pdftext">
<h2>PDF to Text</h2>
<input id="pdfTextInput" type="file" accept="application/pdf">
<label>Output format <select id="pdfTextFormat"><option value="txt" selected>Plain text (.txt)</option><option value="md">Markdown — headings marked (.md)</option><option value="csv">Tables as CSV (.csv)</option></select></label>
<button id="pdfTextBtn" type="button" class="btn-primary">Extract Text</button>
<p class="status" id="pdfTextStatus"></p>
<h3>Summarize this PDF with AI</h3>
<p>After you extract the text above, AI can write a summary and key points from the extracted text. Only the extracted text is sent, never your PDF file.</p>
<button id="pdfTextAiBtn" type="button" class="btn-secondary">Summarize with AI</button>
<p class="file-limit-note">AI mode sends the extracted text to AI to summarize it, so do not use it on a private or secret document. It runs on a free limit that can run out. Extracting text above works fully in your browser and uploads nothing.</p>
<p class="status" id="pdfTextAiStatus" aria-live="polite"></p>
<pre id="pdfTextAiOutput" class="output-box"></pre>
<button id="pdfTextAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')

ws_replace("tool-compare", '''<div class="workspace-tool" id="tool-compare">
<h2>Compare PDF</h2>
<input id="compareInputA" type="file" accept="application/pdf">
<input id="compareInputB" type="file" accept="application/pdf">
<button id="comparePdfBtn" type="button" class="btn-primary">Compare PDFs</button>
<p class="status" id="comparePdfStatus"></p>
<pre id="comparePdfOutput" class="output-box"></pre>
<h3>Explain the differences with AI</h3>
<p>After you compare above, AI can explain in plain words what was added, removed or changed. Only the extracted text of both PDFs is sent, never your files.</p>
<button id="compareAiBtn" type="button" class="btn-secondary">Explain Differences with AI</button>
<p class="file-limit-note">AI mode sends the extracted text of both PDFs to AI to explain the differences, so do not use it on private or secret documents. It runs on a free limit that can run out. Comparing above works fully in your browser and uploads nothing.</p>
<p class="status" id="compareAiStatus" aria-live="polite"></p>
<pre id="compareAiOutput" class="output-box"></pre>
<button id="compareAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''')


ws_replace("tool-jpgtopdf", '''<div class="workspace-tool" id="tool-jpgtopdf">
<h2>JPG to PDF</h2>
<p>Turns JPG images into one PDF. Phone photos are rotated upright from their EXIF data when that option is on.</p>
<input id="jpgToPdfInput" type="file" accept=".jpg,.jpeg" multiple>
<label>Images per page <select id="jpgLayout"><option value="1" selected>1 — one image per page</option><option value="2">2 — two side by side</option><option value="4">4 — two by two grid</option></select></label>
<label>Page size <select id="jpgPageSize"><option value="a4" selected>A4</option><option value="letter">Letter</option></select></label>
<label>Print size <select id="jpgPrintSize"><option value="fit" selected>Fit to page</option><option value="full">Full size — one photo at its natural size</option></select></label>
<label><input id="jpgRotate" type="checkbox" checked> Auto-rotate photos from EXIF data</label>
<label><input id="jpgGray" type="checkbox"> Grayscale</label>
<label>JPEG quality <input id="jpgQuality" type="range" min="50" max="100" value="92"> <span id="jpgQualityLabel">92%</span></label>
<button id="jpgToPdfBtn" type="button" class="btn-primary">Convert JPG to PDF</button>
<p class="status" id="jpgToPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pngtopdf", '''<div class="workspace-tool" id="tool-pngtopdf">
<h2>PNG to PDF</h2>
<p>Turns PNG images into one PDF. Transparent areas are kept as they are, or flattened onto white, black or a colour of your choice.</p>
<input id="pngToPdfInput" type="file" accept=".png" multiple>
<label>Images per page <select id="pngLayout"><option value="1" selected>1 — one image per page</option><option value="2">2 — two side by side</option><option value="4">4 — two by two grid</option></select></label>
<label>Page size <select id="pngPageSize"><option value="a4" selected>A4</option><option value="letter">Letter</option></select></label>
<label>Transparency <select id="pngFlatten"><option value="keep" selected>Keep as-is (transparent stays transparent)</option><option value="#ffffff">Flatten onto white</option><option value="#000000">Flatten onto black</option><option value="custom">Flatten onto a colour…</option></select></label>
<div id="pngFlattenColorRow" style="display:none"><label>Flatten colour <input id="pngFlattenColor" type="color" value="#ffffff"></label></div>
<label><input id="pngGray" type="checkbox"> Grayscale</label>
<label><input id="pngToJpeg" type="checkbox"> Save images as JPEG inside the PDF (smaller file, no transparency)</label>
<label>JPEG quality <input id="pngQuality" type="range" min="50" max="100" value="92"> <span id="pngQualityLabel">92%</span></label>
<button id="pngToPdfBtn" type="button" class="btn-primary">Convert PNG to PDF</button>
<p class="status" id="pngToPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pdftojpg", '''<div class="workspace-tool" id="tool-pdftojpg">
<h2>PDF to JPG</h2>
<p>Renders every page of a PDF as a JPG image. Higher DPI means sharper images and bigger files.</p>
<input id="pdfToJpgInput" type="file" accept="application/pdf">
<label>Resolution <select id="jpgOutDpi"><option value="72">72 DPI — quick preview</option><option value="96">96 DPI</option><option value="150" selected>150 DPI — good quality</option><option value="200">200 DPI</option><option value="300">300 DPI — print quality</option></select></label>
<label>JPEG quality <input id="jpgOutQuality" type="range" min="50" max="100" value="90"> <span id="jpgOutQualityLabel">90%</span></label>
<label>Pages <input id="jpgOutPages" type="text" placeholder="all, or for example 1-3, 5" value="all"></label>
<label>Resize to width <select id="jpgOutWidth"><option value="0" selected>Original size</option><option value="800">800 px</option><option value="1200">1200 px</option><option value="1920">1920 px</option></select></label>
<label><input id="jpgOutGray" type="checkbox"> Grayscale</label>
<button id="pdfToJpgBtn" type="button" class="btn-primary">Convert PDF to JPG</button>
<div id="pdfToJpgOutput" class="image-output"></div>
<p class="status" id="pdfToJpgStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-pdftopng", '''<div class="workspace-tool" id="tool-pdftopng">
<h2>PDF to PNG</h2>
<p>Renders every page of a PDF as a PNG image. Higher DPI means sharper images and bigger files.</p>
<input id="pdfToPngInput" type="file" accept="application/pdf">
<label>Resolution <select id="pngOutDpi"><option value="72">72 DPI — quick preview</option><option value="96">96 DPI</option><option value="150" selected>150 DPI — good quality</option><option value="200">200 DPI</option><option value="300">300 DPI — print quality</option></select></label>
<label>Pages <input id="pngOutPages" type="text" placeholder="all, or for example 1-3, 5" value="all"></label>
<label>Resize to width <select id="pngOutWidth"><option value="0" selected>Original size</option><option value="800">800 px</option><option value="1200">1200 px</option><option value="1920">1920 px</option></select></label>
<label><input id="pngOutTransparent" type="checkbox"> Transparent background (where the page has none)</label>
<label>File names <input id="pngOutPattern" type="text" value="report-p{nn}.png" placeholder="For example report-p{nn}.png"></label>
<button id="pdfToPngBtn" type="button" class="btn-primary">Convert PDF to PNG</button>
<div id="pdfToPngOutput" class="image-output"></div>
<p class="status" id="pdfToPngStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-htmltopdf", '''<div class="workspace-tool" id="tool-htmltopdf">
<h2>HTML to PDF</h2>
<p>Paste HTML or choose a saved HTML file. The page is rendered as it looks — headings, bold text, tables and embedded pictures — and links stay clickable. Scripts are removed before rendering, and pictures must be embedded in the file to appear.</p>
<label class="sr-only" for="htmlPaste">Paste HTML</label>
<textarea id="htmlPaste" rows="8" placeholder="Paste your HTML here, or choose a file below…"></textarea>
<label>HTML file (optional) <input id="htmlToPdfInput" type="file" accept=".html,.htm"></label>
<label>Font <select id="htmlFont"><option value="Arial, Helvetica, sans-serif" selected>Arial</option><option value="Georgia, 'Times New Roman', serif">Georgia</option><option value="'Times New Roman', Times, serif">Times New Roman</option><option value="'Courier New', Courier, monospace">Courier New</option></select></label>
<label>Font size <select id="htmlFontSize"><option value="12">12 px</option><option value="14" selected>14 px</option><option value="16">16 px</option><option value="18">18 px</option></select></label>
<label>Page size <select id="htmlPageSize"><option value="a4" selected>A4</option><option value="letter">Letter</option></select></label>
<button id="htmlToPdfBtn" type="button" class="btn-primary">Convert HTML to PDF</button>
<p class="status" id="htmlToPdfStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-extractimages", '''<div class="workspace-tool" id="tool-extractimages">
<h2>Extract Images from PDF</h2>
<p>Saves the images embedded inside a PDF. JPEG, JPEG 2000 and JBIG2 pictures are saved in their original format and size; other pictures are saved as PNG.</p>
<input id="extractImagesInput" type="file" accept="application/pdf">
<button id="extractImagesBtn" type="button" class="btn-primary">Extract Images</button>
<div id="extractImagesResults" class="image-output"></div>
<p class="status" id="extractImagesStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-headerfooter", '''<div class="workspace-tool" id="tool-headerfooter">
<h2>Add Header and Footer to PDF</h2>
<p>Stamps header and footer text on the pages of a PDF. Use {page} for the page number, {total} for the page count and {date} for today's date.</p>
<input id="headerFooterInput" type="file" accept="application/pdf">
<label>Header text <input id="headerText" type="text" placeholder="Header text — try Page {page} of {total}"></label>
<label>Footer text <input id="footerText" type="text" placeholder="Footer text"></label>
<label>Font <select id="hfFont"><option value="helvetica" selected>Helvetica</option><option value="times">Times</option><option value="courier">Courier</option></select></label>
<label>Font size <select id="hfSize"><option value="8">8 pt</option><option value="10" selected>10 pt</option><option value="12">12 pt</option><option value="14">14 pt</option><option value="16">16 pt</option></select></label>
<label>Colour <input id="hfColor" type="color" value="#595959"></label>
<label>Alignment <select id="hfAlign"><option value="left" selected>Left</option><option value="center">Centre</option><option value="right">Right</option></select></label>
<label>Pages <select id="hfScope"><option value="all" selected>All pages</option><option value="odd">Odd pages only</option><option value="even">Even pages only</option><option value="notfirst">All except the first page</option><option value="first">First page only</option></select></label>
<label><input id="hfDiffFirst" type="checkbox"> Different header and footer on the first page</label>
<div id="hfFirstRow" style="display:none"><label>First-page header <input id="hfFirstHeader" type="text" placeholder="First-page header (blank = none)"></label><label>First-page footer <input id="hfFirstFooter" type="text" placeholder="First-page footer (blank = none)"></label></div>
<label>Logo in header (optional) <input id="hfLogoInput" type="file" accept="image/*"></label>
<button id="headerFooterBtn" type="button" class="btn-primary">Add Header &amp; Footer</button>
<p class="status" id="headerFooterStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-flatten", '''<div class="workspace-tool" id="tool-flatten">
<h2>Flatten PDF</h2>
<p>Makes form fields and annotations a permanent part of the page, so they can no longer be changed. Links are kept as links. Flattening cannot be undone, so keep the original file.</p>
<input id="flattenInput" type="file" accept="application/pdf">
<label>Flatten <select id="flattenMode"><option value="both" selected>Form fields and annotations</option><option value="fields">Form fields only</option><option value="annotations">Annotations only</option></select></label>
<button id="flattenBtn" type="button" class="btn-primary">Flatten PDF</button>
<p class="status" id="flattenStatus" aria-live="polite"></p>
<pre id="flattenReport" class="output-box"></pre>
<a id="flattenReportLink" href="#" download="ak-premium-flatten-report.txt" style="display:none">Download field report (.txt)</a>
</div>''')

ws_replace("tool-metadata", '''<div class="workspace-tool" id="tool-metadata">
<h2>PDF Metadata Editor</h2>
<p>Shows and changes a PDF's title, author, subject, keywords, creator and dates. The app that saves the file always writes its own name as Producer and the save time as the Modification Date, so your Producer and Modification Date values are also stored in the XMP packet, where a reader can still see them.</p>
<input id="metadataInput" type="file" accept="application/pdf">
<pre id="metadataCurrent" class="output-box"></pre>
<label>Preset <select id="metaPreset"><option value="edit" selected>Edit the fields below</option><option value="remove">Remove all personal metadata</option></select></label>
<label>Title <input id="metaTitle" type="text" placeholder="Title"></label>
<label>Author <input id="metaAuthor" type="text" placeholder="Author"></label>
<label>Subject <input id="metaSubject" type="text" placeholder="Subject"></label>
<label>Keywords <input id="metaKeywords" type="text" placeholder="Keywords, separated by commas"></label>
<label>Creator <input id="metaCreator" type="text" placeholder="Creator"></label>
<label>Producer <input id="metaProducer" type="text" placeholder="Producer"></label>
<label>Creation date <input id="metaCreated" type="datetime-local"></label>
<label>Modification date <input id="metaModified" type="datetime-local"></label>
<label><input id="metaXmp" type="checkbox" checked> Also write these details into the XMP packet</label>
<button id="metadataBtn" type="button" class="btn-primary">Update Metadata</button>
<p class="status" id="metadataStatus" aria-live="polite"></p>
</div>''')

ws_replace("tool-resizepage", '''<div class="workspace-tool" id="tool-resizepage">
<h2>Resize PDF Page Size</h2>
<p>Scales pages to A4, Letter, Legal or a custom size, without turning them into pictures: text and drawings stay vector, and form fields and links are scaled with their pages.</p>
<input id="resizePageInput" type="file" accept="application/pdf">
<label>Page size <select id="pageSizeSelect"><option value="A4" selected>A4</option><option value="Letter">Letter</option><option value="Legal">Legal</option><option value="Custom">Custom size…</option></select></label>
<div id="resizeCustomRow" style="display:none"><label>Custom width (mm) <input id="resizeCustomW" type="number" min="50" max="1200" placeholder="210"></label><label>Custom height (mm) <input id="resizeCustomH" type="number" min="50" max="1200" placeholder="297"></label></div>
<label>Pages <input id="resizePages" type="text" placeholder="all, or for example 1-3, 5" value="all"></label>
<button id="resizePageBtn" type="button" class="btn-primary">Resize Pages</button>
<p class="status" id="resizePageStatus" aria-live="polite"></p>
</div>''')

# v30 workspace overrides (Advanced Batch 10, Image core, 2026-11-24)
ws_replace("tool-imgresize", '''<div class="workspace-tool" id="tool-imgresize">
<h2>Image Resizer</h2>
<input id="imgResizeInput" type="file" accept="image/jpeg,image/png,image/webp">
<label>Size preset <select id="imgResizePreset"><option value="">Custom size</option><option value="ig-post">Instagram post (1080 x 1080)</option><option value="ig-story">Instagram story (1080 x 1920)</option><option value="fb-post">Facebook post (1200 x 630)</option><option value="yt-thumb">YouTube thumbnail (1280 x 720)</option><option value="li-post">LinkedIn post (1200 x 627)</option><option value="wa-dp">WhatsApp display picture (640 x 640)</option><option value="passport">Passport photo (413 x 531)</option><option value="a4-300">A4 at 300 DPI (2480 x 3508)</option><option value="a4-150">A4 at 150 DPI (1240 x 1754)</option></select></label>
<div class="field-row">
<label>Width (px) <input id="imgResizeWidth" type="number" min="1" max="8000" placeholder="Width"></label>
<label>Height (px) <input id="imgResizeHeight" type="number" min="1" max="8000" placeholder="Height"></label>
</div>
<label><input id="imgResizeKeep" type="checkbox" checked> Keep aspect ratio</label>
<label><input id="imgResizeFaceCrop" type="checkbox"> Face-aware crop (keeps the face in the frame)</label>
<p class="file-limit-note">Face-aware crop uses the FaceDetector built into Chrome. In other browsers, or when no face is found, the image is cropped from the centre instead.</p>
<label>Output format
<select id="imgResizeFormat"><option value="png">PNG</option><option value="jpg">JPG</option><option value="webp">WebP</option><option value="avif">AVIF</option></select>
</label>
<label>Quality <select id="imgResizeQuality"><option value="0.92" selected>92% (best)</option><option value="0.85">85%</option><option value="0.75">75% (smallest)</option></select></label>
<button id="imgResizeBtn" type="button" class="btn-primary">Resize Image</button>
<p class="status" id="imgResizeStatus"></p>
</div>''')

ws_replace("tool-imgconvert", '''<div class="workspace-tool" id="tool-imgconvert">
<h2>Image Converter</h2>
<input id="imgConvertInput" type="file" multiple accept="image/jpeg,image/png,image/webp,image/avif,image/bmp,image/gif,image/x-icon,.tif,.tiff">
<label>Output format
<select id="imgConvertFormat"><option value="jpg">JPG</option><option value="png">PNG</option><option value="webp">WebP</option><option value="avif">AVIF</option><option value="bmp">BMP</option><option value="gif">GIF (still image)</option><option value="ico">ICO (icon)</option></select>
</label>
<label>Quality <select id="imgConvertQuality"><option value="0.92" selected>92% (best)</option><option value="0.85">85%</option><option value="0.75">75% (smallest)</option></select></label>
<label><input id="imgConvertBatch" type="checkbox"> Batch mode (convert several images at once, download as a ZIP)</label>
<label><input id="imgConvertAutoRotate" type="checkbox" checked> Auto-rotate from EXIF (fix sideways phone photos)</label>
<label><input id="imgConvertKeepExif" type="checkbox"> Keep EXIF photo details (JPG to JPG only)</label>
<p class="file-limit-note">TIFF input is supported. GIF output is a still image, not an animation. ICO output holds 16, 32 and 48 pixel sizes.</p>
<button id="imgConvertBtn" type="button" class="btn-primary">Convert Image</button>
<p class="status" id="imgConvertStatus"></p>
</div>''')

ws_replace("tool-svgtopng", '''<div class="workspace-tool" id="tool-svgtopng">
<h2>SVG to PNG</h2>
<p>Turns an SVG file into a PNG, JPG, WebP or AVIF image at the size you choose.</p>
<input id="svgToPngInput" type="file" accept=".svg,image/svg+xml">
<label>Scale <select id="svgToPngScale"><option value="1" selected>1x (original size)</option><option value="2">2x</option><option value="3">3x</option></select></label>
<label>Icon size <select id="svgToPngIcon"><option value="" selected>Not an icon</option><option value="16">16 px</option><option value="32">32 px</option><option value="48">48 px</option><option value="64">64 px</option><option value="128">128 px</option><option value="180">180 px</option><option value="192">192 px</option><option value="256">256 px</option><option value="512">512 px</option></select></label>
<div class="field-row">
<label>Width (px) <input id="svgToPngWidth" type="number" min="16" max="8000" placeholder="1024"></label>
<label>Height (px) <input id="svgToPngHeight" type="number" min="16" max="8000" placeholder="auto"></label>
</div>
<p class="file-limit-note">Leave width and height empty to use the scale above. Type a width to keep the shape and work out the height for you.</p>
<label>Background <select id="svgToPngBg"><option value="transparent" selected>Transparent</option><option value="white">White</option><option value="custom">Custom colour</option></select></label>
<label>Background colour <input id="svgToPngBgColor" type="color" value="#ffffff"></label>
<label>Output format <select id="svgToPngFormat"><option value="png" selected>PNG</option><option value="jpg">JPG</option><option value="webp">WebP</option><option value="avif">AVIF</option></select></label>
<button id="svgToPngBtn" type="button" class="btn-primary">Convert SVG to PNG</button>
<p class="status" id="svgToPngStatus"></p>
</div>''')

ws_replace("tool-imgcrop", '''<div class="workspace-tool" id="tool-imgcrop">
<h2>Image Cropper</h2>
<p>Drag the box on the preview to choose the part to keep, then download it.</p>
<input id="imgCropInput" type="file" accept="image/jpeg,image/png,image/webp">
<div class="cropper-wrap"><img id="imgCropImg" alt="Image to crop" loading="lazy" style="display:none"></div>
<div class="field-row">
<label>X (px) <input id="imgCropX" type="number" min="0" value="0" placeholder="0"></label>
<label>Y (px) <input id="imgCropY" type="number" min="0" value="0" placeholder="0"></label>
<label>Width (px) <input id="imgCropW" type="number" min="1" value="0" placeholder="0"></label>
<label>Height (px) <input id="imgCropH" type="number" min="1" value="0" placeholder="0"></label>
</div>
<label>Aspect ratio <select id="imgCropAspect"><option value="free" selected>Free</option><option value="1/1">Square (1 to 1)</option><option value="4/3">4 to 3</option><option value="3/2">3 to 2</option><option value="16/9">16 to 9</option><option value="9/16">9 to 16</option><option value="3/4">3 to 4</option><option value="2/3">2 to 3</option></select></label>
<label><input id="imgCropLock" type="checkbox"> Lock ratio</label>
<label>Straighten <input id="imgCropStraighten" type="range" min="-45" max="45" step="1" value="0"> <span>degrees, -45 to 45</span></label>
<div class="field-row">
<button id="imgCropRotateLeft" type="button" class="btn-secondary">Rotate Left</button>
<button id="imgCropRotateRight" type="button" class="btn-secondary">Rotate Right</button>
<button id="imgCropFlipH" type="button" class="btn-secondary">Flip Horizontal</button>
<button id="imgCropFlipV" type="button" class="btn-secondary">Flip Vertical</button>
</div>
<label>Output format <select id="imgCropFormat"><option value="png" selected>PNG</option><option value="jpg">JPG</option><option value="webp">WebP</option></select></label>
<label>Quality <select id="imgCropQuality"><option value="0.92" selected>92% (best)</option><option value="0.85">85%</option><option value="0.75">75% (smallest)</option></select></label>
<button id="imgCropBtn" type="button" class="btn-primary">Crop Image</button>
<button id="imgCropResetBtn" type="button" class="btn-secondary">Start Over</button>
<p class="status" id="imgCropStatus"></p>
</div>''')

ws_replace("tool-imgrotateflip", '''<div class="workspace-tool" id="tool-imgrotateflip">
<h2>Rotate and Flip Image</h2>
<p>Turn a picture left or right, or mirror it, then download it.</p>
<input id="rotateFlipInput" type="file" multiple accept="image/jpeg,image/png,image/webp">
<canvas id="rotateFlipCanvas" style="max-width:100%"></canvas>
<div class="field-row">
<button id="rotateLeftBtn" type="button" class="btn-secondary">Rotate Left</button>
<button id="rotateRightBtn" type="button" class="btn-secondary">Rotate Right</button>
<button id="flipHBtn" type="button" class="btn-secondary">Flip Horizontal</button>
<button id="flipVBtn" type="button" class="btn-secondary">Flip Vertical</button>
</div>
<label>Straighten <input id="rotateFlipStraighten" type="range" min="-45" max="45" step="1" value="0"> <span>degrees, -45 to 45</span></label>
<p class="file-limit-note">Phone photos are turned the right way up from their EXIF details when they load. Choose several images to rotate them all the same way and download them as a ZIP.</p>
<label>Output format
<select id="rotateFlipFormat"><option value="png">PNG</option><option value="jpg">JPG</option><option value="webp">WebP</option></select>
</label>
<button id="rotateFlipBtn" type="button" class="btn-primary">Download Image</button>
<p class="status" id="rotateFlipStatus"></p>
</div>''')

# Excel wizards: replace the shared tool-excel workspace with 5 standalone workspaces
def wizard_ws(wid, title, task_id, task_options, btn_id, out_id, status_id, fields_hint, extra="", intro=""):
    opts = "".join('<option value="%s">%s</option>' % (v, n) for v, n in task_options)
    return ('<div class="workspace-tool" id="%s">\n<h2>%s</h2>\n%s'
            '<label>Task <select id="%s">%s</select></label>\n'
            '<div id="%s"></div>\n'
            '<p class="file-limit-note">%s</p>\n'
            '<button id="%s" type="button" class="btn-primary">Generate</button>\n'
            '<pre id="%s" class="terminal" aria-live="polite">Your result will appear here.</pre>\n'
            '<p class="status" id="%s" aria-live="polite"></p>\n%s</div>' % (
        wid, title, intro, task_id, opts, task_id.replace("Task", "Fields"), fields_hint, btn_id, out_id, status_id, extra))

EXCEL_WS = {
"tool-excel-formula": wizard_ws("tool-excel-formula", "Excel Formula Generator",
    "formulaTask", [("sumif","SUMIF"),("sumifs","SUMIFS"),("countifs","COUNTIFS"),("vlookup","VLOOKUP"),("xlookup","XLOOKUP"),("indexmatch","INDEX + MATCH"),("ifformula","IF"),("nestedif","Nested IF"),("textformula","TEXT"),("datedif","DATEDIF"),("unique","UNIQUE (remove duplicates)"),("averageif","AVERAGEIF"),("eomonth","EOMONTH"),("rank","RANK"),("large","LARGE"),("small","SMALL"),("round","ROUND"),("vlookupIferror","VLOOKUP + IFERROR"),("xlookupMulti","XLOOKUP with several criteria"),("letformula","LET")],
    "formulaBtn", "formulaOutput", "formulaStatus",
    "Pick a task, fill in the labelled fields, and get the exact formula with a plain-language explanation and an example. This offline template builder uploads nothing. Every generated formula is checked: brackets, function names, and the formula parser.",
    '\n<h2>Check a formula</h2>\n<label>Formula to check <textarea id="formulaCheckInput" rows="3" placeholder="Paste a formula here, for example: =SUMIF(A2:A20, &quot;Lahore&quot;, B2:B20)"></textarea></label>\n<button id="formulaCheckBtn" type="button" class="btn-secondary">Check Formula</button>\n<pre id="formulaCheckOutput" class="terminal" aria-live="polite">The check result will appear here.</pre>', intro='''<p>Describe the formula you need in plain words and let AI write it, or build one offline with the template wizard below.</p>
<h3>Create a formula with AI</h3>
<label>Describe what you want the formula to do <textarea id="formulaAiText" rows="4" placeholder="Total sales for Lahore branch only, sales in column D, branch in column B"></textarea></label>
<p class="file-limit-note" id="formulaAiCount">0 / 600 characters</p>
<button id="formulaAiBtn" type="button" class="btn-primary">Create Formula with AI</button>
<button id="formulaAiClearBtn" type="button" class="btn-secondary">Clear</button>
<p class="file-limit-note">AI mode sends your description to Google Gemini to write the formula, so do not paste private or secret data. It runs on a free daily limit that can run out. The offline wizard below works fully in your browser and uploads nothing.</p>
<p class="status" id="formulaAiStatus" aria-live="polite"></p>
<pre id="formulaAiOutput" class="output-box"></pre>
<button id="formulaAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
<h3>Build a formula offline (template wizard)</h3>
'''),
"tool-excel-explainer": '''<div class="workspace-tool" id="tool-excel-explainer">
<h2>Formula Explainer</h2>
<p>Paste a formula and read what it does in plain words, with the offline dictionary or with AI step by step.</p>
<label>Formula <textarea id="explainerInput" rows="4" placeholder="Paste a formula here, for example: =VLOOKUP(A2, Sheet2!A:B, 2, FALSE)"></textarea></label>
<button id="explainerBtn" type="button" class="btn-primary">Explain Formula</button>
<pre id="explainerOutput" class="terminal" aria-live="polite">The explanation will appear here.</pre>
<p class="status" id="explainerStatus" aria-live="polite"></p>
<h3>Explain this formula with AI</h3>
<p>AI explains the same formula step by step in plain words, using only the functions and ranges in your formula.</p>
<button id="explainerAiBtn" type="button" class="btn-secondary">Explain Formula with AI</button>
<p class="file-limit-note">AI mode sends your pasted formula to AI to explain it, so do not paste private or secret data. It runs on a free limit that can run out. The offline explanation above works fully in your browser and uploads nothing.</p>
<p class="status" id="explainerAiStatus" aria-live="polite"></p>
<pre id="explainerAiOutput" class="output-box"></pre>
<button id="explainerAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
</div>''',
"tool-excel-vba": wizard_ws("tool-excel-vba", "VBA Macro Writer",
    "vbaTask", [("looprows","Loop through rows"),("copydata","Copy data to another sheet"),("autofilter","AutoFilter a table"),("sortdata","Sort a table"),("hidesheet","Hide a sheet (very hidden)"),("copyfilter","Copy rows that meet a condition"),("importcsv","Import a CSV file"),("pivottable","Create a PivotTable"),("outlookmail","Send an Outlook email with attachment"),("protectsheet","Protect sheets with a password"),("unprotectsheet","Unprotect sheets with a password"),("datavalidation","Add a dropdown list (data validation)"),("findreplace","Find and replace across the workbook"),("splitworkbook","Split the workbook: one file per sheet"),("mergeworkbooks","Merge workbooks from a folder")],
    "vbaBtn", "vbaOutput", "vbaStatus",
    "Pick a task, fill in the labelled fields, and get VBA code built from a fixed template. Test it on a copy of your workbook first.",
    '\n<h2>Check my VBA code</h2>\n<label>VBA code to check <textarea id="vbaCheckInput" rows="6" placeholder="Paste your VBA code here..."></textarea></label>\n<button id="vbaCheckBtn" type="button" class="btn-secondary">Check Syntax</button>\n<pre id="vbaCheckOutput" class="terminal" aria-live="polite">The check result will appear here.</pre>', intro='''<p>Describe the macro you need in plain words and let AI write it, or build one offline with the template wizard below.</p>
<h3>Write a macro with AI</h3>
<label>Describe what you want the macro to do <textarea id="vbaAiText" rows="4" placeholder="Highlight duplicate rows in column A, do not delete anything"></textarea></label>
<p class="file-limit-note" id="vbaAiCount">0 / 1,000 characters</p>
<button id="vbaAiBtn" type="button" class="btn-secondary">Write Macro with AI</button>
<p class="file-limit-note">AI mode sends your description to AI to write the macro, so do not paste private or secret data. It runs on a free limit that can run out. The offline wizard below works fully in your browser and uploads nothing.</p>
<p class="status" id="vbaAiStatus" aria-live="polite"></p>
<pre id="vbaAiOutput" class="output-box"></pre>
<button id="vbaAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
<h3>Build a macro offline (template wizard)</h3>
'''),
"tool-excel-regex": '''<div class="workspace-tool" id="tool-excel-regex">
<h2>Regex Creator</h2>
<p>Describe the pattern you need and let AI build it with examples, or use the offline pattern builder below.</p>
<h3>Create a regex with AI</h3>
<label>Describe the pattern you need <textarea id="regexAiText" rows="4" placeholder="Pakistani mobile number starting with 03, 11 digits in total"></textarea></label>
<p class="file-limit-note" id="regexAiCount">0 / 600 characters</p>
<button id="regexAiBtn" type="button" class="btn-secondary">Create Regex with AI</button>
<p class="file-limit-note">AI mode sends your description to AI to build the pattern, so do not paste private or secret data. It runs on a free limit that can run out. The offline builder below works fully in your browser and uploads nothing.</p>
<p class="status" id="regexAiStatus" aria-live="polite"></p>
<pre id="regexAiOutput" class="output-box"></pre>
<button id="regexAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
<h3>Build a pattern offline</h3>
<label>Pattern for <select id="regexTask"><option value="email">Email address</option><option value="phonepk">Pakistan mobile number</option><option value="date">Date (DD/MM/YYYY)</option><option value="url">Web link</option><option value="numbers">Numbers in text</option><option value="cnic">Pakistan CNIC</option><option value="ntn">Pakistan NTN</option><option value="ibanpk">Pakistan IBAN</option><option value="passport">Pakistan passport</option><option value="postalcode">Pakistan postal code</option><option value="amounts">Amount with commas</option><option value="time">Time (24-hour)</option><option value="urdu">Urdu text</option></select></label>
<label>Test text (optional) <textarea id="regexTest" rows="4" placeholder="Paste some text to test the pattern on..."></textarea></label>
<button id="regexBtn" type="button" class="btn-primary">Generate Pattern</button>
<pre id="regexOutput" class="terminal" aria-live="polite">Your pattern will appear here.</pre>
<div id="regexHighlight" class="terminal" aria-live="polite"></div>
<pre id="regexGroups" class="terminal" aria-live="polite"></pre>
<h2>Build a pattern from blocks</h2>
<p class="file-limit-note">Pick a block, add it, and the pattern is assembled in order. Use the count box for a fixed number of repeats, or leave it empty.</p>
<label>Block <select id="regexBlockType"><option value="digits">Digits</option><option value="letters">Letters</option><option value="word">Word characters</option><option value="spaces">Spaces</option><option value="any">Any character</option><option value="dash">Dash (-)</option><option value="dot">Dot (.)</option><option value="literal">Literal text</option></select></label>
<label>Count or literal text <input id="regexBlockValue" type="text" placeholder="Example: 5, or the text itself"></label>
<button id="regexBlockAdd" type="button" class="btn-secondary">Add Block</button>
<button id="regexBlockClear" type="button" class="btn-secondary">Clear Blocks</button>
<p class="file-limit-note" id="regexBlockList">No blocks yet. Add a block below.</p>
<label>Built pattern <input id="regexBuiltPattern" type="text" readonly placeholder="Your built pattern will appear here"></label>
<button id="regexBlockUse" type="button" class="btn-primary">Test Built Pattern</button>
<h2>Explain a pattern</h2>
<label>Regex pattern to explain <textarea id="regexExplainInput" rows="3" placeholder="Paste a regex here, for example: \\d{5}-\\d{7}-\\d"></textarea></label>
<button id="regexExplainBtn" type="button" class="btn-secondary">Explain Pattern</button>
<pre id="regexExplainOutput" class="terminal" aria-live="polite">The explanation will appear here.</pre>
<p class="status" id="regexStatus" aria-live="polite"></p>
</div>''',
"tool-excel-dax": wizard_ws("tool-excel-dax", "DAX Query",
    "daxTask", [("totalsales","Total Sales"),("average","Average"),("ytd","Year to Date"),("pcttotal","Percent of Total"),("countrows","Count Rows"),("mom","Month on Month growth"),("yoy","Year on Year growth"),("runningtotal","Running Total"),("movingavg","Moving Average (3 months)"),("previousmonth","Previous Month"),("mtd","Month to Date"),("qtd","Quarter to Date"),("rankx","RANKX"),("topn","Top N total"),("switchmeasure","SWITCH dynamic measure"),("datetable","Date Table (Calendar)")],
    "daxBtn", "daxOutput", "daxStatus",
    "Pick a measure, fill in your table and column names, and get a DAX measure with an explanation. Paste it into Power BI or Excel Power Pivot.",
    '\n<h2>Check my DAX measure</h2>\n<label>DAX measure to check <textarea id="daxCheckInput" rows="4" placeholder="Paste your DAX measure here, for example: Total Sales = SUM(Sales[Amount])"></textarea></label>\n<button id="daxCheckBtn" type="button" class="btn-secondary">Check Syntax</button>\n<pre id="daxCheckOutput" class="terminal" aria-live="polite">The check result will appear here.</pre>', intro='''<p>Describe the measure you need in plain words and let AI write it, or build one offline with the template wizard below.</p>
<h3>Write a DAX measure with AI</h3>
<label>Describe the measure, with your table and column names <textarea id="daxAiText" rows="4" placeholder="Total sales from the Sales table, Amount column"></textarea></label>
<p class="file-limit-note" id="daxAiCount">0 / 600 characters</p>
<button id="daxAiBtn" type="button" class="btn-secondary">Write DAX with AI</button>
<p class="file-limit-note">AI mode sends your description to AI to write the measure, so do not paste private or secret data. It runs on a free limit that can run out. The offline wizard below works fully in your browser and uploads nothing.</p>
<p class="status" id="daxAiStatus" aria-live="polite"></p>
<pre id="daxAiOutput" class="output-box"></pre>
<button id="daxAiCopyBtn" type="button" class="btn-secondary" style="display:none">Copy Result</button>
<h3>Build a measure offline (template wizard)</h3>
'''),
}

# v33: time-zone converter — meeting planner, working-hours overlap, calendar file.
ws_replace("tool-timezone", '''<div class="workspace-tool" id="tool-timezone">
<h2>Convert Time Zones</h2>
<div class="field-row">
<label>Date <input id="tzDate" type="date" aria-label="Date"></label>
<label>Time <input id="tzTime" type="time" value="12:00" aria-label="Time"></label>
</div>
<div class="field-row">
<label>From time zone <select id="tzFrom" aria-label="From time zone"><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/London">London (Europe/London)</option><option value="Europe/Paris">Paris (Europe/Paris)</option><option value="Europe/Berlin">Berlin (Europe/Berlin)</option><option value="America/New_York">New York (America/New_York)</option><option value="America/Los_Angeles">Los Angeles (America/Los_Angeles)</option><option value="America/Toronto">Toronto (America/Toronto)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="Asia/Riyadh">Riyadh (Asia/Riyadh)</option><option value="Asia/Kolkata">India (Asia/Kolkata)</option><option value="Asia/Dhaka">Dhaka (Asia/Dhaka)</option><option value="Asia/Singapore">Singapore (Asia/Singapore)</option><option value="Asia/Kuala_Lumpur">Kuala Lumpur (Asia/Kuala_Lumpur)</option><option value="Asia/Tokyo">Tokyo (Asia/Tokyo)</option><option value="Australia/Sydney">Sydney (Australia/Sydney)</option><option value="Pacific/Auckland">Auckland (Pacific/Auckland)</option><option value="UTC">UTC</option></select></label>
<label>To time zone <select id="tzTo" aria-label="To time zone"><option value="Europe/London">London (Europe/London)</option><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/Paris">Paris (Europe/Paris)</option><option value="Europe/Berlin">Berlin (Europe/Berlin)</option><option value="America/New_York">New York (America/New_York)</option><option value="America/Los_Angeles">Los Angeles (America/Los_Angeles)</option><option value="America/Toronto">Toronto (America/Toronto)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="Asia/Riyadh">Riyadh (Asia/Riyadh)</option><option value="Asia/Kolkata">India (Asia/Kolkata)</option><option value="Asia/Dhaka">Dhaka (Asia/Dhaka)</option><option value="Asia/Singapore">Singapore (Asia/Singapore)</option><option value="Asia/Kuala_Lumpur">Kuala Lumpur (Asia/Kuala_Lumpur)</option><option value="Asia/Tokyo">Tokyo (Asia/Tokyo)</option><option value="Australia/Sydney">Sydney (Australia/Sydney)</option><option value="Pacific/Auckland">Auckland (Pacific/Auckland)</option><option value="UTC">UTC</option></select></label>
</div>
<button id="tzBtn" type="button" class="btn-primary">Convert</button>
<pre id="tzOutput" class="terminal" aria-live="polite">The converted time will appear here.</pre>
<p class="status" id="tzStatus" aria-live="polite"></p>
<h2>Plan a Meeting Across Time Zones</h2>
<p class="tool-note">Pick a time in your home zone and see it in three other zones at once.</p>
<div class="field-row">
<label>Date <input id="tzPlanDate" type="date" aria-label="Meeting date"></label>
<label>Time <input id="tzPlanTime" type="time" value="15:00" aria-label="Meeting time"></label>
</div>
<div class="field-row">
<label>My time zone <select id="tzPlanHome" aria-label="My time zone"><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/London">London (Europe/London)</option><option value="America/New_York">New York (America/New_York)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="UTC">UTC</option></select></label>
</div>
<div class="field-row">
<label>Zone 1 <select id="tzPlanZ1" aria-label="First other time zone"><option value="Europe/London">London (Europe/London)</option><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="America/New_York">New York (America/New_York)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="UTC">UTC</option></select></label>
<label>Zone 2 <select id="tzPlanZ2" aria-label="Second other time zone"><option value="America/New_York">New York (America/New_York)</option><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/London">London (Europe/London)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="UTC">UTC</option></select></label>
<label>Zone 3 <select id="tzPlanZ3" aria-label="Third other time zone"><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/London">London (Europe/London)</option><option value="America/New_York">New York (America/New_York)</option><option value="UTC">UTC</option></select></label>
</div>
<button id="tzPlanBtn" type="button" class="btn-secondary">Show Meeting Time in All Zones</button>
<pre id="tzPlanOutput" class="terminal" aria-live="polite">The meeting time in each zone will appear here.</pre>
<p class="status" id="tzPlanStatus" aria-live="polite"></p>
<h2>Find Overlapping Working Hours</h2>
<p class="tool-note">Finds the hours that are inside 09:00 to 17:00 in both zones on one date.</p>
<div class="field-row">
<label>Date <input id="tzOverlapDate" type="date" aria-label="Overlap date"></label>
<label>Zone A <select id="tzOverlapA" aria-label="First zone for overlap"><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="Europe/London">London (Europe/London)</option><option value="America/New_York">New York (America/New_York)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="UTC">UTC</option></select></label>
<label>Zone B <select id="tzOverlapB" aria-label="Second zone for overlap"><option value="Europe/London">London (Europe/London)</option><option value="Asia/Karachi">Pakistan Time (PKT) (Asia/Karachi)</option><option value="America/New_York">New York (America/New_York)</option><option value="Asia/Dubai">Dubai (Asia/Dubai)</option><option value="UTC">UTC</option></select></label>
</div>
<button id="tzOverlapBtn" type="button" class="btn-secondary">Find Overlap</button>
<pre id="tzOverlapOutput" class="terminal" aria-live="polite">The overlap will appear here.</pre>
<p class="status" id="tzOverlapStatus" aria-live="polite"></p>
<h2>Save the Converted Time to Your Calendar</h2>
<p class="tool-note">Downloads a calendar file (.ics) for the time you converted above.</p>
<div class="field-row">
<label>Event title <input id="tzIcsTitle" type="text" value="Meeting" aria-label="Event title"></label>
<label>Length (minutes) <input id="tzIcsDuration" type="number" value="60" min="5" step="5" inputmode="numeric" aria-label="Event length in minutes"></label>
</div>
<button id="tzIcsBtn" type="button" class="btn-secondary">Download Calendar File (.ics)</button>
<p class="status" id="tzIcsStatus" aria-live="polite"></p>
</div>''')

# v33: date difference — working days, add/subtract days, live countdown.
ws_replace("tool-datediff", '''<div class="workspace-tool" id="tool-datediff">
<h2>Date Difference</h2>
<div class="field-row">
<label>From <input id="ddFrom" type="date" aria-label="From date"></label>
<label>To <input id="ddTo" type="date" aria-label="To date"></label>
</div>
<label><input id="ddWorking" type="checkbox"> Count working days only (Monday to Friday, skipping Pakistan public holidays 2026)</label>
<button id="ddBtn" type="button" class="btn-primary">Calculate</button>
<pre id="ddOutput" class="terminal" aria-live="polite">The difference will appear here.</pre>
<p class="status" id="ddStatus" aria-live="polite"></p>
<h2>Add or Subtract Days</h2>
<p class="tool-note">Start from a date and add or subtract a number of days.</p>
<div class="field-row">
<label>Start date <input id="ddBase" type="date" aria-label="Start date"></label>
<label>Days to add (use a minus number to subtract) <input id="ddDays" type="number" value="30" step="1" inputmode="numeric" aria-label="Days to add"></label>
</div>
<button id="ddAddBtn" type="button" class="btn-secondary">Add Days</button>
<pre id="ddAddOutput" class="terminal" aria-live="polite">The new date will appear here.</pre>
<p class="status" id="ddAddStatus" aria-live="polite"></p>
<h2>Countdown to a Date</h2>
<p class="tool-note">Counts down live to a date and time you pick.</p>
<div class="field-row">
<label>Target date and time <input id="ddTarget" type="datetime-local" aria-label="Target date and time"></label>
</div>
<button id="ddCountBtn" type="button" class="btn-secondary">Start Countdown</button>
<button id="ddCountStop" type="button" class="btn-secondary">Stop</button>
<pre id="ddCountOutput" class="terminal" aria-live="polite">The countdown will appear here.</pre>
<p class="status" id="ddCountStatus" aria-live="polite"></p>
</div>''')

# v33: TDEE — imperial units, body fat, goal targets, macro split.
ws_replace("tool-tdee", '''<div class="workspace-tool" id="tool-tdee">
<h2>Calorie and TDEE Calculator</h2>
<label>Units <select id="tdeeUnit" aria-label="Units"><option value="metric">Metric (cm and kg)</option><option value="imperial">Imperial (feet, inches and lb)</option></select></label>
<div class="field-row">
<label>Age <input id="tdeeAge" type="number" min="15" max="100" step="1" inputmode="numeric" aria-label="Age in years"></label>
<label>Sex <select id="tdeeSex" aria-label="Sex"><option value="male">Male</option><option value="female">Female</option></select></label>
</div>
<div class="field-row" id="tdeeHeightRow">
<label>Height (cm) <input id="tdeeHeight" type="number" min="100" max="250" step="0.1" inputmode="decimal" aria-label="Height in centimetres"></label>
</div>
<div class="field-row" id="tdeeFeetRow" style="display: none">
<label>Height (feet) <input id="tdeeFeet" type="number" min="3" max="8" step="1" inputmode="numeric" aria-label="Height in feet"></label>
<label>Height (inches) <input id="tdeeInches" type="number" min="0" max="11" step="1" inputmode="numeric" aria-label="Height in inches"></label>
</div>
<div class="field-row" id="tdeeWeightRow">
<label>Weight (kg) <input id="tdeeWeight" type="number" min="30" max="300" step="0.1" inputmode="decimal" aria-label="Weight in kilograms"></label>
</div>
<div class="field-row" id="tdeeLbRow" style="display: none">
<label>Weight (lb) <input id="tdeeLb" type="number" min="60" max="660" step="0.1" inputmode="decimal" aria-label="Weight in pounds"></label>
</div>
<div class="field-row">
<label>Activity level <select id="tdeeActivity" aria-label="Activity level"><option value="1.2">Sedentary (little or no exercise)</option><option value="1.375">Lightly active (1-3 days a week)</option><option value="1.55">Moderately active (3-5 days a week)</option><option value="1.725">Very active (6-7 days a week)</option><option value="1.9">Extra active (physical job)</option></select></label>
<label>Body fat % (optional, for the Katch-McArdle formula) <input id="tdeeBodyFat" type="number" min="3" max="70" step="0.1" inputmode="decimal" aria-label="Body fat percentage"></label>
</div>
<div class="field-row">
<label>Goal <select id="tdeeGoal" aria-label="Goal"><option value="maintain">Stay the same weight</option><option value="lose">Lose weight</option><option value="gain">Gain weight</option></select></label>
<label>Macro split <select id="tdeeMacro" aria-label="Macro split"><option value="balanced">Balanced (30% protein, 40% carbs, 30% fat)</option><option value="high-protein">High protein (40% protein, 30% carbs, 30% fat)</option><option value="low-carb">Low carb (35% protein, 20% carbs, 45% fat)</option></select></label>
</div>
<button id="tdeeBtn" type="button" class="btn-primary">Calculate</button>
<pre id="tdeeOutput" class="terminal" aria-live="polite">Your BMR and TDEE will appear here.</pre>
<p class="status" id="tdeeStatus" aria-live="polite"></p>
</div>''')

# v33: scientific calculator — angle mode, memory, history, new functions.
ws_replace("tool-scientific", '''<div class="workspace-tool" id="tool-scientific">
<h2>Scientific Calculator</h2>
<label>Display <input id="sciDisplay" type="text" readonly value="0" aria-label="Calculator display"></label>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="sin(">sin</button>
<button type="button" class="btn-secondary" data-sci-key="cos(">cos</button>
<button type="button" class="btn-secondary" data-sci-key="tan(">tan</button>
<button type="button" class="btn-secondary" data-sci-key="log(">log</button>
<button type="button" class="btn-secondary" data-sci-key="ln(">ln</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="asin(">sin-1</button>
<button type="button" class="btn-secondary" data-sci-key="acos(">cos-1</button>
<button type="button" class="btn-secondary" data-sci-key="atan(">tan-1</button>
<button type="button" class="btn-secondary" data-sci-key="exp(">exp</button>
<button type="button" class="btn-secondary" data-sci-key="pow10(">10^x</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="sinh(">sinh</button>
<button type="button" class="btn-secondary" data-sci-key="cosh(">cosh</button>
<button type="button" class="btn-secondary" data-sci-key="tanh(">tanh</button>
<button type="button" class="btn-secondary" data-sci-key="cbrt(">cube root</button>
<button type="button" class="btn-secondary" data-sci-key="inv(">1/x</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="sqrt(">sqrt</button>
<button type="button" class="btn-secondary" data-sci-key="^2">x²</button>
<button type="button" class="btn-secondary" data-sci-key="^">^</button>
<button type="button" class="btn-secondary" data-sci-key="pi">π</button>
<button type="button" class="btn-secondary" data-sci-key="e">e</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="7">7</button>
<button type="button" class="btn-secondary" data-sci-key="8">8</button>
<button type="button" class="btn-secondary" data-sci-key="9">9</button>
<button type="button" class="btn-secondary" data-sci-key="/">÷</button>
<button type="button" class="btn-secondary" data-sci-key="(">(</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="4">4</button>
<button type="button" class="btn-secondary" data-sci-key="5">5</button>
<button type="button" class="btn-secondary" data-sci-key="6">6</button>
<button type="button" class="btn-secondary" data-sci-key="*">×</button>
<button type="button" class="btn-secondary" data-sci-key=")">)</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="1">1</button>
<button type="button" class="btn-secondary" data-sci-key="2">2</button>
<button type="button" class="btn-secondary" data-sci-key="3">3</button>
<button type="button" class="btn-secondary" data-sci-key="-">−</button>
<button type="button" class="btn-secondary" data-sci-key="!">!</button>
</div>
<div class="field-row">
<button type="button" class="btn-secondary" data-sci-key="0">0</button>
<button type="button" class="btn-secondary" data-sci-key=".">.</button>
<button type="button" class="btn-secondary" data-sci-key="%">%</button>
<button type="button" class="btn-secondary" data-sci-key="+">+</button>
<button type="button" class="btn-secondary" id="sciBack">Back</button>
</div>
<div class="field-row">
<button id="sciClear" type="button" class="btn-secondary">C</button>
<button id="sciEquals" type="button" class="btn-primary">=</button>
<button id="sciAngleBtn" type="button" class="btn-secondary">DEG</button>
<button id="sciMPlus" type="button" class="btn-secondary">M+</button>
<button id="sciMR" type="button" class="btn-secondary">MR</button>
<button id="sciMC" type="button" class="btn-secondary">MC</button>
<button id="sciAns" type="button" class="btn-secondary">Ans</button>
</div>
<pre id="sciOutput" class="terminal">Result will appear here.</pre>
<p class="status" id="sciStatus"></p>
<h2>History</h2>
<p class="tool-note">Tap a past calculation to use it again. The last 10 are kept.</p>
<div id="sciHistory" class="field-row" aria-live="polite">No calculations yet.</div>
</div>''')

# New Pakistan tools: workspaces + tool entries
# Pakistan tool entries now live in data/tools.json (category "pakistan").
# Their workspace HTML stays in PAKISTAN_WS below.
PAKISTAN_WS = {
"tool-land": '''<div class="workspace-tool" id="tool-land">
<h2>Land Converter</h2>
<label>Area <input id="landValue" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 1"></label>
<label>From <select id="landFrom"><option value="marla">Marla</option><option value="kanal" selected>Kanal</option><option value="acre">Acre</option><option value="sqft">Square feet</option><option value="sqyd">Square yards</option><option value="sqm">Square metres</option><option value="bigha">Bigha (Punjab)</option><option value="guntha">Guntha</option><option value="cent">Cent</option><option value="ropani">Ropani (Nepal)</option><option value="perch">Perch</option><option value="hectare">Hectare</option><option value="sarsai">Sarsai</option></select></label>
<label>Marla size <select id="landMarla"><option value="revenue">Revenue marla (272.25 sq ft, land records)</option><option value="society">Housing-society marla (225 sq ft, DHA and Bahria)</option><option value="scheme">Some schemes (250 sq ft)</option><option value="custom">Custom size (type it below)</option></select></label>
<label>Custom marla size in sq ft (only for the custom choice) <input id="landCustomMarla" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 272.25"></label>
<h2>From Length and Width</h2>
<p class="tool-note">Or work out a plot's area from its length and width in feet.</p>
<div class="field-row"><label>Length (feet) <input id="landLength" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 60"></label><label>Width (feet) <input id="landWidth" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 90"></label></div>
<h2>Price Estimate</h2>
<p class="tool-note">Optional. Uses the rate you type only; it is not a market price.</p>
<label>Rate per marla (Rs) <input id="landRate" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 500000"></label>
<button id="landBtn" type="button" class="btn-primary">Convert Land Area</button>
<pre id="landOutput" class="terminal" aria-live="polite">The converted areas will appear here.</pre>
<p class="status" id="landStatus" aria-live="polite"></p>
<p class="file-limit-note">There is no single provincial marla. The revenue marla is 272.25 sq ft (9 sarsai, 5.5 ft karam) and is used in land records. Housing societies such as DHA and Bahria use a 225 sq ft marla. Sindh mostly sells land in square yards, not marla.</p>
</div>''',
"tool-tax": '''<div class="workspace-tool" id="tool-tax">
<h2>Pakistan Salary Tax Calculator</h2>
<label>Tax year <select id="taxYear"><option>Loading tax slabs...</option></select></label>
<label>Monthly salary (Rs) <input id="taxMonthly" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 200000"></label>
<label><input id="taxCompareYears" type="checkbox"> Compare Tax Year 2026 vs 2027</label>
<label><input id="taxCompareSalary" type="checkbox"> Compare with a second salary</label>
<label>Second monthly salary (Rs) <input id="taxMonthly2" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 300000"></label>
<button id="taxBtn" type="button" class="btn-primary">Calculate Tax</button>
<pre id="taxOutput" class="terminal" aria-live="polite">Your tax estimate will appear here.</pre>
<p class="tax-source" id="taxSource"></p>
<div id="taxBreakdown"></div>
<div id="taxCompare"></div>
<p class="status" id="taxStatus" aria-live="polite"></p>
<p class="file-limit-note">Estimate only, using FBR slabs for salaried individuals. Not tax advice.</p>
</div>''',
"tool-zakat": '''<div class="workspace-tool" id="tool-zakat">
<h2>Zakat Calculator</h2>
<label>Currency of your amounts <select id="zakatCurrency"><option value="pkr">Pakistani rupees (Rs)</option><option value="usd">US dollars (converted at the rate you type below)</option></select></label>
<label>Exchange rate: Rs per US dollar (only for US dollars) <input id="zakatFxRate" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 280"></label>
<div class="field-row"><label>Cash and bank <input id="zakatCash" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label><label>Debts to subtract <input id="zakatDebts" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label></div>
<div class="field-row"><label>Gold (tola) <input id="zakatGold" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label><label>Gold rate per tola (Rs) <input id="zakatGoldRate" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label></div>
<div class="field-row"><label>Silver (tola) <input id="zakatSilver" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label><label>Silver rate per tola (Rs) <input id="zakatSilverRate" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label></div>
<div class="field-row"><label>Trade goods, stock value <input id="zakatTrade" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label><label>Shares, current value <input id="zakatShares" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label></div>
<div class="field-row"><label>Foreign currency held <input id="zakatForex" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label><label>Rate per unit in Rs <input id="zakatForexRate" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label></div>
<label>Loans given to others (money you expect back) <input id="zakatLoans" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" value="0"></label>
<label>Nisab to use <select id="zakatNisabMode"><option value="silver">Silver nisab (52.5 tola silver)</option><option value="gold">Gold nisab (7.5 tola gold)</option></select></label>
<label>Custom nisab in Rs (optional, overrides the choice above) <input id="zakatNisab" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Leave empty to use the rate-based nisab"></label>
<label>Date your wealth first reached the nisab (optional, for the lunar-year reminder) <input id="zakatHawlDate" type="date"></label>
<button id="zakatBtn" type="button" class="btn-primary">Calculate Zakat</button>
<pre id="zakatOutput" class="terminal" aria-live="polite">Your Zakat estimate will appear here.</pre>
<p class="status" id="zakatStatus" aria-live="polite"></p>
<p class="file-limit-note">Estimate only, not religious advice. Nisab is 7.5 tola gold or 52.5 tola silver. The government bank-deduction nisab for Ramadan 2026 was reported as Rs 503,529, but that figure was not directly verified from an official source, and the government re-notifies it every year — verify before relying on it.</p>
</div>''',
"tool-amountwords": '''<div class="workspace-tool" id="tool-amountwords">
<h2>Amount to Words</h2>
<label>Amount <input id="amountWordsInput" type="text" placeholder="Example: 125000"></label>
<div class="field-row"><label>Currency <select id="atwCurrency"><option value="pkr">Pakistani rupees (Rs)</option><option value="usd">US dollars</option><option value="gbp">British pounds</option><option value="aed">UAE dirhams</option></select></label><label>Paise handling <select id="atwPaisa"><option value="exact">Exact paise</option><option value="round">Round to the nearest rupee</option><option value="down">Ignore the paise</option></select></label></div>
<button id="amountWordsBtn" type="button" class="btn-primary">Write in Words</button>
<div id="amountWordsOutput" class="terminal" aria-live="polite">The amount in words will appear here.</div>
<button id="atwCopyBtn" type="button" class="btn-secondary">Copy Both Lines</button>
<h2>Cheque Line</h2>
<p class="tool-note">Optional. Fill in the payee and date to get a cheque line you can copy.</p>
<div class="field-row"><label>Payee name <input id="atwPayee" type="text" placeholder="Example: Ahmed Khan"></label><label>Date <input id="atwDate" type="date"></label></div>
<pre id="amountWordsCheque" class="terminal" aria-live="polite">The cheque line will appear here.</pre>
<button id="atwCopyChequeBtn" type="button" class="btn-secondary">Copy Cheque Line</button>
<p class="status" id="amountWordsStatus" aria-live="polite"></p>
</div>''',
"tool-urducount": '''<div class="workspace-tool" id="tool-urducount">
<h2>Urdu Word Counter</h2>
<label>Urdu text <textarea id="urduCounterInput" rows="6" dir="rtl" lang="ur" placeholder="یہاں اردو متن لکھیں..."></textarea></label>
<button id="urduCounterBtn" type="button" class="btn-primary">Count Words</button>
<pre id="urduCounterOutput" class="terminal" aria-live="polite">The count will appear here.</pre>
<p class="status" id="urduCounterStatus" aria-live="polite"></p>
</div>''',
"tool-merit": '''<div class="workspace-tool" id="tool-merit">
<h2>Percentage &amp; Merit Calculator</h2>
<p class="file-limit-note">Enter up to 5 parts. Weights must add up to 100%.</p>
<div class="field-row"><label>Part 1 obtained <input id="meritObtained1" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 1 total <input id="meritTotal1" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 1 weight % <input id="meritWeight1" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label></div>
<div class="field-row"><label>Part 2 obtained <input id="meritObtained2" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 2 total <input id="meritTotal2" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 2 weight % <input id="meritWeight2" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label></div>
<div class="field-row"><label>Part 3 obtained <input id="meritObtained3" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 3 total <input id="meritTotal3" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 3 weight % <input id="meritWeight3" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label></div>
<div class="field-row"><label>Part 4 obtained <input id="meritObtained4" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 4 total <input id="meritTotal4" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 4 weight % <input id="meritWeight4" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label></div>
<div class="field-row"><label>Part 5 obtained <input id="meritObtained5" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 5 total <input id="meritTotal5" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label><label>Part 5 weight % <input id="meritWeight5" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done"></label></div>
<button id="meritBtn" type="button" class="btn-primary">Calculate Aggregate</button>
<pre id="meritOutput" class="terminal" aria-live="polite">Your aggregate will appear here.</pre>
<p class="status" id="meritStatus" aria-live="polite"></p>
<h2>What Do I Need in the Last Part?</h2>
<p class="tool-note">Fill in parts 1 to 4 above, then enter your target aggregate and the last part's total and weight.</p>
<div class="field-row"><label>Target aggregate % <input id="meritTarget" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 85"></label><label>Last part total marks <input id="meritRevTotal" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 1100"></label><label>Last part weight % <input id="meritRevWeight" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 50"></label></div>
<button id="meritRevBtn" type="button" class="btn-secondary">Work Out the Marks I Need</button>
<pre id="meritRevOutput" class="terminal" aria-live="polite">The marks you need will appear here.</pre>
<p class="status" id="meritRevStatus" aria-live="polite"></p>
<h2>Percentage to GPA</h2>
<p class="tool-note">A common 4.0 conversion, not an official scale. Universities set their own grade boundaries, so check your university's official policy.</p>
<div class="field-row"><label>Percentage <input id="meritGpaPct" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 87"></label><label>Or GPA (0 to 4.0) <input id="meritGpaVal" type="text" inputmode="decimal" autocomplete="off" enterkeyhint="done" placeholder="Example: 3.5"></label></div>
<button id="meritGpaBtn" type="button" class="btn-secondary">Convert</button>
<pre id="meritGpaOutput" class="terminal" aria-live="polite">The conversion will appear here.</pre>
<p class="status" id="meritGpaStatus" aria-live="polite"></p>
</div>''',
}

# ---- Assemble the full tool list: 62 + 6 Pakistan, Excel split into 5 ----
# Excel remap no longer needed: the registry already carries the final
# workspace ids and slugs for the five Excel wizards.
assert LITERAL_WS == set(EXCEL_WS) | set(PAKISTAN_WS), "LITERAL_WS out of sync"


def _workspace_html(wid):
    if wid in WORKSPACES:
        return WORKSPACES[wid]
    if wid in EXCEL_WS:
        return EXCEL_WS[wid]
    return PAKISTAN_WS[wid]


# Internal tool dicts, built from the registry in registry order (the order
# the homepage and /tools index list tools in). "name"/"desc" are the
# registry's title.en / short.en, kept under the old keys so the page
# builders below are unchanged.
ALL_TOOLS = []
for e in REGISTRY:
    ALL_TOOLS.append({
        "slug": e["slug"], "workspace": e["workspace"],
        "name": e["title"]["en"], "desc": e["short"]["en"],
        "category": e["category"], "group": e.get("group", ""),
        "icon": e["icon"], "tool_ws": _workspace_html(e["workspace"]),
    })
assert len({t["slug"] for t in ALL_TOOLS}) == len(ALL_TOOLS), "duplicate slugs"

# Per-tool JS hashes are added in main() (below), after split-app.py has
# written tools/<slug>.js: one tools/<slug>.js per tool. The 10 category
# bundles from v9-v11 are gone.

# Library needs per workspace (pinned versions in app.js LIB_URLS)
# Library needs per workspace now live in data/tools.json ("libs").
LIB_MAP = {e["workspace"]: list(e["libs"]) for e in REGISTRY}
LIB_SCRIPT = {
 "pdf-lib": '<script defer src="https://cdn.jsdelivr.net/npm/pdf-lib@1.17.1/dist/pdf-lib.min.js" integrity="' + SRI["pdf-lib"] + '" crossorigin="anonymous"></script>',
 "pdfjs": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js" integrity="' + SRI["pdfjs"] + '" crossorigin="anonymous"></script>',
 "xlsx": '<script defer src="https://cdn.jsdelivr.net/npm/xlsx@0.18.5/dist/xlsx.full.min.js" integrity="' + SRI["xlsx"] + '" crossorigin="anonymous"></script>',
 "jszip": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js" integrity="' + SRI["jszip"] + '" crossorigin="anonymous"></script>',
 "mammoth": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/mammoth/1.6.0/mammoth.browser.min.js" integrity="' + SRI["mammoth"] + '" crossorigin="anonymous"></script>',
 "docx": '<script defer src="https://cdn.jsdelivr.net/npm/docx@8.5.0/build/index.umd.js" integrity="' + SRI["docx"] + '" crossorigin="anonymous"></script>',
 "pptxgenjs": '<script defer src="https://cdn.jsdelivr.net/npm/pptxgenjs@3.12.0/dist/pptxgen.bundle.js" integrity="' + SRI["pptxgenjs"] + '" crossorigin="anonymous"></script>',
 "tesseract": '<script defer src="https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js" integrity="' + SRI["tesseract"] + '" crossorigin="anonymous"></script>',
 "qrcode": '<script defer src="https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js" integrity="' + SRI["qrcode"] + '" crossorigin="anonymous"></script>',
 "jspdf": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js" integrity="' + SRI["jspdf"] + '" crossorigin="anonymous"></script>',
 "js-yaml": '<script defer src="https://cdn.jsdelivr.net/npm/js-yaml@4.1.0/dist/js-yaml.min.js" integrity="' + SRI["js-yaml"] + '" crossorigin="anonymous"></script>',
 "md5": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/spark-md5/3.0.2/spark-md5.min.js" integrity="' + SRI["md5"] + '" crossorigin="anonymous"></script>',
 "jsonrepair": '<script defer src="https://cdn.jsdelivr.net/npm/jsonrepair@3.11.0/lib/umd/jsonrepair.min.js" integrity="' + SRI["jsonrepair"] + '" crossorigin="anonymous"></script>',
 "ajv2020": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/ajv/8.17.1/ajv2020.min.js" integrity="' + SRI["ajv2020"] + '" crossorigin="anonymous"></script>',
 # jsonpath-plus ships no classic-script UMD .js build (only ESM .js and UMD
 # .cjs, which jsDelivr serves as application/node and browsers refuse).
 # So it loads as an ESM module script with SRI, plus a tiny bridge module
 # (assets/js/jsonpath-bridge.js, same-origin and content-hashed) that
 # imports the same URL (the browser reuses the SRI-verified module fetch)
 # and exposes it as window.JSONPath. The bridge is an external file, not
 # an inline script, because the enforced CSP has no 'unsafe-inline' and
 # would block an inline module script.
 "jsonpath-plus": '<script type="module" src="https://cdn.jsdelivr.net/npm/jsonpath-plus@10.3.0/dist/index-browser-esm.min.js" integrity="' + SRI["jsonpath-plus"] + '" crossorigin="anonymous"></script><script type="module" src="' + HASHED["jsonpath-bridge"] + '"></script>',
 "marked": '<script defer src="https://cdn.jsdelivr.net/npm/marked@15.0.12/marked.min.js" integrity="' + SRI["marked"] + '" crossorigin="anonymous"></script>',
 "marked-footnote": '<script defer src="https://cdn.jsdelivr.net/npm/marked-footnote@1.3.0/dist/index.umd.js" integrity="' + SRI["marked-footnote"] + '" crossorigin="anonymous"></script>',
 "forge": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/forge/1.3.1/forge.min.js" integrity="' + SRI["forge"] + '" crossorigin="anonymous"></script>',
 "jspdf-autotable": '<script defer src="https://cdn.jsdelivr.net/npm/jspdf-autotable@3.8.4/dist/jspdf.plugin.autotable.js" integrity="' + SRI["jspdf-autotable"] + '" crossorigin="anonymous"></script>',
 "html2canvas": '<script defer src="https://cdn.jsdelivr.net/npm/html2canvas@1.4.1/dist/html2canvas.min.js" integrity="' + SRI["html2canvas"] + '" crossorigin="anonymous"></script>',
 "chartjs": '<script defer src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.js" integrity="' + SRI["chartjs"] + '" crossorigin="anonymous"></script>',
 "papaparse": '<script defer src="https://cdn.jsdelivr.net/npm/papaparse@5.5.3/papaparse.min.js" integrity="' + SRI["papaparse"] + '" crossorigin="anonymous"></script>',
 "formula-parser": '<script defer src="https://cdn.jsdelivr.net/npm/fast-formula-parser@1.0.19/build/parser.min.js" integrity="' + SRI["formula-parser"] + '" crossorigin="anonymous"></script>',
 "utif": '<script defer src="https://cdn.jsdelivr.net/npm/utif@3.1.0/UTIF.js" integrity="' + SRI["utif"] + '" crossorigin="anonymous"></script>',
 "exifr": '<script defer src="https://cdn.jsdelivr.net/npm/exifr@7.1.3/dist/full.umd.js" integrity="' + SRI["exifr"] + '" crossorigin="anonymous"></script>',
 "cropperjs": '<script defer src="https://cdn.jsdelivr.net/npm/cropperjs@1.6.2/dist/cropper.min.js" integrity="' + SRI["cropperjs"] + '" crossorigin="anonymous"></script>',
 "pako": '<script defer src="https://cdn.jsdelivr.net/npm/pako@2.1.0/dist/pako.min.js" integrity="' + SRI["pako"] + '" crossorigin="anonymous"></script>',
 "upng": '<script defer src="https://cdn.jsdelivr.net/npm/upng-js@2.1.0/UPNG.js" integrity="' + SRI["upng"] + '" crossorigin="anonymous"></script>',
 "colorthief": '<script defer src="https://cdn.jsdelivr.net/npm/colorthief@2.4.0/dist/color-thief.umd.js" integrity="' + SRI["colorthief"] + '" crossorigin="anonymous"></script>',
 "jsqr": '<script defer src="https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.js" integrity="' + SRI["jsqr"] + '" crossorigin="anonymous"></script>',
 "zxcvbn": '<script defer src="https://cdn.jsdelivr.net/npm/zxcvbn@4.4.2/dist/zxcvbn.js" integrity="' + SRI["zxcvbn"] + '" crossorigin="anonymous"></script>',
 "dompurify": '<script defer src="https://cdn.jsdelivr.net/npm/dompurify@3.5.0/dist/purify.min.js" integrity="' + SRI["dompurify"] + '" crossorigin="anonymous"></script>',
 "highlight": '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.12.0/highlight.min.js" integrity="' + SRI["highlight"] + '" crossorigin="anonymous"></script>',
 "hashwasm": '<script defer src="https://cdn.jsdelivr.net/npm/hash-wasm@4.13.0/dist/index.umd.min.js" integrity="' + SRI["hashwasm"] + '" crossorigin="anonymous"></script>',
 # diff-match-patch is VENDORED, not CDN: the published npm file ends with
 # five unguarded "module.exports = ..." lines, which throw "ReferenceError:
 # module is not defined" at the end of every browser page load (and trip
 # the site's anonymous error counter). The vendored copy in
 # assets/js/diff-match-patch.js is the same 1.0.5 file with only those five
 # lines removed; it is content-hashed like the other local scripts, and
 # the CDN URL stays as the loadLibrary fallback in app.js (LIB_URLS).
 "diff-match-patch": '<script defer src="' + HASHED["diff-match-patch"] + '"></script>',
}

# Preconnect hosts (Phase 4.3): one <link rel="preconnect"> per CDN host a
# tool page actually loads libraries from (see tool_page).
LIB_HOST = {
 "pdf-lib": "https://cdn.jsdelivr.net", "xlsx": "https://cdn.jsdelivr.net",
 "docx": "https://cdn.jsdelivr.net", "pptxgenjs": "https://cdn.jsdelivr.net",
 "tesseract": "https://cdn.jsdelivr.net", "pdfjs": "https://cdnjs.cloudflare.com",
 "jszip": "https://cdnjs.cloudflare.com", "mammoth": "https://cdnjs.cloudflare.com",
 "qrcode": "https://cdn.jsdelivr.net", "jspdf": "https://cdnjs.cloudflare.com",
 "js-yaml": "https://cdn.jsdelivr.net", "md5": "https://cdnjs.cloudflare.com",
 "jsonrepair": "https://cdn.jsdelivr.net", "ajv2020": "https://cdnjs.cloudflare.com",
 "jsonpath-plus": "https://cdn.jsdelivr.net",
 "marked": "https://cdn.jsdelivr.net", "marked-footnote": "https://cdn.jsdelivr.net",
 "forge": "https://cdnjs.cloudflare.com",
 "jspdf-autotable": "https://cdn.jsdelivr.net",
 "html2canvas": "https://cdn.jsdelivr.net",
 "chartjs": "https://cdn.jsdelivr.net",
 "papaparse": "https://cdn.jsdelivr.net",
 "formula-parser": "https://cdn.jsdelivr.net",
 "utif": "https://cdn.jsdelivr.net",
 "exifr": "https://cdn.jsdelivr.net",
 "cropperjs": "https://cdn.jsdelivr.net",
 "pako": "https://cdn.jsdelivr.net",
 "upng": "https://cdn.jsdelivr.net",
 "colorthief": "https://cdn.jsdelivr.net",
 "jsqr": "https://cdn.jsdelivr.net",
 "zxcvbn": "https://cdn.jsdelivr.net",
 "dompurify": "https://cdn.jsdelivr.net",
 "highlight": "https://cdnjs.cloudflare.com",
 "hashwasm": "https://cdn.jsdelivr.net",
}

def esc(x): return html.escape(str(x), quote=True)
def tool_url(t): return SITE_URL + "/tools/" + t["slug"]
def content_for(t):
    c = CONTENT.get(t["slug"], {})
    name, desc = t["name"], t["desc"]
    use = c.get("use", "Use " + name + " when you need to " + desc[0].lower() + desc[1:] + " It is made for that one job, and it does it in your browser, so you do not have to install anything or create an account. People use it at work, at home and at school, whenever the job comes up and a quick, free tool is what they need.")
    tip = c.get("tip", "Start with a small file or a short piece of text the first time, so you can see how the result looks. Once you are happy with it, use the tool on your real file.")
    limit = c.get("limit", "This tool works in your browser, so it is limited by what a browser can do. Very large files may take a while, and the result is a browser-made file, not a desktop program's output. Check the result before you rely on it.")
    example = c.get("example", "Try it once with a sample file and you will see the result in under a minute.")
    faq_extra = c.get("faq", [])
    return use, tip, limit, example, faq_extra

def faq_list(t, use, tip, limit):
    name = t["name"]
    # Only the tool's own FAQs from the registry content (exactly 4 per
    # tool). The generic "Is it free?" / "Do my files leave my browser?"
    # questions used to be templated onto every page; they are gone now, so
    # each page shows only its own questions, visible and in the JSON-LD.
    # The two remaining generic entries are filler only for a tool with
    # fewer than 4 registry FAQs, and the list is capped at 4 total.
    faqs = list(content_for(t)[4])
    faqs += [
        ("How do I use " + name + "?", "Open the tool on this page and follow the steps under How to use, then download or copy your result."),
        ("What are the limits of " + name + "?", limit),
    ]
    return faqs[:4]

# Specific steps per tool (Phase 3.5): they name the real buttons and fields
# on the page. Tools not listed here fall back to the category steps below.
# Specific steps now live in data/tools.json ("steps").
STEPS = {e["slug"]: list(e["steps"]) for e in REGISTRY if "steps" in e}
# Related tools by workflow (Phase 3.5), not just by category.
# Curated related tools now live in data/tools.json ("related").
RELATED = {e["slug"]: list(e["related"]) for e in REGISTRY if "related" in e}
def related_tools(t):
    curated = [next((x for x in ALL_TOOLS if x["slug"] == s), None) for s in RELATED.get(t["slug"], [])]
    curated = [x for x in curated if x]
    if curated:
        return curated[:4]
    same = [x for x in ALL_TOOLS if x["category"] == t["category"] and x["slug"] != t["slug"]]
    others = [x for x in ALL_TOOLS if x["category"] != t["category"]]
    return (same + others)[:4]

# Mega-menu top tools per category (Global shell, design brief 2.4).
MEGA_TOP = {
    "ai": ["local-summarizer", "translate-helper", "paraphrasing-tool", "grammar-checker", "cover-letter-generator"],
    "pdf": ["merge-pdf", "compress-pdf", "split-pdf"],
    "image": ["image-compressor", "image-resizer", "image-converter"],
    "convert": ["pdf-to-word", "pdf-to-excel", "word-to-pdf"],
    "text": ["word-frequency", "markdown-previewer", "character-counter"],
    "calculators": ["percentage-calculator", "loan-emi-calculator", "age-calculator"],
    "developer": ["json-formatter", "base64", "text-diff-checker"],
    "excel": ["formula-generator", "vba-macro-writer", "regex-creator"],
    "business": ["invoice-generator", "resume-builder"],
    "everyday": ["qr-code-generator", "password-generator", "word-counter"],
    "design": ["color-palette"],
}
MEGA_CATS = ["ai", "pdf", "image", "convert", "text", "calculators", "developer", "excel", "business", "everyday", "design"]

def site_header(active="", lang_href="/ur/", lang_label="اردو", lang_lang="ur"):
    def cur(page):
        return ' aria-current="page"' if active == page else ""
    brand_cur = ' aria-current="page"' if active == "home" else ""
    # Mega-menu: one column per tool category (Pakistan lives under
    # Country tools, not here). Top 3 tools + "See all N tools".
    mega_cols = []
    for cat in MEGA_CATS:
        tools = [t for t in ALL_TOOLS if t["category"] == cat]
        top = [next(t for t in tools if t["slug"] == s) for s in MEGA_TOP[cat]]
        mega_cols.append('<div class="mega-col"><p class="mega-col-title"><a href="' + HUB_URLS[cat] + '">' + CAT_LABELS[cat] + '</a></p><ul>'
            + "".join('<li><a href="/tools/%s" role="menuitem">%s</a></li>' % (t["slug"], esc(t["name"])) for t in top)
            + '<li><a href="' + HUB_URLS[cat] + '" role="menuitem" class="mega-seeall">' + see_all_label(len(tools)) + ' \u2192</a></li></ul></div>')
    # Globe panel (design brief 2.4): Language / Region / Units / Paper size.
    # Defaults come from navigator.language and the timezone (JS); choices
    # are remembered in localStorage. No IP or geo lookup is ever used.
    g = STRINGS["globe"]
    def sel_options(opts):
        return "".join('<option value="%s">%s</option>' % (v, esc(l)) for v, l in opts)
    globe_panel = ('<div class="globe-panel" id="globePanel" hidden><p class="globe-title">' + esc(g["title"]) + '</p>'
        '<label for="prefLanguage">' + esc(g["language"]) + '</label><select id="prefLanguage">' + sel_options(list(g["languageOptions"].items())) + '</select>'
        '<label for="prefRegion">' + esc(g["region"]) + '</label><select id="prefRegion">' + sel_options([("global", g["regionOptions"]["global"]), ("pk", g["regionOptions"]["pk"]), ("in", g["regionOptions"]["in"]), ("ae", g["regionOptions"]["ae"]), ("uk", g["regionOptions"]["uk"]), ("us", g["regionOptions"]["us"])]) + '</select>'
        '<label for="prefUnits">' + esc(g["units"]) + '</label><select id="prefUnits">' + sel_options([("metric", g["unitsOptions"]["metric"]), ("imperial", g["unitsOptions"]["imperial"])]) + '</select>'
        '<label for="prefPaper">' + esc(g["paper"]) + '</label><select id="prefPaper">' + sel_options([("a4", g["paperOptions"]["a4"]), ("letter", g["paperOptions"]["letter"])]) + '</select>'
        '<p class="globe-note">' + esc(g["note"]) + '</p></div>')
    # Header search dropdown (Global shell): searches every tool from the
    # search index, on any page. The homepage keeps its own big search box.
    hs = STRINGS["headerSearch"]
    header_search = ('<div class="header-search" id="headerSearch" hidden><label class="sr-only" for="headerSearchInput">' + esc(hs["placeholder"]) + '</label>'
        '<input id="headerSearchInput" type="search" placeholder="' + esc(hs["placeholder"]) + '" autocomplete="off">'
        '<div id="headerSearchResults" class="header-search-results" role="listbox" aria-label="Search results"><p class="header-search-hint">' + esc(hs["hint"]) + '</p></div></div>')
    mobile_links = "".join('<a href="%s">%s</a>' % (HUB_URLS[c], CAT_LABELS[c]) for c in MEGA_CATS)
    return ('<header class="site-header"><div class="header-inner">'
    '<a class="brand" href="/"'+brand_cur+'><svg class="brand-mark" viewBox="0 0 40 40" width="34" height="34" aria-hidden="true" focusable="false"><rect width="40" height="40" rx="8"/><text x="20" y="27" text-anchor="middle">AK</text></svg><span>AK Premium</span><span class="brand-tag">Free tools. Private by design.</span>' + ('<span class="home-local-pill">100% Local &amp; Private</span>' if active == "home" else '') + '</a>'
    '<nav class="main-nav" aria-label="Main navigation">'
    '<div class="nav-drop nav-drop--mega"><button type="button" class="nav-btn" id="toolsMenuBtn" aria-expanded="false" aria-haspopup="true">Tools</button>'
    '<div class="nav-menu nav-menu--mega" id="toolsMenu" role="menu" aria-label="Tool categories">'
    '<a href="/tools" role="menuitem" class="mega-all">All tools</a>'
    '<div class="mega-grid">' + "".join(mega_cols) + '</div></div></div>'
    '<a class="nav-btn nav-desktop" href="/#section-country"'+cur("country")+'>' + ("Pakistan Pack" if active == "home" else "Country tools") + '</a>'
    '<a class="nav-btn nav-desktop" href="/about"'+cur("about")+'>About</a>'
    '<a class="nav-btn nav-desktop" href="/contact"'+cur("contact")+'>Contact</a>'
    '<a class="nav-btn nav-desktop nav-lang" href="'+lang_href+'" lang="'+lang_lang+'">'+lang_label+'</a>'
        + '<button type="button" class="nav-icon" id="headerSearchBtn" aria-label="Search tools" aria-expanded="false" aria-haspopup="true"><svg aria-hidden="true"><use href="#i-search"/></svg></button>'
    '<button type="button" class="nav-icon" id="globeBtn" aria-label="' + ("Settings: language, region, units and paper size" if active == "home" else "Language and region") + '" aria-expanded="false" aria-haspopup="true">' + ('<span aria-hidden="true">\u2699</span>' if active == "home" else '<svg aria-hidden="true"><use href="#i-globe"/></svg>') + '</button>'
    '<button type="button" class="theme-toggle" id="darkModeToggle" aria-label="Dark mode" aria-pressed="false"><svg class="theme-icon--moon" aria-hidden="true"><use href="#i-moon"/></svg><svg class="theme-icon--sun" aria-hidden="true"><use href="#i-sun"/></svg></button>'
    '<button type="button" class="nav-burger" id="navBurger" aria-expanded="false" aria-controls="mobileMenu" aria-label="Menu"><svg aria-hidden="true"><use href="#i-menu"/></svg></button>'
    '</nav>' + header_search + globe_panel + '</div></header>'
    '<div class="mobile-menu" id="mobileMenu" hidden><div class="mobile-menu-head"><span>AK Premium</span>'
    '<button type="button" class="nav-icon" id="mobileMenuClose" aria-label="Close menu"><svg aria-hidden="true"><use href="#i-x"/></svg></button></div>'
    '<a href="/tools">All tools</a>' + mobile_links
    + '<a href="/#section-country">Country tools</a><a href="/about">About</a><a href="/contact">Contact</a><a href="/privacy">Privacy Policy</a><a href="'+lang_href+'" lang="'+lang_lang+'">'+lang_label+'</a></div>')
FOOTER = '''<footer class="site-footer"><div class="footer-inner"><div class="footer-col"><h3>Tools</h3><ul><li><a href="/ai-tools">AI Tools</a></li><li><a href="/pdf-tools">PDF Tools</a></li><li><a href="/image-tools">Image Tools</a></li><li><a href="/convert-tools">Convert</a></li><li><a href="/calculators">Calculators</a></li><li><a href="/developer-tools">Developer Tools</a></li><li><a href="/excel-tools">Excel Tools</a></li><li><a href="/business-tools">Business Tools</a></li><li><a href="/tools">All tools</a></li></ul></div><div class="footer-col"><h3>Country tools</h3><ul><li><a href="/country/pakistan">Pakistan tools</a></li></ul></div><div class="footer-col"><h3>Company</h3><ul><li><a href="/about">About</a></li><li><a href="/contact">Contact</a></li><li><a href="/whats-new">What&rsquo;s new</a></li></ul></div><div class="footer-col"><h3>Legal</h3><ul><li><a href="/privacy">Privacy Policy</a></li><li><a href="/cookies">Cookie Policy</a></li><li><a href="/terms">Terms of Service</a></li><li><a href="/disclaimer">Disclaimer</a></li><li><a href="/dmca">DMCA</a></li><li><a href="/licenses">Licenses</a></li></ul></div></div><div class="footer-bottom"><p>&copy; 2026 AK Premium. Free tools, private by design. Files are processed in your browser and are not uploaded to an AK Premium server.</p></div></footer>'''
CONSENT = '''<div class="consent-banner" id="consentBanner" hidden><p>AK Premium uses cookies for ads and analytics only if you accept. Your files are processed in your browser and are never uploaded. <a href="/privacy">Read the Privacy Policy</a>.</p><button type="button" class="btn-primary" id="consentAccept">Accept</button><button type="button" class="btn-secondary" id="consentReject">Reject</button><button type="button" class="consent-dismiss" id="consentDismiss" aria-label="Close">&times;</button></div>'''
AD_SLOT = '<div class="ad-slot ad-slot-%s" data-ad-slot="%s" role="complementary" aria-label="Advertisement"></div>'

def page_head(title, description, canonical, og_type="website", extra="", body_class="", lang="en", dir="ltr", body_extra=""):
    # Theme init (Phase 4.2, CSP): an external script, not an inline one, so
    # the enforced policy needs no 'unsafe-inline'. It loads synchronously
    # in <head> before the stylesheet, so the page never flashes the wrong
    # theme. Saved choice ("ak-theme") wins, else the OS setting.
    return ('<!DOCTYPE html>\n<html lang="' + lang + '" dir="' + dir + '">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
    + '<script src="' + HASHED["theme-init"] + '"></script>\n'
    + '<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">\n<meta name="theme-color" content="#0b1220" media="(prefers-color-scheme: dark)">\n'
    '<title>' + esc(title) + '</title>\n<meta name="description" content="' + esc(description) + '">\n'
    '<link rel="canonical" href="' + esc(canonical) + '">\n'
    '<meta property="og:title" content="' + esc(title) + '">\n<meta property="og:description" content="' + esc(description) + '">\n'
    '<meta property="og:type" content="' + og_type + '">\n<meta property="og:url" content="' + esc(canonical) + '">\n<meta property="og:site_name" content="' + esc(SITE_NAME) + '">\n'
    '<meta property="og:image" content="' + SITE_URL + '/assets/og-image.png">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n<meta property="og:locale" content="' + ("ur_PK" if lang == "ur" else "en_US") + '">\n'
    '<meta name="twitter:card" content="summary_large_image">\n<meta name="twitter:title" content="' + esc(title) + '">\n<meta name="twitter:description" content="' + esc(description) + '">\n<meta name="twitter:image" content="' + SITE_URL + '/assets/og-image.png">\n'
    '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
    '<link rel="icon" href="/favicon-32x32.png" sizes="32x32" type="image/png">\n'
    '<link rel="icon" href="/favicon-16x16.png" sizes="16x16" type="image/png">\n'
    '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
    '<link rel="manifest" href="/site.webmanifest">\n'
    '<link rel="preload" href="' + FONT_HASHED["inter-var"] + '" as="font" type="font/woff2" crossorigin>\n'
    '<link rel="preload" href="' + FONT_HASHED["plus-jakarta-var"] + '" as="font" type="font/woff2" crossorigin>\n'
    '<link rel="stylesheet" href="' + HASHED["styles"] + '">\n' + extra + '</head>\n<body' + (' class="' + body_class + '"' if body_class else '') + body_extra + '>\n<a class="skip-link" href="#main">Skip to content</a>\n' + SPRITE + '\n')

def page_scripts(libs, slug=None):
    # All first-party scripts are deferred and content-hashed (Phase 4.3);
    # defer keeps document order, so config -> common -> core -> tool file.
    # Tool pages load core.js plus their own tools/<slug>.js; every other
    # page loads core.js only.
    # window.AK_STRINGS (Global shell, expansion brief 6A): the UI strings
    # from locales/en.json, so core.js never hard-codes user-facing copy.
    # It is an external deferred file (assets/js/strings.js, generated in
    # main()), so no page needs an inline script under the enforced CSP.
    tags = '<script defer src="' + HASHED["strings"] + '"></script>\n'
    tags += "".join(LIB_SCRIPT[l] for l in libs)
    tags += '<script defer src="/config.js?v=' + ASSET_V + '"></script>\n'
    tags += '<script defer src="' + HASHED["common"] + '"></script>\n'
    tags += '<script defer src="' + HASHED["core"] + '"></script>\n'
    if slug and ("tool-" + slug) in HASHED:
        tags += '<script defer src="' + HASHED["tool-" + slug] + '"></script>\n'
    return tags

# Per-tool privacy callout override (Task 7): speech-to-text audio may go to
# the browser vendor's speech service, so that page must not carry the
# blanket "not uploaded" claim. Every other tool keeps the standard callout.
PRIVACY_CALLOUT_OVERRIDE = {
    "speech-to-text": "Speech to Text listens through your browser's speech recognition, and your browser may send the audio to its own speech service to turn it into text, so do not dictate private or secret words. The AI mode is different again: only your transcript text goes to AI to clean it when you press the Clean Transcript with AI button, never your audio. You do not need an account.",
    "image-to-text": "Reading an image in Image to Text runs in your browser and your image is not uploaded. The AI mode is different: only the text read from the image goes to AI to clean it when you press the Clean Text with AI button, never the image itself, so do not use it on private or secret text. You do not need an account.",
    "ocr-pdf": "OCR in OCR PDF runs in your browser and your PDF file is not uploaded. The AI mode is different: only the text read from the pages goes to AI to clean it when you press the Clean Text with AI button, never the PDF file, so do not use it on a private or secret document. You do not need an account.",
    "pdf-to-text": "Extracting text in PDF to Text runs in your browser and your PDF file is not uploaded. The AI mode is different: only the extracted text goes to AI to summarize it when you press the Summarize with AI button, never the PDF file, so do not use it on a private or secret document. You do not need an account.",
    "compare-pdf": "Comparing in Compare PDF runs in your browser and your PDF files are not uploaded. The AI mode is different: only the extracted text of both PDFs goes to AI to explain the differences when you press the Explain Differences with AI button, never the files, so do not use it on private or secret documents. You do not need an account.",
    "local-summarizer": "The PDF mode of Text Summarizer runs in your browser and your file is not uploaded. The AI mode is different: text you paste and send with the Summarize with AI button goes to Google Gemini to write the summary, so do not paste private or secret text. You do not need an account.",
    "paraphrasing-tool": "The basic offline rephrase in Paraphrasing Tool runs in your browser and your text is not uploaded. The AI mode is different: text you paste and send with the Paraphrase with AI button goes to Google Gemini to rewrite it, so do not paste private or secret text. You do not need an account.",
    "grammar-checker": "The basic offline check in Grammar Checker runs in your browser and your text is not uploaded. The AI mode is different: text you paste and send with the Check Grammar with AI button goes to Google Gemini to check it, so do not paste private or secret text. You do not need an account.",
    "formula-generator": "The offline template wizard in Excel Formula Generator runs in your browser and your description is not uploaded there. The AI mode is different: the description you type and send with the Create Formula with AI button goes to Google Gemini to write the formula, so do not paste private or secret data. You do not need an account.",
    "resume-builder": "The resume form, templates and downloads in Resume Builder run in your browser and your details are not uploaded. The AI mode is different: your job title, skills and experience text go to Google Gemini to write the summary when you press the Write My Summary with AI button, so do not paste private or secret details. Your name, email and phone are not sent. You do not need an account.",
    "cover-letter-generator": "The basic offline letter in Cover Letter Generator fills a template in your browser and your details are not uploaded. The AI mode is different: your name, job title, company name and experience points go to Google Gemini to write the letter when you press the Write Cover Letter with AI button, so do not paste private or secret details. You do not need an account.",
    "translate-helper": "The PDF glossary mode of English to Urdu Translator runs in your browser and your file is not uploaded. The AI mode is different: text you paste and send with the Translate with AI button goes to Google Gemini to translate it, so do not paste private or secret text. You do not need an account.",
    "formula-explainer": "The offline explanation in Formula Explainer runs in your browser and your formula is not uploaded there. The AI mode is different: the formula you paste and send with the Explain Formula with AI button goes to AI to explain it, so do not paste private or secret data. You do not need an account.",
    "dax-query": "The offline template wizard in DAX Query runs in your browser and your description is not uploaded there. The AI mode is different: the description you type and send with the Write DAX with AI button goes to AI to write the measure, so do not paste private or secret data. You do not need an account.",
    "regex-creator": "The offline pattern builder in Regex Creator runs in your browser and your description is not uploaded there. The AI mode is different: the description you type and send with the Create Regex with AI button goes to AI to build the pattern, so do not paste private or secret data. You do not need an account.",
    "vba-macro-writer": "The offline template wizard in VBA Macro Writer runs in your browser and your description is not uploaded there. The AI mode is different: the description you type and send with the Write Macro with AI button goes to AI to write the macro, so do not paste private or secret data. You do not need an account.",
    "readability-checker": "The readability score in Readability Checker is worked out in your browser and your text is not uploaded there. The AI mode is different: your text and the score from this page go to AI to explain the score when you press the Explain Score with AI button, so do not paste private or secret text. You do not need an account.",
    "markdown-previewer": "The Markdown preview in Markdown Previewer runs in your browser and your text is not uploaded there. The AI mode is different: the Markdown you send with the Clean Markdown with AI button goes to AI to clean it, so do not paste private or secret text. You do not need an account.",
    "lorem-ipsum-generator": "The offline lorem ipsum in Lorem Ipsum Generator runs in your browser and your topic is not uploaded there. The AI mode is different: the topic you type and send with the Write Dummy Text with AI button goes to AI to write dummy text, so do not paste private or secret details. You do not need an account.",
}

def tool_page(t):
    use, tip, limit, example, _ = content_for(t)
    faqs = faq_list(t, use, tip, limit)
    name = t["name"]
    privacy_note = PRIVACY_CALLOUT_OVERRIDE.get(t["slug"]) or ("Your files are processed in your browser by " + esc(name) + ". They are not uploaded to an AK Premium server, and you do not need an account.")
    title = (name + " Free Online | " + SITE_NAME)
    if len(title) > 60: title = (name + " | " + SITE_NAME)
    desc = (OLD.get(t["slug"], {}).get("description") or t["desc"])
    # Meta description: base text + suffix, never cut mid-word or mid-phrase.
    # Shorten the base so base + suffix fits in 155 chars. Prefer a full
    # sentence (cut after the last ". " inside the budget); otherwise cut at
    # a word boundary and drop any dangling function word left at the end.
    suffix = " Free, in your browser. No sign-up."
    if len(desc) + len(suffix) > 155:
        cut = desc[:155 - len(suffix)]
        dot = cut.rfind(". ")
        if dot > 40:
            desc = cut[:dot + 1]
        else:
            desc = cut.rsplit(" ", 1)[0].rstrip().rstrip(",;:")
            while " " in desc and desc.rsplit(" ", 1)[-1].lower() in ("and", "or", "with", "to", "for", "the", "a", "an", "of", "in", "on", "at", "by", "from", "free"):
                desc = desc.rsplit(" ", 1)[0]
            desc = desc.rstrip().rstrip(",;:")
    # Never repeat the suffix: drop a trailing "free in your browser" clause
    # from the base (with any trailing punctuation) so the suffix is the only
    # place that phrase appears. Drop a dangling function word left behind.
    desc = re.sub(r"[,;]?\s*free in your browser\.?\s*$", "", desc, flags=re.I).rstrip(" ,;:")
    while " " in desc and desc.rsplit(" ", 1)[-1].lower() in ("and", "or", "with", "to", "for", "the", "a", "an", "of", "in", "on", "at", "by", "from", "free"):
        desc = desc.rsplit(" ", 1)[0]
    desc = desc.rstrip().rstrip(",;:")
    desc = desc + suffix
    url = tool_url(t)
    cat_label = CAT_LABELS[t["category"]]
    libs = LIB_MAP.get(t["workspace"], [])
    preconnect = "".join('<link rel="preconnect" href="%s">\n' % h for h in sorted({LIB_HOST[l] for l in libs if l in LIB_HOST}))
    faq_json = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}, ensure_ascii=False)
    app_json = json.dumps({"@context": "https://schema.org", "@type": "SoftwareApplication", "name": name, "applicationCategory": CAT_APP[t["category"]], "operatingSystem": "Web browser", "inLanguage": "en", "description": desc, "url": url, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}}, ensure_ascii=False)
    crumb_json = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"}, {"@type": "ListItem", "position": 2, "name": cat_label, "item": SITE_URL + "/tools"}, {"@type": "ListItem", "position": 3, "name": name, "item": url}]}, ensure_ascii=False)
    steps = STEPS.get(t["slug"]) or {
        "pdf": ["Choose your PDF file using the file button above.", "Choose the settings the tool offers for this file.", "Press the main button and download or copy your result. Your file stays in your browser."],
        "convert": ["Choose the file to convert using the file button above.", "Check the options the tool offers for this file.", "Press the main button and download your new file."],
        "excel": ["Pick the task from the list, then fill in the labelled fields with your own ranges and values.", "Press Generate.", "Copy the result and paste it into Excel, then test it on a copy of your data."],
        "image": ["Choose one or more images.", "Set the quality, format or size you want.", "Press the main button and download the result, or the ZIP file if there is more than one."],
        "everyday": ["Enter or paste your text in the box above.", "Press the main button.", "Copy or download your result."],
        "developer": ["Enter or paste your text in the box above.", "Press the main button.", "Copy your result."],
        "calculators": ["Enter your numbers in the labelled fields.", "Press Calculate.", "Read the result, which is shown on the page."],
        "business": ["Fill in the fields for your business, client or resume.", "Choose a template if the tool offers one.", "Press Download and save the PDF."],
        "design": ["Enter your starting colour.", "Press the main button.", "Click a colour to copy its code."],
        "pakistan": ["Enter your numbers in the labelled fields.", "Press Calculate or Convert.", "Read the result, which is shown on the page."],
        "ai": ["Paste your text in the box above.", "Press the AI button.", "Copy your result."],
    }[t["category"]]
    steps_html = "".join("<li>" + esc(s) + "</li>" for s in steps)
    faq_html = "".join('<details><summary>' + esc(q) + '</summary>\n<p>' + esc(a) + '</p></details>' for q, a in faqs)
    related_html = "".join(card_html(r) for r in related_tools(t))
    badge = BADGES.get(t["slug"])
    badge_html = ('<p class="tool-badges"><span class="badge %s">%s</span></p>\n' % (badge[1], badge[0])) if badge else ""
    ur_html = ('<p class="ur-sub" lang="ur" dir="rtl">' + esc(UR_SUB[t["slug"]]) + '</p>\n') if t["slug"] in UR_SUB else ""
    extra = preconnect + '<script type="application/ld+json">' + app_json + '</script>\n<script type="application/ld+json">' + faq_json + '</script>\n<script type="application/ld+json">' + crumb_json + '</script>\n'
    if t["slug"] in UR_CONTENT:
        extra += '<link rel="alternate" hreflang="ur" href="' + SITE_URL + '/ur/' + t["slug"] + '">\n<link rel="alternate" hreflang="en" href="' + url + '">\n<link rel="alternate" hreflang="x-default" href="' + url + '">\n' 
    body = (page_head(title, desc, url, body_class="tool-page", extra=extra, body_extra=' data-tool="' + t["slug"] + '"')
    + site_header("")
    + '<main class="page" id="main">\n<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">\u203a</span> <a href="' + HUB_URLS[t["category"]] + '">' + esc(cat_label) + '</a> <span aria-hidden="true">\u203a</span> <span aria-current="page">' + esc(name) + '</span></nav>\n'
    + '<h1>' + esc(name) + '</h1>\n' + badge_html + ur_html
    + '<p><strong>' + esc(t["desc"]) + '</strong></p>\n'
    + '<section class="workspace" aria-label="' + esc(name) + ' tool">\n' + t["tool_ws"] + '\n</section>\n'
    + AD_SLOT % ("incontent", "incontent")
    + '<h2>What ' + esc(name) + ' does</h2>\n<p>' + esc(use) + '</p>\n'
    + '<h2>How to use ' + esc(name) + '</h2>\n<ol>' + steps_html + '</ol>\n'
    + '<h2>Tips for a good result</h2>\n<p>' + esc(tip) + '</p>\n'
    + '<div class="callout callout--limits"><p><strong>Limits to know about.</strong> ' + esc(limit) + '</p></div>\n'
    + '<h2>Example</h2>\n<p>' + esc(example) + '</p>\n'
    + '<h2>Frequently asked questions</h2>\n' + faq_html
    + '<div class="related">\n<h2>Related tools</h2>\n<div class="tool-grid">' + related_html + '</div>\n<p><a href="/tools">Browse all AK Premium tools \u2192</a></p>\n</div>\n'
    + '<div class="callout callout--privacy"><p>' + privacy_note + ' <a href="/privacy">Privacy Policy</a>.</p></div>\n'
    + AD_SLOT % ("bottom", "bottom")
    + '</main>\n' + FOOTER + CONSENT + page_scripts(libs, t["slug"]) + '</body>\n</html>\n')
    return body

def word_count(text):
    return len(re.findall(r"[A-Za-z\u0600-\u06FF]+", re.sub(r"<[^>]+>", " ", text)))

def build_tool_pages():
    out_dir = OUT / "tools"
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = []
    for t in ALL_TOOLS:
        body = tool_page(t)
        # content word count: strip tags, count words in main
        wc = word_count(body)
        counts.append((t["slug"], wc))
        (out_dir / (t["slug"] + ".html")).write_text(body)
    return counts

# ---- Homepage: lists and searches tools, no workspaces ----
# Icon-tile variants (styles.css: 4 only). "warn" = text-only / basic tools
# whose output is limited; Pakistan and Excel get their own tile colour.
WARN_SLUGS = {"pdf-to-word", "pdf-to-excel", "pdf-to-ppt", "word-to-pdf", "excel-to-pdf", "ppt-to-pdf"}
def n_tools(n):
    """'1 tool' / 'N tools' — the hub.seeAll template has no plural form."""
    return "1 tool" if n == 1 else "%d tools" % n


def see_all_label(n):
    """'See all 1 tool' / 'See all N tools' (from locales)."""
    if n == 1:
        return STRINGS["hub"]["seeAllOne"]
    return STRINGS["hub"]["seeAll"].replace("{n}", str(n))


def card_icon_class(t):
    if t["slug"] in WARN_SLUGS: return " icon-warn"
    if t["category"] == "pakistan": return " icon-pk"
    if t["category"] == "excel": return " icon-excel"
    return ""

# Most-used tools, in the "Popular tools" strip at the top of the homepage.
# Global shell (design brief 2.2): the brief's 8 are Merge PDF, Compress PDF,
# JPG to PDF, PDF to Word, Image Compressor, Background Remover, Unit
# Converter, Percentage Calculator. Background Remover and Unit Converter
# do not exist yet (Wave 1 tools), so the strip uses the 6 named tools that
# exist plus PDF to Excel and Image to Text, the next most-used.
POPULAR = ["merge-pdf", "compress-pdf", "images-to-pdf", "pdf-to-word", "image-compressor", "percentage-calculator", "pdf-to-excel", "image-to-text"]
# The PDF section on the homepage shows these 8 (the most common PDF tasks)
# plus a "See all 27 tools" link to the /pdf-tools hub, which lists all 27.
TOP_PDF = ["merge-pdf", "compress-pdf", "split-pdf", "images-to-pdf", "pdf-to-word", "pdf-to-excel", "protect-pdf", "unlock-pdf"]
# Small pill shown at the top-right of a card (and on the tool page).
# Badges now live in data/tools.json ("badges").
BADGES = {e["slug"]: (e["badges"][0]["label"], e["badges"][0]["class"]) for e in REGISTRY if e.get("badges")}  # v28: e.get guards an empty "badges": [] list (was IndexError at import)
# Small format pill on Convert cards, so identical icons stay distinguishable.
# Format badges now live in data/tools.json ("format").
FORMAT = {e["slug"]: e["format"] for e in REGISTRY if "format" in e}
# Urdu subtitle under the six Pakistan cards (Phase 3a: lang="ur" dir="rtl").
# Urdu subtitles now live in data/tools.json ("ur_sub").
UR_SUB = {e["slug"]: e["ur_sub"] for e in REGISTRY if "ur_sub" in e}
# Urdu pages (Phase 3b): headings, steps, tips, limits and one FAQ per
# Pakistan tool. The tool controls themselves stay in English; the Urdu
# text around them explains the tool. These lines were written for this
# site, not translated by a machine, but they still need a native-speaker
# proofread before being called verified.
# Urdu page copy now lives in data/tools.json ("ur").
UR_CONTENT = {e["slug"]: {"name": e["ur"]["name"], "desc": e["ur"]["desc"], "steps": list(e["ur"]["steps"]), "tip": e["ur"]["tip"], "limit": e["ur"]["limit"], "faq": [tuple(f) for f in e["ur"]["faq"]]} for e in REGISTRY if "ur" in e}
# Search synonyms / Urdu aliases per tool (Phase 2.7). Name + category are
# already in data-keywords; these add the words people actually type.
# Search keywords now live in data/tools.json ("keywords").
KEYWORDS = {e["slug"]: ", ".join(e["keywords"]) for e in REGISTRY}

def card_html(t, extra_class=""):
    # Global shell: the card is a <div> so the favourite star can be a real
    # <button> next to the link (a button inside an <a> is invalid HTML).
    # The link keeps the row layout; the star sits at the top-right of the
    # card. data-slug is on the card so the search and the favourite
    # toggle can find it; data-target/data-group/data-keywords are unchanged.
    badge = BADGES.get(t["slug"])
    badge_html = '<span class="badge %s">%s</span>' % (badge[1], badge[0]) if badge else ""
    fmt = FORMAT.get(t["slug"])
    fmt_html = '<span class="format">%s</span>' % esc(fmt) if fmt else ""
    ur = UR_SUB.get(t["slug"])
    ur_html = '<span class="ur-sub" lang="ur" dir="rtl">%s</span>' % esc(ur) if ur else ""
    kw = (t["name"] + " " + t["category"] + " " + KEYWORDS.get(t["slug"], "")).strip()
    fav_label = STRINGS["favourites"]["add"].replace("{name}", t["name"])
    return ('<div class="tool-card%s%s" data-target="%s" data-group="%s" data-keywords="%s" data-slug="%s">'
            '<a class="tool-card-link" href="/tools/%s"><span class="icon"><svg aria-hidden="true"><use href="#%s"/></svg></span>'
            '<span class="tool-card-body"><span class="tool-card-head"><strong>%s</strong>%s%s</span>'
            '<span class="tool-card-desc">%s</span>%s</span></a>'
            '<button type="button" class="fav-btn" data-slug="%s" aria-pressed="false" aria-label="%s" title="%s">\u2605</button></div>' % (
                card_icon_class(t), extra_class, t["workspace"], esc(t.get("group", "")),
                esc(kw), t["slug"], t["slug"], esc(t["icon"]), esc(t["name"]), fmt_html, badge_html, esc(t["desc"]), ur_html,
                t["slug"], esc(fav_label), esc(fav_label)))

# ---- v53 homepage (Noman UI/UX blueprint, 2026-12-27) ----
# Homepage-scoped CSS + one homepage-only script (assets/js/home-v53.js).
# Core bundle, global stylesheet and every other page stay byte-identical,
# so the deploy is index.html + build/build.py + assets/js/home-v53.js.
# Existing logic preserved: core search filtering (heroSearch/filterCards),
# favourites/recent localStorage, globe settings panel, theme, Urdu switch.
HOME_V53_CSS = """
body.home-v53{background:#FAFAFA;color:#09090B}
html[data-theme="dark"] body.home-v53{background:#0A0A0A;color:#FAFAFA}
.home-v53 .site-header{background:#fff;border-bottom:1px solid #E4E4E7;position:sticky;top:0;z-index:60}
html[data-theme="dark"] .home-v53 .site-header{background:#0A0A0A;border-bottom-color:rgba(255,255,255,.08)}
.home-v53 .header-inner{max-width:1180px;height:60px;margin:0 auto;padding:0 20px;display:flex;align-items:center;gap:14px;box-sizing:border-box}
.home-v53 .brand{display:flex;align-items:center;gap:9px;text-decoration:none;color:#09090B;font-weight:700;font-size:1rem;letter-spacing:-.02em;white-space:nowrap}
html[data-theme="dark"] .home-v53 .brand{color:#FAFAFA}
.home-v53 .brand-mark rect{fill:#09090B}.home-v53 .brand-mark text{fill:#fff;font-size:15px;font-weight:800}
.home-v53 .brand-tag{display:none}
.home-v53 .home-local-pill{background:#DCFCE7;color:#166534;font-size:.7rem;font-weight:600;padding:3px 9px;border-radius:999px;white-space:nowrap}
html[data-theme="dark"] .home-v53 .home-local-pill{background:#14532D;color:#BBF7D0}
.home-v53 .main-nav{margin-left:auto;display:flex;align-items:center;gap:6px}
.home-v53 .nav-desktop[href="/about"],.home-v53 .nav-desktop[href="/contact"],.home-v53 #headerSearchBtn,.home-v53 .home-all-btn{display:none}
.home-v53 .nav-btn{font:inherit;font-size:.88rem;font-weight:500;color:#3F3F46;background:none;border:0;border-radius:8px;padding:7px 10px;cursor:pointer;text-decoration:none;white-space:nowrap}
html[data-theme="dark"] .home-v53 .nav-btn{color:#D4D4D8}
.home-v53 .nav-btn:hover{background:#F4F4F5}html[data-theme="dark"] .home-v53 .nav-btn:hover{background:#171717}
.home-v53 #toolsMenuBtn::after{content:" \\25BE";font-size:.75em;color:#71717A}
.home-v53 .nav-drop{position:relative}
.home-v53 .nav-menu--mega{display:none;position:absolute;top:calc(100% + 10px);left:50%;transform:translateX(-50%);width:min(920px,92vw);background:#fff;border:1px solid #E4E4E7;border-radius:14px;padding:18px 20px;z-index:70}
html[data-theme="dark"] .home-v53 .nav-menu--mega{background:#171717;border-color:rgba(255,255,255,.08)}
.home-v53 .nav-drop.open .nav-menu--mega{display:block}
.home-v53 .mega-all{display:inline-block;font-weight:600;font-size:.88rem;color:#09090B;text-decoration:none;margin-bottom:12px}
html[data-theme="dark"] .home-v53 .mega-all{color:#FAFAFA}
.home-v53 .mega-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:16px 22px}
.home-v53 .mega-col-title{margin:0 0 7px;font-size:.8rem;font-weight:700;letter-spacing:-.01em}
.home-v53 .mega-col-title a{color:#09090B;text-decoration:none}html[data-theme="dark"] .home-v53 .mega-col-title a{color:#FAFAFA}
.home-v53 .mega-col ul{list-style:none;margin:0;padding:0}
.home-v53 .mega-col li{margin:0 0 5px}
.home-v53 .mega-col li a{color:#52525B;text-decoration:none;font-size:.84rem}
html[data-theme="dark"] .home-v53 .mega-col li a{color:#A1A1AA}
.home-v53 .mega-col li a:hover{color:#09090B}html[data-theme="dark"] .home-v53 .mega-col li a:hover{color:#FAFAFA}
.home-v53 .mega-seeall{font-weight:600}
.home-v53 .nav-lang{border:1px solid #E4E4E7;border-radius:8px;padding:6px 12px}
html[data-theme="dark"] .home-v53 .nav-lang{border-color:rgba(255,255,255,.12)}
.home-v53 #globeBtn,.home-v53 .theme-toggle,.home-v53 .nav-burger{width:36px;height:36px;min-height:36px;border:1px solid #E4E4E7;border-radius:8px;background:none;color:#3F3F46;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;font-size:1rem}
html[data-theme="dark"] .home-v53 #globeBtn,html[data-theme="dark"] .home-v53 .theme-toggle,html[data-theme="dark"] .home-v53 .nav-burger{border-color:rgba(255,255,255,.12);color:#D4D4D8}
.home-v53 #globeBtn svg,.home-v53 .theme-toggle svg,.home-v53 .nav-burger svg{width:17px;height:17px}
.home-v53 .globe-panel{position:absolute;top:66px;right:20px;background:#fff;border:1px solid #E4E4E7;border-radius:12px;padding:16px;z-index:70;width:260px}
html[data-theme="dark"] .home-v53 .globe-panel{background:#171717;border-color:rgba(255,255,255,.08)}
.home-v53 .home-wrap{max-width:1180px;margin:0 auto;padding:0 20px 8px;box-sizing:border-box}
.home-v53 .hero{padding:40px 0 24px;text-align:center;border:0;background:none}
.home-v53 .hero-pill{display:inline-block;border:1px solid #E4E4E7;background:#fff;color:#52525B;font-size:.78rem;padding:5px 13px;border-radius:999px;margin:0 0 18px}
html[data-theme="dark"] .home-v53 .hero-pill{background:#171717;border-color:rgba(255,255,255,.08);color:#A1A1AA}
.home-v53 .hero h1{font-size:2.5rem;line-height:1.12;letter-spacing:-.035em;color:#09090B;margin:0 auto 14px;max-width:680px;text-align:center}
html[data-theme="dark"] .home-v53 .hero h1{color:#FAFAFA}
.home-v53 .hero h1 .h1-accent{color:#4338CA}html[data-theme="dark"] .home-v53 .hero h1 .h1-accent{color:#A5B4FC}
.home-v53 .hero-sub{color:#52525B;font-size:1rem;line-height:1.55;max-width:560px;margin:0 auto 24px;text-align:center}
html[data-theme="dark"] .home-v53 .hero-sub{color:#A1A1AA}
.home-v53 .search-box{position:relative;max-width:680px;margin:0 auto}
.home-v53 #heroSearch{width:100%;height:52px;box-sizing:border-box;padding:0 104px 0 44px;border:1px solid #E4E4E7;border-radius:12px;background:#fff;color:#09090B;font:inherit;font-size:.97rem;box-shadow:0 1px 2px rgba(9,9,11,.05)}
html[data-theme="dark"] .home-v53 #heroSearch{background:#171717;border-color:rgba(255,255,255,.1);color:#FAFAFA}
.home-v53 #heroSearch:focus{outline:2px solid #4338CA;outline-offset:1px}
.home-v53 #heroSearch::-webkit-search-cancel-button{display:none}
.home-v53 .search-box::before{content:"\\2315";position:absolute;left:16px;top:50%;transform:translateY(-50%);color:#71717A;font-size:1.15rem;pointer-events:none}
.home-v53 .search-kbd{position:absolute;right:14px;top:50%;transform:translateY(-50%);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.72rem;color:#71717A;border:1px solid #E4E4E7;border-radius:6px;padding:3px 7px;background:#FAFAFA;pointer-events:none}
html[data-theme="dark"] .home-v53 .search-kbd{background:#0A0A0A;border-color:rgba(255,255,255,.12)}
.home-v53 .search-clear{position:absolute;right:72px;top:50%;transform:translateY(-50%);border:0;background:transparent;color:#71717A;font-size:1.2rem;cursor:pointer;padding:4px 8px}
.home-v53 .quick-chips{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin:16px auto 0}
.home-v53 .chip{font:inherit;font-size:.84rem;font-weight:500;color:#3F3F46;background:#fff;border:1px solid #E4E4E7;border-radius:999px;padding:7px 14px;cursor:pointer}
html[data-theme="dark"] .home-v53 .chip{background:#171717;border-color:rgba(255,255,255,.1);color:#D4D4D8}
.home-v53 .chip:hover{border-color:#A1A1AA}
.home-v53 .search-status{color:#52525B;font-size:.9rem;margin:14px 0 0;min-height:0;text-align:center}
.home-v53 .no-results{max-width:680px;margin:18px auto 0;border:1px solid #E4E4E7;border-radius:12px;background:#fff;padding:20px;text-align:center;color:#52525B}
html[data-theme="dark"] .home-v53 .no-results{background:#171717;border-color:rgba(255,255,255,.08);color:#A1A1AA}
.home-v53 .no-results-links{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin:12px 0}
.home-v53 .no-results-links a{color:#4338CA;text-decoration:none;font-weight:600;font-size:.88rem}
.home-v53 .filter-bar{position:sticky;top:60px;z-index:50;background:#FAFAFA;border-bottom:1px solid #E4E4E7;margin:18px -20px 0;padding:10px 20px;display:flex;gap:8px;overflow-x:auto;scrollbar-width:none}
.home-v53 .filter-bar::-webkit-scrollbar{display:none}
html[data-theme="dark"] .home-v53 .filter-bar{background:#0A0A0A;border-bottom-color:rgba(255,255,255,.08)}
.home-v53 .filter-tab{font:inherit;font-size:.85rem;font-weight:500;color:#3F3F46;background:#fff;border:1px solid #E4E4E7;border-radius:999px;padding:7px 14px;cursor:pointer;white-space:nowrap;font-variant-numeric:tabular-nums}
html[data-theme="dark"] .home-v53 .filter-tab{background:#171717;border-color:rgba(255,255,255,.1);color:#D4D4D8}
.home-v53 .filter-tab .f-count{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.78rem;color:#71717A}
.home-v53 .filter-tab.active{background:#09090B;color:#fff;border-color:#09090B}
.home-v53 .filter-tab.active .f-count{color:#D4D4D8}
html[data-theme="dark"] .home-v53 .filter-tab.active{background:#FAFAFA;color:#09090B;border-color:#FAFAFA}
html[data-theme="dark"] .home-v53 .filter-tab.active .f-count{color:#52525B}
.home-v53 .tool-section{padding:28px 0 4px}
.home-v53 .tool-section h2{font-size:1.28rem;letter-spacing:-.025em;color:#09090B;margin:0 0 16px}
html[data-theme="dark"] .home-v53 .tool-section h2{color:#FAFAFA}
.home-v53 .fav-tip{height:44px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;border:1px dashed #D4D4D8;border-radius:10px;color:#52525B;font-size:.88rem;margin:22px 0 0;padding:0 14px;text-align:center;background:#fff}
html[data-theme="dark"] .home-v53 .fav-tip{background:#171717;border-color:rgba(255,255,255,.14);color:#A1A1AA}
.home-v53 .tool-section.pk-bento{padding:24px}.home-v53 #section-more{padding-top:2px}.home-v53 .pk-bento{background:#F0FDF4;border:1px solid #BBF7D0;border-radius:16px;padding:24px;margin-top:28px}
html[data-theme="dark"] .home-v53 .pk-bento{background:#052E22;border-color:rgba(187,247,208,.25)}
.home-v53 .pk-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap}
.home-v53 .pk-bento h2{margin:0 0 5px}
.home-v53 .pk-sub{color:#52525B;font-size:.92rem;margin:0}
html[data-theme="dark"] .home-v53 .pk-sub{color:#A7F3D0}
.home-v53 .pk-badge{background:#047857;color:#ECFDF5;font-size:.66rem;font-weight:700;letter-spacing:.08em;padding:5px 11px;border-radius:999px;white-space:nowrap}
.home-v53 .pk-viewall{display:block;text-align:right;color:#047857;font-size:.85rem;font-weight:600;text-decoration:none;margin-top:8px}
html[data-theme="dark"] .home-v53 .pk-viewall{color:#6EE7B7}
.home-v53 .pk-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:20px}
.home-v53 .dir-cat{padding:26px 0 2px}
.home-v53 .dir-cat h2{font-size:1.15rem;letter-spacing:-.02em;color:#09090B;margin:0 0 14px;display:flex;align-items:center;gap:10px}
html[data-theme="dark"] .home-v53 .dir-cat h2{color:#FAFAFA}
.home-v53 .dir-cat h2 a{color:inherit;text-decoration:none}
.home-v53 .dir-count{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:.78rem;color:#71717A;font-weight:500}
.home-v53 .tool-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.home-v53 .tool-card{position:relative;border:1px solid #E4E4E7;border-radius:12px;background:#fff;padding:16px;min-height:112px;box-sizing:border-box;transition:border-color .15s ease}
html[data-theme="dark"] .home-v53 .tool-card{background:#171717;border-color:rgba(255,255,255,.08)}
.home-v53 .tool-card:hover{border-color:#A1A1AA}
.home-v53 .tool-card-link{display:block;text-decoration:none;color:inherit}
.home-v53 .icon-badge{display:inline-flex;width:36px;height:36px;border-radius:8px;align-items:center;justify-content:center;margin-bottom:11px}
.home-v53 .icon-badge svg{width:18px;height:18px}
.home-v53 .tool-card strong{display:block;font-size:.95rem;color:#09090B;letter-spacing:-.01em;margin-bottom:5px;padding-right:26px}
html[data-theme="dark"] .home-v53 .tool-card strong{color:#FAFAFA}
.home-v53 .tool-card-desc{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:#52525B;font-size:.86rem;line-height:1.45}
html[data-theme="dark"] .home-v53 .tool-card-desc{color:#A1A1AA}
.home-v53 .fav-btn{position:absolute;top:10px;right:10px;width:34px;height:34px;min-height:34px;border:0;background:transparent;color:#C4C4CC;font-size:1.02rem;cursor:pointer;border-radius:8px}
.home-v53 .fav-btn:hover{color:#F59E0B}
.home-v53 .fav-btn.on{color:#F59E0B}
.home-v53 .format,.home-v53 .badge,.home-v53 .ur-sub{display:none}
.home-v53 .privacy-strip{border:1px solid #E4E4E7;border-radius:14px;background:#fff;text-align:center;padding:24px 20px;margin:34px 0 6px}
html[data-theme="dark"] .home-v53 .privacy-strip{background:#171717;border-color:rgba(255,255,255,.08)}
.home-v53 .privacy-strip h2{font-size:1.1rem;letter-spacing:-.02em;color:#09090B;margin:0 0 11px}
html[data-theme="dark"] .home-v53 .privacy-strip h2{color:#FAFAFA}
.home-v53 .privacy-strip p{color:#52525B;font-size:.92rem;margin:0}
html[data-theme="dark"] .home-v53 .privacy-strip p{color:#A1A1AA}
.home-v53 .privacy-strip .tick{color:#16A34A;font-weight:700}
.home-v53 #section-faq{padding:28px 0 34px}
.home-v53 .faq-wrap{max-width:768px;margin:0 auto}
.home-v53 .faq-wrap h2{font-size:1.25rem;letter-spacing:-.025em;color:#09090B;margin:0 0 16px;text-align:center}
html[data-theme="dark"] .home-v53 .faq-wrap h2{color:#FAFAFA}
.home-v53 .faq-item{border:1px solid #E4E4E7;border-radius:10px;background:#fff;margin-bottom:10px}
html[data-theme="dark"] .home-v53 .faq-item{background:#171717;border-color:rgba(255,255,255,.08)}
.home-v53 .faq-item summary{cursor:pointer;font-weight:600;font-size:.95rem;color:#09090B;padding:15px 18px;list-style:none}
html[data-theme="dark"] .home-v53 .faq-item summary{color:#FAFAFA}
.home-v53 .faq-item summary::-webkit-details-marker{display:none}
.home-v53 .faq-item summary::after{content:"+";float:right;color:#71717A;font-weight:500}
.home-v53 .faq-item[open] summary::after{content:"\\2212"}
.home-v53 .faq-item p{color:#52525B;line-height:1.6;margin:0;padding:0 18px 16px;font-size:.92rem}
html[data-theme="dark"] .home-v53 .faq-item p{color:#A1A1AA}
.home-v53 .home-footer{border-top:1px solid #E4E4E7;padding:22px 20px;max-width:1180px;margin:0 auto;box-sizing:border-box;display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;color:#52525B;font-size:.87rem}
html[data-theme="dark"] .home-v53 .home-footer{border-top-color:rgba(255,255,255,.08);color:#A1A1AA}
.home-v53 .home-footer .f-brand{display:flex;align-items:center;gap:10px}
.home-v53 .home-footer .f-mark{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:7px;background:#09090B;color:#fff;font-weight:800;font-size:.75rem}
.home-v53 .home-footer nav{display:flex;gap:18px;flex-wrap:wrap}
.home-v53 .home-footer nav a{color:#52525B;text-decoration:none}
html[data-theme="dark"] .home-v53 .home-footer nav a{color:#A1A1AA}
.home-v53 .home-footer nav a:hover{color:#09090B}html[data-theme="dark"] .home-v53 .home-footer nav a:hover{color:#FAFAFA}
.home-v53 .ad-slot{display:none}
@media(max-width:1000px){.home-v53 .tool-grid{grid-template-columns:repeat(3,1fr)}.home-v53 .pk-grid{grid-template-columns:repeat(2,1fr)}.home-v53 .mega-grid{grid-template-columns:repeat(3,1fr)}}
@media(max-width:768px){.home-v53 .tool-grid{grid-template-columns:repeat(2,1fr)}.home-v53 .nav-desktop[href="/#section-country"]{display:none}}
@media(max-width:640px){.home-v53 .hero{padding:32px 0 20px}.home-v53 .hero h1{font-size:1.95rem}.home-v53 .home-local-pill{display:none}.home-v53 .tool-grid,.home-v53 .pk-grid{grid-template-columns:1fr}.home-v53 .pk-bento{padding:18px}.home-v53 #heroSearch{padding-right:96px}.home-v53 .header-inner{padding:0 14px;gap:8px}.home-v53 .home-wrap{padding:0 14px 8px}.home-v53 .filter-bar{margin:18px -14px 0;padding:10px 14px}}
"""

# Category badge colours (blueprint §2): 10% tint background, full colour icon.
HOME_CAT_COLOUR = {
    "pdf": "#E11D48", "excel": "#10B981", "ai": "#7C3AED", "image": "#D97706",
    "convert": "#D97706", "calculators": "#2563EB", "developer": "#475569",
    "pakistan": "#047857", "text": "#475569", "business": "#475569",
    "everyday": "#475569", "design": "#7C3AED",
}
HOME_PK = [
    ("pakistan-salary-tax-calculator", "Pakistan Salary Tax Calculator", "TY2027 FBR monthly & annual breakdown"),
    ("land-converter", "Land Area Converter", "Marla, Kanal, Acre, Sq Ft, Sq Yds"),
    ("zakat-calculator", "Zakat Calculator (2.5%)", "Calculate on cash, gold, silver, and assets"),
    ("amount-to-words", "Amount to Words", "Convert numbers to English & Urdu Lakh/Crore words"),
    ("urdu-word-counter", "Urdu Word Counter", "Count words, characters, and reading time"),
    ("percentage-marks-calculator", "University Merit Calculator", "Weighted matric, FSc, entry test aggregate"),
]
# Filter tabs (blueprint §3.2). Text & Business groups four registry
# categories so the ten tabs cover all 128 tools exactly once with the
# Pakistan bento (directory itself holds the other 122, no duplicates).
HOME_FILTERS = [
    ("all", "All", None),
    ("pakistan", "Pakistan Pack", ["pakistan"]),
    ("pdf", "PDF", ["pdf"]),
    ("excel", "Excel & Data", ["excel"]),
    ("ai", "AI Tools", ["ai"]),
    ("image", "Images", ["image"]),
    ("convert", "Convert", ["convert"]),
    ("calculators", "Calculators", ["calculators"]),
    ("developer", "Developer", ["developer"]),
    ("text-business", "Text & Business", ["text", "business", "everyday", "design"]),
]
HOME_DIR_ORDER = ["ai", "pdf", "excel", "image", "convert", "calculators",
                  "developer", "text", "business", "everyday", "design"]
HOME_DIR_LABELS = {
    "ai": "AI Tools", "pdf": "PDF Tools", "excel": "Excel & Data Tools",
    "image": "Image Tools", "convert": "Convert Tools",
    "calculators": "Calculators & Finance", "developer": "Developer Tools",
    "text": "Text Tools", "business": "Business Tools",
    "everyday": "Everyday Tools", "design": "Design Tools",
}

def home_dir_card(t, name=None, desc=None):
    colour = HOME_CAT_COLOUR.get(t["category"], "#475569")
    kw = (t["name"] + " " + (name or "") + " " + t["category"] + " " + KEYWORDS.get(t["slug"], "")).strip()
    fav_label = STRINGS["favourites"]["add"].replace("{name}", t["name"])
    return ('<div class="tool-card" data-target="%s" data-group="%s" data-cat="%s" data-keywords="%s" data-slug="%s">'
            '<a class="tool-card-link" href="/tools/%s"><span class="icon-badge" style="background:%s1A;color:%s">'
            '<svg aria-hidden="true"><use href="#%s"/></svg></span>'
            '<strong>%s</strong><span class="tool-card-desc">%s</span></a>'
            '<button type="button" class="fav-btn" data-slug="%s" aria-pressed="false" aria-label="%s" title="%s">★</button></div>' % (
                t["workspace"], esc(t.get("group", "")), esc(t["category"]), esc(kw), t["slug"],
                t["slug"], colour, colour, esc(t["icon"]),
                esc(name or t["name"]), esc(desc or t["desc"]),
                t["slug"], esc(fav_label), esc(fav_label)))

HOME_V53_JS = """/* AK Premium homepage v53 (blueprint 2026-12-27). Homepage only.
   Core logic is untouched: search filtering, favourites/recent
   localStorage, settings panel, theme and Urdu switch all stay in
   core.js. This file only adds the category filter tabs, the empty
   favourites tip banner, and hides Recent/Favourites while searching
   so one tool never shows twice in search results. */
(function () {
  "use strict";
  var tabs = Array.prototype.slice.call(document.querySelectorAll(".filter-tab"));
  var search = document.getElementById("heroSearch");
  var pk = document.getElementById("section-pakistan");
  var recent = document.getElementById("section-recent");
  var favs = document.getElementById("section-favourites");
  var tip = document.getElementById("favTip");
  var active = "all";
  function catsOf(tab) {
    var v = tab.getAttribute("data-cats");
    return v ? v.split(",") : null;
  }
  function favCount() {
    try {
      var v = JSON.parse(localStorage.getItem("ak-favourites") || "[]");
      return Array.isArray(v) ? v.length : 0;
    } catch (e) { return 0; }
  }
  function syncTip() {
    if (tip) tip.hidden = favCount() > 0;
  }
  function applyFilter() {
    var tab = null;
    tabs.forEach(function (t) { if (t.getAttribute("data-filter") === active) tab = t; });
    var cats = tab ? catsOf(tab) : null;
    document.querySelectorAll(".dir-cat").forEach(function (sec) {
      var show = !cats || cats.indexOf(sec.getAttribute("data-cat")) !== -1;
      sec.style.display = show ? "" : "none";
      if (show) sec.querySelectorAll(".tool-card").forEach(function (c) { c.style.display = ""; });
    });
    if (pk) pk.style.display = (!cats || cats.indexOf("pakistan") !== -1) ? "" : "none";
    var searching = search && search.value.trim() !== "";
    if (recent) recent.style.display = (!cats && !searching) ? "" : "none";
    if (favs) favs.style.display = (!cats && !searching) ? "" : "none";
    if (tip) tip.style.display = (!cats && !searching) ? "" : "none";
    syncTip();
  }
  tabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      active = tab.getAttribute("data-filter");
      tabs.forEach(function (t) {
        var on = t === tab;
        t.classList.toggle("active", on);
        t.setAttribute("aria-pressed", on ? "true" : "false");
      });
      if (search && search.value) {
        search.value = "";
        search.dispatchEvent(new Event("input", { bubbles: true }));
      }
      applyFilter();
    });
  });
  if (search) {
    /* Registered after core's own input listener (script order), so core
       has already filtered the cards when this runs. */
    search.addEventListener("input", function () {
      var q = search.value.trim();
      if (q) {
        document.querySelectorAll(".dir-cat").forEach(function (sec) {
          var any = Array.prototype.some.call(
            sec.querySelectorAll(".tool-card"),
            function (c) { return c.style.display !== "none"; });
          sec.style.display = any ? "" : "none";
        });
        if (recent) recent.style.display = "none";
        if (favs) favs.style.display = "none";
        if (tip) tip.style.display = "none";
      } else {
        applyFilter();
        /* core may leave Recent/Favourites hidden after clearing;
           restore them when they hold cards and no tab filter is on */
        if (active === "all") {
          [recent, favs].forEach(function (sec) {
            if (sec && sec.querySelector(".tool-card")) {
              sec.hidden = false; sec.style.display = "";
            }
          });
          if (tip && favCount() === 0) { tip.hidden = false; tip.style.display = ""; }
        }
      }
    });
  }
  document.addEventListener("click", function (e) {
    if (e.target && e.target.closest && e.target.closest(".fav-btn")) {
      setTimeout(function () { syncTip(); applyFilter(); }, 0);
    }
  });
  syncTip();
  applyFilter();
})();
"""

def build_homepage():
    n = len(ALL_TOOLS)
    by_slug = {t["slug"]: t for t in ALL_TOOLS}
    counts = {}
    for t in ALL_TOOLS:
        counts[t["category"]] = counts.get(t["category"], 0) + 1
    pk_html = "".join(home_dir_card(by_slug[s], name, desc) for s, name, desc in HOME_PK)
    tabs_html = ""
    for key, label, cats in HOME_FILTERS:
        total = n if cats is None else sum(counts.get(c, 0) for c in cats)
        tabs_html += ('<button type="button" class="filter-tab%s" data-filter="%s" data-cats="%s" aria-pressed="%s">%s <span class="f-count">(%d)</span></button>' % (
            " active" if key == "all" else "", key, ",".join(cats or []),
            "true" if key == "all" else "false", esc(label), total))
    dir_html = ""
    for cat in HOME_DIR_ORDER:
        tools = [t for t in ALL_TOOLS if t["category"] == cat]
        dir_html += ('<div class="dir-cat" data-cat="%s"><h2><a href="%s">%s</a> <span class="dir-count">%d</span></h2>'
                     '<div class="tool-grid">%s</div></div>' % (
                         cat, HUB_URLS[cat], esc(HOME_DIR_LABELS[cat]), len(tools),
                         "".join(home_dir_card(t) for t in tools)))
    chips = [("merge-pdf", "Merge PDF"), ("pdf-to-excel", "PDF to Excel"),
             ("pakistan-salary-tax-calculator", "PK Salary Tax"),
             ("image-compressor", "Image Compressor"), ("zakat-calculator", "Zakat Calculator")]
    chips_html = "".join('<button type="button" class="chip" data-query="%s">%s</button>' % (esc(by_slug[s]["name"]), esc(label)) for s, label in chips)
    home_faq = [
        ("What is AK Premium?", "AK Premium is a free, browser-based toolkit with %d tools for AI, PDF, image, text, Excel, everyday, developer, calculator, business, design and Pakistan tasks. Every tool runs in your browser, with no sign-up." % n),
        ("Is AK Premium free?", "Yes. The built-in tools on AK Premium are free to use in your browser."),
        ("Do files leave my browser?", "No. Built-in AK Premium tools process files locally in your browser using client-side JavaScript. Files are not uploaded to an AK Premium server."),
        ("Can I preview a file before converting it?", "Yes. When you choose a PDF, the tool page shows its name, size and page count and renders page 1 as a preview under the file chooser before you convert, so you can confirm it is the right document. Images show a thumbnail. Previews are made in your browser and files are not uploaded."),
        ("What are the limits of AK Premium?", "Each tool page states its own limits honestly. For example, PDF compression only re-encodes the photos inside a file, so a text-only PDF shrinks little, and Word, Excel and PowerPoint to PDF are basic text conversions that do not preserve exact layout, fonts or images. Scanned PDFs without a text layer need OCR first."),
        ("How do I find a tool?", "Use the search box at the top of the homepage, browse the category sections, or open a category hub such as PDF Tools or Calculators. Each tool has its own page, so you can bookmark it or share its link."),
        ("What country tools are there?", "Pakistan has a full country pack: salary tax, Zakat, land, amounts in words, Urdu word counting and merit."),
    ]
    title = "Free Online Tools: PDF, Image, Calculators | " + SITE_NAME
    desc = "%d free online tools in your browser: PDF, image, calculators and more. No sign-up, no upload." % n
    faq_json = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in home_faq]}, ensure_ascii=False)
    app_json = json.dumps({"@context": "https://schema.org", "@type": "WebApplication", "name": SITE_NAME, "url": SITE_URL + "/", "applicationCategory": "BusinessApplication", "operatingSystem": "Web browser", "inLanguage": "en", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "description": desc, "featureList": [t["name"] for t in ALL_TOOLS]}, ensure_ascii=False)
    search_json = json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/", "potentialAction": {"@type": "SearchAction", "target": {"@type": "EntryPoint", "urlTemplate": SITE_URL + "/?q={search_term_string}"}, "query-input": "required name=search_term_string"}}, ensure_ascii=False)
    nr_before, nr_after = STRINGS["search"]["noResultsTitle"].split("{q}")
    body = (page_head(title, desc, SITE_URL + "/", body_class="home-v53",
            extra='<style>' + HOME_V53_CSS + '</style>\n<script type="application/ld+json">' + app_json + '</script>\n<script type="application/ld+json">' + faq_json + '</script>\n<script type="application/ld+json">' + search_json + '</script>\n')
    + site_header("home")
    + '<main id="main" class="home-wrap">\n<section class="hero" aria-label="AK Premium tools">\n'
    + '<p class="hero-pill">No sign-up • Zero file uploads • Runs in browser</p>\n'
    + '<h1>Every tool you need, <span class="h1-accent">privately in one place.</span></h1>\n'
    + '<p class="hero-sub">Merge PDFs, build Excel formulas, compress images, or calculate Pakistan FBR tax &amp; Zakat instantly.</p>\n'
    + '<div class="search-box"><label class="sr-only" for="heroSearch">Search AK Premium tools</label>\n'
    + '<input id="heroSearch" type="search" placeholder="Search %d tools (Merge PDF, Zakat, Excel Formula, Urdu)…" autocomplete="off">\n' % n
    + '<kbd class="search-kbd" aria-hidden="true">Ctrl K</kbd><button type="button" class="search-clear" id="heroSearchClear" aria-label="Clear search" hidden>×</button></div>\n'
    + '<div class="quick-chips">' + chips_html + '</div>\n'
    + '<p id="searchStatus" class="search-status" role="status"></p>\n'
    + '<div id="noResults" class="no-results" hidden><p><strong>' + esc(nr_before) + '<span id="noResultsQuery"></span>' + esc(nr_after) + '</strong></p><p>' + esc(STRINGS["search"]["noResultsTry"]) + '</p><div class="no-results-links">'
    + "".join('<a href="/tools/%s">%s</a>' % (s, esc(by_slug[s]["name"])) for s in ["merge-pdf", "pdf-to-excel", "image-compressor", "zakat-calculator"])
    + '</div><p>' + esc(STRINGS["search"]["noResultsRequest"]) + ' <a href="/contact">tell us which tool you need</a>.</p></div>\n'
    + '</section>\n'
    + '<nav class="filter-bar" aria-label="Filter tools by category">' + tabs_html + '</nav>\n'
    + '<section class="tool-section" id="section-recent" aria-label="Recently used" hidden><h2>' + esc(STRINGS["recent"]["heading"]) + '</h2><div class="tool-grid" id="recentGrid"></div><p><button type="button" class="btn-ghost" id="recentClear">' + esc(STRINGS["recent"]["clear"]) + '</button></p></section>\n'
    + '<p class="fav-tip" id="favTip">★ Tip: Click the star on any tool to pin it here for quick access.</p>\n'
    + '<section class="tool-section" id="section-favourites" aria-label="Favourites" hidden><h2>' + esc(STRINGS["favourites"]["heading"]) + '</h2><div class="tool-grid" id="favGrid"></div></section>\n'
    + '<span id="section-country"></span><section class="tool-section pk-bento" id="section-pakistan" aria-label="Pakistan Essential Tools">'
    + '<div class="pk-head"><div><h2>Pakistan Essential Tools</h2><p class="pk-sub">Built for local tax slabs, land measurements, and Urdu workflows</p></div>'
    + '<div><span class="pk-badge">LOCALIZED FOR PAKISTAN</span><a class="pk-viewall" href="/country/pakistan">View all 6 tools →</a></div></div>'
    + '<div class="pk-grid">' + pk_html + '</div></section>\n'
    + '<section class="tool-section" id="section-more" aria-label="All tools by category">' + dir_html + '</section>\n'
    + '<div class="privacy-strip"><h2>Why AK Premium is Private by Design</h2>'
    + '<p><span class="tick">✓</span> Zero Server Uploads &nbsp;·&nbsp; <span class="tick">✓</span> Instant Local Processing &nbsp;·&nbsp; <span class="tick">✓</span> Free Forever</p></div>\n'
    + '<section id="section-faq" aria-label="Frequently asked questions"><div class="faq-wrap"><h2>Frequently Asked Questions</h2>'
    + "".join('<details class="faq-item"><summary>' + esc(q) + '</summary><p>' + esc(a) + '</p></details>' for q, a in home_faq)
    + '</div></section>\n</main>\n'
    + '<footer class="home-footer"><div class="f-brand"><span class="f-mark">AK</span><span>&copy; 2026 AK Premium. Free tools, private by design.</span></div>'
    + '<nav aria-label="Footer"><a href="/about">About</a><a href="/contact">Contact</a><a href="/privacy">Privacy Policy</a><a href="/terms">Terms of Service</a></nav></footer>\n'
    + CONSENT + page_scripts([]) + '<script defer src="/assets/js/home-v53.js"></script>\n</body>\n</html>\n')
    (OUT / "index.html").write_text(body)
    (OUT / "assets" / "js" / "home-v53.js").write_text(HOME_V53_JS)
    return body

def build_tools_index():
    items = []
    for cat in CAT_ORDER_ALL:
        tools = [t for t in ALL_TOOLS if t["category"] == cat]
        if not tools: continue
        items.append('<h2><a href="' + HUB_URLS[cat] + '">' + CAT_LABELS[cat] + '</a></h2><ul>' + "".join('<li><a href="/tools/%s">%s</a> — %s</li>' % (t["slug"], esc(t["name"]), esc(t["desc"])) for t in tools) + '</ul>')
    title = "All Tools | " + SITE_NAME
    desc = "Browse all " + str(len(ALL_TOOLS)) + " free AK Premium tools: PDF, image, Excel, business, calculator and Pakistan tools, all in your browser."
    body = (page_head(title, desc, SITE_URL + "/tools")
    + site_header("tools") + '<main class="page" id="main">\n<p><a href="/">← All tools</a></p>\n<h1>All Tools</h1>\n<p>' + esc(desc) + '</p>\n' + "\n".join(items) + '\n</main>\n' + FOOTER + CONSENT + page_scripts([]) + '</body>\n</html>\n')
    (OUT / "tools" / "index.html").write_text(body)

# ---- Info pages: real, complete rewrites ----
def info_page(slug, title, desc, h1, body_html, extra="", active=""):
    url = SITE_URL + "/" + slug
    body = (page_head(title, desc, url, extra=extra)
    + site_header(active or slug) + '<main class="page" id="main">\n<h1>' + esc(h1) + '</h1>\n' + body_html + '\n</main>\n' + FOOTER + CONSENT + page_scripts([]) + '</body>\n</html>\n')
    (OUT / (slug + ".html")).write_text(body)

def build_info_pages():
    info_page("about", "About AK Premium | Free Browser Tools", "AK Premium is a free, browser-based toolkit run by Mirza Noman Ali. Learn who runs the site, why it exists, and how your files are handled.",
        "About AK Premium",
        '<p>AK Premium is a free, browser-based toolkit for PDF, image, Excel, business, calculator, design and Pakistan tasks. It is run by Mirza Noman Ali, a data analyst from Lahore, Pakistan, who built the site because the everyday tools he needed — merging a PDF, compressing a photo, building an Excel formula, checking salary tax — were either paid, required an account, or sent his files to a server.</p>'
        '<h2>Why this site exists</h2><p>The idea is simple: a tool should do one job well, in your browser, without asking for your files, your email or your money. AK Premium does not have paid features. Every tool on the site is free, and there is no account to create.</p>'
        '<h2>How the tools work</h2><p>Every tool runs in your browser with client-side JavaScript. When you choose a file, it is read by your browser, processed by your browser, and the result is downloaded to your device. AK Premium does not have a server that receives your files, and it does not store them.</p>'
        '<h2>Honest limits</h2><p>Each tool page states what its tool can and cannot do. Some conversions are basic text conversions, and some tools, such as PDF compression, trade one thing for another. Those limits are stated on the tool page, not hidden.</p>'
        '<h2>Contact</h2><p>If a tool does not work, or you have a suggestion, email <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>. There is no support team; the site is run by one person, and every message is read by him.</p>'
        '<p><a href="/whats-new">See what&rsquo;s new on AK Premium &rarr;</a></p>')
    info_page("privacy", "Privacy Policy | AK Premium", "AK Premium Privacy Policy: files are processed in your browser, cookies, Google AdSense and Analytics, and how to opt out of ads.",
        "Privacy Policy",
        '<p><strong>Last updated: 9 November 2026.</strong></p>'
        '<h2>Files you choose</h2><p>AK Premium does not collect, store or transmit the files you choose. Built-in tools process files locally in your browser using client-side JavaScript. Library files load from public CDNs, but your PDF, image and spreadsheet files are not uploaded to an AK Premium server.</p>'
        '<h2>Accounts and personal data</h2><p>AK Premium does not require an account, and does not ask you to sign up to use the built-in tools. If you contact us by email at <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>, we will only use your message to reply to you.</p>'
        '<h2>Cookies and consent</h2><p>AK Premium shows a cookie consent banner. Advertising and analytics scripts are loaded only after you accept. If you reject, those scripts are not loaded and no advertising or analytics cookies are set by this site. You can change your choice by clearing your browser storage for this site.</p>'
        '<h2>Google AdSense and third-party vendors</h2><p>AK Premium may show ads from Google AdSense once an AdSense account is approved and a client ID is set. Google, as a third-party vendor, uses cookies to serve ads on this site. Google\'s use of advertising cookies enables it and its partners to serve ads to you based on your visit to this site and other sites on the Internet. You may opt out of personalized advertising by visiting <a href="https://www.google.com/settings/ads">Google Ads Settings</a>. You can also opt out of a third-party vendor\'s use of cookies for personalized advertising by visiting <a href="https://www.aboutads.info/choices/">www.aboutads.info/choices</a>. Ad slots on this site stay empty and invisible until an AdSense client ID is set, and no ad is placed inside or touching a tool interaction area or a button.</p>'
        '<h2>Google Analytics</h2><p>Google Analytics is loaded only after you accept cookies and only when a measurement ID is set. It collects anonymous usage information, such as which pages are visited, to help improve the site. No advertising or analytics runs while the measurement ID is empty.</p>'
        '<h2>Third-party libraries</h2><p>The site loads open libraries such as pdf-lib, pdf.js, jsPDF, SheetJS, Tesseract, mammoth, docx, pptxgenjs, JSZip and QRCode from public CDNs so tools can run in your browser. Those CDNs may log standard technical information, such as your IP address, when they serve a library file, as any web server does. The qpdf WebAssembly build used for Protect PDF and Unlock PDF is self-hosted on this site, not loaded from a CDN.</p>'
        '<h2>Contact</h2><p>For privacy questions, contact us at <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')
    info_page("terms", "Terms of Service | AK Premium", "AK Premium Terms of Service: free browser tools, lawful use, no warranty, and your responsibility for the files you process.",
        "Terms of Service",
        '<p><strong>Last updated: 9 November 2026.</strong></p>'
        '<h2>Free tools, as they are</h2><p>AK Premium provides free, browser-based tools on an as-is basis, with no warranty of any kind. The tools are provided for lawful use only. You are responsible for the files you choose to process, and for keeping a copy of your original files before you use a tool.</p>'
        '<h2>What you must not do</h2><p>You must not use AK Premium to break the law, to infringe someone else\'s rights, to process files you do not have the right to process, or to try to recover a password for a file that is not yours. Protect PDF and Unlock PDF are for files you own and have the password for.</p>'
        '<h2>Results</h2><p>Results are generated in your browser. AK Premium does not guarantee that a conversion, calculation or generated formula is correct for your purpose. Check every result before you rely on it, and test generated formulas, VBA, regex and DAX on a copy of your data first. Tax and Zakat calculators are estimates only, not professional advice.</p>'
        '<h2>Changes</h2><p>AK Premium may change or remove tools at any time. These terms may be updated, and the last updated date above shows when they changed.</p>'
        '<h2>Contact</h2><p>For questions about these terms, contact <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')
    info_page("disclaimer", "Disclaimer | AK Premium", "AK Premium Disclaimer: tools are not professional advice, text-based conversion limits, e-Sign is visual only, and generated code is a template.",
        "Disclaimer",
        '<p><strong>Last updated: 9 November 2026.</strong></p>'
        '<h2>Not professional advice</h2><p>Nothing on AK Premium is professional advice. Tax and Zakat calculators are estimates only, based on the figures stated on their pages. They are not tax advice, legal advice or religious advice. Consult a qualified professional before you act on a result.</p>'
        '<h2>Conversion limits</h2><p>PDF to Word, PDF to Excel and PDF to PPT rebuild text from the PDF text layer, so layout, fonts, images and complex tables are not preserved. Word, Excel and PowerPoint to PDF are basic text conversions with the same limits. Scanned PDFs without a text layer need OCR first, and OCR is not perfect.</p>'
        '<h2>e-Sign is visual only</h2><p>The e-Sign tool produces a visual signature image. It is not a legal digital signature and does not prove who signed a document.</p>'
        '<h2>Generated code and formulas</h2><p>Generated Excel formulas, VBA macros, regex patterns and DAX measures are templates built from fixed rules. They have not been run against your workbook or your data. Test them on a copy of your data before you use them.</p>'
        '<h2>Contact</h2><p>For questions, contact <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')
    info_page("contact", "Contact AK Premium", "Contact AK Premium by email or with the form on this page. The site is run by Mirza Noman Ali.",
        "Contact AK Premium",
        '<div class="contact-layout"><div class="contact-info">'
        '<p>AK Premium is run by Mirza Noman Ali. The fastest way to reach him is email: <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>'
        '<h2>Email us</h2><p><a class="btn-primary" href="mailto:' + CONTACT_EMAIL + '?subject=AK%20Premium%20feedback">Email ' + CONTACT_EMAIL + '</a></p>'
        '<h2>What to tell us</h2><p>If a tool does not work, say which tool, what file you used, and what happened. A screenshot helps. Suggestions for new tools are welcome, especially tools that are useful in Pakistan.</p>'
        '</div><div class="contact-form-col">'
        '<h2>Send a message</h2>'
        '<p>Fill in the form and press Submit. Your message goes straight to Mirza Noman Ali through Google Forms. No email app is needed.</p>'
        '<iframe class="google-form-embed" src="' + FORM_EMBED + '" title="Contact AK Premium form" loading="lazy" style="width:100%;height:max(1000px, calc(100vh - 180px));border:0;border-radius:12px;background:#fff">Loading the contact form…</iframe>'
        '<p>If the form does not load, <a href="' + FORM_URL + '" target="_blank" rel="noopener">open the contact form in a new tab</a>.</p>'
        '</div></div>')
    info_page("cookies", "Cookie Policy | AK Premium", "AK Premium Cookie Policy: which cookies the site uses, what the consent banner does, and how to change your choice.",
        "Cookie Policy",
        '<p><strong>Last updated: 19 November 2026.</strong></p>'
        '<h2>What cookies are</h2><p>Cookies are small files a website asks your browser to store. AK Premium also uses local storage in your browser for the same kind of small settings. This page lists everything the site stores, and when.</p>'
        '<h2>What this site stores</h2><p>AK Premium stores only small settings in your browser, and only on your device:</p>'
        '<ul><li><strong>Theme</strong> (light or dark) and <strong>language, region, units and paper size</strong> choices, so the site looks and behaves the way you set it.</li>'
        '<li><strong>Your cookie choice</strong> (accepted or rejected), so the banner does not ask again.</li>'
        '<li><strong>Favourites and recently used tools</strong>, so the homepage can show them. These are tool names only, never file names or file contents.</li></ul>'
        '<p>None of these are sent to a server. They stay in your browser and you can delete them by clearing your browser storage for this site.</p>'
        '<h2>Advertising and analytics cookies</h2><p>Advertising (Google AdSense) and analytics (Google Analytics) scripts are loaded only after you press Accept on the consent banner, and only when their IDs are set. Both IDs are empty today, so no advertising or analytics cookies are set by this site at all. When an ID is set, Google may set cookies to serve ads or measure visits; see the Privacy Policy for how to opt out of personalized ads.</p>'
        '<h2>Third-party cookies</h2><p>The contact form is a Google Form. If you open or submit it, Google may set its own cookies, as it does on any Google Form. The libraries the tools use load from public CDNs; those CDNs may log standard technical information when they serve a file, as any web server does.</p>'
        '<h2>Changing your choice</h2><p>To change your consent, clear your browser storage for this site and reload the page; the banner will ask again. To delete the stored settings, clear your browser storage for this site. You can also press the × on the banner to hide it without accepting or rejecting; no advertising or analytics cookies are set when you close it that way.</p>'
        '<h2>Contact</h2><p>For questions about cookies, contact <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')
    info_page("dmca", "DMCA | AK Premium", "AK Premium DMCA: how to report copyright infringement and how takedown notices are handled.",
        "DMCA",
        '<p><strong>Last updated: 19 November 2026.</strong></p>'
        '<h2>What this site hosts</h2><p>AK Premium is a set of browser tools built by Mirza Noman Ali. The site does not host user content: the tools process files in your own browser and do not upload, store or publish them, so there is no user-uploaded content on the site to take down.</p>'
        '<h2>How to send a takedown notice</h2><p>If you believe content on AK Premium infringes your copyright, send a notice by email to <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a> with:</p>'
        '<ul><li>A description of the copyrighted work you believe is infringed.</li><li>The exact URL of the page on AK Premium where the material appears.</li><li>Your name, address, email and phone number.</li><li>A statement that you have a good-faith belief the use is not authorised by the copyright owner, its agent or the law.</li><li>A statement that the information in your notice is accurate and, under penalty of perjury, that you are authorised to act for the copyright owner.</li><li>Your physical or electronic signature.</li></ul>'
        '<h2>What happens next</h2><p>Each notice is reviewed. Material that infringes is removed or disabled promptly. If you believe material was removed by mistake, you can send a counter-notice with the same details to the same email address, and it will be reviewed the same way.</p>'
        '<h2>Contact</h2><p>For DMCA notices, email <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')
    info_page("licenses", "Licenses | AK Premium", "AK Premium Licenses: the open-source libraries, icons and fonts the site uses, with their licences.",
        "Licenses",
        '<p><strong>Last updated: 19 November 2026.</strong></p>'
        '<p>AK Premium is built with open-source libraries, icons and fonts. Each one is listed below with its licence. The full licence text for each project is in that project\u2019s own repository.</p>'
        '<h2>Libraries</h2><ul>'
        '<li>pdf-lib \u2014 MIT License</li>'
        '<li>pdf.js \u2014 Apache License 2.0</li>'
        '<li>jsPDF \u2014 MIT License</li>'
        '<li>SheetJS \u2014 Apache License 2.0</li>'
        '<li>Tesseract.js \u2014 Apache License 2.0</li>'
        '<li>mammoth \u2014 MIT License</li>'
        '<li>docx \u2014 MIT License</li>'
        '<li>PptxGenJS \u2014 MIT License</li>'
        '<li>JSZip \u2014 MIT License</li>'
        '<li>QRCode \u2014 MIT License</li>'
        '<li>js-yaml (used by JSON to YAML and YAML to JSON) \u2014 MIT License</li>'
        '<li>SparkMD5 (used by Hash Generator for MD5) \u2014 WTFPL Version 2</li>'
        '<li>qpdf-wasm (used by Protect PDF and Unlock PDF) \u2014 wrapper under the MIT License; qpdf itself under the Apache License 2.0</li>'
        '<li>jsonrepair (used by JSON Formatter to repair broken JSON) \u2014 ISC License</li>'
        '<li>Ajv (used by JSON Formatter to validate JSON Schema) \u2014 MIT License</li>'
        '<li>jsonpath-plus (used by JSON Formatter for JSONPath queries) \u2014 MIT License</li>'
        '<li>marked (used by Markdown Previewer for full CommonMark rendering) \u2014 MIT License</li>'
        '<li>marked-footnote (used by Markdown Previewer for footnotes) \u2014 MIT License</li>'
        '<li>DOMPurify (used by Markdown Previewer to clean raw HTML) \u2014 MPL-2.0 or Apache-2.0</li>'
        '<li>highlight.js (used by Markdown Previewer to colour code blocks) \u2014 BSD-3-Clause License</li>'
        '<li>node-forge (used by e-Sign to read .p12 certificates and make detached PKCS#7 signatures) \u2014 BSD-3-Clause License</li>'
        '</ul><h2>Icons and fonts</h2><ul>'
        '<li>Lucide icons \u2014 ISC License</li>'
        '<li>Inter, Plus Jakarta Sans and Noto Nastaliq Urdu fonts \u2014 SIL Open Font License 1.1</li>'
        '</ul><p>The libraries are loaded from public CDNs or self-hosted on this site so the tools can run in your browser. Their licences do not change how the tools work for you.</p>'
        '<h2>Full licence texts</h2><p>The qpdf licence is kept on this site at <a href="/vendor/qpdf/LICENSE">vendor/qpdf/LICENSE</a>. The full third-party licence list is at <a href="/THIRD_PARTY_LICENSES">THIRD_PARTY_LICENSES</a>.</p>'
        '<h2>Contact</h2><p>For licence questions, contact <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>.</p>')

# ---- What's new (generated from CHANGELOG.md) + Pakistan hub ----
def md_to_html(text):
    out, para, ul = [], [], False
    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + esc(" ".join(para)) + "</p>")
            para = []
    def close_ul():
        nonlocal ul
        if ul:
            out.append("</ul>")
            ul = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush_para(); close_ul(); continue
        if line.startswith("## "):
            flush_para(); close_ul(); out.append("<h2>" + esc(line[3:].strip()) + "</h2>"); continue
        if line.startswith("### "):
            flush_para(); close_ul(); out.append("<h3>" + esc(line[4:].strip()) + "</h3>"); continue
        if line.startswith("# "):
            flush_para(); close_ul(); continue
        if line.startswith("- "):
            flush_para()
            if not ul:
                out.append("<ul>"); ul = True
            out.append("<li>" + esc(line[2:].strip()) + "</li>"); continue
        para.append(line)
    flush_para(); close_ul()
    return "\n".join(out)

def build_whats_new():
    changelog = (OUT / "docs" / "CHANGELOG.md").read_text()
    body_html = ("<p>The latest changes to AK Premium, newest first. Older entries are kept below, so you can see what changed and when.</p>\n"
                 + md_to_html(changelog))
    info_page("whats-new", "What's new | " + SITE_NAME, "The latest changes to AK Premium, newest first.",
              "What's new", body_html, active="whats-new")

# ---- Category hubs (Global shell, design brief 2.3 / expansion brief 4.2):
# one page per category with an 80-150-word intro, all its tools, a
# grid/list toggle, category tabs with counts, and 3-5 FAQs. The Pakistan
# hub lives at /country/pakistan (the country pack); /pakistan 301s to it.
def build_hub(hub):
    cat = hub["category"]
    tools = [t for t in ALL_TOOLS if t["category"] == cat]
    intro = hub["intro"]
    # Meta description: the intro's first sentence.
    desc = intro.split(". ")[0] + "."
    if len(desc) > 155:
        desc = desc[:152].rsplit(" ", 1)[0] + "."
    faq_json = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in hub["faqs"]]}, ensure_ascii=False)
    crumb_json = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
        {"@type": "ListItem", "position": 2, "name": hub["title"], "item": SITE_URL + hub["url"]}]}, ensure_ascii=False)
    extra = '<script type="application/ld+json">' + faq_json + '</script>\n<script type="application/ld+json">' + crumb_json + '</script>\n'
    if cat == "pakistan":
        # hreflang pair with the Urdu Pakistan index (/ur/): en <-> ur + x-default -> EN page.
        extra += '<link rel="alternate" hreflang="en" href="' + SITE_URL + '/country/pakistan">\n<link rel="alternate" hreflang="ur" href="' + SITE_URL + '/ur/">\n<link rel="alternate" hreflang="x-default" href="' + SITE_URL + '/country/pakistan">\n'
    # Category tabs: every hub, with its tool count; the current hub is marked.
    tabs = []
    for h in HUBS:
        n_h = len([t for t in ALL_TOOLS if t["category"] == h["category"]])
        cur = ' aria-current="page"' if h["category"] == cat else ""
        tabs.append('<a class="hub-tab" href="' + h["url"] + '"' + cur + '>' + h["title"] + ' (' + str(n_h) + ')</a>')
    ur_html = ('<p class="section-sub" lang="ur" dir="rtl">' + esc(hub["ur_intro"]) + '</p>\n') if "ur_intro" in hub else ""
    grid_html = '<div class="tool-grid hub-grid" id="hubGrid">' + "".join(card_html(t) for t in tools) + '</div>'
    if cat == "pakistan":
        grid_html = '<div class="pk-band">' + grid_html + '</div>'
    body_html = ('<p>' + esc(intro) + '</p>\n' + ur_html
        + '<nav class="hub-tabs" aria-label="Tool categories">' + "".join(tabs) + '</nav>\n'
        + '<div class="hub-tools-head"><h2>All ' + n_tools(len(tools)) + '</h2>'
        + '<div class="view-toggle" role="group" aria-label="Change view"><button type="button" data-view="grid" class="active" aria-pressed="true">' + esc(STRINGS["hub"]["gridView"]) + '</button><button type="button" data-view="list" aria-pressed="false">' + esc(STRINGS["hub"]["listView"]) + '</button></div></div>\n'
        + grid_html + '\n'
        + '<h2>Frequently asked questions</h2>\n' + "".join('<details><summary>' + esc(q) + '</summary>\n<p>' + esc(a) + '</p></details>' for q, a in hub["faqs"])
        + '<p><a href="/tools">Browse all AK Premium tools \u2192</a></p>')
    url = SITE_URL + hub["url"]
    body = (page_head(hub["title"] + " | " + SITE_NAME, desc, url, extra=extra)
        + site_header("country" if cat == "pakistan" else "")
        + '<main class="page" id="main">\n<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">\u203a</span> <span aria-current="page">' + esc(hub["title"]) + '</span></nav>\n'
        + '<h1>' + esc(hub["title"]) + '</h1>\n' + body_html + '\n</main>\n' + FOOTER + CONSENT + page_scripts([]) + '</body>\n</html>\n')
    out_path = OUT / (hub["url"].lstrip("/") + ".html")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body)

def build_hubs():
    for hub in HUBS:
        build_hub(hub)

# ---- Urdu pages (Phase 3b): /ur/ index + one page per Pakistan tool ----
def build_ur_tool_page(t):
    u = UR_CONTENT[t["slug"]]
    # The "What this tool does" paragraph reuses the English registry text
    # in plain English, the same paragraph the English page shows.
    use_en = content_for(t)[0]
    # The Urdu FAQ list has only 1 question, so the page would fall short
    # of the 3-5 FAQ rule. Keep the Urdu question first, then add the 4
    # English registry FAQs in plain English, visible and in the JSON-LD,
    # so the two always match.
    faq_en = content_for(t)[4]
    faq_pairs = list(u["faq"]) + list(faq_en)
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq_pairs]}
    app_ld = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": u["name"], "applicationCategory": CAT_APP[t["category"]], "operatingSystem": "Web browser", "inLanguage": "ur", "description": u["desc"], "url": SITE_URL + "/ur/" + t["slug"], "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": SITE_URL + "/"}}
    extra = '<script type="application/ld+json">' + json.dumps(app_ld, ensure_ascii=False) + '</script>\n'
    extra += '<script type="application/ld+json">' + json.dumps(faq_ld, ensure_ascii=False) + '</script>\n'
    extra += '<link rel="alternate" hreflang="ur" href="' + SITE_URL + '/ur/' + t["slug"] + '">\n<link rel="alternate" hreflang="en" href="' + SITE_URL + '/tools/' + t["slug"] + '">\n<link rel="alternate" hreflang="x-default" href="' + SITE_URL + '/tools/' + t["slug"] + '">\n'
    body = (page_head(u["name"] + " | " + SITE_NAME, u["desc"], SITE_URL + "/ur/" + t["slug"], extra=extra, lang="ur", dir="rtl")
    + site_header("", lang_href="/", lang_label="English", lang_lang="en")
    + '<main class="page" id="main">\n<nav class="crumbs" aria-label="Breadcrumb"><a href="/ur/">پاکستان ٹولز</a> <span aria-hidden="true">›</span> <span aria-current="page">' + esc(u["name"]) + '</span></nav>\n'
    + '<h1 lang="ur" dir="rtl">' + esc(u["name"]) + '</h1>\n<p lang="ur" dir="rtl"><strong>' + esc(u["desc"]) + '</strong></p>\n'
    + '<section class="workspace" dir="ltr" aria-label="' + esc(t["name"]) + ' tool">\n' + t["tool_ws"] + '\n</section>\n'
    + '<h2 lang="en" dir="ltr">What this tool does</h2>\n<p lang="en" dir="ltr">' + esc(use_en) + '</p>\n'
    + '<h2 lang="ur" dir="rtl">استعمال کا طریقہ</h2>\n<ol>' + "".join('<li lang="ur" dir="rtl">' + esc(s) + '</li>' for s in u["steps"]) + '</ol>\n'
    + '<h2 lang="ur" dir="rtl">نصیحت</h2>\n<p lang="ur" dir="rtl">' + esc(u["tip"]) + '</p>\n'
    + '<div class="callout callout--limits"><p lang="ur" dir="rtl"><strong>حدود:</strong> ' + esc(u["limit"]) + '</p></div>\n'
    + '<h2 lang="ur" dir="rtl">عمومی سوالات</h2>\n' + "".join('<details><summary lang="ur" dir="rtl">' + esc(q) + '</summary>\n<p lang="ur" dir="rtl">' + esc(a) + '</p></details>' for q, a in u["faq"]) + "".join('<details><summary lang="en" dir="ltr">' + esc(q) + '</summary>\n<p lang="en" dir="ltr">' + esc(a) + '</p></details>' for q, a in faq_en)
    + '<div class="related">\n<h2 lang="ur" dir="rtl">متعلقہ ٹولز</h2>\n<div class="tool-grid">' + "".join(card_html(r) for r in related_tools(t)) + '</div>\n<p><a href="/tools">Browse all AK Premium tools →</a></p>\n</div>\n'
    + '<div class="callout callout--privacy"><p lang="ur" dir="rtl">آپ کی فائلیں آپ کے براؤزر میں ہی پروسیس ہوتی ہیں، کہیں اپ لوڈ نہیں ہوتیں۔ <a href="/privacy">Privacy Policy</a>.</p></div>\n'
    + '</main>\n' + FOOTER + CONSENT + page_scripts(LIB_MAP.get(t["workspace"], []), t["slug"]) + '</body>\n</html>\n')
    (OUT / "ur" / (t["slug"] + ".html")).write_text(body)

def build_ur_index():
    tools = [t for t in ALL_TOOLS if t["slug"] in UR_CONTENT]
    cards = ""
    for t in tools:
        u = UR_CONTENT[t["slug"]]
        cards += ('<a class="tool-card' + card_icon_class(t) + '" href="/ur/' + t["slug"] + '">'
                  '<span class="icon"><svg aria-hidden="true"><use href="#' + esc(t["icon"]) + '"/></svg></span>'
                  '<span class="tool-card-body"><span class="tool-card-head"><strong lang="ur" dir="rtl">' + esc(u["name"]) + '</strong></span>'
                  '<span class="tool-card-desc" lang="ur" dir="rtl">' + esc(u["desc"]) + '</span>'
                  '<span class="tool-card-desc">' + esc(t["name"]) + '</span></span></a>')
    extra = '<link rel="alternate" hreflang="ur" href="' + SITE_URL + '/ur/">\n<link rel="alternate" hreflang="en" href="' + SITE_URL + '/country/pakistan">\n<link rel="alternate" hreflang="x-default" href="' + SITE_URL + '/country/pakistan">\n'
    body = (page_head("پاکستان ٹولز | " + SITE_NAME, "پاکستان کے لیے مفت ٹولز: ٹیکس، زکوٰۃ، زمین، رقم الفاظ میں، اردو الفاظ اور میرٹ کیلکولیٹر۔", SITE_URL + "/ur/", extra=extra, lang="ur", dir="rtl")
    + site_header("", lang_href="/", lang_label="English", lang_lang="en")
    + '<main class="page" id="main">\n<h1 lang="ur" dir="rtl">پاکستان ٹولز</h1>\n<p lang="ur" dir="rtl"><strong>ٹیکس، زکوٰۃ، زمین اور اردو کے مفت ٹولز۔ آپ کی فائلیں آپ کے براؤزر سے باہر نہیں جاتیں۔</strong></p>\n'
    + '<div class="tool-grid">' + cards + '</div>\n'
    + '<p lang="ur" dir="rtl"><a href="/tools">تمام ٹولز دیکھیں</a> · <a href="/country/pakistan">Pakistan Tools (English)</a></p>\n'
    + '</main>\n' + FOOTER + CONSENT + page_scripts([]) + '</body>\n</html>\n')
    (OUT / "ur" / "index.html").write_text(body)

def build_ur_pages():
    (OUT / "ur").mkdir(parents=True, exist_ok=True)
    for t in ALL_TOOLS:
        if t["slug"] in UR_CONTENT:
            build_ur_tool_page(t)
    build_ur_index()

# ---- Sitemap, robots, 404 ----
def git_lastmod(rel_path):
    """Real per-page lastmod (expansion brief 10): the date of the last
    commit that changed this file on main. The repo is read from a local
    clone (AK_GIT, default ~/workspace/ak-premium-git); run `git pull` in
    it before building so the dates are current. If the generated file
    differs from HEAD it will change in the next commit, so the build date
    is used instead; if git is unavailable, the build date is used too."""
    gitdir = os.environ.get("AK_GIT") or str(pathlib.Path.home() / "workspace" / "ak-premium-git")
    try:
        head = subprocess.run(["git", "-C", gitdir, "show", "HEAD:" + rel_path],
                              capture_output=True, timeout=30)
        cur = (OUT / rel_path).read_bytes() if (OUT / rel_path).exists() else None
        if head.returncode != 0 or cur is None or head.stdout != cur:
            return BUILD_DATE
        log = subprocess.run(["git", "-C", gitdir, "log", "-1", "--format=%cs",
                              "--", rel_path], capture_output=True, text=True, timeout=30)
        d = log.stdout.strip()
        return d if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else BUILD_DATE
    except Exception:
        return BUILD_DATE


def build_seo_files():
    pages = [(SITE_URL + "/", "index.html"),
             (SITE_URL + "/whats-new", "whats-new.html"),
             (SITE_URL + "/about", "about.html"),
             (SITE_URL + "/privacy", "privacy.html"),
             (SITE_URL + "/terms", "terms.html"),
             (SITE_URL + "/disclaimer", "disclaimer.html"),
             (SITE_URL + "/cookies", "cookies.html"),
             (SITE_URL + "/dmca", "dmca.html"),
             (SITE_URL + "/licenses", "licenses.html"),
             (SITE_URL + "/contact", "contact.html"),
             (SITE_URL + "/tools", "tools/index.html")]
    # Category hubs (incl. /country/pakistan); /pakistan is a 301 to it.
    for h in HUBS:
        pages.append((SITE_URL + h["url"], h["url"].lstrip("/") + ".html"))
    for t in ALL_TOOLS:
        pages.append((tool_url(t), "tools/" + t["slug"] + ".html"))
    pages.append((SITE_URL + "/ur/", "ur/index.html"))
    for t in ALL_TOOLS:
        if t["slug"] in UR_CONTENT:
            pages.append((SITE_URL + "/ur/" + t["slug"], "ur/" + t["slug"] + ".html"))
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u, rel in pages:
        # Real per-page lastmod (git date); no changefreq/priority (Phase 4.1).
        sitemap += '  <url><loc>' + esc(u) + '</loc><lastmod>' + git_lastmod(rel) + '</lastmod></url>\n'
    sitemap += '</urlset>\n'
    (OUT / "sitemap.xml").write_text(sitemap)
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + SITE_URL + "/sitemap.xml\n")
    body = (page_head("Page Not Found | " + SITE_NAME, "The page you were looking for does not exist on AK Premium. Browse all free tools instead.", SITE_URL + "/404")
    + site_header("") + '<main class="page" id="main">\n<h1>Page not found</h1>\n<p>Sorry, that page does not exist. It may have moved, or the link may be wrong.</p>\n<p><a href="/">Go to the homepage</a> or <a href="/tools">browse all tools</a>.</p>\n</main>\n' + FOOTER + CONSENT + page_scripts([]) + '</body>\n</html>\n')
    (OUT / "404.html").write_text(body)
    return len(pages)

# ---- Service worker (Phase 4.4): cache the hashed core assets and the
# key pages on install; serve /assets/ cache-first (they are content-hashed
# and immutable) and pages network-first with a cache fallback. No "Works
# offline" badge is shown anywhere until this is tested in a real browser.
def build_sw():
    precache = ["/", "/country/pakistan", "/tools", HASHED["styles"], HASHED["common"], HASHED["core"],
                "/assets/fonts/inter-var.woff2", "/assets/fonts/plus-jakarta-var.woff2",
                "/assets/fonts/noto-nastaliq-urdu.woff2", "/assets/og-image.png", "/favicon.svg"]
    sw = '''/* AK Premium service worker (v18). Generated by build.py; do not hand-edit. */
const CACHE = "ak-premium-v51";
const PRECACHE = %s;
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/assets/")) {
    e.respondWith(caches.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      const copy = res.clone();
      caches.open(CACHE).then((c) => c.put(e.request, copy));
      return res;
    })));
    return;
  }
  e.respondWith(fetch(e.request).then((res) => {
    const copy = res.clone();
    caches.open(CACHE).then((c) => c.put(e.request, copy));
    return res;
  }).catch(() => caches.match(e.request).then((hit) => hit || caches.match("/"))));
});
''' % json.dumps(precache)
    (OUT / "sw.js").write_text(sw)

def build_search_index():
    """search-index.json (expansion brief 3.1/4.3): the whole registry in
    search shape, so the homepage search can run off an index instead of
    the DOM. Only published tools are listed."""
    entries = [{"slug": e["slug"], "title": e["title"]["en"],
                "short": e["short"]["en"], "category": e["category"],
                "keywords": e["keywords"], "icon": e["icon"],
                "iconClass": card_icon_class(e).strip(),
                "badges": e.get("badges", []), "format": e.get("format", "")}
               for e in REGISTRY if e.get("status", "published") == "published"]
    (OUT / "data").mkdir(exist_ok=True)
    (OUT / "data" / "search-index.json").write_text(
        json.dumps({"version": 1, "tools": entries}, ensure_ascii=False, indent=1) + "\n")
    return len(entries)


def write_id2slug():
    """Element id -> tool slug map for the per-tool JS split (Phase 4.3).
    split-app.py reads BUILD/id2slug.json and routes each app.js chunk to
    tools/<slug>.js. An id used by more than one tool's workspace is shared
    (listed separately); a chunk touching a shared id goes to core.js."""
    id2slug, shared = {}, set()
    for t in ALL_TOOLS:
        for m in re.finditer(r'id="([^"]+)"', t["tool_ws"]):
            i = m.group(1)
            if i in shared:
                continue
            if i in id2slug and id2slug[i] != t["slug"]:
                shared.add(i)
                id2slug.pop(i, None)
            elif i not in id2slug:
                id2slug[i] = t["slug"]
    (BUILD / "id2slug.json").write_text(json.dumps({"map": id2slug, "shared": sorted(shared)}, indent=1, sort_keys=True) + "\n")
    return len(id2slug), len(shared)


def build_generator_files():
    """Ship the generator in the repo (expansion brief 3.1): build.py, the
    vendored v3 index, the README, the registry source, the hub content and
    the UI strings are copied into OUT/build/ (excluded from deployment by
    .vercelignore), and public copies of the registry and the UI strings are
    written to OUT/data/tools.json and OUT/locales/en.json (re-created on
    every build; edit the sources in build/data/ and build/locales/)."""
    gen = OUT / "build"
    (gen / "data").mkdir(parents=True, exist_ok=True)
    (gen / "locales").mkdir(parents=True, exist_ok=True)
    for src_file, dst_file in [(BUILD / "build.py", gen / "build.py"),
                               (BUILD / "v3-index.html", gen / "v3-index.html"),
                               (BUILD / "README.md", gen / "README.md"),
                               (BUILD / "split-app.py", gen / "split-app.py"),
                               (BUILD / "dump-id2slug.py", gen / "dump-id2slug.py"),
                               (BUILD / "id2slug.json", gen / "id2slug.json"),
                               (BUILD / "id2cat.json", gen / "id2cat.json"),
                               (BUILD / "data" / "tools.json", gen / "data" / "tools.json"),
                               (BUILD / "data" / "hubs.json", gen / "data" / "hubs.json"),
                               (BUILD / "locales" / "en.json", gen / "locales" / "en.json")]:
        if src_file.exists() and src_file.resolve() != dst_file.resolve():
            shutil.copyfile(src_file, dst_file)
    (OUT / "data").mkdir(exist_ok=True)
    shutil.copyfile(BUILD / "data" / "tools.json", OUT / "data" / "tools.json")
    (OUT / "locales").mkdir(exist_ok=True)
    # v18: write the substituted STRINGS (header-search count resolved), not
    # the raw source file, so the public copy never shows "{n}".
    (OUT / "locales" / "en.json").write_text(json.dumps(STRINGS, ensure_ascii=False, indent=1) + "\n")


def main():
    n_ids, n_shared = write_id2slug()
    print("id2slug: %d unique ids, %d shared" % (n_ids, n_shared))
    # Per-tool JS hashes (Phase 4.3, v12): split-app.py must run before the
    # build, so tools/<slug>.js exist by now. Each tool page loads core.js
    # plus its own file, both deferred and content-hashed.
    for _t in ALL_TOOLS:
        HASHED["tool-" + _t["slug"]] = hashed_asset("assets/js/tools/" + _t["slug"] + ".js")
    # v18: the header-search count is dynamic from the registry total, so it
    # never goes stale again. Only the headerSearch strings carry "{n}" as a
    # build-time placeholder; other "{n}" strings (hub "See all", search
    # results) are runtime placeholders replaced by core.js, so the
    # substitution below is deliberately targeted, not a blanket replace.
    _total = len(ALL_TOOLS)
    STRINGS["headerSearch"]["hint"] = STRINGS["headerSearch"]["hint"].replace("{n}", str(_total))
    STRINGS["headerSearch"]["placeholder"] = STRINGS["headerSearch"]["placeholder"].replace("{n}", str(_total))
    # window.AK_STRINGS as an external file (Phase 4.2, CSP): the UI strings
    # from locales/en.json, so no page needs an inline script.
    (OUT / "assets" / "js" / "strings.js").write_text("window.AK_STRINGS=" + json.dumps(STRINGS, ensure_ascii=False) + ";\n")
    HASHED["theme-init"] = hashed_asset("assets/js/theme-init.js")
    HASHED["strings"] = hashed_asset("assets/js/strings.js")
    counts = build_tool_pages()
    build_homepage()
    build_tools_index()
    build_info_pages()
    build_whats_new()
    build_hubs()
    build_ur_pages()
    build_sw()
    n_urls = build_seo_files()
    n_index = build_search_index()
    build_generator_files()
    print("tool pages:", len(counts))
    print("search index tools:", n_index)
    print("word counts (whole page incl. header/footer): min %d, max %d" % (min(w for _, w in counts), max(w for _, w in counts)))
    print("sitemap URLs:", n_urls)
    for slug, wc in sorted(counts, key=lambda x: x[1])[:5]:
        print("  shortest:", slug, wc)

if __name__ == "__main__":
    main()
