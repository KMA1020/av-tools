import json, re, urllib.request
BASE = "https://kma1020.github.io/av-tools/"
KEY = "5a7932db42dca3ad47b599adbc1bd171"
urls = re.findall(r"<loc>(.*?)</loc>", open("sitemap.xml").read())
body = json.dumps({"host": "kma1020.github.io", "key": KEY, "keyLocation": BASE + KEY + ".txt", "urlList": urls}).encode()
req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
try:
    print("IndexNow status:", urllib.request.urlopen(req, timeout=30).status, "for", len(urls), "urls")
except Exception as e:
    print("IndexNow ping failed (not fatal):", e)
