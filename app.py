"""
SEO Data Studio — main Streamlit application
Phase 1: professional UI shell, theme, grouped nav, dashboard cards
All previous analysis / ingest / export capabilities preserved.
"""

from __future__ import annotations

import io
import json

import pandas as pd
import streamlit as st

import domain.compare_crawl as compare_crawl
import domain.decisions as decisions
import domain.filters_tasks as filters_tasks
import domain.frog_import as frog_import
import domain.money_map as money_map
import domain.onpage_checks as onpage_checks
import domain.scoring as scoring
import domain.war_log as war_log
import services.analyze as analyze
import services.db as db
import services.export as export
import services.ingest as ingest
import services.notifications as notifications
import services.notify_channels as notify_channels
import services.ops.deploy_checklist as deploy_checklist
import services.ops.report_brief as report_brief
import services.ops.tickets as tickets
import services.ops.url_migration as url_migration
import services.projects as project_store
import services.rag.rag_export as rag_export
import services.rag.rag_retrieve as rag_retrieve
import services.rag.rag_vector as rag_vector
import services.scheduler as scheduler
import services.system_health as system_health
from crawler import trial
from crawler.patterns import extract_with_patterns
from domain.link_graph import summarize_links
from ui.layout import (
    action_row,
    empty_state,
    metric_card,
    page_title,
    render_header,
    render_job_dock,
    render_sidebar,
    render_topbar,
)
from ui.nav import label_for
from ui.theme import get_theme_mode, inject_theme, set_theme_mode
from ui.views import table_tools

st.set_page_config(
    page_title="SEO Data Studio",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

db.init()
inject_theme()

# ---------------------------------------------------------------------------
# Session defaults
# ---------------------------------------------------------------------------
if "nav" not in st.session_state:
    st.session_state["nav"] = "dashboard"
if "theme_mode" not in st.session_state:
    st.session_state["theme_mode"] = "dark"

# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------
projects = project_store.list_active()

# Handle pending project creation from sidebar form
if "_pending_project" in st.session_state:
    pending = st.session_state.pop("_pending_project")
    try:
        project_store.create_project(pending["name"], pending.get("domain", ""), pending.get("client", ""))
    except ValueError as e:
        st.session_state["_project_error"] = str(e)
    st.rerun()

_project_error = st.session_state.pop("_project_error", None)
if _project_error:
    st.sidebar.error(_project_error)
active_project = st.session_state.get("active_project")
if projects and active_project not in [r["id"] for r in projects]:
    active_project = projects[0]["id"]
elif not projects:
    active_project = None

project_id, nav = render_sidebar(projects, active_project, st.session_state["nav"])
st.session_state["nav"] = nav
st.session_state["active_project"] = project_id

# Due schedules (start quietly if due — user can see in notifications)
try:
    for sch in scheduler.due_schedules():
        if sch.get("project_id") == project_id:
            from crawler.worker import start_job as _sj

            _jid = _sj(
                project_id,
                {
                    "start_url": sch["start_url"],
                    "max_pages": int(sch.get("max_pages") or 30),
                    "max_depth": 2,
                    "delay_seconds": 1.0,
                    "use_sitemap": True,
                    "respect_robots": True,
                    "same_host_only": True,
                },
            )
            scheduler.mark_ran(project_id, sch["start_url"])
            notifications.add(project_id, "خزش زمان‌بندی‌شده شروع شد", f"Job {_jid} · {sch['start_url']}", "info")
            st.session_state["active_crawl_job"] = _jid
except Exception:
    pass


if not projects or project_id is None:
    render_header("SEO Data Studio", "برای شروع یک پروژه بسازید", "شروع", "info")
    empty_state("هنوز پروژه‌ای ندارید", "از سایدبار «پروژه جدید» را باز کنید")
    st.stop()

project = next(r for r in projects if r["id"] == project_id)
project_label = project["name"]
if project.get("domain"):
    project_label = f"{project['name']} · {project['domain']}"

snaps = db.query(
    "SELECT id,name,kind,created,filename FROM snapshots WHERE project=? ORDER BY id DESC",
    (project_id,),
)
ids = [r["id"] for r in snaps]
labels = {r["id"]: f"{r['name']} | {r['kind']} | {r['created']} | #{r['id']}" for r in snaps}


def pick(label: str = "داده", key: str | None = None):
    return st.selectbox(label, ids, format_func=lambda x: labels[x], key=key)


def downloads(tables: dict):
    a, b, c = st.columns(3)
    with a:
        st.download_button("Excel", export.excel(tables), "report.xlsx", key=f"dl_xlsx_{nav}")
    with b:
        st.download_button("Word", export.word(tables), "report.docx", key=f"dl_docx_{nav}")
    with c:
        first = next(iter(tables.values()))
        st.download_button(
            "CSV (جدول اول)",
            first.to_csv(index=False).encode("utf-8-sig"),
            "report.csv",
            key=f"dl_csv_{nav}",
        )


# ===========================================================================
# TOPBAR + JOB DOCK STATE
# ===========================================================================
_unread = notifications.list_for(project_id, unread_only=True) if project_id else []
_job_hint = ""
_active_job = None
try:
    from crawler.worker import get_job, list_jobs

    jobs = list_jobs(project_id, limit=5)
    for j in jobs:
        if j.get("status") in ("running", "queued", "cancelling"):
            _active_job = get_job(j["id"])
            _job_hint = f"{j.get('status')} · {j.get('done', 0)}"
            break
    if _active_job is None and jobs:
        # show last completed briefly on crawler pages via dock
        last = get_job(jobs[0]["id"])
        if last and last.get("status") in ("completed", "failed", "running", "queued"):
            st.session_state["_last_job"] = last
except Exception:
    pass

render_topbar(
    project.get("name") or "",
    project.get("domain") or "",
    nav_id=nav,
    unread=len(_unread),
    job_hint=_job_hint,
)

# Global search
with st.expander("جست‌وجوی سراسری در پروژه", expanded=False):
    gq = st.text_input("URL، عنوان، تسک یا یادداشت", key="global_search_q", placeholder="عبارت…")
    if gq and gq.strip():
        q = gq.strip().lower()
        hits = []
        for t in db.records(project_id, "task"):
            blob = f"{t.get('title','')} {t.get('body','')} {t.get('url','')}".lower()
            if q in blob:
                hits.append({"نوع": "تسک", "عنوان": t.get("title"), "جزئیات": (t.get("body") or "")[:120]})
        for n in db.records(project_id, "note"):
            blob = f"{n.get('title','')} {n.get('body','')}".lower()
            if q in blob:
                hits.append({"نوع": "یادداشت", "عنوان": n.get("title"), "جزئیات": (n.get("body") or "")[:120]})
        for s in snaps[:30]:
            if q in str(s.get("name", "")).lower() or q in str(s.get("kind", "")).lower():
                hits.append({"نوع": "snapshot", "عنوان": s.get("name"), "جزئیات": s.get("kind")})
        # latest crawl titles
        try:
            for s in snaps:
                if s.get("kind") in ("crawl", "broken"):
                    df = db.load_snapshot(s)
                    if df is None or df.empty:
                        continue
                    cols = [c for c in ("url", "title", "h1") if c in df.columns]
                    if not cols:
                        continue
                    for _, row in df.head(500).iterrows():
                        blob = " ".join(str(row.get(c, "")) for c in cols).lower()
                        if q in blob:
                            hits.append(
                                {
                                    "نوع": "صفحه",
                                    "عنوان": str(row.get("title") or "")[:80],
                                    "جزئیات": str(row.get("url") or "")[:120],
                                }
                            )
                            if len(hits) >= 40:
                                break
                    break
        except Exception:
            pass
        if hits:
            st.dataframe(pd.DataFrame(hits[:40]), use_container_width=True, hide_index=True)
        else:
            st.info("نتیجه‌ای پیدا نشد.")

# ===========================================================================
# DASHBOARD
# ===========================================================================
if nav == "dashboard":
    unread = _unread
    page_title("خانه عملیاتی", "امتیاز، اقدامات اولویت‌دار و وضعیت پروژه")
    if unread:
        with st.expander(f"اعلان‌های خوانده‌نشده ({len(unread)})", expanded=False):
            for n in unread[:8]:
                st.write(f"**{n.get('title')}** — {n.get('body','')}")
            if st.button("خواندم"):
                notifications.mark_all_read(project_id)
                st.rerun()

    n_snaps = len(snaps)
    n_tasks = len(db.records(project_id, "task"))
    n_experiments = len(db.records(project_id, "experiment"))
    n_rules = len(db.records(project_id, "rule"))
    n_notes = len(db.records(project_id, "note"))

    # Aggregate quick issue counts from latest crawl/broken snapshots if present
    critical_hint = "—"
    broken_count = 0
    pages_count = 0
    for s in snaps:
        if s["kind"] in ("crawl", "broken") and pages_count == 0:
            try:
                d = db.load_snapshot(s["id"])
                pages_count = len(d)
                if "status" in d.columns:
                    from services.ingest import num as _num

                    statuses = _num(d["status"])
                    critical_hint = int((statuses >= 400).sum())
                if s["kind"] == "broken" or "broken" in d.columns:
                    broken_count = len(d)
            except Exception:
                pass
            break

    from domain import dashboard as dash_metrics

    dm = dash_metrics.metrics(project_id)
    dm_cols = st.columns(4)
    with dm_cols[0]:
        metric_card("تعداد URL", dm["urls"] if dm["urls"] is not None else "قابل ارزیابی نیست", "آخرین خزش")
    with dm_cols[1]:
        metric_card(
            "خطاهای 4xx",
            dm["http_4xx"] if dm["http_4xx"] is not None else "قابل ارزیابی نیست",
            "آخرین خزش",
            tone="danger" if dm["http_4xx"] else "",
        )
    with dm_cols[2]:
        metric_card("تسک باز", dm["open_tasks"], "وضعیت غیر از «بسته»")
    with dm_cols[3]:
        metric_card("آخرین خزش", dm["last_crawl"] or "هنوز نیست", "زمان ذخیره آخرین Snapshot خزش")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("فایل‌های ثبت‌شده", n_snaps, "Snapshotهای پروژه")
    with c2:
        metric_card("وظایف", n_tasks, "تسک‌های ثبت‌شده")
    with c3:
        metric_card(
            "خطاهای HTTP (نمونه خزش)",
            critical_hint if critical_hint != "—" else "—",
            "از آخرین داده خزش/خطا",
            tone="danger" if isinstance(critical_hint, int) and critical_hint > 0 else "",
        )
    with c4:
        metric_card(
            "لینک‌های شکسته (ورودی)",
            broken_count if broken_count else "—",
            "از آخرین فایل broken",
            tone="warning" if broken_count else "",
        )

    st.markdown("")

    # Health from latest crawl snapshot
    health = None
    for s in snaps:
        if s["kind"] == "crawl":
            try:
                cdf = db.load_snapshot(s["id"])
                health = scoring.score_from_crawl(cdf)
                break
            except Exception:
                pass
    if health and health.get("score") is not None:
        st.metric("امتیاز سلامت سئو", f"{health['score']} / 100", delta=str(health.get("label") or ""))
        st.progress(min(100, float(health["score"])) / 100.0)
        with st.expander("جزئیات امتیاز و کسری‌ها"):
            st.caption(health.get("formula", ""))
            for name, sec in (health.get("sections") or {}).items():
                st.write(
                    f"**{name}**: {sec.get('score')} (وزن {sec.get('weight')}) — {'قابل ارزیابی' if sec.get('evaluable') else 'داده ناکافی'}"
                )
            if health.get("deductions"):
                st.dataframe(pd.DataFrame(health["deductions"]), use_container_width=True, hide_index=True)

    _actions = []
    if n_tasks:
        _actions.append({"title": "پیگیری وظایف باز", "detail": f"{n_tasks} تسک در صف کار", "tone": "info"})
    if broken_count:
        _actions.append(
            {"title": "رفع خطاهای ۴xx / شکسته", "detail": f"{broken_count} مورد شناسایی‌شده", "tone": "danger"}
        )
    if n_snaps == 0:
        _actions.append(
            {"title": "اولین خزش یا ورود داده", "detail": "از بخش خزشگر یا مرکز ورود داده شروع کنید", "tone": "warning"}
        )
    elif not _actions:
        _actions.append(
            {"title": "بررسی گزارش مدیریتی", "detail": "از بخش گزارش، خروجی Word/RAG بسازید", "tone": "info"}
        )
    if len(_actions) < 3 and n_snaps:
        _actions.append({"title": "مقایسه با خزش قبلی", "detail": "تغییر title و URLهای جدید/حذف‌شده", "tone": "info"})
    page_title("اقدامات اولویت‌دار")
    action_row(_actions[:3])
    q1, q2, q3 = st.columns(3)
    with q1:
        if st.button("رفتن به خزشگر", use_container_width=True):
            st.session_state["nav"] = "crawler"
            st.rerun()
    with q2:
        if st.button("رفتن به وظایف", use_container_width=True):
            st.session_state["nav"] = "tasks"
            st.rerun()
    with q3:
        if st.button("گزارش و RAG", use_container_width=True):
            st.session_state["nav"] = "reports"
            st.rerun()

    # Weekly decision + war log
    page_title("برنامه هفته")
    _pdf = None
    for s in snaps:
        if s.get("kind") == "crawl":
            try:
                _pdf = db.load_snapshot(s["id"])
                break
            except Exception:
                pass
    plan = decisions.build_weekly_plan(_pdf, open_tasks=n_tasks)
    st.write("**باید انجام شود**")
    for x in plan.get("must") or []:
        st.write(f"- {x}")
    st.write("**اگر وقت بود**")
    for x in plan.get("maybe") or []:
        st.write(f"- {x}")
    st.write("**عمداً نه**")
    for x in plan.get("skip") or []:
        st.write(f"- {x}")
    with st.expander("War Log"):
        for e in war_log.list_entries(db.records, project_id)[:10]:
            st.caption(e.get("created", ""))
            st.write(f"**{e.get('title','')}** — {e.get('body','')}")
        with st.form("war_log_form"):
            wt = st.text_input("عنوان رخداد")
            wb = st.text_area("شرح")
            if st.form_submit_button("ثبت در War Log") and wt.strip():
                war_log.add_entry(project_id, wt.strip(), wb.strip(), db.add_record)
                st.rerun()

    col_a, col_b = st.columns([2, 1])
    with col_a:
        page_title("آخرین ورودی‌های داده", "Snapshotهای ذخیره‌شده در این پروژه")
        if snaps:
            st.dataframe(pd.DataFrame(snaps), use_container_width=True, hide_index=True)
        else:
            empty_state("هنوز فایلی وارد نشده. از «مرکز ورود داده» شروع کنید یا داده نمونه اضافه کنید.")
    with col_b:
        page_title("دسترسی سریع")
        st.write("**پروژه فعال**")
        st.write(project["name"])
        st.caption(project.get("domain") or "—")
        st.metric("قوانین / یادداشت‌ها", f"{n_rules} / {n_notes}")
        demo_on = st.toggle(
            "حالت Demo (فقط آزمایش رابط)",
            value=False,
            key="demo_mode_toggle",
            help="داده ساختگی فقط وقتی این گزینه روشن است نمایش داده می‌شود. روی داده واقعی اثر ندارد.",
        )
        if demo_on and st.button("ساخت داده نمونه در پروژه Demo", use_container_width=True):
            demo = pd.DataFrame(
                {
                    "url": [
                        "https://example.com/a",
                        "https://example.com/b",
                        "https://example.com/c",
                    ],
                    "query": ["سنگ قبر", "سنگ قبر", "سنگ مرمر"],
                    "clicks": [40, 15, 12],
                    "impressions": [3000, 900, 450],
                    "position": [6, 9, 12],
                }
            )
            # Fake rows go to a dedicated [DEMO] project, never into the current real project.
            demo_pid = db.get_or_create_demo_project()
            db.save_snapshot(demo_pid, "[DEMO] نمونه — داده ساختگی", "gsc", demo, "demo")
            st.session_state["active_project"] = demo_pid
            st.rerun()
        if demo_on:
            st.caption("داده نمونه در پروژه جدای «[DEMO]» ذخیره می‌شود و پروژه واقعی تغییر نمی‌کند.")

# ===========================================================================
# PROJECTS MANAGEMENT (Phase 1 shell — edit/archive later)
# ===========================================================================
elif nav == "projects":
    render_header("مدیریت پروژه‌ها", "پروژه‌های مستقل؛ داده‌ها ترکیب نمی‌شوند", "فاز ۲")
    page_title("فهرست پروژه‌ها")
    all_projects = project_store.list_all()
    if not all_projects:
        empty_state("هنوز پروژه‌ای ندارید", "از منوی کناری «پروژه جدید» را بسازید")
    else:
        st.dataframe(
            pd.DataFrame(all_projects)[
                ["id", "name", "domain", "client", "site_type", "language", "archived", "created"]
            ],
            use_container_width=True,
            hide_index=True,
        )
        ids = [p["id"] for p in all_projects]
        labels = {p["id"]: f"{p['name']}{' (بایگانی)' if p['archived'] else ''}" for p in all_projects}
        pm_id = st.selectbox("پروژه برای ویرایش", ids, format_func=lambda x: labels[x], key="pm_select")
        target = project_store.get_project(pm_id)
        st.markdown("### ویرایش پروژه")
        site_labels = {
            "": "نامشخص",
            "blog": "وبلاگ",
            "ecommerce": "فروشگاهی",
            "corporate": "شرکتی",
            "news": "خبری",
            "other": "سایر",
        }
        lang_labels = {"fa": "فارسی", "en": "انگلیسی", "ar": "عربی", "mixed": "ترکیبی"}
        with st.form(f"edit_project_{pm_id}"):
            e_name = st.text_input("نام پروژه", value=target["name"])
            e_domain = st.text_input("دامنه", value=target.get("domain") or "", placeholder="example.com")
            e_client = st.text_input("کارفرما", value=target.get("client") or "")
            e_site = st.selectbox(
                "نوع سایت",
                project_store.SITE_TYPES,
                index=project_store.SITE_TYPES.index(target.get("site_type") or ""),
                format_func=lambda x: site_labels.get(x, x),
            )
            e_lang = st.selectbox(
                "زبان اصلی",
                project_store.LANGUAGES,
                index=project_store.LANGUAGES.index(target.get("language") or "fa"),
                format_func=lambda x: lang_labels.get(x, x),
            )
            e_excl = st.text_area(
                "الگوهای حذف از خزش (هر خط یک مسیر، مثل /cart/*)",
                value=target.get("exclude_patterns") or "",
                help="ذخیره می‌شود؛ موتور خزش در نسخه‌های بعدی از آن استفاده می‌کند.",
            )
            if st.form_submit_button("ذخیره تغییرات", type="primary"):
                try:
                    project_store.update_project(
                        pm_id,
                        name=e_name,
                        domain=e_domain,
                        client=e_client,
                        site_type=e_site,
                        language=e_lang,
                        exclude_patterns=e_excl,
                    )
                    st.success("تغییرات ذخیره شد.")
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

        col_arch, _ = st.columns([1, 2])
        with col_arch:
            if target["archived"]:
                if st.button("بازگردانی از بایگانی", key=f"unarch_{pm_id}", use_container_width=True):
                    project_store.set_archived(pm_id, False)
                    st.rerun()
            elif st.button("بایگانی پروژه", key=f"arch_{pm_id}", use_container_width=True):
                project_store.set_archived(pm_id, True)
                st.session_state.pop("active_project", None)
                st.rerun()
            st.caption("بایگانی داده را پاک نمی‌کند؛ پروژه از فهرست فعال پنهان می‌شود.")

        with st.expander("حذف دائمی پروژه (برگشت‌ناپذیر)"):
            st.warning(
                "همه Snapshotها، رکوردها و الگوهای نگاشت این پروژه حذف می‌شود. "
                "برای تأیید، نام دقیق پروژه را تایپ کنید."
            )
            del_confirm = st.text_input("نام پروژه برای تأیید", key=f"del_confirm_{pm_id}")
            if st.button("حذف دائمی این پروژه", type="primary", key=f"del_btn_{pm_id}"):
                try:
                    project_store.delete_project(pm_id, del_confirm)
                    st.session_state.pop("active_project", None)
                    st.rerun()
                except ValueError as err:
                    st.error(str(err))

        # ===========================================================================
        # INGEST
        # ===========================================================================
        st.markdown("### یادداشت و تگ پروژه")
        from services import project_notes

        with st.form("proj_note_form", clear_on_submit=True):
            pn_text = st.text_area("یادداشت پروژه", key="pn_text")
            pn_tags = st.text_input("تگ‌ها (با ویرگول جدا کنید)", key="pn_tags")
            pn_save = st.form_submit_button("ذخیره یادداشت")
        if pn_save:
            try:
                project_notes.add_note(pm_id, pn_text, pn_tags)
                st.success("یادداشت ذخیره شد.")
            except ValueError as exc:
                st.warning(str(exc))
        pn_filter = st.selectbox(
            "فیلتر بر اساس تگ",
            ["همه"] + project_notes.all_tags(pm_id),
            key="pn_filter",
        )
        for note in project_notes.list_notes(pm_id, None if pn_filter == "همه" else pn_filter):
            with st.container(border=True):
                st.write(note["text"])
                st.caption("تگ: " + (", ".join(note.get("tags") or []) or "—"))
                if st.button("حذف", key=f"pn_del_{note['id']}"):
                    project_notes.delete_note(pm_id, note["id"])
                    st.rerun()

        st.markdown("### گزارش کوتاه و بکاپ پروژه")
        from services import backup as backup_svc
        from services import latest_report as latest_report_svc

        if st.button("ساخت گزارش Word از آخرین خزش", key="lr_btn"):
            try:
                st.session_state["lr_blob"] = (pm_id, latest_report_svc.build_latest_report(pm_id))
            except ValueError as exc:
                st.warning(str(exc))
        lr = st.session_state.get("lr_blob")
        if lr and lr[0] == pm_id:
            st.download_button("دریافت گزارش کوتاه Word", lr[1], "seo-latest-report.docx", key="lr_dl")
        st.download_button(
            "دریافت بکاپ ZIP این پروژه",
            backup_svc.export_project(pm_id),
            f"project-{pm_id}-backup.zip",
            key="bk_dl",
        )
        st.caption("بازیابی بکاپ در پایگاه داده به‌صورت پروژه جدید انجام می‌شود و پروژه موجود بازنویسی نمی‌شود.")
        up = st.file_uploader("بازیابی از ZIP بکاپ", type=["zip"], key="bk_up")
        if up is not None and st.button("بازیابی به‌عنوان پروژه جدید", key="bk_restore"):
            try:
                new_id = backup_svc.restore_project(up.getvalue())
                st.success(f"پروژه بازیابی شد (شناسه {new_id}).")
            except backup_svc.BackupError as exc:
                st.error(str(exc))

elif nav == "ingest":
    render_header("مرکز ورود داده", "CSV · Excel · JSON · TXT — پردازش مرحله‌ای با بازخورد زنده", "ایجکس‌مانند")

    st.caption("مراحل: ۱ انتخاب فایل → ۲ پیش‌نمایش → ۳ نگاشت → ۴ ثبت")
    kinds = ["screaming_frog", "gsc", "ga4", "crawl", "broken", "backlinks", "links", "other"]
    c_kind, c_multi = st.columns([2, 1])
    with c_kind:
        kind = st.selectbox("نوع داده / منبع", kinds, help="نوع گزارش برای تحلیل بعدی")
    with c_multi:
        st.caption("چند فایل هم‌زمان پشتیبانی می‌شود")

    st.info(
        "خروجی Screaming Frog باید **CSV یا Excel** باشد — نه فایل پروژه `.dbseospider`.\n\n"
        "در Frog: Bulk Export → Internal → HTML  (یا File → Export) و فایل CSV را اینجا بگذارید."
    )
    files = st.file_uploader(
        "فایل CSV / Excel / JSON / TXT",
        type=["csv", "xlsx", "xls", "txt", "json"],
        accept_multiple_files=True,
        key="ingest_uploader",
    )
    st.caption("فرمت‌های پروژه Frog مثل dbseospider / seospider پشتیبانی نمی‌شوند.")

    if not files:
        empty_state(
            "فایلی انتخاب نشده",
            "از Screaming Frog خروجی CSV بگیرید، نوع را screaming_frog بگذارید، بعد آپلود کنید",
        )
    else:
        if "ingest_saved_hashes" not in st.session_state:
            st.session_state["ingest_saved_hashes"] = set()
        for i, f in enumerate(files):
            with st.container(border=True):
                frog_error = ingest.frog_project_error(f.name)
                if frog_error:
                    st.error(frog_error)
                    continue
                st.markdown(f"**📄 {f.name}** · {len(f.getvalue()):,} بایت")
                digest = ingest.file_hash(f.getvalue())
                st.caption(f"SHA-256: `{digest[:16]}…`")

                # Already saved in this browser session → stop the loop
                if digest in st.session_state["ingest_saved_hashes"]:
                    st.success(
                        "این فایل در این نشست ثبت شد. "
                        "برای import جدید، فایل را از باکس حذف کنید یا فایل دیگری انتخاب کنید."
                    )
                    continue

                dup = ingest.find_duplicate_snapshot(project_id, digest, db.query)
                if dup:
                    st.warning(
                        f"این محتوا قبلاً در Snapshot #{dup['id']} " f"({dup['name']} · {dup['created']}) ثبت شده."
                    )
                    force = st.checkbox(
                        "می‌خواهم دوباره ثبت کنم (نسخه جدید)",
                        key=f"force_dup_{digest[:12]}",
                    )
                    if not force:
                        st.caption("بدون تیک «ثبت دوباره»، پردازش کامل تکرار نمی‌شود.")
                        continue

                progress = st.progress(0, text="در انتظار پردازش…")
                status_box = st.empty()

                try:
                    progress.progress(15, text="خواندن فایل…")
                    sheet = 0
                    if f.name.lower().endswith((".xlsx", ".xls")):
                        sheets = pd.ExcelFile(io.BytesIO(f.getvalue())).sheet_names
                        sheet = st.selectbox("Sheet", sheets, key=f"sheet{i}")

                    with st.status("در حال بارگذاری و تشخیص ستون‌ها…", expanded=False) as status:
                        raw = ingest.read_file(f, sheet)
                        raw.columns = [str(x) for x in raw.columns]
                        progress.progress(40, text="پیش‌نمایش…")
                        status.update(label=f"خوانده شد: {len(raw)} ردیف، {len(raw.columns)} ستون", state="complete")

                    st.dataframe(raw.head(20), use_container_width=True, height=220)

                    guess = ingest.guess(raw.columns)
                    opts = [""] + list(raw.columns)
                    templates = project_store.list_mappings(project_id)
                    tpl_labels = {t["id"]: t["name"] for t in templates}
                    tpl_choice = st.selectbox(
                        "الگوی ذخیره‌شده این پروژه",
                        [None] + [t["id"] for t in templates],
                        format_func=lambda x: "بدون الگو" if x is None else tpl_labels[x],
                        key=f"tpl_{i}",
                    )
                    base = dict(guess)
                    if tpl_choice is not None:
                        base.update(next(t["mapping"] for t in templates if t["id"] == tpl_choice))
                    mapping = {}
                    with st.expander("۳ — نگاشت ستون‌ها (خودکار + اصلاح دستی)", expanded=True):
                        mcols = st.columns(3)
                        keys = list(guess.keys())
                        for ki, k in enumerate(keys):
                            with mcols[ki % 3]:
                                mapping[k] = st.selectbox(
                                    k,
                                    opts,
                                    index=opts.index(base[k]) if base.get(k) in opts else 0,
                                    key=f"m{i}_{k}_{tpl_choice}",
                                )
                    tpl_c1, tpl_c2 = st.columns([2, 1])
                    with tpl_c1:
                        tpl_name = st.text_input(
                            "نام این نگاشت برای استفاده بعدی",
                            key=f"tpl_name_{i}",
                            placeholder="مثلاً اسکرینمینگ فروشگاه",
                        )
                    with tpl_c2:
                        st.write("")
                        if st.button("ذخیره به‌عنوان الگو", key=f"tpl_save_{i}", use_container_width=True):
                            try:
                                project_store.save_mapping(project_id, tpl_name, mapping)
                                st.success("الگو ذخیره شد.")
                            except ValueError as err:
                                st.error(str(err))

                    do_clean = st.checkbox("پاک‌سازی فاصله و ی/ک فارسی", value=True, key=f"clean{i}")
                    progress.progress(70, text="نرمال‌سازی…")

                    work = ingest.clean(raw) if do_clean else raw
                    if kind == "screaming_frog" or frog_import.is_frog_headers(work.columns):
                        renames = frog_import.frog_rename_map(work.columns)
                        work = frog_import.normalize_frog(work)
                        st.caption("پروفایل Screaming Frog اعمال شد")
                        # Keep the user's manual choices (made on raw column names),
                        # translated to the renamed columns.
                        mapping = {k: (renames.get(v, v) if v else v) for k, v in mapping.items()}
                    d = ingest.normalize(work, mapping)
                    if not len(d.columns):
                        progress.progress(100, text="نگاشت ناقص")
                        st.warning("حداقل یک ستون نگاشت کنید.")
                        continue

                    mapped_n = len([c for c in d.columns if c])
                    d, rejected = ingest.split_rejected(d, kind)
                    st.success(
                        f"آماده ثبت: **{len(d)}** ردیف معتبر · **{mapped_n}** ستون نگاشت‌شده · "
                        f"**{len(rejected)}** ردیف ردشده"
                    )
                    if len(rejected):
                        st.warning("ردیف‌های ردشده ذخیره نمی‌شوند. فایل را اصلاح کنید یا فهرست آن‌ها را دانلود کنید.")
                        st.download_button(
                            "دانلود ردیف‌های ردشده (CSV)",
                            rejected.to_csv(index=False).encode("utf-8-sig"),
                            file_name=f"rejected-{f.name.rsplit('.', 1)[0]}.csv",
                            mime="text/csv",
                            key=f"rej_dl_{i}",
                        )
                    st.dataframe(d.head(10), use_container_width=True, height=200)

                    progress.progress(90, text="آماده ذخیره")
                    save_col1, save_col2 = st.columns([1, 2])
                    with save_col1:
                        save_clicked = st.button(
                            "ثبت و ذخیره Snapshot",
                            type="primary",
                            key=f"save{i}",
                            use_container_width=True,
                            disabled=len(d) == 0,
                        )
                    with save_col2:
                        st.caption("داده نگاشت‌شده در دیتابیس پروژه ذخیره می‌شود و بعد از Refresh باقی می‌ماند.")

                    if save_clicked:
                        with st.status("در حال ذخیره در پایگاه داده…", expanded=True) as save_status:
                            meta_name = f"{f.name}#sha256:{digest}"
                            sid = db.save_snapshot(project_id, f.name, kind, d, meta_name, digest=digest)
                            save_status.update(
                                label=f"ذخیره شد — Snapshot #{sid}",
                                state="complete",
                            )
                        st.session_state["ingest_saved_hashes"].add(digest)
                        progress.progress(100, text="تمام")
                        st.success(f"Snapshot #{sid} ذخیره شد. " "فایل را از آپلودر بردارید تا پیام تکرار نیاید.")
                        st.rerun()
                    else:
                        progress.progress(100, text="منتظر تأیید شما برای ثبت")

                except Exception as e:
                    progress.progress(100, text="خطا")
                    st.error(f"خطا در پردازش فایل: {e}")

    st.markdown("### تاریخچه ورودهای این پروژه")
    history = project_store.list_imports(project_id)
    if not history:
        st.caption("هنوز داده‌ای برای این پروژه ثبت نشده است.")
    else:
        st.dataframe(
            pd.DataFrame(history)[["id", "name", "kind", "created"]],
            use_container_width=True,
            hide_index=True,
        )
        hist_labels = {h["id"]: f"#{h['id']} · {h['name']} · {h['created']}" for h in history}
        hist_pick = st.selectbox(
            "نوبت ورود برای حذف",
            [h["id"] for h in history],
            format_func=lambda x: hist_labels[x],
            key="hist_del_sel",
        )
        if st.checkbox("حذف این نوبت را تأیید می‌کنم", key="hist_del_ok"):
            if st.button("حذف نوبت ورود", type="primary", key="hist_del_btn"):
                picked = next(h for h in history if h["id"] == hist_pick)
                project_store.delete_snapshot(project_id, hist_pick)
                st.session_state.get("ingest_saved_hashes", set()).discard(picked.get("digest"))
                st.rerun()

# ===========================================================================
# CRAWLER
# ===========================================================================
elif nav == "crawler":
    import time as _time

    from crawler.worker import cancel_job, get_job, list_jobs, start_job

    render_header("Site Crawler", "پیشرفت زنده · مراحل اجرا · نمودار نتایج", "فعال")
    st.caption("خزش در پس‌زمینه اجرا می‌شود. فقط روی سایت‌هایی که اجازه دارید.")

    tab_run, tab_jobs, tab_patterns, tab_graph = st.tabs(["اجرای خزش", "صف و وضعیت", "الگوی استخراج", "گراف لینک"])

    # ---- patterns ----
    with tab_patterns:
        st.markdown("### الگوهای CSS / XPath / JSON-LD")
        if st.button("بارگذاری قالب فروشگاهی پیش‌فرض", key="load_shop_tpl"):
            from crawler.patterns import SHOP_TEMPLATE

            for pat in SHOP_TEMPLATE:
                db.add_record(project_id, "extract_pattern", pat)
            st.rerun()
        with st.form("pat_form"):
            pname = st.text_input("نام فیلد", "قیمت")
            method = st.selectbox("روش", ["css", "xpath", "attr", "jsonld"])
            expr = st.text_input("Selector / XPath / @type", ".price")
            attr = st.text_input("Attribute (برای attr یا فیلد jsonld)", "")
            if st.form_submit_button("ذخیره الگو"):
                db.add_record(
                    project_id,
                    "extract_pattern",
                    {"name": pname, "method": method, "expr": expr, "attr": attr},
                )
                st.rerun()
        pats = db.records(project_id, "extract_pattern")
        if pats:
            st.dataframe(pd.DataFrame(pats), use_container_width=True, hide_index=True)
        else:
            st.info("الگویی نیست — قالب فروشگاهی را بارگذاری کنید.")

        st.markdown("#### تست الگوها روی یک HTML نمونه")
        st.caption("HTML یک صفحه را بچسبانید. الگوهای همین پروژه روی آن اجرا می‌شوند؛ هیچ درخواست شبکه‌ای ارسال نمی‌شود.")
        sample_html = st.text_area("HTML صفحه نمونه", height=160, key="pat_sample_html")
        if st.button("اعمال الگوها روی این HTML", key="pat_test_btn"):
            if not sample_html.strip():
                st.warning("ابتدا HTML صفحه را وارد کنید.")
            elif not pats:
                st.warning("ابتدا حداقل یک الگو ذخیره کنید.")
            else:
                extracted = extract_with_patterns(
                    sample_html, [{k: r.get(k) for k in ("name", "method", "expr", "attr")} for r in pats]
                )
                st.dataframe(
                    pd.DataFrame([{"فیلد": k, "مقدار استخراج‌شده": v or "—"} for k, v in extracted.items()]),
                    use_container_width=True,
                    hide_index=True,
                )

    pattern_list = [
        {
            "name": r.get("name"),
            "method": r.get("method"),
            "expr": r.get("expr"),
            "attr": r.get("attr"),
        }
        for r in db.records(project_id, "extract_pattern")
    ]

    def _render_live_job(jid: str, auto_poll: bool = True) -> None:
        """Show step pipeline + progress + charts for one job."""
        detail = get_job(jid)
        if not detail:
            st.warning(f"Job `{jid}` پیدا نشد.")
            return

        status = detail.get("status") or "—"
        prog = detail.get("progress") or {}
        done = int(prog.get("done") or 0)
        total = int((detail.get("config") or {}).get("max_pages") or 30)
        pct = min(100, int(100 * done / max(total, 1)))

        # Pipeline steps visual
        steps = [
            ("queued", "۱. صف"),
            ("running", "۲. دریافت صفحات"),
            ("running2", "۳. استخراج SEO"),
            ("completed", "۴. آماده‌سازی نتیجه"),
        ]
        # map status to active step index
        if status in ("queued",):
            active_i = 0
        elif status in ("running", "cancelling"):
            active_i = 1 if done == 0 else 2
        elif status == "completed":
            active_i = 3
        elif status == "failed":
            active_i = -1
        else:
            active_i = 0

        cols = st.columns(4)
        for i, (_, label) in enumerate(steps):
            with cols[i]:
                if status == "failed" and i == 0:
                    st.markdown("❌ **ناموفق**")
                elif i < active_i or status == "completed":
                    st.markdown(f"✅ **{label}**")
                elif i == active_i:
                    st.markdown(f"🔄 **{label}**")
                else:
                    st.markdown(f"⏳ {label}")

        st.progress(pct / 100.0, text=f"{done} از {total} صفحه · {status}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("پردازش‌شده", done)
        m2.metric("صف باقی‌مانده", prog.get("queued", "—"))
        m3.metric("خطاها", prog.get("errors", 0))
        m4.metric("HTTP آخرین", prog.get("status", "—"))
        if prog.get("url"):
            st.caption(f"در حال پردازش: `{prog.get('url')}`")

        # events / log
        events = detail.get("events") or []
        with st.expander("لاگ مراحل (رویدادها)", expanded=status in ("running", "queued")):
            if events:
                for ev in events[-25:]:
                    st.text(str(ev))
            else:
                st.caption("هنوز رویدادی ثبت نشده…")

        cA, cB = st.columns(2)
        with cA:
            if status in ("running", "queued", "cancelling"):
                if st.button("⏹ توقف خزش", key=f"stop_{jid}"):
                    cancel_job(jid)
                    st.rerun()
        with cB:
            if st.button("↻ بروزرسانی وضعیت", key=f"ref_{jid}"):
                st.rerun()

        if detail.get("error"):
            st.error(detail["error"])

        # Completed → charts + table + auto-save once
        if status == "completed" and detail.get("result_pages"):
            pages_df = pd.DataFrame(detail["result_pages"])
            st.success(f"خزش تمام شد — {detail.get('stopped_reason')} · " f"آمار: {detail.get('stats')}")

            # Auto-save snapshot once per job
            saved_key = f"crawl_saved_{jid}"
            if not st.session_state.get(saved_key):
                sid = db.save_snapshot(
                    project_id,
                    f"crawl:{detail.get('stats', {}).get('host')}",
                    "crawl",
                    pages_df,
                    f"job:{jid}",
                )
                if detail.get("result_links"):
                    db.save_snapshot(
                        project_id,
                        f"links:{detail.get('stats', {}).get('host')}",
                        "links",
                        pd.DataFrame(detail["result_links"]),
                        f"joblinks:{jid}",
                    )
                st.session_state[saved_key] = sid
                st.info(f"نتایج خودکار در Snapshot #{sid} ذخیره شد.")

            # --- graphical summary ---
            st.markdown("### خلاصه گرافیکی استخراج")
            g1, g2, g3, g4 = st.columns(4)
            n = len(pages_df)
            if "status" in pages_df.columns:
                from services.ingest import num as _num

                stt = _num(pages_df["status"])
                ok = int((stt.between(200, 399)).sum())
                bad = int((stt >= 400).sum())
            else:
                ok, bad = n, 0
            miss_title = (
                int(pages_df["title"].astype(str).str.strip().isin(["", "nan"]).sum())
                if "title" in pages_df.columns
                else 0
            )
            miss_h1 = (
                int(pages_df["h1"].astype(str).str.strip().isin(["", "nan"]).sum()) if "h1" in pages_df.columns else 0
            )
            g1.metric("صفحات", n)
            g2.metric("موفق (۲xx–۳xx)", ok)
            g3.metric("خطای ≥۴۰۰", bad)
            g4.metric("بدون Title / H1", f"{miss_title} / {miss_h1}")

            if "status" in pages_df.columns:
                st.markdown("**توزیع Status Code**")
                vc = pages_df.assign(status=_num(pages_df["status"])).groupby("status").size().reset_index(name="count")
                st.bar_chart(vc.set_index("status"))

            if "word_count" in pages_df.columns:
                st.markdown("**توزیع تعداد کلمات**")
                st.bar_chart(pages_df.assign(word_count=_num(pages_df["word_count"]))["word_count"].clip(0, 2000))

            custom_cols = [c for c in pages_df.columns if str(c).startswith("custom:")]
            if custom_cols:
                st.markdown("**فیلدهای الگوی اختصاصی**")
                st.dataframe(pages_df[["url"] + custom_cols].head(30), use_container_width=True)

            st.markdown("**جدول صفحات استخراج‌شده**")
            shown_pages = table_tools.render_table_tools(
                pages_df,
                key=f"pages_{project_id}_{jid}",
                saved_views=project_store.list_views(project_id),
                on_save=lambda name, state: project_store.save_view(project_id, name, state),
                on_delete=lambda vid: project_store.delete_view(project_id, vid),
            )
            downloads({"crawl_pages": shown_pages})

            # health mini
            h = scoring.score_from_crawl(pages_df)
            if h.get("score") is not None:
                st.metric("امتیاز سلامت این خزش", f"{h['score']} / 100", delta=h.get("label"))

            _links_df = pd.DataFrame(detail["result_links"]) if detail.get("result_links") else None
            onpage = onpage_checks.analyze_onpage(pages_df, _links_df)
            st.markdown("**بررسی‌های on-page**")
            st.dataframe(pd.DataFrame(onpage_checks.checks_table(onpage)), use_container_width=True, hide_index=True)

        elif status == "cancelled":
            st.warning("خزش لغو شد.")
        elif status == "failed":
            st.error("خزش ناموفق بود.")

        # Auto-poll while running
        if auto_poll and status in ("running", "queued", "cancelling"):
            _time.sleep(1.8)
            st.rerun()

    with tab_run:
        with st.form("crawl_form"):
            _dom = (project.get("domain") or "").strip()
            if _dom and not _dom.startswith("http"):
                _dom = "https://" + _dom.lstrip("/")
            elif _dom.startswith("/http"):
                _dom = _dom.lstrip("/")
            start_url = st.text_input("آدرس شروع", value=_dom or "https://example.com")
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                max_pages = st.number_input("حداکثر صفحات", 1, 500, 30)
            with c2:
                max_depth = st.number_input("حداکثر عمق", 0, 10, 2)
            with c3:
                delay = st.number_input("تأخیر (ثانیه)", 0.2, 10.0, 1.0, 0.1)
            with c4:
                timeout = st.number_input("Timeout", 5.0, 60.0, 15.0, 1.0)
            d1, d2, d3 = st.columns(3)
            with d1:
                use_sitemap = st.checkbox("Sitemap", True)
                respect_robots = st.checkbox("robots.txt", True)
                render_js = st.checkbox("رندر JS (Playwright)", False, help="نیاز به نصب playwright در کانتینر")
            with d2:
                same_host = st.checkbox("فقط همان دامنه", True)
                strip_query = st.checkbox("حذف Query", False)
            with d3:
                include_pat = st.text_input("Include regex", "")
                exclude_pat = st.text_input("Exclude regex", "")
            trial_size = st.selectbox(
                "اندازه خزش آزمایشی",
                list(trial.TRIAL_SIZES),
                index=0,
                format_func=lambda n: f"{n} صفحه",
                help="نتیجهٔ آزمایش را قبل از خزش کامل بررسی کنید.",
            )
            run_test = st.form_submit_button("خزش آزمایشی", use_container_width=True)
            run_bg = st.form_submit_button("شروع خزش کامل در پس‌زمینه", type="primary", use_container_width=True)

        if (run_bg or run_test) and start_url.strip():
            cfg_dict = dict(
                start_url=start_url.strip(),
                max_pages=int(max_pages),
                max_depth=int(max_depth),
                delay_seconds=float(delay),
                timeout=float(timeout),
                respect_robots=respect_robots,
                use_sitemap=use_sitemap,
                same_host_only=same_host,
                strip_query=strip_query,
                include_pattern=include_pat.strip(),
                exclude_pattern=exclude_pat.strip(),
                custom_patterns=pattern_list,
            )
            cfg_dict = (
                trial.trial_config(cfg_dict, int(trial_size))
                if run_test
                else trial.full_config(cfg_dict, int(max_pages))
            )
            jid = start_job(project_id, cfg_dict, pattern_list)
            st.session_state["active_crawl_job"] = jid
            st.success(f"خزش شروع شد — Job `{jid}`")
            st.rerun()

        # Live panel under the form (same tab)
        st.markdown("---")
        st.markdown("### وضعیت اجرای فعلی")
        active = st.session_state.get("active_crawl_job")
        if not active:
            # pick latest job for this project if any running/completed
            jobs = list_jobs(project_id, limit=5)
            if jobs:
                active = jobs[0]["id"]
                st.session_state["active_crawl_job"] = active
        if active:
            _render_live_job(active, auto_poll=True)
        else:
            st.info("هنوز خزشی برای این پروژه شروع نشده. فرم بالا را پر کنید و شروع بزنید.")

    with tab_jobs:
        jobs = list_jobs(project_id, limit=30)
        if st.button("بروزرسانی لیست jobها"):
            st.rerun()
        if not jobs:
            st.info("jobی ثبت نشده.")
        for j in jobs:
            with st.container(border=True):
                st.markdown(f"**`{j['id']}`** · **{j['status']}** · done={j.get('done')} · {j.get('start_url','')}")
                if st.button("نمایش جزئیات", key=f"show_{j['id']}"):
                    st.session_state["active_crawl_job"] = j["id"]
                    st.rerun()

    with tab_graph:
        st.markdown("### گراف لینک داخلی (خلاصه)")
        link_snaps = [s for s in snaps if s["kind"] == "links"]
        if not link_snaps:
            st.info("ابتدا خزش را تمام و ذخیره کنید تا Snapshot لینک ساخته شود.")
        else:
            ls = st.selectbox(
                "Snapshot لینک",
                [s["id"] for s in link_snaps],
                format_func=lambda i: next(f"{x['name']} #{x['id']}" for x in link_snaps if x["id"] == i),
            )
            ldf = db.load_snapshot(ls)
            summary = summarize_links(ldf)
            st.write(
                f"یال داخلی: **{summary.get('total_internal_edges')}** · "
                f"گره یکتا: **{summary.get('unique_nodes')}**"
            )
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**بیشترین لینک ورودی**")
                st.dataframe(
                    pd.DataFrame(summary.get("top_targets") or []),
                    use_container_width=True,
                    hide_index=True,
                )
            with c2:
                st.markdown("**کم‌لینک**")
                st.dataframe(
                    pd.DataFrame(summary.get("low_inlink") or []),
                    use_container_width=True,
                    hide_index=True,
                )

# ===========================================================================
# ANALYZE
# ===========================================================================
elif nav == "analyze":
    render_header("تحلیل داده", "بر اساس Snapshot انتخاب‌شده", "فعال")
    if not ids:
        empty_state("ابتدا از مرکز ورود داده یک فایل وارد کنید.")
        st.stop()
    sid = pick()
    kind = next(r["kind"] for r in snaps if r["id"] == sid)
    d = db.load_snapshot(sid)
    tables = analyze.analyze(d, kind)
    for name, t in tables.items():
        with st.expander(f"{name} — {len(t)}", expanded=True):
            st.dataframe(t, use_container_width=True)
    if kind == "gsc" and "clicks" in d.columns and "url" in d.columns:
        chart = d.assign(clicks=ingest.num(d.clicks)).groupby("url").clicks.sum().sort_values(ascending=False).head(20)
        st.bar_chart(chart)
    downloads(tables)
    if kind == "crawl":
        st.markdown("### فیلتر آماده و ساخت تسک")
        fkeys = list(filters_tasks.FILTERS.keys())
        flabels = {k: filters_tasks.FILTERS[k]["label"] for k in fkeys}
        fk = st.selectbox("فیلتر", fkeys, format_func=lambda k: flabels[k])
        filtered = filters_tasks.apply_filter(d, fk)
        st.caption(f"{len(filtered)} ردیف")
        st.dataframe(filtered.head(100), use_container_width=True)
        if st.button("ساخت تسک از نتایج فیلتر (حداکثر ۵۰)"):
            n = filters_tasks.create_tasks_from_filter(project_id, d, fk, db.add_record, db.records(project_id, "task"))
            notifications.add(project_id, "تسک ساخته شد", f"{n} تسک از فیلتر {flabels[fk]}", "success")
            st.success(f"{n} تسک ایجاد شد")
            st.rerun()
        # depth map
        if "depth" in d.columns:
            st.markdown("### نقشه عمق سایت")
            from services.ingest import num as _num

            depth_vc = d.assign(depth=_num(d.depth)).groupby("depth").size()
            st.bar_chart(depth_vc)


# ===========================================================================
# COMPARE
# ===========================================================================
elif nav == "compare":
    render_header("مقایسه دوره‌ای", "دو Snapshot · مقایسه خزش URL/عنوان", "فعال")
    crawl_ids = [s["id"] for s in snaps if s["kind"] == "crawl"]
    mode = st.radio("نوع مقایسه", ["کلید مشترک عمومی", "دو خزش (SEO)"], horizontal=True)
    if mode.startswith("دو خزش"):
        if len(crawl_ids) < 2:
            empty_state("حداقل دو Snapshot از نوع crawl لازم است.")
            st.stop()
        a = st.selectbox("خزش قدیم", crawl_ids, format_func=lambda x: labels[x], key="c_old")
        b = st.selectbox("خزش جدید", crawl_ids, format_func=lambda x: labels[x], key="c_new")
        if a == b:
            st.warning("دو Snapshot متفاوت انتخاب کنید.")
        else:
            tables = compare_crawl.compare_crawls(db.load_snapshot(a), db.load_snapshot(b))
            status_pick = st.multiselect(
                "فیلتر وضعیت در جدول تغییرات",
                ["قدیم", "جدید"],
                default=[],
                help="اگر خالی باشد همهٔ تغییرات نمایش داده می‌شود.",
            )
            for name, t in tables.items():
                if name == "تغییرات محتوا/وضعیت" and status_pick:
                    cols = [
                        c
                        for c in t.columns
                        if c == "url" or any(c.startswith("status_") and c.endswith(x) for x in status_pick)
                    ]
                    t = t[[c for c in cols if c in t.columns]]
                with st.expander(f"{name} — {len(t)}", expanded=name == "خلاصه"):
                    st.dataframe(t, use_container_width=True)
            downloads(tables)
    else:
        if len(ids) < 2:
            empty_state("حداقل دو Snapshot ذخیره کنید.")
            st.stop()
        a = pick("قدیمی", "old")
        b = pick("جدید", "new")
        x = db.load_snapshot(a)
        y = db.load_snapshot(b)
        keys = sorted(set(x.columns) & set(y.columns))
        if not keys:
            st.warning("ستون مشترک وجود ندارد.")
            st.stop()
        key = st.selectbox("کلید تطبیق", keys)
        st.caption("نبودن در فایل جدید به معنی رفع مشکل نیست.")
        t = analyze.compare(x, y, key)
        st.dataframe(t, use_container_width=True)
        downloads({"comparison": t})

elif nav == "rules":
    render_header("موتور قوانین", "قوانین تک‌شرطی قابل ذخیره", "فعال")
    if not ids:
        empty_state("ابتدا داده وارد کنید.")
        st.stop()
    sid = pick()
    d = db.load_snapshot(sid)
    with st.form("rule"):
        title = st.text_input("نام قانون")
        col = st.selectbox("ستون", list(d.columns))
        op = st.selectbox("عملگر", ["بزرگتر", "کوچکتر", "برابر", "شامل"])
        val = st.text_input("مقدار")
        priority = st.selectbox("اولویت", ["بالا", "متوسط", "پایین"])
        action = st.text_input("اقدام پیشنهادی")
        save = st.form_submit_button("ذخیره قانون")
    if save and title:
        db.add_record(
            project_id,
            "rule",
            dict(title=title, col=col, op=op, val=val, priority=priority, action=action),
        )
        st.rerun()
    st.markdown("### قوانین آماده → تسک")
    from domain import rules as ready_rules

    ready_key = st.selectbox(
        "قانون",
        list(ready_rules.RULES),
        format_func=lambda k: ready_rules.RULES[k]["label"],
        key="ready_rule",
    )
    ready = ready_rules.build_tasks(d, ready_key, db.records(project_id, "task"))
    if ready["status"] != "ok":
        st.info(f"{ready['reason']}: این داده ستون لازم را ندارد، پس تسکی ساخته نمی‌شود.")
    else:
        st.caption(f"{len(ready['tasks'])} تسک جدید · {ready['skipped_duplicates']} مورد تکراری رد شد")
        if st.button("ساخت تسک‌ها از این قانون", disabled=not ready["tasks"], key="ready_make"):
            for t in ready["tasks"]:
                db.add_record(project_id, "task", t)
            notifications.add(project_id, "تسک از قانون ساخته شد", f"{len(ready['tasks'])} تسک", "success")
            st.rerun()
    rules = db.records(project_id, "rule")
    tables = {}
    for r in rules:
        if r["col"] not in d.columns:
            continue
        s = d[r["col"]]
        op = r["op"]
        v = r["val"]
        mask = None
        if op in ["بزرگتر", "کوچکتر"]:
            try:
                mask = ingest.num(s) > float(v) if op == "بزرگتر" else ingest.num(s) < float(v)
            except ValueError:
                st.warning("مقدار عددی نامعتبر: " + r["title"])
                continue
        elif op == "برابر":
            mask = s.astype(str) == v
        else:
            mask = s.astype(str).str.contains(v, regex=False, na=False)
        t = d[mask]
        st.write(r["title"], len(t), r["action"])
        st.dataframe(t, use_container_width=True)
        tables[r["title"] + " " + str(r["id"])] = t
    if tables:
        downloads(tables)

# ===========================================================================
# URL DOSSIER
# ===========================================================================
elif nav == "url_dossier":
    render_header("پرونده URL", "همه داده‌های مرتبط با یک آدرس", "فعال")
    with st.expander("Money Map — ارزش URL"):
        mu = st.text_input("URL برچسب", key="mm_url")
        mt = st.selectbox(
            "برچسب",
            ["money", "support", "dead", "risk"],
            format_func=lambda x: money_map.LABELS.get(x, x),
            key="mm_tag",
        )
        if st.button("ثبت برچسب") and mu.strip():
            money_map.set_tag(project_id, mu.strip(), mt, db.add_record)
            st.success("ثبت شد")
        tags = money_map.as_dict(db.records, project_id)
        if tags:
            st.dataframe(
                pd.DataFrame([{"url": k, "tag": v} for k, v in list(tags.items())[:50]]),
                use_container_width=True,
                hide_index=True,
            )
    url = st.text_input("URL دقیق صفحه")
    found = False
    if url:
        for s in snaps:
            d = db.load_snapshot(s["id"])
            cols = [c for c in ["url", "source", "target", "broken"] if c in d.columns]
            if not cols:
                continue
            mask = pd.Series(False, index=d.index)
            for c in cols:
                mask |= d[c].astype(str).eq(url)
            if mask.any():
                found = True
                st.subheader(labels[s["id"]])
                st.dataframe(d[mask], use_container_width=True)
        if not found:
            st.info("رکورد منطبق یافت نشد.")
        for kind in ["task", "note"]:
            for r in db.records(project_id, kind):
                if r.get("url") == url:
                    st.write(r)

        # پرونده غنی از آخرین خزش
        st.markdown("### پرونده غنی (از داده crawl)")
        for s in snaps:
            if s["kind"] != "crawl":
                continue
            d = db.load_snapshot(s["id"])
            if "url" not in d.columns:
                continue
            hit = d[d["url"].astype(str).eq(url)]
            if hit.empty and "final_url" in d.columns:
                hit = d[d["final_url"].astype(str).eq(url)]
            if hit.empty:
                continue
            row = hit.iloc[0]
            t1, t2, t3 = st.tabs(["فنی", "محتوا", "لینک/رسانه"])
            with t1:
                st.write(
                    {
                        k: row.get(k)
                        for k in ["status", "canonical", "robots_meta", "content_type", "response_ms", "depth"]
                        if k in hit.columns
                    }
                )
            with t2:
                st.write(
                    {
                        k: row.get(k)
                        for k in ["title", "meta", "h1", "h2", "h3", "word_count", "schema_types"]
                        if k in hit.columns
                    }
                )
            with t3:
                st.write({k: row.get(k) for k in ["internal_links", "external_links", "images"] if k in hit.columns})
            break

        with st.form("note"):
            note = st.text_area("یادداشت صفحه")
            ok = st.form_submit_button("ذخیره")
            if ok and note:
                db.add_record(project_id, "note", dict(url=url, text=note))
                st.rerun()

# ===========================================================================
# TASKS / BRIEFS / EXPERIMENTS / KNOWLEDGE
# ===========================================================================
elif nav in ("tasks", "briefs", "experiments", "knowledge"):
    kind_map = {
        "tasks": ("task", "وظایف سئو"),
        "briefs": ("brief", "بریف محتوا"),
        "experiments": ("experiment", "آزمایش‌ها"),
        "knowledge": ("knowledge", "بانک دانش"),
    }
    kind, title = kind_map[nav]
    render_header(title, "ثبت و پیگیری رکوردهای پروژه", "فعال")
    with st.form("record"):
        rtitle = st.text_input("عنوان")
        url = st.text_input("URL")
        text = st.text_area("شرح / فرضیه / ساختار / راه‌حل")
        owner = st.text_input("مسئول")
        priority = st.selectbox("اولویت", ["بالا", "متوسط", "پایین"])
        status = st.selectbox(
            "وضعیت",
            ["جدید", "در انتظار", "در حال انجام", "انجام‌شده", "نیازمند بررسی", "تأییدشده"],
        )
        due = st.date_input("موعد")
        ok = st.form_submit_button("ثبت")
        if ok and rtitle:
            db.add_record(
                project_id,
                kind,
                dict(
                    title=rtitle,
                    url=url,
                    text=text,
                    owner=owner,
                    priority=priority,
                    status=status,
                    due=str(due),
                ),
            )
            st.rerun()
    rec = db.records(project_id, kind)
    if rec:
        t = pd.DataFrame(rec)
        st.dataframe(t, use_container_width=True)
        downloads({title: t})
        rid = st.selectbox(
            "رکورد برای تغییر",
            list(t.id),
            format_func=lambda i: str(i) + " - " + str(t[t.id == i].iloc[0]["title"]),
        )
        row = next(r for r in rec if r["id"] == rid)
        statuses = ["جدید", "در انتظار", "در حال انجام", "انجام‌شده", "نیازمند بررسی", "تأییدشده"]
        try:
            sidx = statuses.index(row["status"])
        except ValueError:
            sidx = 0
        new = st.selectbox("وضعیت جدید", statuses, index=sidx)
        if st.button("به‌روزرسانی وضعیت"):
            row["status"] = new
            payload = {k: v for k, v in row.items() if k not in ["id", "created"]}
            db.execute(
                "UPDATE records SET payload=? WHERE id=? AND project=?",
                (json.dumps(payload, ensure_ascii=False), rid, project_id),
            )
            st.rerun()

# ===========================================================================
# SIMULATOR
# ===========================================================================
elif nav == "simulator":
    render_header("شبیه‌ساز رشد", "تخمین اثر بهبود CTR", "فعال")
    imp = st.number_input("ایمپرشن دوره", min_value=0, value=10000)
    current = st.number_input("CTR فعلی درصد", 0.0, 100.0, 2.0)
    conv = st.number_input("نرخ تبدیل درصد", 0.0, 100.0, 2.0)
    order = st.number_input("ارزش متوسط سفارش", min_value=0, value=1_000_000)
    rows = []
    for name, default in [("محافظه‌کارانه", 2.5), ("متوسط", 3.0), ("خوش‌بینانه", 4.0)]:
        ctr = st.number_input("CTR " + name, 0.0, 100.0, default, key=name)
        clicks = imp * (ctr - current) / 100
        rows.append(
            {
                "سناریو": name,
                "کلیک اضافه": round(clicks, 1),
                "تبدیل اضافه": round(clicks * conv / 100, 2),
                "ارزش تخمینی": round(clicks * conv / 100 * order),
            }
        )
    t = pd.DataFrame(rows)
    st.dataframe(t, use_container_width=True)
    st.caption("با فرض ثابت بودن ایمپرشن، نرخ تبدیل و ارزش سفارش؛ پیش‌بینی قطعی نیست.")
    downloads({"سناریو": t})

# ===========================================================================
# REPORTS / BACKUP
# ===========================================================================
elif nav == "reports":
    render_header("گزارش و پشتیبان", "Excel/Word/CSV · RAG پروپوزال · مدیریتی", "فعال")
    st.markdown("### بسته RAG / پروپوزال")
    st.caption("مشتق از DB — برای اتصال به مدل؛ منبع حقیقت همچنان SQLite است.")
    out_dir = rag_export.rag_dir(db.DATA, project_id)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("ساخت / به‌روز کردن بسته RAG این پروژه", type="primary"):
            manifest = rag_export.build_rag_package(project, db.load_snapshot, snaps, db.records, out_dir)
            notifications.add(
                project_id,
                "بسته RAG آماده شد",
                f"{manifest.get('chunks')} chunk در {out_dir}",
                "success",
            )
            st.success(f"ساخته شد: {manifest.get('chunks')} chunk")
            st.rerun()
    with c2:
        if out_dir.exists():
            st.caption(f"مسیر: `{out_dir}`")
            sum_path = out_dir / "summary.md"
            jl = out_dir / "chunks.jsonl"
            if sum_path.exists():
                st.download_button("summary.md", sum_path.read_bytes(), "summary.md", key="dl_sum")
            if jl.exists():
                st.download_button("chunks.jsonl", jl.read_bytes(), "chunks.jsonl", key="dl_jl")

    st.markdown("### پرسش روی داده پروژه (بازیابی بدون embedding)")
    st.caption("فقط از chunks همین پروژه. بدون API کار می‌کند.")
    q = st.text_input("سؤال یا عبارت جست‌وجو", placeholder="مثلاً: صفحات 404 یا عنوان خالی")
    top_k = st.slider("تعداد نتیجه", 3, 20, 8)
    type_f = st.selectbox(
        "فیلتر نوع chunk",
        ["همه", "page", "issue_summary", "health", "task", "note", "project"],
    )
    if st.button("جست‌وجو در بسته RAG") and q.strip():
        hits = rag_retrieve.retrieve(
            out_dir,
            q.strip(),
            top_k=top_k,
            type_filter=None if type_f == "همه" else type_f,
        )
        st.session_state["rag_hits"] = hits
        st.session_state["rag_query"] = q.strip()
    hits = st.session_state.get("rag_hits") or []
    if hits:
        st.markdown(rag_retrieve.answer_extractive(st.session_state.get("rag_query", q), hits))
        with st.expander("Context خام برای LLM"):
            st.code(rag_retrieve.format_context(hits), language="text")
        if st.session_state.get("openai_api_key"):
            if st.button("پاسخ با AI روی همین context"):
                import services.ai_optional as ai_optional

                ctx = rag_retrieve.format_context(hits)
                prompt_issues = [
                    {
                        "url": h["chunk"].get("url"),
                        "type": h["chunk"].get("type"),
                        "evidence": h["chunk"].get("text", "")[:800],
                        "priority": str(h["score"]),
                    }
                    for h in hits
                ]
                with st.spinner("ارسال context بازیابی‌شده به API…"):
                    ans = ai_optional.explain_issues(prompt_issues, st.session_state["openai_api_key"])
                st.markdown(ans)
        else:
            st.caption("برای پاسخ generative، در تنظیمات API Key بگذارید. بازیابی بالا بدون کلید کار می‌کند.")
    elif (out_dir / "chunks.jsonl").exists():
        st.info("بسته موجود است — یک عبارت جست‌وجو وارد کنید.")
    else:
        st.warning("هنوز بسته RAG ساخته نشده.")

    st.markdown("### بازیابی برداری (Vector)")
    st.caption("local_hash همیشه؛ OpenAI embedding اگر API Key باشد.")
    vmode = st.radio("موتور بردار", ["local_hash", "openai"], horizontal=True)
    if st.button("ساخت / به‌روز کردن vectors.json"):
        if not (out_dir / "chunks.jsonl").exists():
            st.error("اول بسته RAG را بسازید.")
        else:
            key = st.session_state.get("openai_api_key", "") if vmode == "openai" else ""
            try:
                info = rag_vector.build_vectors(out_dir, mode=vmode, api_key=key or "")
                st.success(f"بردارها: {info}")
                notifications.add(project_id, "بردار RAG ساخته شد", str(info), "success")
            except Exception as e:
                st.error(str(e))
    vq = st.text_input("جست‌وجوی برداری", key="vec_q")
    if st.button("جست‌وجوی Vector") and vq.strip():
        hits = rag_vector.vector_search(
            out_dir, vq.strip(), top_k=8, api_key=st.session_state.get("openai_api_key", "")
        )
        if not hits:
            st.info("نتیجه‌ای نیست — اول vectors را بسازید.")
        else:
            st.markdown(rag_retrieve.answer_extractive(vq, hits))

    if ids:
        sid = pick()
        d = db.load_snapshot(sid)
        kind = next(r["kind"] for r in snaps if r["id"] == sid)
        tables = analyze.analyze(d, kind)
        downloads(tables)
        if kind == "crawl":
            health = scoring.score_from_crawl(d)
            issues = tables.get("موارد بررسی")
            if st.button("دانلود گزارش مدیریتی Word (آخرین تحلیل خزش)"):
                blob = export.managerial_word(
                    project["name"],
                    project.get("domain") or "",
                    health,
                    d,
                    issues,
                    stats={"rows": len(d), "kind": kind},
                )
                st.download_button("دریافت فایل Word", blob, "seo-management-report.docx", key="mgr_dl")
            st.caption(f"امتیاز سلامت این Snapshot: {health.get('score')} — {health.get('label')}")
    st.caption("پشتیبان کامل پایگاه داده همه پروژه‌ها؛ شامل داده‌های حساس است.")
    with db.conn() as c:
        c.execute("PRAGMA wal_checkpoint(FULL)")
    db_path = db.DATA / "studio.sqlite3"
    if db_path.exists():
        st.download_button(
            "دانلود پشتیبان SQLite",
            db_path.read_bytes(),
            "studio.sqlite3",
            key="dl_sqlite",
        )

elif nav == "settings":
    render_header("تنظیمات", "ظاهر شیشه‌ای · شخصی‌سازی · خزش پیش‌فرض", "فعال")

    st.markdown("### ظاهر")
    t1, t2 = st.columns(2)
    with t1:
        mode = st.radio(
            "تم",
            ["dark", "light"],
            index=0 if get_theme_mode() == "dark" else 1,
            format_func=lambda x: "مشکی شیشه‌ای" if x == "dark" else "سفید شیشه‌ای",
            horizontal=True,
        )
        set_theme_mode(mode)
    with t2:
        accent = st.color_picker("رنگ تأکیدی (بنفش پیشنهادی)", st.session_state.get("accent_color", "#8B5CF6"))
        st.session_state["accent_color"] = accent

    if st.button("اعمال ظاهر", type="primary"):
        st.rerun()

    st.markdown("### پیش‌فرض خزش")
    st.session_state.setdefault("crawl_defaults", {})
    cd = st.session_state["crawl_defaults"]
    c1, c2, c3 = st.columns(3)
    with c1:
        cd["max_pages"] = st.number_input("حداکثر صفحات پیش‌فرض", 1, 500, int(cd.get("max_pages", 30)))
    with c2:
        cd["delay"] = st.number_input("تأخیر پیش‌فرض", 0.2, 10.0, float(cd.get("delay", 1.0)))
    with c3:
        cd["depth"] = st.number_input("عمق پیش‌فرض", 0, 10, int(cd.get("depth", 2)))

    st.markdown("### پروژه فعال")
    st.json(
        {
            "id": project["id"],
            "name": project["name"],
            "domain": project.get("domain"),
            "client": project.get("client"),
            "created": project.get("created"),
        }
    )

    st.markdown("### سیستم")
    st.write(f"پروژه‌ها: **{len(projects)}** · Snapshot این پروژه: **{len(snaps)}**")
    from crawler.worker import redis_status as _redis_status

    rs = _redis_status()
    st.markdown("### صف Redis / Worker")
    st.write(("✅ " if rs["enabled"] else "ℹ️ ") + rs["detail"])
    st.caption("برای Redis: docker compose --profile with-redis up -d و REDIS_URL=redis://redis:6379/0")

    st.markdown("### ایمیل ساده")
    st.caption("فقط ایمیل خودت + رمز اپلیکیشن. برای جیمیل از App Password استفاده کن.")
    ns = notify_channels.load_settings()
    with st.form("notify_settings_form"):
        my_email = st.text_input("ایمیل شما (فرستنده و گیرنده)", value=ns.get("smtp_to") or ns.get("smtp_user") or "")
        provider = st.selectbox("سرویس", ["Gmail", "Outlook", "Yahoo", "سایر"], index=0)
        app_pass = st.text_input(
            "رمز / App Password",
            value="",
            type="password",
            help="رمز عادی جیمیل معمولاً کار نمی‌کند؛ App Password لازم است",
        )
        en_mail = st.checkbox("ارسال ایمیل بعد از خزش فعال", value=bool(ns.get("enable_email", True)))
        save_n = st.form_submit_button("ذخیره")
        test_n = st.form_submit_button("بفرست تست")
    presets = {
        "Gmail": ("smtp.gmail.com", 587),
        "Outlook": ("smtp.office365.com", 587),
        "Yahoo": ("smtp.mail.yahoo.com", 587),
        "سایر": (ns.get("smtp_host") or "smtp.gmail.com", int(ns.get("smtp_port") or 587)),
    }
    host, port = presets.get(provider, ("smtp.gmail.com", 587))
    if save_n or test_n:
        payload = {
            "enable_telegram": False,
            "enable_email": en_mail,
            "smtp_host": host,
            "smtp_port": int(port),
            "smtp_user": my_email.strip(),
            "smtp_from": my_email.strip(),
            "smtp_to": my_email.strip(),
            "smtp_use_tls": True,
        }
        if app_pass.strip():
            payload["smtp_password"] = app_pass.strip()
        elif ns.get("smtp_password"):
            payload["smtp_password"] = ns.get("smtp_password")
        notify_channels.save_settings(payload)
        if save_n:
            st.success("ذخیره شد")
        if test_n:
            er = notify_channels.send_email(
                subject="تست SEO Data Studio",
                title="ایمیل آزمایشی",
                intro="اگر این را می‌بینی، ارسال ایمیل درست کار می‌کند.",
                rows=[("ایمیل", my_email), ("سرویس", provider)],
            )
            st.write(er)
            if not er.get("ok"):
                st.warning("اگر Gmail است: حساب Google → Security → App passwords")

    st.markdown("### سلامت سیستم")

    st.dataframe(pd.DataFrame(system_health.check(db.DATA)), use_container_width=True, hide_index=True)

    st.markdown("### چک‌لیست Deploy")
    checks = {}
    for item in deploy_checklist.DEFAULT_ITEMS:
        checks[item["id"]] = st.checkbox(item["label"], key=f"dep_{item['id']}")
    sc = deploy_checklist.score(checks)
    st.metric("آمادگی Deploy", f"{sc['percent']}%")

    st.markdown("### نقشه انتقال URL")
    with st.form("mig_form"):
        s_url = st.text_input("از URL")
        t_url = st.text_input("به URL")
        code = st.number_input("کد", 301, 308, 301)
        st_status = st.selectbox("وضعیت", url_migration.STATUSES)
        if st.form_submit_button("ثبت ردیف") and s_url.strip() and t_url.strip():
            db.add_record(
                project_id, "url_migration", url_migration.make_row(s_url.strip(), t_url.strip(), int(code), st_status)
            )
            st.rerun()
    migs = db.records(project_id, "url_migration")
    if migs:
        st.dataframe(
            pd.DataFrame(migs)[["source", "target", "code", "status"]], use_container_width=True, hide_index=True
        )
        st.caption(str(url_migration.progress(migs)))

    st.markdown("### گزارش ۱۵ دقیقه‌ای / تیکت دولوپر")
    has_crawl = any(s.get("kind") == "crawl" for s in snaps)
    open_tasks = len(db.records(project_id, "task"))
    has_war = bool(db.records(project_id, "war_log"))
    rd = report_brief.readiness(has_crawl, open_tasks, has_war)
    st.write(rd)
    if st.button("ساخت متن گزارش ۱۵ دقیقه‌ای"):
        plan = decisions.build_weekly_plan(None, open_tasks)
        wars = [f"{w.get('title')}: {w.get('body')}" for w in db.records(project_id, "war_log")[:5]]
        md = report_brief.brief_markdown(project.get("name") or "", None, plan.get("must") or [], wars)
        st.code(md)
        st.download_button("دانلود brief.md", md.encode("utf-8"), "brief.md")
    # sample tickets from open tasks
    tlist = []
    for t in db.records(project_id, "task")[:20]:
        tlist.append(
            tickets.ticket_from_row(t.get("url") or "", t.get("title") or "seo-task", t.get("priority") or "بالا")
        )
    if tlist and st.button("دانلود تیکت‌های دولوپر (Markdown)"):
        st.download_button("tickets.md", tickets.to_markdown(tlist).encode("utf-8"), "tickets.md", key="dl_tix")

    st.markdown("### زمان‌بندی خزش")

    _dom = (project.get("domain") or "").strip()
    if _dom and not _dom.startswith("http"):
        _dom = "https://" + _dom.lstrip("/")
    sched_url = st.text_input("URL زمان‌بندی", value=_dom or "https://example.com", key="sched_url")
    cadence = st.selectbox(
        "دوره",
        ["weekly", "daily", "monthly"],
        format_func=lambda x: {"weekly": "هفتگی", "daily": "روزانه", "monthly": "ماهانه"}[x],
    )
    smp = st.number_input("حداکثر صفحه زمان‌بندی", 1, 200, 30)
    if st.button("ذخیره زمان‌بندی"):
        row = scheduler.upsert(project_id, sched_url.strip(), cadence, int(smp), True)
        st.success(f"ذخیره شد — اجرای بعدی: {row.get('next_run')}")
    st.dataframe(pd.DataFrame(scheduler.list_schedules(project_id)), use_container_width=True)

    st.markdown("### اعلان‌ها")
    notes = notifications.list_for(project_id)
    if st.button("همه اعلان‌ها خوانده شد"):
        notifications.mark_all_read(project_id)
        st.rerun()
    for n in notes[:15]:
        st.write(
            f"{'🆕' if not n.get('read') else '✓'} **{n.get('title')}** — {n.get('body','')[:120]} · {n.get('created')}"
        )

    st.markdown("### هوش مصنوعی اختیاری")

    key = st.text_input("OpenAI API Key", type="password", value=st.session_state.get("openai_api_key", ""))
    if st.button("ذخیره کلید در session"):
        st.session_state["openai_api_key"] = key
        st.success("ذخیره شد — فقط در این مرورگر/session؛ وارد Git نمی‌شود.")
    st.caption("هسته برنامه بدون AI کار می‌کند. ارسال داده فقط با تأیید شما و وجود کلید.")

    if st.session_state.get("openai_api_key") and snaps:
        crawl_ids = [s["id"] for s in snaps if s["kind"] == "crawl"]
        if crawl_ids and st.button("توضیح مسائل آخرین خزش با AI"):
            import services.ai_optional as ai_optional

            d = db.load_snapshot(crawl_ids[0])
            tables = analyze.analyze(d, "crawl")
            issues = tables.get("موارد بررسی")
            rows = issues.to_dict(orient="records") if issues is not None and len(issues) else []
            with st.spinner("در حال تماس با API…"):
                ans = ai_optional.explain_issues(rows, st.session_state["openai_api_key"])
            st.markdown(ans)

    st.caption("تم و رنگ در session مرورگر است. کلید API هرگز در Git ذخیره نشود.")

else:
    render_header(label_for(nav), "این بخش در نقشه راه است", "به‌زودی", "warning")
    empty_state(f"صفحه «{label_for(nav)}» هنوز فعال نشده است.")


# Fixed job dock. While a job runs, only this fragment re-executes (every ~1.2s);
# the rest of the page (uploads, DB queries) is not re-run on each tick.
@st.fragment(run_every=1.2)
def _live_job_dock(job_id: str) -> None:
    from crawler.worker import get_job

    job = get_job(job_id)
    if not job:
        return
    if job.get("status") in ("queued", "running", "cancelling"):
        render_job_dock(job)
    else:
        # Job finished: refresh the whole page once so results appear everywhere.
        st.rerun(scope="app")


_dock_job = _active_job or st.session_state.get("_last_job")
try:
    if _dock_job and _dock_job.get("status") in ("running", "queued", "cancelling"):
        _live_job_dock(_dock_job["id"])
    elif _dock_job and _dock_job.get("status") in ("completed", "failed") and nav == "crawler":
        render_job_dock(_dock_job)
except Exception as e:  # show the problem instead of hiding it
    st.caption(f"⚠️ نمایش وضعیت خزش ناموفق بود: {e}")
