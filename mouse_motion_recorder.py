#!/usr/bin/env python3

import json
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from pynput import mouse
from pynput.mouse import Button, Controller as MouseController


# --------------------------------------------------------------------------
# Recording
# --------------------------------------------------------------------------
class MouseRecorder:
    """Captures mouse move/click/scroll events with relative timestamps."""

    def __init__(self, status_callback=None):
        self.events = []
        self.listener = None
        self.recording = False
        self.paused = False
        self._start_time = None
        self._pause_start = None
        self._paused_duration = 0.0
        self._lock = threading.Lock()
        self.status_callback = status_callback

    def _now(self):
        return time.time() - self._start_time - self._paused_duration

    def start(self):
        with self._lock:
            self.events = []
            self.recording = True
            self.paused = False
            self._start_time = time.time()
            self._paused_duration = 0.0
        self.listener = mouse.Listener(
            on_move=self._on_move,
            on_click=self._on_click,
            on_scroll=self._on_scroll,
        )
        self.listener.start()
        self._notify("Recording...")

    def pause(self):
        with self._lock:
            if self.recording and not self.paused:
                self.paused = True
                self._pause_start = time.time()
        self._notify("Paused")

    def resume(self):
        with self._lock:
            if self.recording and self.paused:
                self._paused_duration += time.time() - self._pause_start
                self.paused = False
        self._notify("Recording...")

    def stop(self):
        with self._lock:
            was_recording = self.recording
            self.recording = False
            self.paused = False
        if self.listener:
            self.listener.stop()
            self.listener = None
        if was_recording:
            self._notify(f"Stopped. {len(self.events)} events recorded.")

    def _record_event(self, event):
        with self._lock:
            if not self.recording or self.paused:
                return
            event["t"] = self._now()
            self.events.append(event)

    def _on_move(self, x, y):
        self._record_event({"type": "move", "x": x, "y": y})

    def _on_click(self, x, y, button, pressed):
        self._record_event(
            {"type": "click", "x": x, "y": y, "button": button.name, "pressed": pressed}
        )

    def _on_scroll(self, x, y, dx, dy):
        self._record_event({"type": "scroll", "x": x, "y": y, "dx": dx, "dy": dy})

    def _notify(self, msg):
        if self.status_callback:
            self.status_callback(msg)


# --------------------------------------------------------------------------
# Playback
# --------------------------------------------------------------------------
class MousePlayer:
    """Replays a recorded event sequence with original (or scaled) timing."""

    def __init__(self, status_callback=None):
        self.controller = MouseController()
        self.playing = False
        self.stop_requested = False
        self.status_callback = status_callback

    def play(self, events, speed=1.0, loop=False):
        if not events:
            self._notify("Nothing to play.")
            return
        self.playing = True
        self.stop_requested = False
        thread = threading.Thread(
            target=self._play_thread, args=(events, speed, loop), daemon=True
        )
        thread.start()

    def stop(self):
        self.stop_requested = True

    def _play_thread(self, events, speed, loop):
        try:
            while True:
                self._notify("Playing...")
                last_t = 0.0
                for ev in events:
                    if self.stop_requested:
                        self._notify("Playback stopped.")
                        return
                    dt = (ev["t"] - last_t) / max(speed, 0.01)
                    if dt > 0:
                        time.sleep(dt)
                    last_t = ev["t"]
                    self._apply_event(ev)
                if not loop or self.stop_requested:
                    break
            self._notify("Playback finished.")
        finally:
            self.playing = False

    def _apply_event(self, ev):
        etype = ev["type"]
        if etype == "move":
            self.controller.position = (ev["x"], ev["y"])
        elif etype == "click":
            self.controller.position = (ev["x"], ev["y"])
            btn = getattr(Button, ev["button"], Button.left)
            if ev["pressed"]:
                self.controller.press(btn)
            else:
                self.controller.release(btn)
        elif etype == "scroll":
            self.controller.position = (ev["x"], ev["y"])
            self.controller.scroll(ev["dx"], ev["dy"])

    def _notify(self, msg):
        if self.status_callback:
            self.status_callback(msg)


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        root.title("Mouse Motion Recorder")
        root.geometry("440x400")
        root.resizable(False, False)

        self.recorder = MouseRecorder(status_callback=self.set_status)
        self.player = MousePlayer(status_callback=self.set_status)
        self.events = []
        self.is_recording = False
        self.is_paused = False

        self._build_ui()

    # -- UI construction ---------------------------------------------------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 6}

        title = ttk.Label(
            self.root, text="Mouse Motion Recorder", font=("Segoe UI", 14, "bold")
        )
        title.pack(pady=(12, 4))

        # Status
        status_frame = ttk.LabelFrame(self.root, text="Status")
        status_frame.pack(fill="x", **pad)

        self.status_var = tk.StringVar(value="Idle")
        ttk.Label(status_frame, textvariable=self.status_var, font=("Segoe UI", 10)).pack(
            anchor="w", padx=8, pady=6
        )

        self.count_var = tk.StringVar(value="Events recorded: 0")
        ttk.Label(status_frame, textvariable=self.count_var).pack(
            anchor="w", padx=8, pady=(0, 6)
        )

        # Recording controls
        rec_frame = ttk.LabelFrame(self.root, text="Recording")
        rec_frame.pack(fill="x", **pad)
        rec_btns = ttk.Frame(rec_frame)
        rec_btns.pack(fill="x", padx=8, pady=8)

        self.start_btn = ttk.Button(rec_btns, text="Start", command=self.on_start)
        self.start_btn.grid(row=0, column=0, padx=4)

        self.pause_btn = ttk.Button(
            rec_btns, text="Pause", command=self.on_pause, state="disabled"
        )
        self.pause_btn.grid(row=0, column=1, padx=4)

        self.stop_btn = ttk.Button(
            rec_btns, text="Stop", command=self.on_stop, state="disabled"
        )
        self.stop_btn.grid(row=0, column=2, padx=4)

        # Playback controls
        play_frame = ttk.LabelFrame(self.root, text="Playback")
        play_frame.pack(fill="x", **pad)

        play_btns = ttk.Frame(play_frame)
        play_btns.pack(fill="x", padx=8, pady=8)

        self.play_btn = ttk.Button(play_btns, text="Play", command=self.on_play)
        self.play_btn.grid(row=0, column=0, padx=4)

        self.stop_play_btn = ttk.Button(
            play_btns, text="Stop Playback", command=self.on_stop_playback, state="disabled"
        )
        self.stop_play_btn.grid(row=0, column=1, padx=4)

        self.loop_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(play_frame, text="Loop playback", variable=self.loop_var).pack(
            anchor="w", padx=8, pady=(0, 4)
        )

        speed_row = ttk.Frame(play_frame)
        speed_row.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Label(speed_row, text="Speed:").pack(side="left")
        self.speed_var = tk.DoubleVar(value=1.0)
        self.speed_scale = ttk.Scale(
            speed_row,
            from_=0.25,
            to=4.0,
            variable=self.speed_var,
            orient="horizontal",
            command=self._update_speed_label,
        )
        self.speed_scale.pack(side="left", fill="x", expand=True, padx=6)
        self.speed_label = ttk.Label(speed_row, text="1.00x", width=6)
        self.speed_label.pack(side="left")

        # File controls
        file_frame = ttk.LabelFrame(self.root, text="File")
        file_frame.pack(fill="x", **pad)
        file_btns = ttk.Frame(file_frame)
        file_btns.pack(fill="x", padx=8, pady=8)

        self.save_btn = ttk.Button(file_btns, text="Save Recording", command=self.on_save)
        self.save_btn.grid(row=0, column=0, padx=4)

        self.load_btn = ttk.Button(file_btns, text="Load Recording", command=self.on_load)
        self.load_btn.grid(row=0, column=1, padx=4)

        note = ttk.Label(
            self.root,
            text="For automating repetitive desktop tasks where permitted.",
            font=("Segoe UI", 8),
            foreground="#666666",
        )
        note.pack(pady=(4, 0))

    def _update_speed_label(self, _=None):
        self.speed_label.config(text=f"{self.speed_var.get():.2f}x")

    # -- Status handling -----------------------------------------------------
    def set_status(self, msg):
        def _update():
            self.status_var.set(msg)
            self.count_var.set(f"Events recorded: {len(self.recorder.events)}")

        self.root.after(0, _update)

    # -- Recording handlers ---------------------------------------------------
    def on_start(self):
        if self.player.playing:
            messagebox.showwarning("Busy", "Cannot record while playback is in progress.")
            return
        self.recorder.start()
        self.is_recording = True
        self.is_paused = False
        self.start_btn.config(state="disabled")
        self.pause_btn.config(state="normal", text="Pause")
        self.stop_btn.config(state="normal")
        self.play_btn.config(state="disabled")

    def on_pause(self):
        if not self.is_paused:
            self.recorder.pause()
            self.is_paused = True
            self.pause_btn.config(text="Resume")
        else:
            self.recorder.resume()
            self.is_paused = False
            self.pause_btn.config(text="Pause")

    def on_stop(self):
        self.recorder.stop()
        self.events = list(self.recorder.events)
        self.is_recording = False
        self.is_paused = False
        self.start_btn.config(state="normal")
        self.pause_btn.config(state="disabled", text="Pause")
        self.stop_btn.config(state="disabled")
        self.play_btn.config(state="normal")
        self.count_var.set(f"Events recorded: {len(self.events)}")

    # -- Playback handlers ------------------------------------------------
    def on_play(self):
        if self.is_recording:
            messagebox.showwarning("Busy", "Cannot play back while recording.")
            return
        events = self.events or self.recorder.events
        if not events:
            messagebox.showinfo("No data", "There is no recording to play. Record or load one first.")
            return
        self.play_btn.config(state="disabled")
        self.stop_play_btn.config(state="normal")
        self.start_btn.config(state="disabled")
        speed = self.speed_var.get()
        loop = self.loop_var.get()
        self.player.play(events, speed=speed, loop=loop)
        self.root.after(200, self._poll_playback)

    def _poll_playback(self):
        if self.player.playing:
            self.root.after(200, self._poll_playback)
        else:
            self.play_btn.config(state="normal")
            self.stop_play_btn.config(state="disabled")
            self.start_btn.config(state="normal")

    def on_stop_playback(self):
        self.player.stop()

    # -- File handlers ------------------------------------------------------
    def on_save(self):
        events = self.events or self.recorder.events
        if not events:
            messagebox.showinfo("No data", "There is no recording to save.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Save Recording",
        )
        if not path:
            return
        try:
            with open(path, "w") as f:
                json.dump(events, f, indent=2)
            self.set_status(f"Saved {len(events)} events to {path}")
        except Exception as e:
            messagebox.showerror("Save failed", str(e))

    def on_load(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Load Recording",
        )
        if not path:
            return
        try:
            with open(path, "r") as f:
                events = json.load(f)
            self.events = events
            self.recorder.events = events
            self.count_var.set(f"Events recorded: {len(events)}")
            self.set_status(f"Loaded {len(events)} events from {path}")
        except Exception as e:
            messagebox.showerror("Load failed", str(e))


def main():
    root = tk.Tk()
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
