#!/usr/bin/env python3
"""Weekly full-mirror refresh of Full/ from the three big upstreams.

Downloads each upstream as ONE tarball (per-file fetching is far too
slow through proxies), regroups the files into thematic folders and
regenerates Full/INDEX.md. Layout produced:

  Full/blackmatrix7/<Loon|Clash>/<group>/<Category>/<files verbatim>
  Full/metacubex/geosite/<group>/<name>.list|.yaml
  Full/metacubex/geoip/<name>.list|.yaml
  Full/v2fly/<group>/<data file>
  Full/aapls/Ai.list|Ai.yaml            (whole table, viewer: rules.aapls.com)
  Full/OverseasAI/OverseasAI.list|.yaml (whole table, viewer12)

The merged Loon AI list (Full/blackmatrix7/Loon/人工智能/AI.list) is
owned by scripts/update_rules.py, not by this script; it is preserved
across refreshes. A failed download aborts before touching Full/.
"""
import io
import re
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL = ROOT
PRESERVE = [FULL / "blackmatrix7" / "Loon" / "人工智能" / "AI.list"]

GROUPS = [
    ("广告与隐私", ["advertis", "adblock", "adguard", "block", "reject", "tracker",
                    "privacy", "telemetry", "malware", "phishing", "fingerprint"]),
    ("分流功能", ["global", "china", "proxy", "direct", "lan", "asn", "geoip",
                  "private", "download", "httpdns", "hijack", "dns", "region",
                  "domestic", "oversea", "final", "fallback", "icloudprivate",
                  "scholar", "education", "university"]),
    ("人工智能", ["ai", "openai", "claude", "anthropic", "chatgpt", "gemini",
                  "copilot", "bard", "perplexity", "poe", "huggingface", "midjourney"]),
    ("流媒体", ["netflix", "youtube", "disney", "hbo", "spotify", "music", "video",
                "tv", "primevideo", "appletv", "twitch", "bilibili", "iqiyi",
                "youku", "tencentvideo", "niconico", "abema", "hulu", "dazn",
                "paramount", "peacock", "crunchyroll", "tidal", "deezer",
                "podcast", "radio", "streaming", "media", "viu", "wetv",
                "mytvsuper", "nowtv", "kkbox", "kktv", "friday", "litv",
                "hamivideo", "catchplay", "bbtv", "vimeo", "dailymotion",
                "soundcloud", "pandora", "bbc", "itv", "channel4", "skygo",
                "encore", "starz", "showtime", "amc", "fx", "cwtv", "plex"]),
    ("社交通讯", ["telegram", "twitter", "facebook", "instagram", "whatsapp",
                  "discord", "line", "wechat", "weixin", "qq", "weibo", "tiktok",
                  "reddit", "pinterest", "snapchat", "linkedin", "tumblr",
                  "mastodon", "bluesky", "threads", "signal", "viber", "kakao",
                  "naver", "clubhouse", "spaces", "social", "messenger", "meta"]),
    ("游戏", ["game", "steam", "xbox", "playstation", "nintendo", "epic",
              "gog", "origin", "ea", "ubisoft", "blizzard", "battlenet", "riot",
              "minecraft", "roblox", "fortnite", "genshin", "mihoyo", "hoyoverse",
              "tencentgames", "neteasegames", "garena", "rockstar", "valve",
              "nvidia", "geforce", "assassin", "pokemon", "konami", "sega",
              "capcom", "bandai", "squareenix", "nexon", "ncsoft", "pearlabyss"]),
    ("购物支付", ["paypal", "amazon", "ebay", "shopping", "shop", "taobao",
                  "tmall", "jd", "pinduoduo", "alipay", "payment", "visa",
                  "mastercard", "stripe", "wise", "revolut", "payoneer",
                  "shopee", "lazada", "rakuten", "etsy", "walmart", "costco",
                  "ikea", "nike", "adidas", "commerce"]),
    ("金融财经", ["binance", "crypto", "coin", "bank", "finance", "stock",
                  "trading", "okx", "bybit", "huobi", "gate", "kucoin",
                  "coinbase", "kraken", "bitfinex", "bitstamp", "broker",
                  "invest", "forex", "bloomberg", "wsj", "ftchinese"]),
    ("开发与工具", ["github", "gitlab", "docker", "developer", "dev", "npm",
                    "python", "jetbrains", "stackoverflow", "cloudflare",
                    "aws", "amazonwebservices", "azure", "googlecloud", "gcp",
                    "digitalocean", "linode", "vultr", "oracle", "ibm", "cdn",
                    "akamai", "fastly", "cloudfront", "notion", "figma",
                    "dropbox", "drive", "onedrive", "box", "mega", "sync",
                    "vpn", "tool", "software", "update",
                    "adobe", "microsoft", "office", "windows", "google",
                    "apple", "icloud", "samsung", "xiaomi", "huawei", "oppo",
                    "vivo", "mozilla", "firefox", "chrome", "opera", "brave"]),
    ("新闻阅读", ["news", "nytimes", "bbcnews", "cnn", "reuters", "apnews",
                  "guardian", "washingtonpost", "economist", "nikkei", "zaobao",
                  "mingpao", "hk01", "initium", "medium", "substack", "quora",
                  "zhihu", "douban", "wikipedia", "wiki", "reading", "novel",
                  "manga", "comic", "kindle", "book"]),
    ("成人", ["porn", "adult", "xvideos", "pornhub", "xhamster",
              "missav", "youporn", "redtube", "brazzers"]),
    ("生活出行", ["map", "airline", "hangkong", "hotel", "travel", "flight",
                  "booking", "airbnb", "uber", "didi", "food", "delivery",
                  "weather", "health", "fitness", "sport", "nba", "fifa",
                  "espn", "olympic", "ticket", "movie", "cinema"]),
]
TOKEN_ONLY = {"line"}


def _tokens(name: str):
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)
    return [t.lower() for t in re.split(r"[^A-Za-z0-9]+", spaced) if t]


def classify(name: str) -> str:
    squashed = re.sub(r"[^a-z0-9]+", "", name.lower())
    toks = _tokens(name)
    for group, keys in GROUPS:
        for k in keys:
            if len(k) <= 3 or k in TOKEN_ONLY:
                if k in toks:
                    return group
            elif k in squashed:
                return group
    return "其他"


def fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "loon-full-mirror/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


def fetch_text(url: str) -> str:
    return fetch_bytes(url).decode("utf-8", "replace")


def extract(tar_bytes: bytes, stage: Path, patterns) -> Path:
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        members = [m for m in tf.getmembers()
                   if any(re.search(p, m.name) for p in patterns)]
        tf.extractall(stage, members=members)
    return next(p for p in stage.iterdir() if p.is_dir())


def rebuild_bm7(stage_root: Path):
    src = stage_root / "rule"
    dest_base = FULL / "blackmatrix7"
    shutil.rmtree(dest_base, ignore_errors=True)
    n = 0
    for platform in ("Loon", "Clash"):
        for cat_dir in sorted((src / platform).iterdir()):
            if not cat_dir.is_dir():
                continue
            for f in cat_dir.iterdir():
                if f.is_file():
                    dest = dest_base / platform / classify(cat_dir.name) / cat_dir.name / f.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, dest)
                    n += 1
    print(f"blackmatrix7: {n} files")


def rebuild_metax(stage_root: Path):
    src = stage_root / "geo"
    dest_base = FULL / "metacubex"
    shutil.rmtree(dest_base, ignore_errors=True)
    n = 0
    for sub in ("geosite", "geoip"):
        for f in sorted((src / sub).iterdir()):
            if f.is_file() and f.suffix in (".list", ".yaml"):
                cat = f.name.rsplit(".", 1)[0]
                dest = (dest_base / "geosite" / classify(cat) / f.name) if sub == "geosite" \
                    else (dest_base / "geoip" / f.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
                n += 1
    print(f"metacubex: {n} files")


def rebuild_v2fly(stage_root: Path):
    src = stage_root / "data"
    dest_base = FULL / "v2fly"
    shutil.rmtree(dest_base, ignore_errors=True)
    n = 0
    for f in sorted(src.iterdir()):
        if f.is_file():
            dest = dest_base / classify(f.name) / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
            n += 1
    print(f"v2fly: {n} files")


def list_to_yaml(text: str):
    kinds = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-REGEX",
             "IP-CIDR", "IP-CIDR6"}
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "," not in s:
            continue
        kind, value = (p.strip() for p in s.split(",", 1))
        if kind.upper() in kinds:
            out.append(f"{kind.upper()},{value}")
    return out


def rebuild_tables():
    jobs = [
        ("https://rules.aapls.com/RuleSet/Ai.list", FULL / "aapls" / "Ai"),
        ("https://raw.githubusercontent.com/viewer12/OverseasAI.list/main/rule/Loon/OverseasAI/OverseasAI.list",
         FULL / "OverseasAI" / "OverseasAI"),
    ]
    for url, stem in jobs:
        text = fetch_text(url)
        stem.parent.mkdir(parents=True, exist_ok=True)
        stem.with_suffix(".list").write_text(text, encoding="utf-8")
        rules = list_to_yaml(text)
        stem.with_suffix(".yaml").write_text(
            "payload:\n" + "".join(f"  - {r}\n" for r in rules), encoding="utf-8")
        print(f"{stem.parent.name}: list + yaml ({len(rules)} rules)")


SPLIT_LIMIT = 755458  # connector per-file cap; git itself has no such limit,
SPLIT_CHUNK = 700_000  # but the repo layout must stay identical either way


def split_oversize():
    """Split any Full/ file over the connector cap into .partNN pieces so
    the snapshot push path and the Actions git path produce the same
    layout. The mapping is recorded in Full/SPLIT.md."""
    big = [f for f in sorted(FULL.rglob("*"))
           if f.is_file() and f.stat().st_size > SPLIT_LIMIT
           and ".part" not in f.name]
    lines = ["# 超限文件拆分清单", "",
             f"以下 {len(big)} 个上游文件超过 GitHub 连接器单文件上限（{SPLIT_LIMIT} 字节），",
             "已按 700,000 字节顺序拆成 `.partNN` 分片存入本仓库，内容逐字节可拼回原文件：",
             "`cat <原名>.part* > <原名>`。每周自动刷新时按同一规则重新拆分。", ""]
    for f in big:
        data = f.read_bytes()
        parts = [data[i:i + SPLIT_CHUNK] for i in range(0, len(data), SPLIT_CHUNK)]
        for i, part in enumerate(parts, 1):
            f.with_name(f.name + f".part{i:02d}").write_bytes(part)
        f.unlink()
        lines.append(f"- `{f.relative_to(ROOT)}`（{len(data)} 字节）→ {len(parts)} 片")
    (FULL / "SPLIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"split: {len(big)} oversize files")


def main() -> int:
    saved = {}
    for p in PRESERVE:
        if p.exists():
            saved[p] = p.read_bytes()

    with tempfile.TemporaryDirectory() as td:
        stage = Path(td)
        bm = extract(fetch_bytes(
            "https://codeload.github.com/blackmatrix7/ios_rule_script/tar.gz/refs/heads/master"),
            stage / "bm7", [r"/rule/(Loon|Clash)/"])
        rebuild_bm7(bm)
        mx = extract(fetch_bytes(
            "https://codeload.github.com/MetaCubeX/meta-rules-dat/tar.gz/refs/heads/meta"),
            stage / "mx", [r"/geo/(geosite|geoip)/[^/]+\.(list|yaml)$"])
        rebuild_metax(mx)
        vf = extract(fetch_bytes(
            "https://codeload.github.com/v2fly/domain-list-community/tar.gz/refs/heads/master"),
            stage / "vf", [r"/data/"])
        rebuild_v2fly(vf)

    rebuild_tables()
    for p, data in saved.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    split_oversize()

    sys.path.insert(0, str(Path(__file__).parent))
    import gen_index
    gen_index.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
