import sys, os, json
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "app.html"), encoding="utf-8").read()
data = open(os.path.join(here, "data.json"), encoding="utf-8").read()
json.loads(data)
data = data.replace("</", "<\\/")
frag = src.replace("/*__DATA__*/", data, 1)
# Logos (web/assets/*.png) go inline as data URIs so the page works offline and inside the artifact sandbox
import base64, re
def img(m):
    p = os.path.join(here, "assets", m.group(1) + ".png")
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode()
frag = re.sub(r"__IMG_([a-z0-9-]+)__", img, frag)
out = here
open(os.path.join(out, "caster-hub.html"), "w", encoding="utf-8").write(frag)
# Title, icons and theme colour must be in <head>: Edge/Chrome ignore icons in <body> and the window shows a globe.
# casterhub.ico (multi-size, next to index.html in the installed PC app) goes first for the Windows taskbar.
head_re = r'<title>.*?</title>\n?|<link rel="(?:icon|apple-touch-icon)"[^>]*>\n?|<meta name="theme-color"[^>]*>\n?'
cut = min(i for i in (frag.find("<style"), frag.find("<script"), len(frag)) if i >= 0)   # only the leading tags, not ones inside the JS
head = "".join(re.findall(head_re, frag[:cut]))
body = re.sub(head_re, "", frag[:cut]) + frag[cut:]
full = ('<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '<link rel="icon" href="casterhub.ico" sizes="16x16 32x32 48x48 64x64 128x128 256x256" type="image/x-icon">\n' + head +
        '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n'
        '</head>\n<body>\n' + body + '\n</body>\n</html>\n')
open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(full)
print("ok", len(full) // 1024, "KB")
