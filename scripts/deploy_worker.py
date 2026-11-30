"""Deploy a static site as a single Cloudflare Worker that embeds every file as a module.

usage: python3 deploy_worker.py <site_dir> <script_name>
Text files become text modules (imported as strings), binaries become data modules
(imported as ArrayBuffer). The account credential is injected by the session proxy.
"""
import json
import os
import sys

import requests

SITE, NAME = sys.argv[1], sys.argv[2]
ACCOUNT = os.environ["CLOUDFLARE_ACCOUNT_ID"]
API = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers/scripts/{NAME}"

TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".webp": "image/webp", ".png": "image/png",
    ".json": "application/json", ".svg": "image/svg+xml", ".ico": "image/x-icon",
    ".webmanifest": "application/manifest+json",
}
TEXT = {".html", ".js", ".css", ".json", ".svg", ".webmanifest"}

files = []
for root, _, names in os.walk(SITE):
    for n in sorted(names):
        full = os.path.join(root, n)
        rel = os.path.relpath(full, SITE).replace(os.sep, "/")
        files.append(rel)
files.sort()

imports, table, parts = [], [], []
for i, rel in enumerate(files):
    ext = os.path.splitext(rel)[1].lower()
    mod = f"static/{rel}"
    imports.append(f"import f{i} from {json.dumps('./' + mod)};")
    # html stays fresh; everything else may be cached for an hour
    # no-transform: Cloudflare must not inject anything (e.g. the analytics beacon)
    cache = "no-cache, no-transform" if ext == ".html" else "public, max-age=3600, no-transform"
    table.append(f"  {json.dumps('/' + rel)}: [f{i}, {json.dumps(TYPES.get(ext, 'application/octet-stream'))}, {json.dumps(cache)}],")
    data = open(os.path.join(SITE, rel), "rb").read()
    ctype = "text/plain" if ext in TEXT else "application/octet-stream"
    parts.append((mod, (mod, data, ctype)))

worker = "\n".join(imports) + """

const FILES = {
""" + "\n".join(table) + """
};

export default {
  async fetch(request) {
    const url = new URL(request.url);
    let path = decodeURIComponent(url.pathname);
    if (path.endsWith('/')) path += 'index.html';
    const hit = FILES[path];
    if (!hit || !['GET', 'HEAD'].includes(request.method)) {
      return new Response('Not found', { status: 404, headers: { 'content-type': 'text/plain' } });
    }
    const [body, type, cache] = hit;
    return new Response(request.method === 'HEAD' ? null : body, {
      headers: {
        'content-type': type,
        'cache-control': cache,
        'x-content-type-options': 'nosniff',
        'referrer-policy': 'strict-origin-when-cross-origin',
      },
    });
  },
};
"""

metadata = {"main_module": "index.js", "compatibility_date": "2024-11-01"}
multipart = [("metadata", (None, json.dumps(metadata), "application/json")),
             ("index.js", ("index.js", worker.encode(), "application/javascript+module"))] + parts
total = sum(len(p[1][1]) for p in multipart[1:])
print(f"{len(files)} files, {total / 1024:.0f} KB payload")
r = requests.put(API, headers={"Authorization": "Bearer dummy"}, files=multipart, timeout=180)
d = r.json()
print("upload", r.status_code, d.get("success"), d.get("errors"))
if not d.get("success"):
    sys.exit(1)
