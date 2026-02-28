"""
Symon's Internet Radio Player v4.0.0 - Player UI
Main player interface component - Layout based on Player_layout_20260201_203233.json
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable
from io import BytesIO
from .ui_base import BaseUIComponent

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class PlayerUI(BaseUIComponent):
    """Main player interface with controls and metadata display"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_play: Optional[Callable] = None
        self.on_stop: Optional[Callable] = None
        self.on_record_toggle: Optional[Callable] = None
        self.on_timed_record: Optional[Callable] = None
        self.on_minimize_to_tray: Optional[Callable] = None
        self.on_volume_change: Optional[Callable] = None
        self.on_station_select: Optional[Callable] = None

        self.is_playing = False
        self.is_recording = False
        self.auto_split_enabled = False
        self.split_duration_minutes = 60

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the player UI based on layout JSON"""
        # Main container
        main = ttk.Frame(self.parent)
        main.pack(fill='both', expand=True, padx=10, pady=10)

        # Left column: Controls (width ~407)
        left = ttk.Frame(main, width=407)
        left.pack(side='left', fill='y', padx=(0, 10))
        left.pack_propagate(False)
        self._build_controls(left)

        # Right column: Now Playing (width ~350)
        right = ttk.Frame(main, width=350)
        right.pack(side='left', fill='both', expand=True)
        self._build_now_playing(right)

    def _build_controls(self, parent):
        """Build control section - left column"""

        # ═══════════════════════════════════════════════════════════
        # STATION SELECTION (height: 111)
        # ═══════════════════════════════════════════════════════════
        station_frame = ttk.LabelFrame(parent, text="Station Selection", padding=10)
        station_frame.pack(fill='x', pady=(0, 10))

        # Row 1: Select Station
        row1 = ttk.Frame(station_frame)
        row1.pack(fill='x', pady=2)
        ttk.Label(row1, text="Select Station:", width=12).pack(side='left')
        self.station_combo = ttk.Combobox(row1, state='readonly', width=28)
        self.station_combo.pack(side='left', fill='x', expand=True, padx=(5, 0))
        self.station_combo.bind('<<ComboboxSelected>>', lambda e: self._on_station_selected())
        self.register_widget('station_combo', self.station_combo)

        # Row 2: Favorites
        row2 = ttk.Frame(station_frame)
        row2.pack(fill='x', pady=2)
        ttk.Label(row2, text="Favorites:", width=12).pack(side='left')
        self.fav_combo = ttk.Combobox(row2, state='readonly', width=28)
        self.fav_combo.pack(side='left', fill='x', expand=True, padx=(5, 0))
        self.fav_combo.bind('<<ComboboxSelected>>', lambda e: self._on_favorite_selected())
        self.register_widget('fav_combo', self.fav_combo)

        # ═══════════════════════════════════════════════════════════
        # VOLUME (height: 60)
        # ═══════════════════════════════════════════════════════════
        volume_frame = ttk.LabelFrame(parent, text="Volume", padding=10)
        volume_frame.pack(fill='x', pady=(0, 10))

        vol_row = ttk.Frame(volume_frame)
        vol_row.pack(fill='x')

        self.volume_scale = ttk.Scale(vol_row, from_=0, to=100, orient='horizontal',
                                      command=self._on_volume_changed, length=313)
        self.volume_scale.pack(side='left', fill='x', expand=True)
        self.volume_scale.set(50)

        self.volume_label = ttk.Label(vol_row, text="50%", width=5)
        self.volume_label.pack(side='left', padx=(10, 0))
        self.register_widget('volume_label', self.volume_label)

        # ═══════════════════════════════════════════════════════════
        # PLAYBACK CONTROLS (height: 69)
        # ═══════════════════════════════════════════════════════════
        controls_frame = ttk.LabelFrame(parent, text="Playback Controls", padding=10)
        controls_frame.pack(fill='x', pady=(0, 10))

        btn_row = ttk.Frame(controls_frame)
        btn_row.pack(fill='x')

        # Pause/Play button (width: 107)
        self.play_btn = ttk.Button(btn_row, text="▶ Play", command=self._on_play_clicked,
                                   width=12, takefocus=False)
        self.play_btn.pack(side='left', padx=(0, 5))
        self.register_widget('play_btn', self.play_btn)

        # Stop button (width: 107)
        self.stop_btn = ttk.Button(btn_row, text="⬛ Stop", command=self._on_stop_clicked,
                                   width=12, takefocus=False)
        self.stop_btn.pack(side='left', padx=5)

        # Tray button (width: 83)
        self.tray_btn = ttk.Button(btn_row, text="🗕 Tray", command=self._on_minimize_to_tray,
                                   width=10, takefocus=False)
        self.tray_btn.pack(side='left', padx=5)
        self.register_widget('tray_btn', self.tray_btn)

        # ═══════════════════════════════════════════════════════════
        # RECORDING (height: 108)
        # ═══════════════════════════════════════════════════════════
        record_frame = ttk.LabelFrame(parent, text="Recording", padding=10)
        record_frame.pack(fill='x', pady=(0, 10))

        # Row 1: Record buttons
        rec_btn_row = ttk.Frame(record_frame)
        rec_btn_row.pack(fill='x', pady=(0, 5))

        # Record/Stop Recording button (width: 123)
        self.record_btn = ttk.Button(rec_btn_row, text="⏺ Record",
                                     command=self._on_record_clicked,
                                     width=15, takefocus=False)
        self.record_btn.pack(side='left', padx=(0, 5))
        self.register_widget('record_btn', self.record_btn)

        # Timed button (width: 83)
        self.record_timer_btn = ttk.Button(rec_btn_row, text="⏲ Timed",
                                           command=self._on_timed_record_clicked,
                                           width=10, takefocus=False)
        self.record_timer_btn.pack(side='left', padx=5)
        self.register_widget('record_timer_btn', self.record_timer_btn)

        # Row 2: Auto-split options
        split_row = ttk.Frame(record_frame)
        split_row.pack(fill='x', pady=2)

        self.auto_split_var = tk.BooleanVar(value=False)
        self.auto_split_check = ttk.Checkbutton(split_row, text="Auto-split every",
                                                 variable=self.auto_split_var,
                                                 command=self._on_auto_split_toggle)
        self.auto_split_check.pack(side='left')

        self.split_duration_var = tk.StringVar(value="60")
        self.split_duration_entry = ttk.Entry(split_row, textvariable=self.split_duration_var,
                                              width=5, state='disabled')
        self.split_duration_entry.pack(side='left', padx=5)

        ttk.Label(split_row, text="min").pack(side='left')

        # Row 3: Recording status
        status_row = ttk.Frame(record_frame)
        status_row.pack(fill='x', pady=(5, 0))

        self.record_status = ttk.Label(status_row, text="Not recording", foreground="gray")
        self.record_status.pack(side='left')
        self.register_widget('record_status', self.record_status)

        self.record_timer_label = ttk.Label(status_row, text="", foreground="blue")
        self.record_timer_label.pack(side='right')
        self.register_widget('record_timer_label', self.record_timer_label)

        # ═══════════════════════════════════════════════════════════
        # STATUS (height: 95) - with spectrum analyzer on right
        # ═══════════════════════════════════════════════════════════
        status_frame = ttk.LabelFrame(parent, text="Status", padding=10)
        status_frame.pack(fill='x')

        # Container for labels (left) and spectrum (right)
        status_container = ttk.Frame(status_frame)
        status_container.pack(fill='x')

        # Left side: Status labels
        labels_frame = ttk.Frame(status_container)
        labels_frame.pack(side='left', fill='y')

        # Status row
        stat_row1 = ttk.Frame(labels_frame)
        stat_row1.pack(fill='x', pady=1)
        ttk.Label(stat_row1, text="Status:", font=('Arial', 9, 'bold'), width=8).pack(side='left')
        status_label = ttk.Label(stat_row1, text="Stopped", foreground="gray", font=('Arial', 9))
        status_label.pack(side='left')
        self.register_widget('status_label', status_label)

        # Network row
        stat_row2 = ttk.Frame(labels_frame)
        stat_row2.pack(fill='x', pady=1)
        ttk.Label(stat_row2, text="Network:", font=('Arial', 9, 'bold'), width=8).pack(side='left')
        network_label = ttk.Label(stat_row2, text="0 kbps", foreground="gray", font=('Arial', 9))
        network_label.pack(side='left')
        self.register_widget('network_label', network_label)

        # Data row
        stat_row3 = ttk.Frame(labels_frame)
        stat_row3.pack(fill='x', pady=1)
        ttk.Label(stat_row3, text="Data:", font=('Arial', 9, 'bold'), width=8).pack(side='left')
        data_label = ttk.Label(stat_row3, text="0 MB", foreground="gray", font=('Arial', 9))
        data_label.pack(side='left')
        self.register_widget('data_label', data_label)

        # Right side: Spectrum analyzer (small)
        self.spectrum_canvas = tk.Canvas(status_container, bg='#1a1a1a',
                                         width=180, height=55, highlightthickness=0)
        self.spectrum_canvas.pack(side='right', padx=(10, 0))

        # Initialize spectrum bars
        self.num_bars = 16
        self.spectrum_bars = []
        self.spectrum_heights = [0] * self.num_bars
        self._spectrum_running = False

        # Start spectrum analyzer after UI is ready
        self.parent.after(500, self.start_spectrum_analyzer)

    def _build_now_playing(self, parent):
        """Build now playing section - right column"""
        now_playing_frame = ttk.LabelFrame(parent, text="Now Playing", padding=10)
        now_playing_frame.pack(fill='both', expand=True)

        # Metadata text (width: 300, height: 140)
        metadata_frame = ttk.Frame(now_playing_frame)
        metadata_frame.pack(fill='x', pady=(0, 10))

        self.metadata_text = tk.Text(metadata_frame, wrap='word', height=7,
                                     relief='sunken', borderwidth=1,
                                     font=('Arial', 12, 'bold'))
        self.metadata_text.pack(fill='x')
        self.register_widget('metadata_text', self.metadata_text)
        self._update_metadata_display()

        # Artwork - no border, matching background
        self.artwork_label = tk.Label(now_playing_frame, text="🎵", font=('Arial', 72),
                                      relief='flat', borderwidth=0)
        self.artwork_label.pack(fill='both', expand=True)

    def start_spectrum_analyzer(self):
        """Start the spectrum analyzer animation"""
        import random
        import math

        self._spectrum_running = True
        self._spectrum_after_id = None

        def update_spectrum():
            if not self._spectrum_running:
                return

            # Check if canvas still exists (shutdown protection)
            try:
                if not self.spectrum_canvas.winfo_exists():
                    self._spectrum_running = False
                    return
            except:
                self._spectrum_running = False
                return

            try:
                canvas_width = self.spectrum_canvas.winfo_width()
                canvas_height = self.spectrum_canvas.winfo_height()

                if canvas_width <= 1:
                    canvas_width = 180
                if canvas_height <= 1:
                    canvas_height = 55

                if self.is_playing:
                    bar_width = (canvas_width / self.num_bars) - 2

                    for i in range(self.num_bars):
                        # Smooth animation with random variation
                        target = random.randint(10, canvas_height - 5) + math.sin(i * 0.3) * 10
                        self.spectrum_heights[i] = self.spectrum_heights[i] * 0.7 + target * 0.3

                        height = int(self.spectrum_heights[i])
                        x = i * (canvas_width / self.num_bars) + 1

                        # Color gradient based on height
                        height_percent = height / canvas_height
                        if height_percent < 0.3:
                            color = '#00ff00'  # Green
                        elif height_percent < 0.6:
                            color = '#88ff00'  # Yellow-green
                        elif height_percent < 0.8:
                            color = '#ffff00'  # Yellow
                        else:
                            color = '#ff4400'  # Orange-red

                        # Create or update bar
                        if i < len(self.spectrum_bars):
                            self.spectrum_canvas.coords(self.spectrum_bars[i],
                                                       x, canvas_height - height,
                                                       x + bar_width, canvas_height)
                            self.spectrum_canvas.itemconfig(self.spectrum_bars[i], fill=color)
                        else:
                            bar = self.spectrum_canvas.create_rectangle(
                                x, canvas_height - height,
                                x + bar_width, canvas_height,
                                fill=color, outline=''
                            )
                            self.spectrum_bars.append(bar)
                else:
                    # Decay when not playing
                    for i in range(self.num_bars):
                        self.spectrum_heights[i] = max(0, self.spectrum_heights[i] * 0.85)

                        if i < len(self.spectrum_bars):
                            height = int(self.spectrum_heights[i])
                            x = i * (canvas_width / self.num_bars) + 1
                            bar_width = (canvas_width / self.num_bars) - 2
                            self.spectrum_canvas.coords(self.spectrum_bars[i],
                                                       x, canvas_height - height,
                                                       x + bar_width, canvas_height)

                # Schedule next update
                if self._spectrum_running and self.spectrum_canvas.winfo_exists():
                    self._spectrum_after_id = self.spectrum_canvas.after(50, update_spectrum)

            except Exception as e:
                # Stop on error (likely shutdown)
                self._spectrum_running = False

        update_spectrum()

    def stop_spectrum_analyzer(self):
        """Stop the spectrum analyzer"""
        self._spectrum_running = False
        # Cancel pending after callback
        if hasattr(self, '_spectrum_after_id') and self._spectrum_after_id:
            try:
                self.spectrum_canvas.after_cancel(self._spectrum_after_id)
            except:
                pass
            self._spectrum_after_id = None

    # ═══════════════════════════════════════════════════════════
    # EVENT HANDLERS
    # ═══════════════════════════════════════════════════════════

    def _on_station_selected(self):
        if self.on_station_select and self.station_combo.get():
            self.on_station_select(self.station_combo.get())

    def _on_favorite_selected(self):
        station = self.fav_combo.get()
        if station:
            self.station_combo.set(station)
            self._on_station_selected()

    def _on_volume_changed(self, value):
        volume = int(float(value))
        if hasattr(self, 'volume_label'):
            self.volume_label.config(text=f"{volume}%")
        if self.on_volume_change:
            self.on_volume_change(volume)

    def _on_play_clicked(self):
        if self.on_play and self.station_combo.get():
            self.on_play(self.station_combo.get())

    def _on_stop_clicked(self):
        if self.on_stop:
            self.on_stop()

    def _on_record_clicked(self):
        if self.on_record_toggle:
            self.on_record_toggle()

    def _on_timed_record_clicked(self):
        if self.on_timed_record:
            self.on_timed_record()

    def _on_auto_split_toggle(self):
        """Handle auto-split checkbox toggle"""
        self.auto_split_enabled = self.auto_split_var.get()
        if self.auto_split_enabled:
            self.split_duration_entry.config(state='normal')
            try:
                self.split_duration_minutes = int(self.split_duration_var.get())
            except ValueError:
                self.split_duration_minutes = 60
        else:
            self.split_duration_entry.config(state='disabled')

    def _on_minimize_to_tray(self):
        if self.on_minimize_to_tray:
            self.on_minimize_to_tray()

    def get_split_settings(self) -> tuple:
        """Get auto-split settings"""
        try:
            duration = int(self.split_duration_var.get())
        except ValueError:
            duration = 60
        return self.auto_split_var.get(), duration

    def set_record_timer_display(self, text: str):
        """Update the recording timer display"""
        if hasattr(self, 'record_timer_label'):
            self.record_timer_label.config(text=text)

    # ═══════════════════════════════════════════════════════════
    # PUBLIC UPDATE METHODS
    # ═══════════════════════════════════════════════════════════

    def update_stations(self, stations: list):
        """Update station list"""
        self.station_combo['values'] = stations
        if stations and not self.station_combo.get():
            self.station_combo.current(0)

    def update_favorites(self, favorites: list):
        """Update favorites list"""
        self.fav_combo['values'] = favorites

    def set_playing_state(self, is_playing: bool):
        """Update playing state"""
        self.is_playing = is_playing
        self.play_btn.config(text="⏸ Pause" if is_playing else "▶ Play")
        self.get_widget('status_label').config(
            text="Playing" if is_playing else "Stopped",
            foreground="green" if is_playing else "gray"
        )
        if not is_playing:
            self.get_widget('network_label').config(text="0 kbps", foreground="gray")
            self.get_widget('data_label').config(text="0 MB", foreground="gray")

    def update_stream_info(self, bitrate: str = "", data_received: str = ""):
        """Update network and data status labels"""
        if bitrate:
            self.get_widget('network_label').config(text=bitrate, foreground="black")
        if data_received:
            self.get_widget('data_label').config(text=data_received, foreground="black")

    def set_recording_state(self, is_recording: bool, status_text: str = ""):
        """Update recording state"""
        self.is_recording = is_recording
        self.record_btn.config(text="⏹ Stop Recording" if is_recording else "⏺ Record")
        self.record_status.config(
            text=status_text or ("Recording..." if is_recording else "Not recording"),
            foreground="red" if is_recording else "gray"
        )

    def update_metadata(self, station="", artist="", track="", album="", genre=""):
        """Update metadata display with blue labels and aligned values"""
        self._update_metadata_display(
            station=station or 'None',
            artist=artist or '—',
            track=track or '—',
            album=album or '—',
            genre=genre or '—'
        )

    def _update_metadata_display(self, station="None", artist="—", track="—", album="—", genre="—"):
        """Update metadata text with blue labels and aligned values"""
        self.metadata_text.delete('1.0', 'end')

        # Configure tag for blue labels
        self.metadata_text.tag_configure('label', foreground='blue', font=('Arial', 12, 'bold'))
        self.metadata_text.tag_configure('value', foreground='black', font=('Arial', 12, 'bold'))

        # Fixed width labels for alignment (9 chars)
        labels = [
            ('Station: ', station),
            ('Artist:  ', artist),
            ('Track:   ', track),
            ('Album:   ', album),
            ('Genre:   ', genre)
        ]

        for i, (label, value) in enumerate(labels):
            # Insert label in blue
            self.metadata_text.insert('end', label, 'label')
            # Insert value in black
            self.metadata_text.insert('end', f' {value}', 'value')
            if i < len(labels) - 1:
                self.metadata_text.insert('end', '\n')

    def set_volume(self, volume: int):
        """Set volume slider"""
        self.volume_scale.set(volume)
        self.volume_label.config(text=f"{volume}%")

    def update_artwork(self, image_data: bytes = None):
        """
        Update artwork display with image data.

        Args:
            image_data: JPEG/PNG image bytes, or None to show default
        """
        if not PIL_AVAILABLE:
            if self.logger:
                self.logger("PIL not available for artwork display", "WARNING")
            return

        if image_data:
            try:
                image = Image.open(BytesIO(image_data))
                # Use LANCZOS resampling (compatible with older Pillow versions)
                resample = getattr(Image, 'Resampling', Image).LANCZOS
                image = image.resize((290, 290), resample)
                photo = ImageTk.PhotoImage(image)

                self.artwork_label.config(image=photo, text="")
                self.artwork_label.image = photo  # Keep reference to prevent garbage collection
                if self.logger:
                    self.logger("Artwork displayed successfully", "DEBUG")
            except Exception as e:
                if self.logger:
                    self.logger(f"Error displaying artwork: {e}", "ERROR")
                self._reset_artwork()
        else:
            self._reset_artwork()

    def _reset_artwork(self):
        """Reset artwork to default emoji"""
        self.artwork_label.config(image="", text="🎵")
        self.artwork_label.image = None
