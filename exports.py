"""CSV and Excel downloads from one tenant snapshot, with no calculated user content."""

import csv, io, zipfile, re
from catalog import COLUMNS
from engine import check, now, log


def safe(v):
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, list):
        v = " | ".join(map(str, v))
    t = re.sub(
        r"[\x00-\x08\x0b-\x0c\x0e-\x1f]",
        "",
        str(v if v is not None and v != "" else "Unknown"),
    )[:32000]
    return "'" + t if t.lstrip(" \t\r\n\ufeff").startswith(("=", "+", "-", "@")) else t


def tables(s, filters):
    result = {k: [] for k in COLUMNS}

    def add(k, *row):
        key = list(COLUMNS)[k]
        assert len(row) == len(COLUMNS[key]), key
        result[key].append(list(map(safe, row)))

    jobs = s["listings"]
    if "jobs" in filters:
        wanted = set(filters["jobs"])
        jobs = [j for j in jobs if j["jid"] in wanted]
    selected = (
        {j["company"] for j in jobs}
        if "jobs" in filters
        else {x["id"] for x in s["companies"]}
    )
    if "companies" in filters:
        selected.intersection_update(filters["companies"])
    xs = {x["id"]: x for x in s["companies"] if x["id"] in selected}
    latest = lambda a, c: next((r for r in reversed(s[a]) if r["company"] == c), {})
    for j in jobs:
        c = j["company"]
        if c not in xs:
            continue
        x = xs[c]
        add(
            0,
            j["jid"],
            c,
            x["name"],
            j["role"],
            j["family"],
            x["industry"],
            j["city"],
            j.get("mode"),
            j["years"],
            j.get("maxYears"),
            j.get("employment"),
            j["salary"],
            j.get("upper"),
            j.get("currency"),
            j.get("payStatus"),
            j["skills"],
            j.get("preferred"),
            j["evidence"],
            j["alignment"],
            j["total"],
            j["provider"],
            j["citations"],
            j["source"],
            j.get("published"),
            j.get("first", j["stamp"]),
            j["stamp"],
            j["status"],
            "Synthetic"
            if s["demo"]
            else "Current source"
            if j["status"] == "Active"
            else "Recheck",
            j["action"],
        )
    for c, x in xs.items():
        reply = latest("responses", c).get("category")
        stage = (
            latest("meetings", c).get("outcome")
            or reply
            or latest("drafts", c).get("state")
            or "Research"
        )
        suggested = x.get("title") or (
            "Founder" if x.get("accelerator") else "University relations"
        )
        add(
            1,
            c,
            x["name"],
            x["website"],
            x.get("careers"),
            x["industry"],
            x.get("hq"),
            [j["city"] for j in jobs if j["company"] == c and j["geo"]],
            x.get("size"),
            x.get("funding"),
            x.get("investor"),
            x.get("accelerator"),
            x["jobTitles"],
            x["openCount"],
            x["kind"],
            x["fits"],
            x["employerScore"],
            x["confidence"],
            x["segment"],
            stage,
            suggested,
            x["format"],
            x["source"],
            x["retrieved"],
            stage,
        )
        if x.get("person"):
            add(
                2,
                c,
                c,
                x["name"],
                x["person"],
                x["title"],
                x.get("division"),
                x.get("seniority"),
                x.get("profile"),
                x.get("email"),
                "Verified" if x.get("checked") else x.get("verification", "Unverified"),
                x.get("reference"),
                x["relevance"],
                [j["family"] for j in jobs if j["company"] == c][:4],
                "Recruitment responsibility"
                if x["responsibility"]
                else "Verify hiring responsibility",
                x.get("checked"),
                x["owner"],
                reply or stage,
                "Suppressed" if x["blocked"] else "Clear",
                "Stop outreach" if x["blocked"] else "Manual review",
            )
    for d in s["drafts"]:
        c = d["company"]
        if c not in xs:
            continue
        x = xs[c]
        approved = next(
            (
                r
                for r in s["events"]
                if r["company"] == c
                and r["action"] == "Approved"
                and (
                    r["detail"].startswith("[" + str(d["id"]) + ",")
                    or r["detail"] == "Simulation"
                )
            ),
            {},
        )
        sent = next(
            (
                r
                for r in s["events"]
                if r["company"] == c
                and r["action"] in ("Delivered", "Submitted")
                and r["detail"]
                in (str(d["id"]), d.get("providerReference"), "Simulation")
            ),
            {},
        )
        reply = latest("responses", c).get("category")
        add(
            3,
            d["id"],
            x["name"],
            x.get("person"),
            d["recipient"],
            d["subject"],
            d["body"],
            x["source"],
            x["format"],
            d["state"],
            approved.get("actor"),
            d["due"],
            sent.get("stamp"),
            d["state"],
            reply,
            "Stopped" if reply or x["blocked"] else "Manual",
            latest("meetings", c).get("outcome"),
            d["owner"],
            "Review correspondence" if reply else "Human review",
        )
    for m in s["meetings"]:
        if m["company"] not in xs:
            continue
        x = xs[m["company"]]
        add(
            4,
            m["id"],
            x["name"],
            x.get("person"),
            x.get("title"),
            x["owner"],
            m["slot"][:10],
            m["slot"][11:],
            m["outcome"],
            x["format"],
            x["jobTitles"],
            m.get("notes"),
            m["outcome"],
            m.get("next"),
            m.get("followUp"),
        )
    for c, x in xs.items():
        signals = [
            j for j in s["evidence"] if j["company"] == c and j["kind"] != "Open roles"
        ]
        if not signals and x["kind"] != "Open roles":
            signals = [x]
        for signal in signals:
            add(
                5,
                str(c) + "-" + str(len(result["Hiring_Signals"]) + 1),
                x["name"],
                signal["kind"],
                signal["evidence"],
                "Confirmed"
                if signal["kind"] in ("Hiring plan", "Campus hiring")
                else "Inferred",
                signal["source"],
                signal["published"],
                signal.get("stamp", x["retrieved"]),
                signal["confidence"],
                signal.get("family", x["role"]),
                x["employerScore"],
                "Review source",
            )
    for j in jobs:
        if j["company"] in xs:
            add(
                5,
                j["jid"],
                xs[j["company"]]["name"],
                "Vacancy",
                j["evidence"],
                "Confirmed" if j["status"] == "Active" else j["status"],
                j["source"],
                j["published"],
                j["stamp"],
                j["confidence"],
                j["family"],
                j["total"],
                j["action"],
            )
    for o in s["diagnostics"]:
        add(
            6,
            o["source"] + " · " + o["board"],
            o["status"],
            o["query"],
            o["stamp"],
            o["raw"],
            o["duplicates"],
            o["expired"],
            o["filtered"],
            o["qualified"],
            o["seconds"],
            o["cost"],
            o["error"] or "—",
        )
    return result


def export(s, kind, filters):
    from fastapi.responses import Response

    check(kind in [*COLUMNS, "zip", "xlsx"], "Unknown export")
    check(
        s["access"] == "admin"
        or kind
        in [
            "Jobs_Master",
            "Companies_Master",
            "Hiring_Signals",
            "Discovery_Diagnostics",
        ],
        "Administrator required for contact exports",
        403,
    )
    data = tables(s, filters)
    stamp = now()
    prefix = ("DEMO_" if s["demo"] else "") + stamp.replace(":", "-") + "_"
    stream = io.BytesIO()

    def csv_bytes(key):
        dest = io.StringIO(newline="")
        writer = csv.writer(dest)
        writer.writerow(COLUMNS[key])
        writer.writerows(data[key])
        return dest.getvalue().encode("utf-8-sig")

    if kind == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        wb.remove(wb.active)
        for key, records in data.items():
            sheet = wb.create_sheet(key)
            sheet.append(
                [
                    key.replace("_", " ")
                    + " · "
                    + stamp
                    + " IST"
                    + (" · Synthetic demo" if s["demo"] else "")
                ]
            )
            sheet.merge_cells(
                start_row=1, start_column=1, end_row=1, end_column=len(COLUMNS[key])
            )
            sheet["A1"].font = Font(name="Arial", size=14, bold=True, color="233650")
            sheet.row_dimensions[1].height = 27
            sheet.append(COLUMNS[key])
            for i, cell in enumerate(sheet[2]):
                cell.fill = PatternFill("solid", fgColor="26395D")
                cell.font = Font(name="Arial", size=10, color="FFFFFF", bold=True)
                sheet.column_dimensions[cell.column_letter].width = min(
                    58,
                    max(
                        [18, len(cell.value) + 5]
                        + [len(str(r[i])) + 2 for r in records[:120]]
                    ),
                )
            sheet.row_dimensions[2].height = 21
            for r in records:
                sheet.append(r)
            sheet.freeze_panes = "C3"
            sheet.auto_filter.ref = (
                "A2:" + get_column_letter(len(COLUMNS[key])) + str(sheet.max_row)
            )
        wb.save(stream)
        name = "Covalent.xlsx"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif kind == "zip":
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
            for key in COLUMNS:
                z.writestr(key + ".csv", csv_bytes(key))
        name = "Covalent.zip"
        mime = "application/zip"
    else:
        stream.write(csv_bytes(kind))
        name = kind + ".csv"
        mime = "text/csv"
    return Response(
        stream.getvalue(),
        media_type=mime,
        headers={"Content-Disposition": 'attachment; filename="' + prefix + name + '"'},
    )
