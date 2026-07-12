# Mouse Detector

Mouse Detector is a simple Python desktop utility for recording and replaying mouse movement, clicks, and scroll events. It provides a small Tkinter-based interface for capturing a sequence of interactions and replaying them at a chosen speed.

## Features
- Start, pause, resume, and stop recording
- Replay recorded actions with adjustable speed
- Loop playback support
- Save recordings to JSON and load them later
- Lightweight desktop UI built with Tkinter

## Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/kavishdhiman247001-spec/Mouse-Detector.git
   cd Mouse-Detector
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python mouse_motion_recorder.py
   ```

## Notes
This project is intended for legitimate automation workflows in environments where such automation is permitted by policy. Recording and playback use global mouse hooks, so you may need to grant the relevant permissions on your operating system.

## License
This project is licensed under the MIT License. See the LICENSE file for details.