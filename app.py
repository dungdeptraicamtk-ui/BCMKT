import streamlit as st
import pandas as pd
from data_loader import load_all_data, get_completed, get_order_revenue
from config import ALL_CHANNELS, ALL_CATEGORIES, APP_TITLE
import os

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Global CSS tweaks
st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 1.6rem; }
[data-testid="stMetricDelta"] { font-size: 0.85rem; }
div[data-testid="metric-container"] {
    background-color: #f8f9fa;
    border: 1px solid #e9ecef;
    border-radius: 8px;
    padding: 12px 16px;
}
</style>
""", unsafe_allow_html=True)

# ── Load data ──────────────────────────────────────────────────────────────────
data = load_all_data()
combined = data.get('combined', pd.DataFrame())

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("⚙️ Bộ lọc")

selected_years = st.sidebar.multiselect(
    "Năm", [2025, 2026], default=[2025, 2026], key='global_years'
)

selected_channels = st.sidebar.multiselect(
    "Kênh bán hàng", ALL_CHANNELS, default=ALL_CHANNELS, key='global_channels'
)

selected_categories = st.sidebar.multiselect(
    "Danh mục sản phẩm", ALL_CATEGORIES, default=ALL_CATEGORIES, key='global_categories'
)

status_options = ['Đã hoàn thành', 'Đã hủy', 'Đang giao dịch', 'Tất cả']
selected_status = st.sidebar.selectbox(
    "Trạng thái đơn hàng", status_options, index=0, key='global_status'
)

if st.sidebar.button("🔄 Reset bộ lọc"):
    for key in ['global_years', 'global_channels', 'global_categories', 'global_status']:
        if key in st.session_state:
            del st.session_state[key]
    st.rerun()

# ── Sidebar stats ──────────────────────────────────────────────────────────────
st.sidebar.markdown("---")
st.sidebar.markdown("**📊 Dữ liệu hiện tại:**")

for year in [2025, 2026]:
    year_key = str(year)
    if year_key in data and not data[year_key].empty:
        completed_count = get_completed(data[year_key])
        completed_count = completed_count.drop_duplicates('order_id').shape[0]
        st.sidebar.markdown(f"• {year}: **{completed_count:,}** đơn hoàn thành")

        # File modification time
        path = f"data/{year}.xlsx"
        if os.path.exists(path):
            mtime = os.path.getmtime(path)
            from datetime import datetime
            ts = datetime.fromtimestamp(mtime).strftime('%d/%m/%Y %H:%M')
            st.sidebar.caption(f"  Cập nhật lần cuối: {ts}")

# Store filters in session state for pages to read
st.session_state['filters'] = {
    'years': selected_years,
    'channels': selected_channels,
    'categories': selected_categories,
    'status': selected_status,
}
st.session_state['data'] = data

# ── Home page ──────────────────────────────────────────────────────────────────
st.title("📊 Sales Analytics Dashboard")
st.markdown("""
Chào mừng đến với **Sales Analytics Dashboard**!

Sử dụng thanh điều hướng bên trái để chuyển giữa các trang phân tích:

| Trang | Mô tả |
|-------|-------|
| **01 Tổng quan** | Snapshot tổng thể — KPI, tỷ trọng kênh & danh mục, xu hướng doanh thu |
| **02 Kênh bán hàng** | So sánh chi tiết hiệu suất từng kênh |
| **03 Danh mục & Sản phẩm** | Portfolio sản phẩm, top N sản phẩm, phân bố size & giá |
| **04 Xu hướng** | Time-series, seasonality, heatmap giờ cao điểm |

Bộ lọc ở cột trái áp dụng cho **tất cả các trang**.
""")

if combined.empty:
    st.error("Chưa có dữ liệu. Vui lòng đặt file `2025.xlsx` và `2026.xlsx` vào thư mục `data/`.")
else:
    total_orders = combined.drop_duplicates('order_id').shape[0]
    completed_df = get_completed(combined)
    total_completed = completed_df.drop_duplicates('order_id').shape[0]
    total_rev = get_order_revenue(completed_df)['order_revenue'].sum()

    c1, c2, c3 = st.columns(3)
    c1.metric("Tổng đơn hàng", f"{total_orders:,}")
    c2.metric("Đơn hoàn thành", f"{total_completed:,}")
    c3.metric("Tổng doanh thu", f"{total_rev/1e6:.1f}M VND")
