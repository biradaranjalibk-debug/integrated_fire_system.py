import cv2
import numpy as np
import serial
import time
import os
from datetime import datetime
from twilio.rest import Client

# ==========================
# TWILIO SETTINGS
# ==========================

account_sid = "AC4e66fcc209629a67fbda2ccda890530e"
auth_token = "08a2a0efe974b1b9bc37ec389d40b454"

client = Client(account_sid, auth_token)

TWILIO_NUMBER = "+16514105523"
MY_NUMBER = "+918867201509"

# ==========================
# ARDUINO CONNECTION
# ==========================

arduino = serial.Serial('COM5', 9600)
time.sleep(2)

# ==========================
# IMAGE FOLDER
# ==========================

if not os.path.exists("captured_images"):
    os.makedirs("captured_images")

# ==========================
# CAMERA
# ==========================

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    print("Could not open webcam")
    exit()

# ==========================
# FLAGS
# ==========================

image_saved = False
sms_sent = False

print("System Started")

# ==========================
# MAIN LOOP
# ==========================

while True:

    # --------------------------
    # READ CAMERA
    # --------------------------

    ret, frame = cap.read()

    if not ret:
        break

    # --------------------------
    # READ ARDUINO
    # --------------------------

    sensor_status = "SAFE"

    if arduino.in_waiting:
        sensor_status = arduino.readline().decode().strip()

    # --------------------------
    # FIRE DETECTION
    # --------------------------

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    lower_fire = np.array([0, 100, 100])
    upper_fire = np.array([35, 255, 255])

    mask = cv2.inRange(hsv, lower_fire, upper_fire)

    fire_pixels = cv2.countNonZero(mask)

    confidence = min(int((fire_pixels / 12500) * 100), 100)

    camera_status = "SAFE"

    if fire_pixels > 10000:
        camera_status = "HIGH FIRE"

    elif fire_pixels > 4000:
        camera_status = "MEDIUM FIRE"

    elif fire_pixels > 1000:
        camera_status = "LOW FIRE"

    # --------------------------
    # CONFIRM FIRE
    # --------------------------

    confirmed_fire = False

    if sensor_status in ["FIRE", "FIRE_SMOKE"] and camera_status != "SAFE":
        confirmed_fire = True

    # --------------------------
    # SAVE IMAGE + SMS + LOG
    # --------------------------

    if confirmed_fire and not image_saved:

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        filename = f"captured_images/fire_{timestamp}.jpg"

        cv2.imwrite(filename, frame)

        print("IMAGE SAVED:", filename)

        image_saved = True

        # Fire log
        with open("fire_log.csv", "a") as f:
            f.write(
                f"{timestamp},{sensor_status},{camera_status},{filename}\n"
            )

        # SMS alert
        if not sms_sent:

            client.messages.create(
                body=f"""🔥 FIRE DETECTED!

Time: {timestamp}
Sensor: {sensor_status}
Severity: {camera_status}
Image: {filename}

Please check immediately.
""",
                from_=TWILIO_NUMBER,
                to=MY_NUMBER
            )

            sms_sent = True

            print("SMS SENT")

            # Optional: send signal to Arduino
            arduino.write(b'3')

    # --------------------------
    # RESET
    # --------------------------

    if not confirmed_fire:
        image_saved = False
        sms_sent = False

    # --------------------------
    # DISPLAY
    # --------------------------

    cv2.putText(
        frame,
        f"Sensor: {sensor_status}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"Camera: {camera_status}",
        (20, 80),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"Pixels: {fire_pixels}",
        (20, 120),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        f"Confidence: {confidence}%",
        (20, 160),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )

    if confirmed_fire:
        cv2.putText(
            frame,
            "CONFIRMED FIRE",
            (20, 220),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 255),
            3
        )

    cv2.imshow("Fire Detection System", frame)
    cv2.imshow("Fire Mask", mask)

    if cv2.waitKey(1) & 0xFF == 27:
        break

# ==========================
# CLEANUP
# ==========================

cap.release()
cv2.destroyAllWindows()
arduino.close()