#!/usr/bin/env python3
"""生成映匣（Yingxia）订阅：只保留能拉到片单、且首集 m3u8 真实可播的苹果 CMS 源。

用法：
  python3 scripts/build.py            # 测全部源，写 sub.json + status.json
  python3 scripts/build.py --offline  # 不联网，直接把 sources.json 原样导出

设计要点：
- sub.json 永远包含 sources.json 里的全部源，测挂的也不会被删掉（避免美国 runner 误判导致源凭空消失）。
- status.json 记录每个源的实测结果，App 里按需禁用即可。
- 任一源连续失败 2 次才在 status 里标 dead（state.json 记次数）。
"""
import json, sys, os, time, subprocess, concurrent.futures as cf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"
TIMEOUT = 15
# 本机 Clash/Verge 的系统代理端口。部分 CMS 域名直连会被 reset（大陆常见），
# 走代理就正常；能直连的仍然优先直连，因为手机上未必挂梯子。
PROXY = os.environ.get("CMSPROXY", "http://127.0.0.1:7897")


def _curl(url, proxy=None, t=TIMEOUT):
    cmd = ["curl", "-sS", "--max-time", str(t), "-L", "-A", UA]
    cmd += ["-x", proxy] if proxy else ["--noproxy", "*"]
    cmd += [url]
    return subprocess.run(cmd, capture_output=True).stdout


USED_PROXY = set()


def get(url, t=TIMEOUT):
    raw = _curl(url, None, t)
    if not raw and PROXY:
        raw = _curl(url, PROXY, t)
        if raw:
            USED_PROXY.add(url)
    try:
        return json.loads(raw.decode("utf-8", "ignore")), len(raw)
    except Exception:
        return None, len(raw)


def jget(url, t=TIMEOUT):
    return get(url, t)[0]


def probe(src):
    api = src["api"].rstrip("/")
    sep = "&" if "?" in api else "?"
    lst = jget(f"{api}{sep}ac=list&pg=1")
    if not isinstance(lst, dict) or str(lst.get("code")) not in ("1", "200"):
        return dict(ok=False, reason=f"ac=list 失败 code={ (lst or {}).get('code') }")

    det = jget(f"{api}{sep}ac=detail&pg=1")
    items = (det or {}).get("list") or []
    if not items:
        return dict(ok=False, reason="ac=detail 空片单")

    play = "-"
    for it in items:
        pu = str(it.get("vod_play_url") or "")
        urls = [u.split("$")[-1] for u in pu.split("#") if ".m3u8" in u]
        if urls:
            raw = _curl(urls[0], None, TIMEOUT)
            if raw[:7] != b"#EXTM3U" and PROXY:
                raw2 = _curl(urls[0], PROXY, TIMEOUT)
                if raw2[:7] == b"#EXTM3U":
                    raw = raw2
                    USED_PROXY.add(urls[0])
            if raw[:7] == b"#EXTM3U":
                play = "ok"
            elif raw.lstrip()[:5] == b"<html":
                play = "404"
            else:
                play = f"bytes{len(raw)}"
            break

    total = lst.get("total") or 0
    latest = max([str(i.get("vod_time") or "") for i in items][:20] or [""])
    via = " via-proxy" if (api in USED_PROXY or f"{api}{sep}ac=list&pg=1" in USED_PROXY) else ""
    return dict(
        ok=play in ("ok", "-"),
        reason=f"classes={len(lst.get('class') or [])} total={total} play={play}{via}",
        total=total,
        latest=latest,
        play=play,
        proxy=bool(via),
    )


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main():
    offline = "--offline" in sys.argv
    conf = load(os.path.join(ROOT, "sources.json"), {"sources": []})
    sources = conf.get("sources", [])
    state = load(os.path.join(ROOT, "state.json"), {})
    results = {}

    if offline:
        for s in sources:
            results[s["key"]] = dict(ok=True, reason="offline build")
    else:
        with cf.ThreadPoolExecutor(10) as ex:
            for src, res in zip(sources, ex.map(probe, sources)):
                results[src["key"]] = res
                print(f"{src['name']:8s} {'OK ' if res['ok'] else 'BAD'} {res['reason']}")

    sites = []
    for s in sources:
        r = results.get(s["key"], {})
        fails = 0 if r.get("ok") else state.get(s["key"], {}).get("fails", 0) + 1
        state[s["key"]] = {"fails": fails, "dead": fails >= 2, "last": r.get("reason", ""),
                           "checked": time.strftime("%Y-%m-%d %H:%M:%S")}
        sites.append({
            "key": s["key"],
            "name": s["name"],
            "type": 1,
            "api": s["api"],
            "searchable": 1,
            "quickSearch": 1,
            "filterable": 1,
            "changeable": 1,
            "playerType": 1,
            "ext": "dead" if state[s["key"]]["dead"]
                   else ("ok-proxy" if r.get("ok") and r.get("proxy") else ("ok" if r.get("ok") else "warn")),
        })

    sub = {
        "spider": "",
        "wallpaper": "",
        "sites": sites,
        "lives": load(os.path.join(ROOT, "lives.json"), {}).get("lives", []),
    }
    dump(os.path.join(ROOT, "sub.json"), sub)
    dump(os.path.join(ROOT, "state.json"), state)
    dump(os.path.join(ROOT, "status.json"), {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "ok": sum(1 for v in results.values() if v.get("ok")),
        "total": len(sources),
        "detail": results,
    })
    print(f"\n写好了：{len(sites)} 条源，{sub['lives'].__len__()} 条直播 → sub.json")


if __name__ == "__main__":
    main()
