"""Assemble index.html from page/: inline the CSS, the scripts and the data."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, "page", *a)

html = open(P("page.src.html")).read()
css = open(P("style.css")).read()
data = open(P("data.json")).read()
js = open(P("cloth.js")).read() + "\n" + open(P("main.js")).read()

assert "</script" not in data
html = html.replace("/*STYLE*/", css).replace("/*DATA*/", data).replace("/*SCRIPT*/", js)
open(os.path.join(HERE, "index.html"), "w").write(html)
print("index.html", os.path.getsize(os.path.join(HERE, "index.html")), "bytes")
