import pandas as pd

from services.ingest import num


def analyze(d, kind):
    d = d.copy()
    out = {}
    issues = []

    def issue(row, typ, detail, priority="متوسط"):
        issues.append(
            {
                "url": str(row.get("url", row.get("source", row.get("broken", "")))),
                "type": typ,
                "evidence": detail,
                "priority": priority,
            }
        )

    if kind == "broken":
        out["لینک‌های شکسته"] = d
        if "broken" in d:
            out["تکرار مقصد"] = (
                d.groupby("broken", dropna=False).size().reset_index(name="count").sort_values("count", ascending=False)
            )
            for _, r in d.iterrows():
                issue(r, "لینک شکسته", str(r["broken"]), "بالا")
    elif kind == "gsc":
        for c in ["clicks", "impressions", "position", "ctr"]:
            if c in d:
                d[c] = num(d[c])
        if "ctr" in d:
            # percent strings already stripped by num; infer per original row
            raw = d["ctr"].copy()
            percent = d["ctr"].gt(1)
            d.loc[percent, "ctr"] = raw[percent] / 100
        if {"clicks", "impressions"} <= set(d):
            d["ctr"] = d["clicks"] / d["impressions"].replace(0, float("nan"))
        out["داده عملکرد"] = d
        if {"impressions", "position", "ctr"} <= set(d):
            q = d[(d.impressions >= 100) & d.position.between(4, 15) & (d.ctr < 0.03)]
            out["فرصت‌های سریع"] = q
            for _, r in q.iterrows():
                issue(r, "بررسی CTR و رتبه", f"impressions={r.impressions}, position={r.position}")
        if {"query", "url"} <= set(d):
            g = d.groupby("query")["url"].nunique().reset_index(name="pages")
            out["کوئری چندصفحه‌ای (نیازمند بررسی)"] = g[g.pages > 1]
    elif kind == "crawl":
        out["داده خزش"] = d
        if "status" in d:
            s = num(d.status)
            out["وضعیت HTTP"] = d.assign(status=s).groupby("status", dropna=False).size().reset_index(name="count")
            for _, r in d[s.ge(400)].iterrows():
                issue(r, "خطای HTTP", str(r.status), "بالا")
        for c in ["title", "meta", "h1"]:
            if c in d:
                for _, r in d[d[c].astype(str).str.strip().eq("")].iterrows():
                    issue(r, "فیلد خالی", c)
                dup = d[c].astype(str).str.strip()
                mask = dup.ne("") & dup.duplicated(keep=False)
                if mask.any():
                    out["تکراری " + c] = d[mask]
        if "depth" in d:
            out["عمق زیاد"] = d[num(d.depth) > 3]
        if "inlinks" in d:
            out["بدون لینک مشاهده‌شده"] = d[num(d.inlinks) == 0]
        if {"url", "redirect"} <= set(d):
            links = dict(zip(d.url.astype(str), d.redirect.astype(str)))
            chains = []
            for start in links:
                seen = set()
                cur = start
                while cur in links and links[cur] and cur not in seen:
                    seen.add(cur)
                    cur = links[cur]
                if cur in seen:
                    chains.append({"url": start, "result": "loop", "end": cur})
                elif len(seen) > 1:
                    chains.append({"url": start, "result": "chain", "end": cur})
            out["زنجیره و حلقه"] = pd.DataFrame(chains)
    elif kind == "backlinks":
        out["بک‌لینک‌ها"] = d
        for c in ["domain", "anchor", "target"]:
            if c in d:
                out["توزیع " + c] = (
                    d.groupby(c, dropna=False).size().reset_index(name="count").sort_values("count", ascending=False)
                )
    elif kind == "ga4":
        out["عملکرد"] = d
        if {"sessions", "events"} <= set(d):
            d["conversion_per_session"] = num(d.events) / num(d.sessions).replace(0, float("nan"))
            out["رویداد به نشست"] = d
    elif kind == "links":
        out["لینک‌ها"] = d
        for c in ["source", "target", "anchor"]:
            if c in d:
                out["توزیع " + c] = d.groupby(c, dropna=False).size().reset_index(name="count")
    else:
        out["داده"] = d
    if issues:
        out["موارد بررسی"] = pd.DataFrame(issues)
    return out


def compare(a, b, key):
    if key not in a or key not in b:
        raise ValueError("ستون کلید در هر دو فایل لازم است")
    x = set(a[key].astype(str))
    y = set(b[key].astype(str))
    return pd.DataFrame(
        [
            {"key": k, "state": "جدید" if k not in x else "مشترک" if k in y else "در فایل جدید مشاهده نشد"}
            for k in sorted(x | y)
        ]
    )


def priority(impact, reach, commercial, urgency, effort, confidence):
    return round((impact + reach + commercial + urgency) * confidence / 4 / (1 + effort / 5), 2)
