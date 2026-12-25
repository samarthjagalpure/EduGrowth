import hashlib, urllib.request
import pandas as pd


def download(RAW, ROOT):
    RAW.mkdir(exist_ok=True)
    for line in (ROOT / "hashes.txt").read_text(encoding="utf8").splitlines():
        digest, name = line.split()
        path = ROOT / name
        if not path.exists():
            repo = (
                "divitk/EdTech-Lead-Scoring-Case-Study"
                if path.name == "Leads.csv"
                else "Ernest-30/Edtech-Analysis"
            )
            data = urllib.request.urlopen(
                "https://raw.githubusercontent.com/" + repo + "/main/" + path.name,
                timeout=60,
            ).read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(
                    "Upstream file changed. Review source before updating hashes: "
                    + name
                )
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Local file differs from reference snapshot: " + name)


def read_tables(RAW):
    def read(file):
        d = pd.read_csv(RAW / (file + ".csv"), skipinitialspace=True)
        for col in d.select_dtypes("object"):
            d[col] = d[col].str.strip().replace({"": "Unknown", "Select": "Unknown"})
        return d

    l = read("leads_basic_details")
    a = read("sales_managers_assigned_leads_details")
    c = read("leads_interaction_details")
    d = read("leads_demo_watched_details")
    r = read("leads_reasons_for_no_interest")
    x = read("Leads")
    return l, a, c, d, r, x
