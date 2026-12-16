#!/usr/bin/env python3
"""抓取四档播客源，合并成一条汇总 RSS，写入 podcasts.xml"""
import re, html, os, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ET.register_namespace("itunes", ITUNES)

SOURCES = [
    ("钱婧老师的会客厅", "https://rsshub.ktachibana.party/xiaoyuzhou/podcast/63b794e9ff0f96d42f829859", 10),
    ("无人知晓", "https://rsshub.ktachibana.party/xiaoyuzhou/podcast/611719d3cb0b82e1df0ad29e", 10),
    ("狗.且偷生", "https://rsshub.ktachibana.party/xiaoyuzhou/podcast/6570409bd6e0ff5822c8df21", 10),
    ("纵横四海", "https://www.ximalaya.com/album/67531569.xml", 10),
]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "podcasts.xml")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml,application/xml,*/*"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()

def strip_html(s, limit=90):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit] + ("…" if len(s) > limit else "")

def parse_date(it):
    for tag in ("pubDate", "{http://purl.org/dc/elements/1.1/}date"):
        v = it.findtext(tag)
        if v:
            try:
                d = parsedate_to_datetime(v.strip())
                if d.tzinfo is None:
                    d = d.replace(tzinfo=timezone.utc)
                return d
            except Exception:
                pass
    return None

def main():
    entries = []
    for name, url, cap in SOURCES:
        root = None
        for attempt in range(3):
            try:
                root = ET.fromstring(fetch(url))
                break
            except Exception as e:
                print("抓取失败", name, "第", attempt + 1, "次：", e)
                time.sleep(5 * (attempt + 1))
        if root is None:
            print("跳过", name)
            continue
        items = root.findall(".//item")[:cap]
        for it in items:
            d = parse_date(it)
            if d is None:
                continue
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            guid = (it.findtext("guid") or link or title).strip()
            enc = it.find("enclosure")
            audio = enc.get("url") if enc is not None else ""
            length = (enc.get("length") if enc is not None else "") or "0"
            entries.append(dict(
                title=f"[{name}] {title}", link=link, guid=f"{name}-{guid}",
                desc=strip_html(it.findtext("description") or ""), audio=audio,
                length=length, dur=it.findtext("{%s}duration" % ITUNES) or "", date=d))
        print("抓取", name, len(items), "条")

    entries.sort(key=lambda x: x["date"], reverse=True)

    rss = ET.Element("rss", {"version": "2.0"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = "我的播客·汇总"
    ET.SubElement(ch, "link").text = "https://www.xiaoyuzhoufm.com/"
    ET.SubElement(ch, "description").text = "小宇宙订阅的四档节目合并源：钱婧老师的会客厅、无人知晓、狗.且偷生、纵横四海。按发布时间倒序。"
    ET.SubElement(ch, "language").text = "zh-cn"
    ET.SubElement(ch, "lastBuildDate").text = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    ET.SubElement(ch, "generator").text = "podcast-merge"

    for e in entries:
        it = ET.SubElement(ch, "item")
        ET.SubElement(it, "title").text = e["title"]
        ET.SubElement(it, "link").text = e["link"]
        g = ET.SubElement(it, "guid", {"isPermaLink": "false"})
        g.text = e["guid"]
        ET.SubElement(it, "pubDate").text = e["date"].strftime("%a, %d %b %Y %H:%M:%S +0000")
        ET.SubElement(it, "description").text = e["desc"]
        if e["audio"]:
            ET.SubElement(it, "enclosure", {"url": e["audio"], "length": e["length"] or "0", "type": "audio/mpeg"})
        if e["dur"]:
            ET.SubElement(it, "{%s}duration" % ITUNES).text = e["dur"]

    ET.ElementTree(rss).write(OUT, encoding="utf-8", xml_declaration=True)
    print("共", len(entries), "条 →", OUT, os.path.getsize(OUT), "字节")

if __name__ == "__main__":
    main()
