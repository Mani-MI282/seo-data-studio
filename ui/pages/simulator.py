"""CTR growth simulator (existing v1 functionality, restyled)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui.components import callout, download_buttons, help_box, page_header, render_table
from ui.pages.common import no_project_state


def render(prefs: dict, page: str, project_id: int | None, projects: list[dict], range_key: str) -> None:
    page_header(
        "شبیه‌ساز رشد",
        "اثر بهبود CTR را بر کلیک، تبدیل و ارزش تخمینی سفارش برآورد کنید. این ابزار فقط یک برآورد سناریومحور است.",
    )
    if no_project_state(project_id, "شبیه‌ساز رشد", ""):
        return

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        impressions = st.number_input("ایمپرشن دوره", min_value=0, value=10000, key="sim_impressions")
    with col2:
        current_ctr = st.number_input("CTR فعلی درصد", min_value=0.0, max_value=100.0, value=2.0, key="sim_current")
    with col3:
        conversion = st.number_input("نرخ تبدیل درصد", min_value=0.0, max_value=100.0, value=2.0, key="sim_conv")
    with col4:
        order_value = st.number_input("ارزش متوسط سفارش", min_value=0, value=1_000_000, step=100_000, key="sim_order")

    st.markdown('<div class="sds-divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="sds-card-title" style="margin-bottom:8px">سناریوهای CTR هدف</div>', unsafe_allow_html=True)
    scenario_cols = st.columns(3)
    scenarios = [("محافظه‌کارانه", 2.5), ("متوسط", 3.0), ("خوش‌بینانه", 4.0)]
    target_ctrs: dict[str, float] = {}
    for column, (name, default) in zip(scenario_cols, scenarios):
        with column:
            target_ctrs[name] = st.number_input(
                f"CTR {name}",
                min_value=0.0,
                max_value=100.0,
                value=default,
                key=f"sim_ctr_{name}",
            )

    rows = []
    for name, target in target_ctrs.items():
        extra_clicks = impressions * (target - current_ctr) / 100
        extra_conversions = extra_clicks * conversion / 100
        rows.append(
            {
                "سناریو": name,
                "CTR هدف درصد": target,
                "کلیک اضافه": round(extra_clicks, 1),
                "تبدیل اضافه": round(extra_conversions, 2),
                "ارزش تخمینی": round(extra_conversions * order_value),
            }
        )
    table = pd.DataFrame(rows)
    render_table(table, key="simulator_table", project_id=project_id, page_size=10, searchable=False)
    callout(
        "فرض‌ها: ایمپرشن، نرخ تبدیل و ارزش سفارش ثابت در نظر گرفته شده‌اند. این خروجی پیش‌بینی قطعی نیست و برای مقایسه سناریوها استفاده می‌شود.",
        "info",
        "calculator",
    )
    download_buttons({"سناریو": table}, key_prefix="simulator")
    help_box(
        [
            ("این ابزار چه می‌کند؟", "با فرض ثابت بودن ایمپرشن و نرخ تبدیل، اثر تغییر CTR را روی کلیک، تبدیل و ارزش تخمینی محاسبه می‌کند."),
            ("چه داده‌ای نیاز دارد؟", "ایمپرشن دوره، CTR فعلی، نرخ تبدیل و ارزش متوسط سفارش؛ همه را خودتان وارد می‌کنید."),
            ("نتیجه چه معنایی دارد؟", "«کلیک اضافه» اختلاف کلیک در CTR هدف با CTR فعلی است و «ارزش تخمینی» حاصل ضرب تبدیل اضافه در ارزش سفارش است."),
            ("محدودیت‌ها", "مدل ساده و خطی است؛ فصل‌بندی، رقابت و تغییر نرخ تبدیل را لحاظ نمی‌کند."),
        ]
    )
