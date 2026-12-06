"""Reads the active sale codes for Apex, MyFundedFutures and Lucid from
ThePropFirmGuide's deals page and writes deals.json."""
import json, os, re, datetime as dt
import requests
from bs4 import BeautifulSoup

URL = "https://thepropfirmguide.com/futures-deals/"
NAMES = {"Apex": "Apex Trader Funding", "MyFundedFutures": "My Funded Futures", "Lucid": "Lucid Trading"}


def main():
    old = json.load(open("deals.json")) if os.path.exists("deals.json") else {"deals": {}}
    out = dict(old, checked=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), error="")
    try:
        r = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (personal price tracker)"}, timeout=30)
        r.raise_for_status()
        lines = list(BeautifulSoup(r.text, "html.parser").stripped_strings)
        starts = [i for i in range(len(lines) - 1) if "active offer" in lines[i + 1] and "active offer" not in lines[i]]
        deals = {}
        for k, i in enumerate(starts):
            firm = next((f for f, n in NAMES.items() if n == lines[i]), None)
            if not firm:
                continue
            block = lines[i:(starts[k + 1] if k + 1 < len(starts) else len(lines))]
            found = []
            for j, l in enumerate(block):
                if "Claim deal" not in l:
                    continue
                inline = l.split("Claim deal")[0].strip()
                b = j + 1 if inline else j
                code = inline or block[j - 1]
                title = block[b - 4] if b >= 4 else ""
                desc = block[b - 2] if b >= 2 else ""
                m = re.search(r"(\d+)\s*%", title)
                found.append(dict(code=code, pct=float(m.group(1)) if m else None, applies=title, note=desc[:220]))
            if found:
                deals[firm] = found
        if not deals:
            raise ValueError("no codes found on the page, showing last saved codes")
        out["deals"] = deals
    except Exception as e:
        out["error"] = str(e)
    json.dump(out, open("deals.json", "w"), indent=1)


if __name__ == "__main__":
    main()
