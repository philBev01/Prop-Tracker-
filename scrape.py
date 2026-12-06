"""Reads current 25K prices, activation fees, rules and each firm's public code from
Save On Prop Firms, then applies your confirmed codes from overrides.json and your
own codes from my_codes.json, and writes data.json."""
import csv, json, os, re, datetime as dt
import requests
from bs4 import BeautifulSoup

BASE = "https://saveonpropfirms.com"
FIRMS = {  # short name: (name on the site, accounts page)
    "Apex": ("Apex Trader Funding", "/prop-firms/apex-trader-funding/accounts"),
    "MyFundedFutures": ("My Funded Futures", "/prop-firms/my-funded-futures/accounts"),
    "Lucid": ("Lucid Trading", "/prop-firms/lucid-trading/accounts"),
}
SIZE = "25K"
GENERIC = re.compile(r"Standard|DLL|NAF|No Act(ivation)?( Fee)?", re.I)  # labels that need the plan heading added


def get(path):
    r = requests.get(BASE + path, headers={"User-Agent": "Mozilla/5.0 (personal price tracker)"}, timeout=30)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")


def money(s):
    m = re.search(r"\d[\d,]*\.?\d*", s or "")
    return float(m.group().replace(",", "")) if m else None


def label(s):
    m = re.match(r"\$(\d+)K\s*(.*)", s.strip())
    return (m.group(1) + "K", m.group(2).strip() or "Standard") if m else (None, None)


def parse_firm(path, site_name):
    prices, rules, group = {}, {}, ""
    for node in get(path).find_all(["h2", "table"]):
        if node.name == "h2":  # plan headings like "Apex Trader Funding Intraday"
            text = node.get_text(" ", strip=True)
            if text.startswith(site_name):
                group = text[len(site_name):].strip()
            continue
        rows = [[c.get_text(" ", strip=True) for c in r.find_all(["th", "td"])] for r in node.find_all("tr")]
        if not rows:
            continue
        head = " ".join(rows[0])
        for c in rows[1:]:
            size, plan = label(c[0]) if c else (None, None)
            if size != SIZE:
                continue
            if group and GENERIC.fullmatch(plan):
                plan = group if plan == "Standard" else f"{group} {plan}"
            if "List price" in head and len(c) >= 5:
                act = money(c[3]) or 0.0
                allin = money(c[2])  # the source's all-in price already includes the activation fee
                public = allin - act if (allin is not None and act and allin - act > 0) else allin
                prices[plan] = dict(plan=plan, list=money(c[1]), public=public, act=act, reset=money(c[4]))
            elif "Target" in head and "Min days" in head and len(c) >= 6:
                rules[plan] = dict(target=c[1], drawdown=c[2], daily=c[3], consistency=c[4], mindays=c[5])
    return [dict(p, **rules.get(n, {})) for n, p in prices.items()]


def parse_codes(soup):
    lines, codes = list(soup.stripped_strings), {}
    for short, (name, _) in FIRMS.items():
        for i, l in enumerate(lines):
            if l != name:
                continue
            block = " ".join(lines[i + 1:i + 16])
            m = re.match(r"Save\s*(\d+)\s*%\s*Applies to\s*(.+?)\s+(\S+)\s+Verified\s+(\w+\s+\d+)", block)
            if m:
                codes[short] = dict(pct=float(m.group(1)), applies=m.group(2), code=m.group(3), verified=m.group(4))
                break
    return codes


def main():
    old = json.load(open("data.json")) if os.path.exists("data.json") else {"rows": []}
    mine = json.load(open("my_codes.json"))
    ov = json.load(open("overrides.json")) if os.path.exists("overrides.json") else {}
    olds = {(r["firm"], r["plan"]): r for r in old["rows"]}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
    errors, codes, rows = [], {}, []
    try:
        codes = parse_codes(get("/promos"))
    except Exception as e:
        errors.append(f"Codes: {e}")
    for short, (name, path) in FIRMS.items():
        try:
            got = [dict(r, firm=short) for r in parse_firm(path, name)]
        except Exception as e:
            got = []
            errors.append(f"{short}: {e}")
        if not got:
            errors.append(f"{short}: no 25K plans read, showing last saved data")
            got = [dict(r, stale=True) for r in old["rows"] if r["firm"] == short]
        rows += got
    for firm, o in ov.items():  # codes you confirmed on the firm's own site
        codes[firm] = dict(pct=o.get("pct"), applies=o.get("applies", "All plans"), code=o.get("code", ""),
                           verified=o.get("verified", "") + " (confirmed by you)")
    for r in rows:
        o = ov.get(r["firm"], {})
        p = o.get("plans", {}).get(r["plan"], {})
        r["list"] = p.get("list", r["list"])
        if o.get("pct") is not None and r["list"]:
            r["public"] = round(r["list"] * (1 - o["pct"] / 100), 2)
        if "price" in p:
            r["public"] = p["price"]
        mc = {n: q[r["firm"]] for n, q in mine.items() if q.get(r["firm"])}
        name, pct = max(mc.items(), key=lambda x: x[1]) if mc else (None, 0)
        r["mine_code"] = name
        r["mine"] = round(r["list"] * (1 - pct / 100), 2) if pct and r["list"] else None
        use_mine = r["mine"] is not None and (r["public"] is None or r["mine"] < r["public"])
        r["best"] = r["mine"] if use_mine else r["public"]
        r["best_code"] = name if use_mine else codes.get(r["firm"], {}).get("code")
        r["total"] = round(r["best"] + (r.get("act") or 0), 2) if r["best"] is not None else None
        old_row = olds.get((r["firm"], r["plan"]))
        if old_row:
            r["prev"] = old_row["best"] if old_row["best"] != r["best"] else old_row.get("prev")
    key = lambda rs: sorted((r["firm"], r["plan"], r["list"], r["public"], r["best"]) for r in rs)
    if key(rows) != key(old["rows"]):
        fresh = not os.path.exists("history.csv")
        with open("history.csv", "a", newline="") as f:
            w = csv.writer(f)
            if fresh:
                w.writerow(["time", "firm", "plan", "list", "public_code_price", "your_code_price", "best", "activation", "total"])
            for r in rows:
                w.writerow([now, r["firm"], r["plan"], r["list"], r["public"], r["mine"], r["best"], r.get("act"), r["total"]])
    json.dump(dict(checked=now, codes=codes, mine=mine, errors=errors, rows=rows), open("data.json", "w"), indent=1)


if __name__ == "__main__":
    main()
