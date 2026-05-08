from __future__ import annotations
import os
import re
import pandas as pd
import streamlit as st
from config import DATA_FILES, ADS_FILES


COLUMN_RENAME = {
    0:  'stt',
    1:  'order_id',
    2:  'order_date',
    3:  'branch',
    4:  'channel_raw',
    5:  'staff',
    6:  'status',
    7:  'customer_name',
    8:  'email',
    9:  'phone',
    10: 'product_name',
    11: 'sku',
    12: 'qty',
    13: 'unit_price',
    14: 'order_total_qty',
    15: 'order_revenue',
    16: 'note',
    17: 'tags',
}

CHANNEL_MAP = {
    'Facebook': 'Facebook',
    'Facebook shopping': 'Facebook',
    'Shopee': 'Shopee',
    'TikTokShop': 'TikTokShop',
    'Tiktok for Business': 'TikTokShop',
    'TikTok': 'TikTokShop',
    'Admin': 'Admin',
    'Zalo': 'Zalo',
    'Website': 'Khác',
    'Hotline': 'Khác',
    'Khác': 'Khác',
}


def classify_category(name):
    if pd.isna(name):
        return 'Khác'
    n = str(name).lower()
    if 'sơ mi' in n or 'smnt' in n or 'smdt' in n:
        return 'Áo sơ mi'
    if 'quần âu' in n or 'quần tây' in n or 'quần ống' in n:
        return 'Quần tây / âu'
    if 'quần đùi' in n or 'short' in n:
        return 'Quần đùi / short'
    if 'sịp' in n or 'boxer' in n or 'lót' in n:
        return 'Đồ lót'
    if 'thun' in n or 'polo' in n:
        return 'Áo thun / polo'
    if 'khaki' in n or 'quần' in n:
        return 'Quần khác'
    if 'áo' in n:
        return 'Áo khác'
    return 'Khác'


def extract_size(name):
    if pd.isna(name):
        return None
    m = re.search(r'/\s*([A-Z0-9]+)\s*$', str(name))
    return m.group(1) if m else None


def get_product_base(name):
    if pd.isna(name):
        return 'Khác'
    n = str(name)
    base = re.sub(r'\s*-\s*[A-Z0-9]+-[A-Z0-9]+\s*/.*$', '', n).strip()
    base = re.sub(r'\s*-\s*Giỏ \d+', '', base).strip()
    return base[:60]


def _load_single(path: str, year: int) -> pd.DataFrame | None:
    if not os.path.exists(path):
        st.error(f"Không tìm thấy file: **{path}**. Vui lòng đặt file vào thư mục `data/`.")
        return None

    try:
        df = pd.read_excel(path, sheet_name='Orders', header=4)
    except Exception as e:
        st.error(f"Lỗi đọc file {path}: {e}")
        return None

    # Rename columns by position
    cols = list(df.columns)
    rename_map = {}
    for idx, new_name in COLUMN_RENAME.items():
        if idx < len(cols):
            rename_map[cols[idx]] = new_name
    df = df.rename(columns=rename_map)

    # Keep only mapped columns that exist
    keep_cols = [c for c in COLUMN_RENAME.values() if c in df.columns]
    df = df[keep_cols].copy()

    # Drop rows without valid order_id
    df = df[df['order_id'].notna() & (df['order_id'].astype(str) != 'Mã đơn hàng')]

    # Parse dates
    before_rows = len(df)
    df['order_date'] = pd.to_datetime(df['order_date'], dayfirst=True, errors='coerce')
    dropped = df['order_date'].isna().sum()
    if dropped > 0:
        st.info(f"File {year}.xlsx: bỏ qua {dropped} hàng do không parse được ngày.")
    df['month'] = df['order_date'].dt.to_period('M')
    df['month_str'] = df['order_date'].dt.strftime('%Y-%m')
    df['year'] = df['order_date'].dt.year.fillna(year).astype(int)
    df['week'] = df['order_date'].dt.to_period('W')
    df['hour'] = df['order_date'].dt.hour
    df['dow'] = df['order_date'].dt.dayofweek  # 0=Mon

    # Numeric
    for col in ['qty', 'unit_price', 'order_total_qty', 'order_revenue']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)

    # Normalize channel
    df['channel'] = df['channel_raw'].map(CHANNEL_MAP).fillna('Khác')

    # Category
    df['category'] = df['product_name'].apply(classify_category)

    # Size
    df['size'] = df['product_name'].apply(extract_size)

    # Product base name
    df['product_base'] = df['product_name'].apply(get_product_base)

    # Line revenue
    df['line_revenue'] = df['qty'] * df['unit_price']

    # Year label
    df['year_label'] = df['year'].astype(str)

    return df


@st.cache_data(ttl=300)
def load_all_data() -> dict:
    frames = {}
    for year, path in DATA_FILES.items():
        df = _load_single(path, year)
        if df is not None:
            frames[year] = df

    if not frames:
        return {'combined': pd.DataFrame()}

    combined = pd.concat(frames.values(), ignore_index=True)
    result = {str(y): df for y, df in frames.items()}
    result['combined'] = combined
    return result


def get_completed(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df['status'] == 'Đã hoàn thành') & (df['qty'] > 0)].copy()


def get_order_revenue(completed: pd.DataFrame) -> pd.DataFrame:
    """One row per order — avoids double counting revenue."""
    cols = ['order_id', 'channel', 'category', 'month_str', 'year',
            'year_label', 'staff', 'order_revenue', 'order_date', 'branch']
    available = [c for c in cols if c in completed.columns]
    return completed.drop_duplicates('order_id')[available].copy()


@st.cache_data(ttl=300)
def load_ads_data() -> pd.DataFrame:
    """Load Facebook Ads CSV. Returns empty DataFrame if file missing."""
    frames = []
    for year, path in ADS_FILES.items():
        if not os.path.exists(path):
            st.error(f"Không tìm thấy file ads: **{path}**")
            continue
        df = pd.read_csv(path)
        # Row 0 is a summary row (no Day value) — drop it
        df = df[df['Day'].notna()].copy()
        df['date'] = pd.to_datetime(df['Day'], errors='coerce')
        df = df[df['date'].notna()]
        df['month_str'] = df['date'].dt.strftime('%Y-%m')
        df['year'] = df['date'].dt.year
        df['account'] = df['Account name'].fillna('Unknown')

        for col in ['Amount spent (VND)', 'Impressions', 'Reach',
                    'Purchases', 'Messaging conversations started',
                    'Cost per purchase', 'Cost per messaging conversation started',
                    'Frequency', 'Post comments']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

        df = df.rename(columns={
            'Amount spent (VND)':                        'spend',
            'Impressions':                               'impressions',
            'Reach':                                     'reach',
            'Purchases':                                 'purchases',
            'Messaging conversations started':           'conversations',
            'Cost per purchase':                         'cpp',
            'Cost per messaging conversation started':   'cpc_conv',
            'Frequency':                                 'frequency',
            'Post comments':                             'comments',
        })
        frames.append(df)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def apply_filters(df: pd.DataFrame, years, channels, categories, status='Đã hoàn thành') -> pd.DataFrame:
    out = df.copy()
    if years:
        out = out[out['year'].isin(years)]
    if channels:
        out = out[out['channel'].isin(channels)]
    if categories:
        out = out[out['category'].isin(categories)]
    if status != 'Tất cả':
        out = out[out['status'] == status]
    return out
