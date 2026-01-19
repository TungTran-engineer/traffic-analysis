import cv2
import numpy as np
import time
import mysql.connector
from ultralytics import YOLO

# ================== LOAD MODEL (OPENVINO) ==================
try:
    model_path = "model N/openvino models/best_openvino_model"
    model = YOLO(model_path)
    print(f"Đã load model OpenVINO thành công: {model_path}")
except Exception as e:
    print("LỖI load model:", str(e))
    exit(1)

VEHICLE_CLASSES = [0, 1]  # 0: car, 1: motor

# ================== DATABASE ==================
try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="giao_thong_thong_minh",
        connection_timeout=10
    )
    cursor = db.cursor()
    print("Kết nối MySQL OK")
except mysql.connector.Error as err:
    print("LỖI DB:", err)
    exit(1)

# ================== VIDEO ==================
video_paths = ["lane1.mp4", "lane2.mp4", "lane3.mp4", "lane4.mp4"]
videos = [cv2.VideoCapture(v) for v in video_paths]

# ================== CONFIG ==================
COUNT_LINE_RATIO = 0.65          # Vị trí đường đếm ngang (65% chiều cao từ trên xuống)
SAVE_INTERVAL = 30               # Lưu DB mỗi 30 giây

# ================== TRACKING ==================
vehicles = [{} for _ in range(4)]      # Lưu tâm xe theo lane
vehicle_ids = [0] * 4                  # ID xe mới
forward = [0] * 4                      # Xe đi thuận (từ trên xuống dưới)
backward = [0] * 4                     # Xe đi ngược (từ dưới lên trên)
last_f = [0] * 4
last_b = [0] * 4
last_save = time.time()

def center(box):
    x1, y1, x2, y2 = box
    return int((x1 + x2)/2), int((y1 + y2)/2)

# ================== MAIN LOOP ==================
print("Bắt đầu xử lý... Nhấn Enter để thoát.")
while True:
    for i in range(4):
        ret, frame = videos[i].read()
        if not ret:
            videos[i].set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop lại video
            ret, frame = videos[i].read()
            if not ret:
                continue

        h, w = frame.shape[:2]
        count_line_y = int(h * COUNT_LINE_RATIO)

        # Vẽ đường đếm ngang màu xanh biển (bạn gọi là xanh biển, mình dùng (255, 0, 0) là xanh dương đậm)
        cv2.line(frame, (0, count_line_y), (w, count_line_y), (255, 0, 0), 3)  # thickness=3 để nổi hơn

        # Detect xe
        results = model(frame, conf=0.4, iou=0.5, verbose=False)[0]
        current = {}

        for box, cls in zip(results.boxes.xyxy, results.boxes.cls):
            if int(cls) not in VEHICLE_CLASSES:
                continue

            c = center(box.cpu().numpy())

            # Không còn lọc polygon nữa → tất cả xe đều được theo dõi
            matched = False
            for vid, prev in vehicles[i].items():
                if abs(c[0] - prev[0]) < 40 and abs(c[1] - prev[1]) < 40:
                    current[vid] = c
                    matched = True

                    # Đếm khi tâm xe vượt qua đường line
                    if prev[1] < count_line_y <= c[1]:      # từ trên xuống dưới → thuận
                        forward[i] += 1
                    elif prev[1] > count_line_y >= c[1]:    # từ dưới lên trên → ngược
                        backward[i] += 1
                    break

            if not matched:
                current[vehicle_ids[i]] = c
                vehicle_ids[i] += 1

            # Vẽ bounding box
            x1, y1, x2, y2 = map(int, box)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 0), 2)  # vàng nhạt

        vehicles[i] = current

        # Hiển thị thông tin lane
        cv2.putText(frame, f"LANE {i+1}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
        cv2.putText(frame, f"THUAN: {forward[i]}", (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)   # đỏ cho thuận
        cv2.putText(frame, f"NGUOC: {backward[i]}", (20, 110),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)  # xanh dương cho ngược

        cv2.imshow(f"Lane {i+1}", frame)

    # ================== SAVE TO DB ==================
    if time.time() - last_save >= SAVE_INTERVAL:
        values = []
        for i in range(4):
            f_delta = max(0, forward[i] - last_f[i])
            b_delta = max(0, backward[i] - last_b[i])
            values.extend([f_delta, b_delta])
            last_f[i], last_b[i] = forward[i], backward[i]

        try:
            cursor.execute("""
                INSERT INTO dem_xe_lan (
                    lane1_thuan, lane1_nguoc,
                    lane2_thuan, lane2_nguoc,
                    lane3_thuan, lane3_nguoc,
                    lane4_thuan, lane4_nguoc
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, tuple(values))
            db.commit()

            # Giữ tối đa 30 dòng mới nhất
            cursor.execute("""
                DELETE FROM dem_xe_lan
                WHERE id NOT IN (
                    SELECT id FROM (
                        SELECT id FROM dem_xe_lan
                        ORDER BY created_at DESC
                        LIMIT 30
                    ) x
                )
            """)
            db.commit()

            print(f"[{time.strftime('%H:%M:%S')}] Đã lưu: {values}")
        except Exception as e:
            print("Lỗi lưu DB:", e)

        last_save = time.time()

    if cv2.waitKey(1) & 0xFF == 13:  # Nhấn Enter để thoát
        break

# ================== CLEAN UP ==================
for v in videos:
    v.release()
cv2.destroyAllWindows()
cursor.close()
db.close()
print("Đóng chương trình xong.")