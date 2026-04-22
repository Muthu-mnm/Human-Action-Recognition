# ============================================================
# HAND GESTURE CONTROLLED POWERPOINT — CLEAN GESTURE SET v2
# ============================================================

import cv2
import mediapipe as mp
import pyautogui
import subprocess
import time
import os
import math
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from pathlib import Path

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.05

SCREEN_W, SCREEN_H = pyautogui.size()

# ─── MediaPipe setup ────────────────────────────────────────
model_path = Path(__file__).with_name("hand_landmarker.task")
if not model_path.exists():
    raise FileNotFoundError(f"Model not found: {model_path}")

base_options = python.BaseOptions(model_asset_path=str(model_path))
options = vision.HandLandmarkerOptions(
    base_options=base_options,
    num_hands=1,
    min_hand_detection_confidence=0.7,
    min_hand_presence_confidence=0.7,
    min_tracking_confidence=0.5,
    running_mode=vision.RunningMode.VIDEO,
)
landmarker = vision.HandLandmarker.create_from_options(options)

HAND_CONNECTIONS = [
    (0,1),(1,2),(2,3),(3,4),
    (0,5),(5,6),(6,7),(7,8),
    (5,9),(9,10),(10,11),(11,12),
    (9,13),(13,14),(14,15),(15,16),
    (13,17),(0,17),(17,18),(18,19),(19,20),
]

# ─── Tunable thresholds ─────────────────────────────────────
PINCH_THRESHOLD  = 0.06   # normalised thumb-to-index distance for pinch/OK
COOLDOWN         = 1.2    # seconds between any two actions
STABLE_FRAMES    = 7      # consecutive frames required to fire

# ─── Launch PowerPoint ──────────────────────────────────────
print("Opening PowerPoint...")
os.system("start powerpnt")
time.sleep(3)

cap = cv2.VideoCapture(0)

prev_action_time = 0
status_text      = "Waiting..."
last_gesture_key = None
stable_count     = 0
pointer_mode     = False
last_ms          = None


# ─── Window focus ───────────────────────────────────────────
def focus_ppt():
    try:
        import pygetwindow as gw
        for w in gw.getAllWindows():
            t = w.title.lower()
            if "powerpoint" in t or "slide show" in t:
                if w.isMinimized:
                    w.restore()
                w.activate()
                return
    except Exception:
        pass


# ─── Finger state vector ────────────────────────────────────
def finger_states(hand, handedness):
    """Returns (thumb, index, middle, ring, pinky) — 1=up, 0=down."""
    s = [0] * 5

    # Thumb: horizontal check (mirrored frame)
    if handedness == "Right":
        s[0] = 1 if hand[4].x > hand[3].x else 0
    else:
        s[0] = 1 if hand[4].x < hand[3].x else 0

    # Fingers: tip must be clearly above pip joint
    for i, tip in enumerate([8, 12, 16, 20], start=1):
        s[i] = 1 if hand[tip].y < hand[tip - 2].y - 0.02 else 0

    return tuple(s)


# ─── Thumb direction ────────────────────────────────────────
def thumb_direction(hand):
    """
    Returns 'up', 'down', or None.
    Only meaningful when only thumb is extended.
    Compares thumb tip y vs wrist y.
    """
    tip_y   = hand[4].y
    wrist_y = hand[0].y
    diff    = wrist_y - tip_y          # positive = tip is above wrist

    if diff > 0.15:
        return "up"
    elif diff < -0.10:
        return "down"
    return None


# ─── Pinch distance ─────────────────────────────────────────
def pinch_dist(hand):
    dx = hand[4].x - hand[8].x
    dy = hand[4].y - hand[8].y
    return math.hypot(dx, dy)


# ─── Gesture classifier ─────────────────────────────────────
def classify(hand, handedness):
    """
    Returns (gesture_key, label) or (None, None).
    Evaluation order matters — more specific checks first.
    """
    s = finger_states(hand, handedness)
    thumb, idx, mid, ring, pinky = s

    # ── Open hand ✋ → Close PPT ──────────────────────────
    if s == (1, 1, 1, 1, 1):
        return "five", "Close PowerPoint"

    # ── 4 fingers 🖖 → Exit slideshow ────────────────────
    if s == (0, 1, 1, 1, 1):
        return "four", "Exit Slideshow"

    # ── 3 fingers 🤟 → Start slideshow ───────────────────
    if s == (0, 1, 1, 1, 0):
        return "three", "Start Slideshow"

    # ── Victory ✌️ → Previous slide ──────────────────────
    if s == (0, 1, 1, 0, 0):
        return "two", "Previous Slide"

    # ── Rock 🤘 → Toggle pointer ──────────────────────────
    if s == (0, 1, 0, 0, 1):
        return "rock", "Toggle Pointer"

    # ── Call me 🤙 → Open Chrome ──────────────────────────
    if s == (1, 0, 0, 0, 1):
        return "callme", "Open Chrome"

    # ── Thumb only — volume (direction-based) ─────────────
    if s == (1, 0, 0, 0, 0):
        d = thumb_direction(hand)
        if d == "up":
            return "vol_up", "Volume Up"
        elif d == "down":
            return "vol_down", "Volume Down"
        return None, None

    # ── OK sign 👌 (pinch + middle up) → Zoom in ─────────
    if thumb == 1 and mid == 1 and idx == 0 and ring == 0 and pinky == 0:
        if pinch_dist(hand) < PINCH_THRESHOLD:
            return "zoom_in", "Zoom In"

    # ── Pure pinch 🤏 (thumb+index close, rest down) → Zoom out
    if thumb == 1 and idx == 0 and mid == 0 and ring == 0 and pinky == 0:
        if pinch_dist(hand) < PINCH_THRESHOLD:
            return "zoom_out", "Zoom Out"

    # ── Index only ☝️ → Next slide (LAST — no direction) ──
    # Checked AFTER all other single-finger combos to avoid false positives.
    if s == (0, 1, 0, 0, 0):
        return "one", "Next Slide"

    return None, None


# ─── Pointer movement ───────────────────────────────────────
def move_pointer(hand, frame_w, frame_h):
    sx = int(hand[8].x * SCREEN_W)
    sy = int(hand[8].y * SCREEN_H)
    pyautogui.moveTo(sx, sy, duration=0)


# ─── Execute action ─────────────────────────────────────────
def execute(key, hand):
    global pointer_mode, status_text

    if key == "one":
        focus_ppt(); pyautogui.press("right")
    elif key == "two":
        focus_ppt(); pyautogui.press("left")
    elif key == "three":
        focus_ppt(); pyautogui.press("f5")
    elif key == "four":
        focus_ppt(); pyautogui.press("esc")
    elif key == "five":
        pyautogui.hotkey("alt", "f4")
    elif key == "vol_up":
        pyautogui.press("volumeup")
    elif key == "vol_down":
        pyautogui.press("volumedown")
    elif key == "zoom_in":
        pyautogui.hotkey("ctrl", "+")
    elif key == "zoom_out":
        pyautogui.hotkey("ctrl", "-")
    elif key == "callme":
        subprocess.Popen(["cmd", "/c", "start", "chrome"], shell=False)
    elif key == "rock":
        pointer_mode = not pointer_mode
        status_text  = "Pointer ON" if pointer_mode else "Pointer OFF"
        return   # skip cooldown re-arm for toggle


# ─── Main loop ──────────────────────────────────────────────
while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)
    h, w, _ = frame.shape

    rgb      = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

    current_ms = int(time.perf_counter() * 1000)
    if last_ms is None:
        last_ms = current_ms - 1
    if current_ms <= last_ms:
        current_ms = last_ms + 1
    last_ms = current_ms

    result       = landmarker.detect_for_video(mp_image, current_ms)
    current_time = time.time()

    if result.hand_landmarks:
        hand = result.hand_landmarks[0]

        # Draw skeleton
        for s, e in HAND_CONNECTIONS:
            cv2.line(frame,
                     (int(hand[s].x * w), int(hand[s].y * h)),
                     (int(hand[e].x * w), int(hand[e].y * h)),
                     (255, 80, 0), 2)
        for lm in hand:
            cv2.circle(frame, (int(lm.x * w), int(lm.y * h)), 4, (0, 255, 80), -1)

        handedness = "Right"
        if result.handedness and result.handedness[0]:
            handedness = result.handedness[0][0].category_name

        # Virtual pointer (continuous, no cooldown)
        if pointer_mode:
            move_pointer(hand, w, h)
            tip = (int(hand[8].x * w), int(hand[8].y * h))
            cv2.circle(frame, tip, 14, (0, 220, 255), 2)
            cv2.circle(frame, tip,  3, (0, 220, 255), -1)

        gesture_key, label = classify(hand, handedness)

        # Stability gate
        if gesture_key == last_gesture_key:
            stable_count += 1
        else:
            stable_count     = 1
            last_gesture_key = gesture_key

        # Fire
        if (gesture_key is not None
                and stable_count >= STABLE_FRAMES
                and current_time - prev_action_time > COOLDOWN):
            status_text = label or "..."
            execute(gesture_key, hand)
            prev_action_time = current_time

        # HUD debug
        states = finger_states(hand, handedness)
        cv2.putText(frame, f"States {states}",
                    (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 80), 2)
        cv2.putText(frame, f"Stable {stable_count}/{STABLE_FRAMES}",
                    (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 220, 0), 2)
        if gesture_key:
            cv2.putText(frame, f"Detected: {label}",
                        (20, 140), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (200, 200, 255), 2)

    else:
        status_text      = "No hand detected"
        last_gesture_key = None
        stable_count     = 0

    # Status bar
    bar_color = (0, 200, 255) if pointer_mode else (0, 255, 220)
    cv2.putText(frame, status_text,
                (20, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.0, bar_color, 2)
    if pointer_mode:
        cv2.putText(frame, "[ POINTER MODE ]",
                    (w - 240, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 200, 255), 2)

    cv2.imshow("Hand Gesture PPT Control", frame)
    if cv2.waitKey(1) & 0xFF == 27:
        break

cap.release()
landmarker.close()
cv2.destroyAllWindows()