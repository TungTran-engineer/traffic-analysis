import streamlit as st
import pandas as pd
import mysql.connector
import matplotlib.pyplot as plt
import seaborn as sns
from streamlit_autorefresh import st_autorefresh

# --- Cấu hình trang ---
st.set_page_config(page_title="Giám sát lưu lượng giao thông đa làn", layout="wide")

# --- Giao diện nền ---
st.markdown(
    """
    <style>
    body {
        background-color: #FFF0F5;
    }
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    .section {
        background-color: white;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        margin-bottom: 20px;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# --- Tự động làm mới ---
refresh_toggle = st.sidebar.checkbox("🔄 Tự động làm mới mỗi 10 giây", value=True)
if refresh_toggle:
    st_autorefresh(interval=10 * 1000, key="auto_refresh")

# --- Kết nối MySQL ---
def connect_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="giao_thong_thong_minh"
    )

# --- Lấy dữ liệu ---
def fetch_data():
    conn = connect_db()
    query = "SELECT * FROM dem_xe_lan"
    df = pd.read_sql(query, conn)
    conn.close()
    return df

# --- Load dữ liệu ---
df = fetch_data()

# chuyển kiểu thời gian
df['created_at'] = pd.to_datetime(df['created_at'])
df = df.sort_values('created_at')
# CHỈ LẤY 20 DÒNG CUỐI
df = df.tail(13)
# Tạo cột thời gian hiển thị
df['formatted_time'] = df['created_at'].dt.strftime('%H:%M:%S')


st.markdown("<div class='section'>", unsafe_allow_html=True)
st.title("🚦 Bảng điều khiển giám sát lưu lượng xe")
st.markdown("</div>", unsafe_allow_html=True)

# --- Dữ liệu thô ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
with st.expander("📄 Xem dữ liệu thô"):
    st.dataframe(df)
st.markdown("</div>", unsafe_allow_html=True)

# --- Tổng hợp ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("🔢 Tổng số lượng xe theo từng làn")
total_data = {
    "Làn 1 - Chiều thuận": df['lane1_thuan'].sum(),
    "Làn 1 - Chiều ngược": df['lane1_nguoc'].sum(),
    "Làn 2 - Chiều thuận": df['lane2_thuan'].sum(),
    "Làn 2 - Chiều ngược": df['lane2_nguoc'].sum(),
    "Làn 3 - Chiều thuận": df['lane3_thuan'].sum(),
    "Làn 3 - Chiều ngược": df['lane3_nguoc'].sum(),
    "Làn 4 - Chiều thuận": df['lane4_thuan'].sum(),
    "Làn 4 - Chiều ngược": df['lane4_nguoc'].sum(),
}
summary_df = pd.DataFrame(list(total_data.items()), columns=["Hướng di chuyển", "Số lượng xe"])
st.bar_chart(summary_df.set_index("Hướng di chuyển"))
st.markdown("</div>", unsafe_allow_html=True)

# --- Biểu đồ lưu lượng ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("📈 Biểu đồ lưu lượng xe theo thời gian")

lanes = {
    "Làn 1 - Thuận": "lane1_thuan",
    "Làn 1 - Ngược": "lane1_nguoc",
    "Làn 2 - Thuận": "lane2_thuan",
    "Làn 2 - Ngược": "lane2_nguoc",
    "Làn 3 - Thuận": "lane3_thuan",
    "Làn 3 - Ngược": "lane3_nguoc",
    "Làn 4 - Thuận": "lane4_thuan",
    "Làn 4 - Ngược": "lane4_nguoc",
}

cols = st.columns(4)
for idx, (lane_name, col_name) in enumerate(lanes.items()):
    with cols[idx % 4]:
        fig, ax = plt.subplots(figsize=(6, 3))
        sns.lineplot(x=df['formatted_time'], y=df[col_name], marker='o', ax=ax)
        ax.set_ylim(bottom=0)
        ax.set_title(lane_name)
        ax.set_xlabel("Thời gian")
        ax.set_ylabel("Số lượng xe")
        plt.xticks(rotation=45)
        fig.tight_layout()
        st.pyplot(fig)

st.markdown("</div>", unsafe_allow_html=True)

# --- Gợi ý đèn giao thông ---
st.markdown("<div class='section'>", unsafe_allow_html=True)

st.subheader("🚥 Gợi ý trạng thái đèn giao thông")

if df.empty:
    st.warning("⚠️ Chưa có dữ liệu lưu lượng xe. Hệ thống chưa thể đề xuất trạng thái đèn.")
    lane_totals = {
        "Làn 1": 0,
        "Làn 2": 0,
        "Làn 3": 0,
        "Làn 4": 0,
    }
else:
    latest = df.iloc[-1]  # lấy dòng mới nhất

    lane_totals = {
        "Làn 1": latest['lane1_thuan'] + latest['lane1_nguoc'],
        "Làn 2": latest['lane2_thuan'] + latest['lane2_nguoc'],
        "Làn 3": latest['lane3_thuan'] + latest['lane3_nguoc'],
        "Làn 4": latest['lane4_thuan'] + latest['lane4_nguoc'],
    }


sorted_lanes = sorted(lane_totals.items(), key=lambda x: x[1], reverse=True)

default_light_status = {}
for i, (lane, _) in enumerate(sorted_lanes):
    if i == 0:
        default_light_status[lane] = "🟢 ĐÈN XANH"
    elif i in [1, 2]:
        default_light_status[lane] = "🟡 ĐÈN VÀNG"
    else:
        default_light_status[lane] = "🔴 ĐÈN ĐỎ"

st.markdown("</div>", unsafe_allow_html=True)

# --- Điều khiển thủ công ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("🎛️ Điều khiển đèn thủ công")

override_cols = st.columns(4)
final_light_status = {}

for i, lane in enumerate(["Làn 1", "Làn 2", "Làn 3", "Làn 4"]):
    with override_cols[i]:
        st.markdown(f"**{lane}**")
        if st.button(f"🔴 Đèn đỏ ({lane})"):
            final_light_status[lane] = "🔴 ĐÈN ĐỎ"
        elif st.button(f"🟡 Đèn vàng ({lane})"):
            final_light_status[lane] = "🟡 ĐÈN VÀNG"
        elif st.button(f"🟢 Đèn xanh ({lane})"):
            final_light_status[lane] = "🟢 ĐÈN XANH"
        else:
            final_light_status[lane] = default_light_status.get(lane, "🔴 ĐÈN ĐỎ")

status_cols = st.columns(4)
for i, lane in enumerate(["Làn 1", "Làn 2", "Làn 3", "Làn 4"]):
    with status_cols[i]:
        st.metric(label=f"Trạng thái {lane}", value=final_light_status[lane])

st.markdown("</div>", unsafe_allow_html=True)

# --- Làn đông nhất ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("🚗 Làn có lưu lượng xe cao nhất")
max_lane = max(lane_totals, key=lane_totals.get)
st.info(f"Làn có số lượng xe cao nhất trong chu kỳ gần nhất: **{max_lane}** ({lane_totals[max_lane]} xe)")
st.markdown("</div>", unsafe_allow_html=True)

# --- Tải báo cáo ---
st.markdown("<div class='section'>", unsafe_allow_html=True)
st.subheader("📥 Tải báo cáo lưu lượng xe")
csv = df.to_csv(index=False).encode('utf-8')
st.download_button("Tải file CSV", data=csv, file_name="bao_cao_luu_luong_xe.csv", mime="text/csv")
st.markdown("</div>", unsafe_allow_html=True)
