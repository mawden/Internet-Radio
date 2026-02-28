"""
Symon's Internet Radio Player v4.0.0 - Audio UI
Equalizer and audio effects interface
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable, Dict, List
from .ui_base import BaseUIComponent


class AudioUI(BaseUIComponent):
    """Audio tab with equalizer and audio effects"""

    # EQ frequency bands
    EQ_BANDS = [
        ("60Hz", 0), ("170Hz", 1), ("310Hz", 2), ("600Hz", 3),
        ("1kHz", 4), ("3kHz", 5), ("6kHz", 6), ("12kHz", 7),
        ("14kHz", 8), ("16kHz", 9)
    ]

    # EQ presets (values for each band, -20 to +20 dB)
    EQ_PRESETS = {
        "Flat": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        "Rock": [5, 4, 3, 1, -1, 1, 3, 4, 5, 5],
        "Pop": [-1, 2, 4, 5, 4, 2, 0, -1, -1, -1],
        "Classical": [0, 0, 0, 0, 0, -2, -4, -4, -2, 0],
        "Jazz": [3, 2, 1, 2, -2, -2, 0, 2, 3, 4],
        "Electronic": [5, 4, 1, 0, -2, 2, 1, 3, 4, 5],
        "Speech": [-2, 0, 2, 4, 5, 5, 4, 2, 0, -2],
        "Bass Boost": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0],
        "Treble Boost": [0, 0, 0, 0, 0, 2, 4, 5, 6, 6],
    }

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_eq_changed: Optional[Callable] = None
        self.on_eq_enabled: Optional[Callable] = None
        self.on_effect_changed: Optional[Callable] = None
        self.on_save_station_eq: Optional[Callable] = None
        self.on_clear_station_eq: Optional[Callable] = None
        self.on_calibrate_volume: Optional[Callable] = None
        self.on_normalization_toggle: Optional[Callable] = None
        self.on_volume_changed: Optional[Callable] = None

        # Current station name
        self._current_station: Optional[str] = None

        # State
        self.eq_sliders: Dict[int, ttk.Scale] = {}
        self.eq_value_labels: Dict[int, ttk.Label] = {}
        self.eq_updating = False  # Prevent callbacks during preset application
        self.eq_initialized = False  # Prevent callbacks during initialization

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def set_station_name(self, station_name: Optional[str]):
        """Update the current station name and enable/disable buttons"""
        self._current_station = station_name
        try:
            if station_name:
                self.station_label.config(text=f"Station: {station_name}", foreground='black')
                self.save_settings_btn.config(state='normal')
                self.clear_settings_btn.config(state='normal')
                self.calibrate_btn.config(state='normal')
                self.norm_station_label.config(text=station_name)
            else:
                self.station_label.config(text="No station playing", foreground='gray')
                self.save_settings_btn.config(state='disabled')
                self.clear_settings_btn.config(state='disabled')
                self.calibrate_btn.config(state='disabled')
                self.norm_station_label.config(text="No station playing")
        except AttributeError as e:
            if self.logger:
                self.logger(f"AudioUI widget error: {e}", "ERROR")

    def set_eq_values(self, values: list):
        """Set EQ values from external source (e.g., loaded station settings)"""
        if len(values) != 10:
            return
        self.eq_updating = True
        for i, value in enumerate(values):
            if i in self.eq_sliders:
                self.eq_sliders[i].set(value)
        self.eq_updating = False
        self._update_frequency_response()
        # Apply EQ values to player
        if self.on_eq_changed:
            self.on_eq_changed(values)
        if self.logger:
            self.logger(f"EQ values applied: {values}", "DEBUG")

    def build(self):
        """Build the audio UI"""
        # TOP ROW: Equalizer (left) | Smart Features (right)
        top_row = ttk.Frame(self.parent)
        top_row.pack(fill='both', expand=True, padx=10, pady=(10, 5))

        # LEFT: Equalizer section
        self._build_equalizer_section(top_row)

        # RIGHT: Smart features section
        self._build_smart_features_section(top_row)

        # BOTTOM: Audio effects
        self._build_effects_section()

        # Volume Normalization section
        self._build_normalization_section()

    def _build_equalizer_section(self, parent):
        """Build the equalizer controls"""
        eq_frame = ttk.LabelFrame(parent, text="Equalizer", padding=10)
        eq_frame.pack(side='left', fill='both', expand=True, padx=(0, 5))

        # Enable + Preset row
        enable_row = ttk.Frame(eq_frame)
        enable_row.pack(fill='x', pady=(0, 5))

        self.eq_enable_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(enable_row, text="Enable Equalizer",
                        variable=self.eq_enable_var,
                        command=self._on_eq_toggle).pack(side='left', padx=5)

        ttk.Label(enable_row, text="Preset:").pack(side='left', padx=(20, 5))

        self.eq_preset_var = tk.StringVar(value="Flat")
        presets = list(self.EQ_PRESETS.keys()) + ["Custom"]
        self.eq_preset_combo = ttk.Combobox(enable_row, textvariable=self.eq_preset_var,
                                            values=presets, state='disabled', width=12)
        self.eq_preset_combo.pack(side='left', padx=5)
        self.eq_preset_combo.bind('<<ComboboxSelected>>', self._on_preset_selected)

        # Sliders frame
        sliders_frame = ttk.LabelFrame(eq_frame, text="Manual Adjustment", padding=8)
        sliders_frame.pack(fill='x', pady=5)

        # Container for sliders with fixed height
        sliders_container = ttk.Frame(sliders_frame, height=160)
        sliders_container.pack(fill='x')
        sliders_container.pack_propagate(False)

        # +20dB label at top
        ttk.Label(sliders_container, text="+20dB", font=('Arial', 7),
                  foreground='gray').place(relx=0.5, rely=0.02, anchor='n')

        # Create sliders for each band using place() with relative positioning
        num_bands = len(self.EQ_BANDS)
        for i, (label, band_id) in enumerate(self.EQ_BANDS):
            # Calculate relative x position for each slider column
            relx = (i + 0.5) / num_bands  # Center each column

            frame = ttk.Frame(sliders_container)
            frame.place(relx=relx, rely=0.5, anchor='center', relwidth=1/num_bands, relheight=0.75)

            # Value label
            value_label = ttk.Label(frame, text="0", font=('Arial', 8),
                                    foreground='blue', width=4)
            value_label.pack()
            self.eq_value_labels[band_id] = value_label

            # Slider
            slider = ttk.Scale(frame, from_=20, to=-20, orient='vertical', length=100,
                               command=lambda v, b=band_id: self._on_slider_changed(b, v))
            slider.set(0)
            slider.pack()
            slider.config(state='disabled')
            self.eq_sliders[band_id] = slider

            # Frequency label
            ttk.Label(frame, text=label, font=('Arial', 8)).pack()

        # -20dB label at bottom
        ttk.Label(sliders_container, text="-20dB", font=('Arial', 7),
                  foreground='gray').place(relx=0.5, rely=0.98, anchor='s')

        # Frequency response visualization
        response_frame = ttk.LabelFrame(eq_frame, text="Frequency Response", padding=8)
        response_frame.pack(fill='x', pady=(8, 0))

        self.freq_canvas = tk.Canvas(response_frame, height=80, bg='#1a1a1a',
                                     highlightthickness=1, highlightbackground='gray')
        self.freq_canvas.pack(fill='x', padx=5, pady=5)

        # Mark initialization complete (allows slider callbacks)
        self.eq_initialized = True

        # Initialize visualization
        self._update_frequency_response()

    def _build_smart_features_section(self, parent):
        """Build smart features panel"""
        smart_frame = ttk.LabelFrame(parent, text="Smart Features", padding=10)
        smart_frame.pack(side='right', fill='y', padx=(5, 0))

        # Station-Specific Settings
        ttk.Label(smart_frame, text="Station Settings:",
                  font=('Arial', 9, 'bold')).pack(anchor='w', pady=(0, 5))

        self.save_settings_btn = ttk.Button(smart_frame, text="Save for Station",
                                            command=self._save_station_settings, width=18)
        self.save_settings_btn.pack(anchor='w', padx=5, pady=2)
        self.save_settings_btn.config(state='disabled')

        self.clear_settings_btn = ttk.Button(smart_frame, text="Clear Station Settings",
                                             command=self._clear_station_settings, width=18)
        self.clear_settings_btn.pack(anchor='w', padx=5, pady=2)
        self.clear_settings_btn.config(state='disabled')

        self.station_label = ttk.Label(smart_frame, text="No station playing",
                                       foreground='gray', font=('Arial', 8),
                                       wraplength=150)
        self.station_label.pack(anchor='w', padx=5, pady=(10, 0))

        # Reset button
        ttk.Separator(smart_frame, orient='horizontal').pack(fill='x', pady=15)

        ttk.Button(smart_frame, text="Reset All to Flat",
                   command=self._reset_to_flat, width=18).pack(anchor='w', padx=5)

    def _build_effects_section(self):
        """Build audio effects controls"""
        effects_frame = ttk.LabelFrame(self.parent, text="Audio Effects", padding=10)
        effects_frame.pack(fill='x', padx=10, pady=(5, 10))

        # Stereo Width
        stereo_frame = ttk.Frame(effects_frame)
        stereo_frame.pack(side='left', padx=10)

        ttk.Label(stereo_frame, text="Stereo Width:").pack(side='left', padx=5)

        self.stereo_var = tk.IntVar(value=100)
        stereo_slider = ttk.Scale(stereo_frame, from_=0, to=200, orient='horizontal',
                                  variable=self.stereo_var, length=100,
                                  command=self._on_stereo_changed)
        stereo_slider.pack(side='left', padx=5)

        self.stereo_label = ttk.Label(stereo_frame, text="100%", width=5)
        self.stereo_label.pack(side='left')

        # Compressor
        comp_frame = ttk.Frame(effects_frame)
        comp_frame.pack(side='left', padx=20)

        self.compressor_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(comp_frame, text="Compressor",
                        variable=self.compressor_var,
                        command=self._on_compressor_toggle).pack(side='left', padx=5)

        ttk.Label(comp_frame, text="Ratio:").pack(side='left', padx=5)

        self.comp_ratio_var = tk.DoubleVar(value=4.0)
        self.comp_ratio_spin = ttk.Spinbox(comp_frame, from_=2.0, to=10.0, increment=0.5,
                                           textvariable=self.comp_ratio_var, width=5,
                                           command=self._on_compressor_changed)
        self.comp_ratio_spin.pack(side='left', padx=2)
        self.comp_ratio_spin.config(state='disabled')

        ttk.Label(comp_frame, text=":1").pack(side='left')

        # Late Night Mode
        late_frame = ttk.Frame(effects_frame)
        late_frame.pack(side='left', padx=20)

        self.late_night_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(late_frame, text="Late Night Mode (70% max)",
                        variable=self.late_night_var,
                        command=self._on_late_night_toggle).pack(side='left')

    def _build_normalization_section(self):
        """Build volume normalization controls"""
        norm_frame = ttk.LabelFrame(self.parent, text="Volume Normalization", padding=10)
        norm_frame.pack(fill='x', padx=10, pady=(5, 10))

        # Single row: Enable checkbox, station name, volume slider, calibrate button
        control_frame = ttk.Frame(norm_frame)
        control_frame.pack(anchor='w', padx=5, pady=5, fill='x')

        self.volume_norm_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(control_frame, text="Enable",
                        variable=self.volume_norm_var,
                        command=self._on_normalization_toggle).pack(side='left')

        ttk.Separator(control_frame, orient='vertical').pack(side='left', fill='y', padx=10)

        # Station name
        self.norm_station_label = ttk.Label(control_frame, text="No station playing",
                                            width=22, anchor='w')
        self.norm_station_label.pack(side='left', padx=(0, 10))

        # Volume slider
        ttk.Label(control_frame, text="Volume:").pack(side='left', padx=(0, 5))

        self.norm_volume_var = tk.IntVar(value=50)
        self.norm_volume_slider = ttk.Scale(control_frame, from_=0, to=100,
                                            orient='horizontal', length=150,
                                            variable=self.norm_volume_var,
                                            command=self._on_norm_volume_changed)
        self.norm_volume_slider.pack(side='left', padx=5)

        self.norm_volume_label = ttk.Label(control_frame, text="50%", width=5)
        self.norm_volume_label.pack(side='left')

        # Calibrate button
        self.calibrate_btn = ttk.Button(control_frame, text="Calibrate",
                                        command=self._on_calibrate_volume, width=10)
        self.calibrate_btn.pack(side='left', padx=(15, 5))

        # Description row
        ttk.Label(norm_frame, text="Set volume, click Calibrate to save for current station. Enable to auto-adjust when switching stations.",
                  foreground="gray", font=('Arial', 8)).pack(anchor='w', padx=5, pady=(5, 0))

        # Update state based on current station
        if self._current_station:
            self.norm_station_label.config(text=f"Station: {self._current_station}")
            self.calibrate_btn.config(state='normal')
        else:
            self.calibrate_btn.config(state='disabled')

    def _on_normalization_toggle(self):
        """Handle normalization toggle"""
        enabled = self.volume_norm_var.get()
        if self.on_normalization_toggle:
            self.on_normalization_toggle(enabled)
        if self.logger:
            self.logger(f"Volume normalization {'enabled' if enabled else 'disabled'}", "INFO")

    def _on_norm_volume_changed(self, value):
        """Handle normalization volume slider change"""
        vol = int(float(value))
        self.norm_volume_label.config(text=f"{vol}%")
        # Also update playback volume in real-time
        if self.on_volume_changed:
            self.on_volume_changed(vol)

    def _on_calibrate_volume(self):
        """Handle calibrate volume button"""
        if not self._current_station:
            return
        volume = int(self.norm_volume_var.get())
        if self.on_calibrate_volume:
            self.on_calibrate_volume(self._current_station, volume)

    # Event handlers
    def _on_eq_toggle(self):
        """Handle EQ enable/disable"""
        enabled = self.eq_enable_var.get()
        state = 'normal' if enabled else 'disabled'

        # Enable/disable controls
        self.eq_preset_combo.config(state='readonly' if enabled else 'disabled')
        for slider in self.eq_sliders.values():
            slider.config(state=state)
        self.save_settings_btn.config(state=state)
        self.clear_settings_btn.config(state=state)

        if self.on_eq_enabled:
            self.on_eq_enabled(enabled)

        if self.logger:
            self.logger(f"Equalizer {'enabled' if enabled else 'disabled'}", "INFO")

    def _on_preset_selected(self, event=None):
        """Apply selected preset"""
        preset = self.eq_preset_var.get()
        if preset in self.EQ_PRESETS:
            self.eq_updating = True
            values = self.EQ_PRESETS[preset]
            for band_id, value in enumerate(values):
                if band_id in self.eq_sliders:
                    self.eq_sliders[band_id].set(value)
                    self.eq_value_labels[band_id].config(text=f"{int(value)}")
            self.eq_updating = False
            self._update_frequency_response()
            self._notify_eq_changed()

            if self.logger:
                self.logger(f"EQ preset applied: {preset}", "INFO")

    def _on_slider_changed(self, band_id: int, value: str):
        """Handle individual slider change"""
        if self.eq_updating or not self.eq_initialized:
            return

        val = int(float(value))
        self.eq_value_labels[band_id].config(text=f"{val}")

        # Set to Custom if not matching a preset
        current_values = self.get_eq_values()
        is_preset = False
        for preset_name, preset_values in self.EQ_PRESETS.items():
            if current_values == preset_values:
                self.eq_preset_var.set(preset_name)
                is_preset = True
                break
        if not is_preset:
            self.eq_preset_var.set("Custom")

        self._update_frequency_response()
        self._notify_eq_changed()

    def _notify_eq_changed(self):
        """Notify that EQ values changed"""
        if self.on_eq_changed and not self.eq_updating:
            values = self.get_eq_values()
            self.on_eq_changed(values)

    def _update_frequency_response(self):
        """Update the frequency response visualization"""
        self.freq_canvas.delete('all')

        width = self.freq_canvas.winfo_width()
        if width < 10:
            width = 400  # Default width
        height = 80

        bar_width = width / 10 - 4
        center_y = height / 2

        # Draw center line
        self.freq_canvas.create_line(0, center_y, width, center_y,
                                     fill='#444444', dash=(2, 2))

        # Draw bars for each band
        for i, (_, band_id) in enumerate(self.EQ_BANDS):
            value = 0
            if band_id in self.eq_sliders:
                value = self.eq_sliders[band_id].get()

            x = i * (width / 10) + 2
            bar_height = (value / 20) * (height / 2 - 5)

            if value >= 0:
                color = '#00aa00'  # Green for boost
                y1 = center_y - bar_height
                y2 = center_y
            else:
                color = '#aa0000'  # Red for cut
                y1 = center_y
                y2 = center_y - bar_height

            self.freq_canvas.create_rectangle(x, y1, x + bar_width, y2,
                                              fill=color, outline='')

    def _on_stereo_changed(self, value=None):
        """Handle stereo width change"""
        val = self.stereo_var.get()
        self.stereo_label.config(text=f"{val}%")
        if self.on_effect_changed:
            self.on_effect_changed('stereo_width', val)

    def _on_compressor_toggle(self):
        """Handle compressor toggle"""
        enabled = self.compressor_var.get()
        self.comp_ratio_spin.config(state='normal' if enabled else 'disabled')
        if self.on_effect_changed:
            self.on_effect_changed('compressor', enabled)

    def _on_compressor_changed(self):
        """Handle compressor ratio change"""
        if self.compressor_var.get() and self.on_effect_changed:
            self.on_effect_changed('compressor_ratio', self.comp_ratio_var.get())

    def _on_late_night_toggle(self):
        """Handle late night mode toggle"""
        if self.on_effect_changed:
            self.on_effect_changed('late_night', self.late_night_var.get())

    def _save_station_settings(self):
        """Save current settings for station"""
        from tkinter import messagebox
        if not self._current_station:
            messagebox.showwarning("No Station", "Please play a station first.")
            return
        if self.on_save_station_eq:
            eq_values = self.get_eq_values()
            self.on_save_station_eq(self._current_station, eq_values)
            messagebox.showinfo("EQ Saved", f"EQ settings saved for {self._current_station}")
        if self.logger:
            self.logger(f"EQ settings saved for {self._current_station}", "INFO")

    def _clear_station_settings(self):
        """Clear saved settings for station"""
        if not self._current_station:
            return
        if self.on_clear_station_eq:
            self.on_clear_station_eq(self._current_station)
        if self.logger:
            self.logger(f"EQ settings cleared for {self._current_station}", "INFO")

    def _reset_to_flat(self):
        """Reset all EQ to flat"""
        self.eq_preset_var.set("Flat")
        self._on_preset_selected()

    # Public methods
    def get_eq_values(self) -> List[int]:
        """Get current EQ values for all bands"""
        return [int(self.eq_sliders[i].get()) for i in range(10)]

    def set_eq_values(self, values: List[int]):
        """Set EQ values for all bands"""
        self.eq_updating = True
        for i, value in enumerate(values):
            if i in self.eq_sliders:
                self.eq_sliders[i].set(value)
                self.eq_value_labels[i].config(text=f"{value}")
        self.eq_updating = False
        self._update_frequency_response()

    def is_eq_enabled(self) -> bool:
        """Check if EQ is enabled"""
        return self.eq_enable_var.get()
