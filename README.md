# Human Action Recognition - PowerPoint Gesture Control

This repository contains a real-time Hand Gesture Controlled PowerPoint presentation system built with **Python**, **OpenCV**, and **MediaPipe**. The system uses a webcam to detect hand gestures and converts them into keyboard shortcuts to control a PowerPoint presentation seamlessly without touching the keyboard or mouse.

## Features & Gestures

- **✋ Open Hand (5 fingers)**: Close PowerPoint (`Alt + F4`)
- **🖖 Four Fingers**: Exit Slideshow (`Esc`)
- **🤟 Three Fingers**: Start Slideshow (`F5`)
- **✌️ Victory (2 fingers)**: Previous Slide (`Left Arrow`)
- **☝️ Index Finger Only**: Next Slide (`Right Arrow`)
- **🤘 Rock Sign**: Toggle Virtual Pointer (moves mouse with index finger)
- **🤙 Call Me Sign**: Open Google Chrome
- **👍 Thumb Up**: Increase System Volume
- **👎 Thumb Down**: Decrease System Volume
- **👌 OK Sign (Pinch + Middle up)**: Zoom In (`Ctrl +`)
- **🤏 Pure Pinch**: Zoom Out (`Ctrl -`)

## Prerequisites

Ensure you have Python installed and install the required dependencies:

```bash
pip install opencv-python mediapipe pyautogui pygetwindow
```

You will also need the MediaPipe Task Model (`hand_landmarker.task`) in the same directory as the script.

## Setup and Usage

1. Clone the repository repository.
2. Run the script:
   ```bash
   python har.py
   ```
3. The script will automatically launch PowerPoint.
4. It will open your webcam; perform hand gestures to control the presentation.
5. Watch the on-screen heads-up display (HUD) to see which gesture is recognized and executed.

The system incorporates stability tracking and cooldowns to prevent accidental double-triggers, ensuring a smooth and responsive experience.
