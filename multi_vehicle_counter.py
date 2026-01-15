import cv2
import numpy as np
import time
import mysql.connector
from ultralytics import YOLO

# ================== LOAD MODEL (OPENVINO) ==================
model = YOLO("model N/openvino models/best_openvino_model")

VEHICLE_CLASSES = [0, 1]   # 0: car, 1: Motor

# ================== DATABASE ==================
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="giao_thong_thong_minh"
)
cursor = db.cursor()

# ================== VIDEO ==================
video_paths = ["lane1.mp4", "lane2.mp4", "lane3.mp4", "lane4.mp4"]
videos = [cv2.VideoCapture(v) for v in video_paths]

# ================== REGION & LINE ==================
COUNT_LINE_RATIO = 0.65
SAVE_INTERVAL = 30

REGIONS_RATIO = [
    [(0.1,0.8),(0.1,0.55),(0.4,0.35),(0.6,0.35),(0.55,0.8)],
    [(0.12,0.82),(0.12,0.55),(0.42,0.35),(0.62,0.35),(0.58,0.82)],
    [(0.15,0.85),(0.15,0.6),(0.45,0.4),(0.65,0.4),(0.6,0.85)],
    [(0.18,0.88),(0.18,0.62),(0.48,0.42),(0.68,0.42),(0.63,0.88)]
]

# ================== TRACKING ==================
vehicles = [{} for _ in range(4)]
vehicle_ids = [0]*4

forward = [0]*4
backward = [0]*4
last_f = [0]*4
last_b = [0]*4

last_save = time.time()

def center(box):
    x1,y1,x2,y2 = box
    return int((x1+x2)/2), int((y1+y2)/2)

# ================== MAIN LOOP ==================
while True:
    for i in range(4):
        ret, frame = videos[i].read()
        if not ret:
            continue

        h, w = frame.shape[:2]
        count_line_y = int(h * COUNT_LINE_RATIO)

        region = np.array([
            (int(x*w), int(y*h)) for x,y in REGIONS_RATIO[i]
        ])

        cv2.polylines(frame, [region], True, (0,255,0), 2)
        cv2.line(frame, (0,count_line_y), (w,count_line_y), (255,0,0), 2)

        results = model(frame, conf=0.4, iou=0.5, verbose=False)[0]
        current = {}

        for box, cls in zip(results.boxes.xyxy, results.boxes.cls):
            if int(cls) not in VEHICLE_CLASSES:
                continue

            c = center(box.cpu().numpy())
            if cv2.pointPolygonTest(region, c, False) < 0:
                continue

            matched = False
            for vid, prev in vehicles[i].items():
                if abs(c[0]-prev[0]) < 40 and abs(c[1]-prev[1]) < 40:
                    current[vid] = c
                    matched = True

                    if prev[1] < count_line_y <= c[1]:
                        backward[i] += 1
                    elif prev[1] > count_line_y >= c[1]:
                        forward[i] += 1
                    break

            if not matched:
                current[vehicle_ids[i]] = c
                vehicle_ids[i] += 1

            cv2.rectangle(frame,
                (int(box[0]),int(box[1])),
                (int(box[2]),int(box[3])),
                (255,255,0),2)

        vehicles[i] = current

        cv2.putText(frame,f"LAN {i+1}",(20,40),
                    cv2.FONT_HERSHEY_SIMPLEX,1,(0,255,255),2)
        cv2.putText(frame,f"THUAN: {forward[i]}",(20,80),
                    cv2.FONT_HERSHEY_SIMPLEX,0.8,(0,0,255),2)
        cv2.putText(frame,f"NGUOC: {backward[i]}",(20,110),
                    cv2.FONT_HERSHEY_SIMPLEX,0.8,(255,0,0),2)

        cv2.imshow(f"Lane {i+1}", frame)

    # ================== SAVE DB ==================
    if time.time() - last_save >= SAVE_INTERVAL:
        values = []
        for i in range(4):
            f = max(0, forward[i] - last_f[i])
            b = max(0, backward[i] - last_b[i])
            values.extend([f, b])
            last_f[i], last_b[i] = forward[i], backward[i]

        cursor.execute("""
            INSERT INTO dem_xe_lan (
                lane1_thuan,lane1_nguoc,
                lane2_thuan,lane2_nguoc,
                lane3_thuan,lane3_nguoc,
                lane4_thuan,lane4_nguoc
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, tuple(values))
        db.commit()

        # ===== GIỮ TỐI ĐA 30 DÒNG =====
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

        print("Đã lưu:", values)
        last_save = time.time()

    if cv2.waitKey(1) == 13:
        break

# ================== CLEAN ==================
for v in videos: v.release()
cv2.destroyAllWindows()
cursor.close()
db.close()
