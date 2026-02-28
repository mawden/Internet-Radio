"""
Symon's Internet Radio Player v4.0.0 - Mood Map UI
Visualize and play music based on mood/energy mapping
Voyager nearest-neighbor integration with auto-next playback
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
from typing import Optional, Callable
from .ui_base import BaseUIComponent

# Optional imports - will be checked at runtime
try:
    import numpy as np
    import matplotlib.pyplot as plt
    import matplotlib.animation as animation
    from matplotlib.patches import Circle, Wedge, Rectangle
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    MOOD_MAP_AVAILABLE = True
except ImportError:
    MOOD_MAP_AVAILABLE = False

# Optional: Plotly for 6D parallel coordinates plot
try:
    import plotly.graph_objects as go
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

# Optional: pywebview for lightweight embedded browser
try:
    import webview
    WEBVIEW_AVAILABLE = True
except ImportError:
    WEBVIEW_AVAILABLE = False

from core.mood_map_backend import MoodMapBackend, VOYAGER_AVAILABLE
from core.constants import RECORDINGS_DIR

# Feature definitions
FEATURES = {
    'BPM': 'bpm',
    'Loudness': 'loudness',
    'Noisiness': 'noisiness',
    'Brightness': 'brightness',
    'Percussion': 'percussion',
    'Crispness': 'crispness'
}

# Preset configurations: (axis1_feature, axis2_feature, description)
PRESETS = {
    'energy': ('BPM', 'Loudness', 'Fast & loud tracks'),
    'texture': ('Noisiness', 'Brightness', 'Gritty vs clean'),
    'club': ('BPM', 'Percussion', 'Heavy beat tracks'),
    'chill': ('Crispness', 'BPM', 'Slow, warm tracks'),
}


class MoodMapUI(BaseUIComponent):
    """Mood Map interface for visualizing music by mood/energy"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_play_file: Optional[Callable] = None
        self.on_stop: Optional[Callable] = None
        self.on_volume_change: Optional[Callable] = None
        self.get_playback_position: Optional[Callable] = None  # Returns (position_ms, is_playing)
        self.get_player_state: Optional[Callable] = None  # Returns VLC state

        # Backend
        self.backend = None

        # State
        self.current_fig = None
        self.canvas = None
        self.songs = []  # List of dicts: {voyager_id, features, path, name, track, artist, duration}
        self.volume_var = None

        # Preset selection
        self.preset_var = None
        self.custom_axis1_var = None
        self.custom_axis2_var = None
        self.sort_var = None

        # Spinner state
        self._spinner_active = False
        self._spinner_index = 0

        # Animation state
        self.active_song_pos = None  # (theta, radius) of playing track
        self.current_song_duration = 0  # Duration in seconds
        self.current_song_idx = None  # Index of playing song in self.songs
        self.pulse_patch = None
        self.progress_wedge = None
        self.ani = None
        self._animation_running = False

        # Store radii/thetas for highlighting
        self._radii = []
        self._thetas = []

        # Voyager / auto-next state
        self.auto_next_var = None
        self._check_loop_id = None
        self._current_voyager_id = None
        self._neighbor_line = None
        self._playing_lock = False  # Guard against re-entrant playback

        # Plot type state
        self.plot_type_var = None  # "Polar Plot", "Box Plot", or "6D Plot"
        self._html_frame = None    # HtmlFrame for 6D Plotly plot

        # Box plot animation state
        self._box_playing_scatter = None
        self._box_playing_line = None
        self._box_pulse_rings = []
        self._box_time_bar = None
        self._box_time_text = None
        self._box_overlay_artists = []  # All removable overlay artists

        # Radar plot animation state
        self._radar_overlay_artists = []
        self._radar_pulse_rings = []

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the mood map UI"""
        # Title row
        title_frame = ttk.Frame(self.parent)
        title_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(title_frame, text="Mood Map", font=('Arial', 12, 'bold')).pack(side='left')
        ttk.Label(title_frame,
                 text=" - Voyager 6D nearest-neighbor index. Analyze, visualize and auto-play by mood/energy.",
                 font=('Arial', 9)).pack(side='left', padx=10)

        if not MOOD_MAP_AVAILABLE:
            msg = ("Mood Map requires: pip install librosa numpy matplotlib")
            ttk.Label(self.parent, text=msg, justify='center', font=('Arial', 10)).pack(pady=50)
            return

        # Main layout: left column (controls/presets/songs) + right column (map spanning full height)
        main_frame = ttk.Frame(self.parent)
        main_frame.pack(fill='both', expand=True, padx=10, pady=(0, 5))
        main_frame.columnconfigure(0, weight=0)  # Left column: fixed width
        main_frame.columnconfigure(1, weight=1)  # Right column: map expands
        main_frame.rowconfigure(0, weight=1)     # Full height

        # ── Left Column ──
        left_col = ttk.Frame(main_frame)
        left_col.grid(row=0, column=0, sticky='nsew', padx=(0, 5))
        left_col.rowconfigure(2, weight=1)  # Songs list expands vertically

        # Controls row
        controls_frame = ttk.Frame(left_col)
        controls_frame.grid(row=0, column=0, sticky='ew', pady=(0, 5))

        self.process_btn = ttk.Button(controls_frame, text="Process", command=self._process_library, width=8)
        self.process_btn.pack(side='left', padx=2)

        ttk.Separator(controls_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        ttk.Button(controls_frame, text="Stop", command=self._stop_playback, width=6).pack(side='left', padx=2)
        ttk.Label(controls_frame, text="Vol:").pack(side='left', padx=(5, 2))
        self.volume_var = tk.IntVar(value=50)
        self.volume_slider = ttk.Scale(controls_frame, from_=0, to=100, orient='horizontal',
                                       variable=self.volume_var, command=self._on_volume_change,
                                       length=100)
        self.volume_slider.pack(side='left', padx=2)
        self.volume_label = ttk.Label(controls_frame, text="50%", width=4)
        self.volume_label.pack(side='left')

        ttk.Separator(controls_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        self.auto_next_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(controls_frame, text="Auto Next", variable=self.auto_next_var,
                        command=self._on_auto_next_toggle).pack(side='left', padx=2)

        ttk.Separator(controls_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        ttk.Label(controls_frame, text="Sort:").pack(side='left', padx=(0, 2))
        self.sort_var = tk.StringVar(value="Track")
        sort_options = ["Track", "Artist", "BPM", "Loudness", "Noisiness",
                        "Brightness", "Percussion", "Crispness", "Duration"]
        self.sort_combo = ttk.Combobox(controls_frame, textvariable=self.sort_var,
                                       values=sort_options, width=10, state='readonly')
        self.sort_combo.pack(side='left', padx=2)
        self.sort_combo.bind('<<ComboboxSelected>>', self._on_sort_change)

        # Preset settings frame
        preset_frame = ttk.LabelFrame(left_col, text="Preset Settings", padding=5)
        preset_frame.grid(row=1, column=0, sticky='ew', pady=(0, 5))

        self.preset_var = tk.StringVar(value='energy')

        preset_frame.columnconfigure(0, weight=0, minsize=100)
        preset_frame.columnconfigure(1, weight=0, minsize=150)
        preset_frame.columnconfigure(2, weight=0, minsize=120)
        preset_frame.columnconfigure(3, weight=0)

        presets_info = [
            ('energy', 'Energy Map', 'BPM', 'Loudness', 'Fast & loud tracks'),
            ('texture', 'Texture Map', 'Noisiness', 'Brightness', 'Gritty vs clean'),
            ('club', 'Club Map', 'BPM', 'Percussion', 'Heavy beat tracks'),
            ('chill', 'Chill Map', 'Crispness', 'BPM', 'Slow, warm tracks'),
            ('custom', 'Custom Map', None, None, 'Your choice'),
        ]

        for i, (key, name, axis1, axis2, desc) in enumerate(presets_info):
            rb = ttk.Radiobutton(preset_frame, text=name, variable=self.preset_var, value=key,
                                command=self._on_preset_change)
            rb.grid(row=i, column=0, sticky='w', padx=5, pady=2)

            if key == 'custom':
                custom_frame = ttk.Frame(preset_frame)
                custom_frame.grid(row=i, column=1, sticky='w', padx=5)

                self.custom_axis1_var = tk.StringVar(value='BPM')
                self.custom_axis2_var = tk.StringVar(value='Loudness')

                self.axis1_combo = ttk.Combobox(custom_frame, textvariable=self.custom_axis1_var,
                                                values=list(FEATURES.keys()), width=10, state='disabled')
                self.axis1_combo.pack(side='left', padx=2)
                self.axis1_combo.bind('<<ComboboxSelected>>', self._on_custom_axis_change)

                ttk.Label(custom_frame, text="->").pack(side='left', padx=2)

                self.axis2_combo = ttk.Combobox(custom_frame, textvariable=self.custom_axis2_var,
                                                values=list(FEATURES.keys()), width=10, state='disabled')
                self.axis2_combo.pack(side='left', padx=2)
                self.axis2_combo.bind('<<ComboboxSelected>>', self._on_custom_axis_change)

                ttk.Label(preset_frame, text=desc, foreground='gray').grid(row=i, column=2, sticky='w', padx=5)
            else:
                ttk.Label(preset_frame, text=f"{axis1} -> {axis2}").grid(row=i, column=1, sticky='w', padx=5)
                ttk.Label(preset_frame, text=desc, foreground='gray').grid(row=i, column=2, sticky='w', padx=5)

        ttk.Button(preset_frame, text="Generate Map", command=self._generate_map, width=12).grid(
            row=0, column=3, padx=15, pady=2, sticky='w')
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(preset_frame, textvariable=self.status_var, font=('Arial', 8)).grid(
            row=1, column=3, padx=15, sticky='w')

        # Plot type selector (Polar Plot / 6D Plot)
        plot_type_frame = ttk.Frame(preset_frame)
        plot_type_frame.grid(row=2, column=3, padx=15, pady=2, sticky='w')
        self.plot_type_var = tk.StringVar(value="Polar Plot")
        plot_types = ["Polar Plot", "Box Plot", "Radar Plot", "6D Plot"]
        if not PLOTLY_AVAILABLE:
            plot_types = ["Polar Plot", "Box Plot", "Radar Plot"]
        self.plot_type_combo = ttk.Combobox(plot_type_frame, textvariable=self.plot_type_var,
                                            values=plot_types, width=10, state='readonly')
        self.plot_type_combo.pack(side='left')
        self.plot_type_combo.bind('<<ComboboxSelected>>', self._on_plot_type_change)

        # Clear Map button moved down
        ttk.Button(preset_frame, text="Clear Map", command=self._clear_map, width=12).grid(
            row=3, column=3, padx=15, pady=2, sticky='w')

        # Songs list frame - fills remaining vertical space in left column
        list_frame = ttk.LabelFrame(left_col, text="Songs", padding=5)
        list_frame.grid(row=2, column=0, sticky='nsew')
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)

        columns = ('track', 'artist', 'bpm')
        self.song_tree = ttk.Treeview(list_frame, columns=columns, show='headings')

        self.song_tree.heading('track', text='Track')
        self.song_tree.heading('artist', text='Artist')
        self.song_tree.heading('bpm', text='BPM')

        self.song_tree.column('track', width=260, minwidth=180)
        self.song_tree.column('artist', width=200, minwidth=120)
        self.song_tree.column('bpm', width=50, minwidth=50, stretch=False)

        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.song_tree.yview)
        self.song_tree.configure(yscrollcommand=scrollbar.set)

        self.song_tree.grid(row=0, column=0, sticky='nsew')
        scrollbar.grid(row=0, column=1, sticky='ns')

        self.song_tree.bind('<<TreeviewSelect>>', self._on_song_select)

        # ── Right Column: Mood Map ──
        self.map_frame = ttk.LabelFrame(main_frame, text="Mood Map", padding=5)
        self.map_frame.grid(row=0, column=1, sticky='nsew')

        self.map_placeholder = ttk.Label(self.map_frame, text="Generate a map\nto view visualization",
                                         font=('Arial', 10), justify='center')
        self.map_placeholder.pack(fill='both', expand=True)

        # Initialize backend and populate song list from persisted data
        self.backend = MoodMapBackend()
        self._populate_song_list()

    # ── Backend / Library Processing ──────────────────────────────

    def _populate_song_list(self):
        """Load persisted songs from backend into treeview and self.songs"""
        for item in self.song_tree.get_children():
            self.song_tree.delete(item)

        self.songs = []
        all_songs = self.backend.get_all_songs()
        for vid, meta in all_songs:
            self.songs.append({
                'voyager_id': vid,
                'features': meta.get('features', {}),
                'path': meta['path'],
                'name': meta['name'],
                'track': meta.get('track', ''),
                'artist': meta.get('artist', ''),
                'duration': meta.get('duration', 0),
            })

        self._apply_sort()

        for i, s in enumerate(self.songs):
            bpm = int(s['features'].get('bpm', 0))
            self.song_tree.insert('', 'end', iid=str(i),
                                 values=(s['track'][:40], s['artist'][:30], bpm))

        if self.songs:
            self.status_var.set(f"{len(self.songs)} songs loaded")
        else:
            self.status_var.set("Ready")

    def _process_library(self):
        """Scan library directories and process new files"""
        split_dir = os.path.join(RECORDINGS_DIR, 'Split')
        library_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), 'data', 'Library')
        scan_dirs = [split_dir, library_dir]

        self.process_btn.config(state='disabled', text="Processing...")
        self.status_var.set("Scanning...")
        self._log("Mood Map: Starting library process", "INFO")
        self._spinner_active = True
        self._spinner_index = 0
        self._tick_spinner()
        threading.Thread(target=self._run_process, args=(scan_dirs,), daemon=True).start()

    def _tick_spinner(self):
        """Animate a spinning character on the status text while processing"""
        if not self._spinner_active:
            return
        chars = '-|/\\'
        current = self.status_var.get()
        # Strip any existing spinner char from end
        if current and current[-1] in chars:
            base = current[:-1].rstrip()
        else:
            base = current
        self._spinner_index = (self._spinner_index + 1) % len(chars)
        self.status_var.set(f"{base} {chars[self._spinner_index]}")
        self.parent.after(200, self._tick_spinner)

    def _process_done(self, message):
        """Re-enable Process button and set final status"""
        self._spinner_active = False
        self.process_btn.config(state='normal', text="Process")
        self.status_var.set(message)

    def _run_process(self, scan_dirs):
        """Background thread: sync, analyze, save"""
        try:
            new_files, deleted_count = self.backend.sync_library(scan_dirs)

            if not new_files and deleted_count == 0:
                self.parent.after(0, self._populate_song_list)
                self.parent.after(0, lambda: self._process_done(
                    f"Library up to date ({len(self.backend.song_data)} songs)"))
                return

            if deleted_count > 0:
                self.parent.after(0, lambda c=deleted_count: self.status_var.set(f"Removed {c} deleted"))

            if new_files:
                def progress_cb(done, total):
                    self.parent.after(0, lambda d=done, t=total: self.status_var.set(f"Analyzing {d}/{t}..."))

                self.backend.batch_process(new_files, progress_cb)

            self.backend.save_all()
            self.parent.after(0, self._populate_song_list)
            self.parent.after(0, self._refresh_map_if_visible)
            self.parent.after(0, lambda n=len(new_files), d=deleted_count:
                              self._process_done(f"Done: +{n} new, -{d} removed"))
            self._log(f"Mood Map: Processed {len(new_files)} new, {deleted_count} removed", "INFO")

        except Exception as e:
            self.parent.after(0, lambda: self._process_done("Process error"))
            self._log(f"Mood Map: Process error: {e}", "ERROR")

    def _refresh_map_if_visible(self):
        """Re-generate map if one is currently displayed"""
        if self.canvas is not None and self.songs:
            plot_type = self.plot_type_var.get() if self.plot_type_var else "Polar Plot"
            if plot_type == "Box Plot":
                self._display_box_plot()
            elif plot_type == "Radar Plot":
                self._display_radar_plot()
            elif plot_type == "6D Plot":
                self._display_6d_plot()
            else:
                self._display_map()

    # ── Preset Handling ───────────────────────────────────────────

    def _on_preset_change(self):
        """Handle preset radio button change"""
        if self.preset_var.get() == 'custom':
            self.axis1_combo.config(state='readonly')
            self.axis2_combo.config(state='readonly')
        else:
            self.axis1_combo.config(state='disabled')
            self.axis2_combo.config(state='disabled')

    def _on_custom_axis_change(self, event=None):
        """Ensure custom axes are different"""
        axis1 = self.custom_axis1_var.get()
        axis2 = self.custom_axis2_var.get()
        if axis1 == axis2:
            available = [f for f in FEATURES.keys() if f != axis1]
            if event and event.widget == self.axis1_combo:
                self.custom_axis2_var.set(available[0])
            else:
                self.custom_axis1_var.set(available[0])

    def _on_plot_type_change(self, event=None):
        """Handle plot type combobox change"""
        if not self.songs:
            return
        plot_type = self.plot_type_var.get()
        if plot_type == "6D Plot":
            if not PLOTLY_AVAILABLE:
                messagebox.showwarning("Missing Dependencies",
                    "6D Plot requires: pip install plotly tkinterweb")
                self.plot_type_var.set("Polar Plot")
                return
            self._display_6d_plot()
        elif plot_type == "Box Plot":
            self._display_box_plot()
        elif plot_type == "Radar Plot":
            self._display_radar_plot()
        else:
            # Switch back to polar - will redraw neighbor line in _display_map
            self._display_map()

    def _get_axis_config(self):
        """Get current axis configuration based on preset"""
        preset = self.preset_var.get()
        if preset == 'custom':
            return self.custom_axis1_var.get(), self.custom_axis2_var.get()
        else:
            return PRESETS[preset][0], PRESETS[preset][1]

    # ── Sort ─────────────────────────────────────────────────────

    def _apply_sort(self):
        """Sort self.songs in-place based on current sort_var selection"""
        sort_key = self.sort_var.get() if self.sort_var else "Track"
        feature_map = {
            'BPM': 'bpm', 'Loudness': 'loudness', 'Noisiness': 'noisiness',
            'Brightness': 'brightness', 'Percussion': 'percussion', 'Crispness': 'crispness',
        }
        if sort_key == "Track":
            self.songs.sort(key=lambda s: s['track'].lower())
        elif sort_key == "Artist":
            self.songs.sort(key=lambda s: s['artist'].lower())
        elif sort_key == "Duration":
            self.songs.sort(key=lambda s: s['duration'], reverse=True)
        elif sort_key in feature_map:
            fk = feature_map[sort_key]
            self.songs.sort(key=lambda s: s['features'].get(fk, 0), reverse=True)

    def _on_sort_change(self, event=None):
        """Handle sort combobox change - re-sort and repopulate the song list"""
        if not self.songs:
            return

        # Remember currently playing voyager id
        playing_vid = self._current_voyager_id

        # Clear and repopulate treeview
        for item in self.song_tree.get_children():
            self.song_tree.delete(item)

        self._apply_sort()

        for i, s in enumerate(self.songs):
            bpm = int(s['features'].get('bpm', 0))
            self.song_tree.insert('', 'end', iid=str(i),
                                 values=(s['track'][:40], s['artist'][:30], bpm))

        # Restore selection and current_song_idx to match new sort order
        if playing_vid is not None:
            for i, s in enumerate(self.songs):
                if s['voyager_id'] == playing_vid:
                    self.current_song_idx = i
                    self.song_tree.selection_set(str(i))
                    self.song_tree.see(str(i))
                    break

    # ── Volume ────────────────────────────────────────────────────

    def _on_volume_change(self, value):
        """Handle volume slider change"""
        vol = int(float(value))
        self.volume_label.config(text=f"{vol}%")
        if self.on_volume_change:
            self.on_volume_change(vol)

    def set_volume(self, value):
        """Set volume slider externally"""
        if self.volume_var:
            self.volume_var.set(value)
            self.volume_label.config(text=f"{value}%")

    # ── Map Generation ────────────────────────────────────────────

    def _generate_map(self):
        """Generate the mood map visualization from backend songs"""
        if not self.songs:
            messagebox.showwarning("No Songs", "No songs in library. Click Process first.")
            return

        self.status_var.set("Generating map...")
        self.parent.update_idletasks()

        # Generate based on selected plot type
        plot_type = self.plot_type_var.get() if self.plot_type_var else "Polar Plot"
        if plot_type == "6D Plot":
            if PLOTLY_AVAILABLE:
                self._display_6d_plot()
            else:
                messagebox.showwarning("Missing Dependencies",
                    "6D Plot requires: pip install plotly tkinterweb")
                self.plot_type_var.set("Polar Plot")
                self._display_map()
        elif plot_type == "Box Plot":
            self._display_box_plot()
        elif plot_type == "Radar Plot":
            self._display_radar_plot()
        else:
            self._display_map()

    def _display_map(self):
        """Display the mood map (must run on main thread)"""
        if not self.songs:
            self.status_var.set("No songs available")
            return

        self._clear_map(show_placeholder=False)

        # Get axis configuration
        axis1_name, axis2_name = self._get_axis_config()
        axis1_key = FEATURES[axis1_name]
        axis2_key = FEATURES[axis2_name]

        # Create figure - size to fill available space
        # Force geometry update to get accurate frame size
        self.parent.update_idletasks()
        self.map_frame.update_idletasks()
        self.map_frame.update()
        frame_width = max(self.map_frame.winfo_width() - 20, 400)
        frame_height = max(self.map_frame.winfo_height() - 40, 400)
        dpi = 80
        fig_width = frame_width / dpi
        fig_height = frame_height / dpi
        self.current_fig = plt.figure(figsize=(fig_width, fig_height), facecolor='#2b2b2b', dpi=dpi)
        self.current_fig.subplots_adjust(left=0.08, right=0.92, top=0.92, bottom=0.08)
        self.ax = self.current_fig.add_subplot(111, projection='polar', facecolor='#1a1a1a')

        # Get feature values from backend features dict and normalize for display
        axis1_vals = [s['features'].get(axis1_key, 0) for s in self.songs]
        axis2_vals = [s['features'].get(axis2_key, 0) for s in self.songs]

        # Normalize to 0-1 range for plot positioning
        a1_min, a1_max = min(axis1_vals), max(axis1_vals)
        a2_min, a2_max = min(axis2_vals), max(axis2_vals)

        if a1_max > a1_min:
            self._radii = [(v - a1_min) / (a1_max - a1_min) * 0.8 + 0.15 for v in axis1_vals]
        else:
            self._radii = [0.5] * len(axis1_vals)

        if a2_max > a2_min:
            self._thetas = [(v - a2_min) / (a2_max - a2_min) * 2 * np.pi for v in axis2_vals]
        else:
            self._thetas = [np.pi] * len(axis2_vals)

        # Style the plot
        self.ax.set_rgrids([0.25, 0.5, 0.75, 1.0],
                      labels=['Low', 'Med', 'High', 'Max'],
                      color='#666', fontsize=7)
        self.ax.tick_params(colors='#888', labelsize=7)
        self.ax.spines['polar'].set_color('#444')
        self.ax.spines['polar'].set_linewidth(2.5)
        self.ax.set_title(f"Radius: {axis1_name}  |  Angle: {axis2_name}",
                    color='#aaa', fontsize=9, pad=10)

        # Plot points
        colors = plt.cm.cool(np.array(self._radii))
        scatter = self.ax.scatter(self._thetas, self._radii, c=colors, s=80, edgecolors='white',
                            linewidths=0.5, picker=5, zorder=3, alpha=0.8)

        # Progress Ring (outer wedge) - starts invisible
        self.progress_wedge = Wedge((0.5, 0.5), 0.52, 90, 90, width=0.02,
                                    color='cyan', transform=self.ax.transAxes, zorder=5)
        self.ax.add_patch(self.progress_wedge)
        self.progress_wedge.set_visible(False)

        # Pulse Effect (expanding circle) - starts invisible
        self.pulse_patch = Circle((0, 0), 0.1, color='cyan', fill=False,
                                  linewidth=2, zorder=4, alpha=0)
        self.ax.add_patch(self.pulse_patch)

        # Status text
        self.map_status = self.ax.text(0.5, -0.06, "Click to play",
                                  transform=self.ax.transAxes, color='cyan',
                                  ha='center', fontsize=9, family='monospace')

        # Embed in tkinter
        if self.map_placeholder:
            try:
                self.map_placeholder.pack_forget()
            except:
                pass
        self.canvas = FigureCanvasTkAgg(self.current_fig, master=self.map_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

        self.current_fig.canvas.mpl_connect('pick_event', self._on_map_pick)

        # Restore active song position if a song is playing
        if self.current_song_idx is not None and self.current_song_idx < len(self._thetas):
            self.active_song_pos = (self._thetas[self.current_song_idx], self._radii[self.current_song_idx])
            song = self.songs[self.current_song_idx]
            display = f"{song['artist']} - {song['track']}" if song['artist'] else song['track']
            bpm = int(song['features'].get('bpm', 0))
            self.map_status.set_text(f"{display[:35]} | {bpm} BPM")

        # Draw neighbor line if a song is currently playing (after canvas exists)
        if self._current_voyager_id is not None:
            self._draw_neighbor_line()

        self.canvas.draw()

        # Start animation
        self._animation_running = True
        self.ani = animation.FuncAnimation(self.current_fig, self._animate_ui,
                                           frames=100, interval=50, blit=True)

        self.status_var.set(f"Mapped {len(self.songs)} songs")
        self._log(f"Mood Map: Generated map with {len(self.songs)} songs", "INFO")

    def _display_box_plot(self):
        """Display box plots for all 6 mood dimensions with song overlays"""
        if not self.songs:
            self.status_var.set("No songs available")
            return

        self._clear_map(show_placeholder=False)

        dimensions = ['BPM', 'Loudness', 'Noisiness', 'Brightness', 'Percussion', 'Crispness']
        feature_keys = ['bpm', 'loudness', 'noisiness', 'brightness', 'percussion', 'crispness']
        box_colors = ['#FF6B6B', '#4ECDC4', '#FFE66D', '#A8E6CF', '#FF8B94', '#B8A9C9']

        # Collect data per dimension
        data = []
        for key in feature_keys:
            vals = [s['features'].get(key, 0) for s in self.songs]
            data.append(vals)

        # Create figure - white background
        self.parent.update_idletasks()
        self.map_frame.update_idletasks()
        self.map_frame.update()
        frame_width = max(self.map_frame.winfo_width() - 20, 400)
        frame_height = max(self.map_frame.winfo_height() - 40, 400)
        dpi = 80
        fig_width = frame_width / dpi
        fig_height = frame_height / dpi
        self.current_fig = plt.figure(figsize=(fig_width, fig_height), facecolor='white', dpi=dpi)
        self.current_fig.subplots_adjust(left=0.08, right=0.95, top=0.95, bottom=0.12)
        self.ax = self.current_fig.add_subplot(111, facecolor='white')

        # Normalize all dimensions to 0-1 for comparable display
        normalized_data = []
        self._box_ranges = []
        for vals in data:
            vmin, vmax = min(vals), max(vals)
            self._box_ranges.append((vmin, vmax))
            if vmax > vmin:
                normalized_data.append([(v - vmin) / (vmax - vmin) for v in vals])
            else:
                normalized_data.append([0.5] * len(vals))

        # Draw box plots
        bp = self.ax.boxplot(normalized_data, patch_artist=True, widths=0.5,
                             medianprops=dict(color='black', linewidth=1.5),
                             whiskerprops=dict(color='black', linewidth=1),
                             capprops=dict(color='black', linewidth=1),
                             flierprops=dict(marker='o', markerfacecolor='black',
                                           markeredgecolor='black', markersize=3, alpha=0.5))

        for patch, color in zip(bp['boxes'], box_colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.7)
            patch.set_edgecolor('black')
            patch.set_linewidth(0.8)

        # Add actual value range labels below each box - black with braces
        for i, (dim, (vmin, vmax)) in enumerate(zip(dimensions, self._box_ranges)):
            self.ax.text(i + 1, -0.08, f"{{{vmin:.0f}-{vmax:.0f}}}",
                        ha='center', va='top', fontsize=7, color='black',
                        transform=self.ax.get_xaxis_transform())

        # Style axes - black on white, no plot title
        self.ax.set_xticklabels(dimensions, fontsize=12, color='black')
        self.ax.tick_params(axis='y', colors='black', labelsize=8)
        self.ax.set_ylabel('')
        self.ax.set_xlim(-0.1, 7.0)
        self.ax.set_ylim(-0.18, 1.05)
        self.ax.set_yticklabels([])  # Remove y-axis numeric labels
        self.ax.spines['top'].set_visible(False)
        self.ax.spines['right'].set_visible(False)
        self.ax.spines['bottom'].set_color('black')
        self.ax.spines['left'].set_color('black')

        # Add gridlines - darker
        self.ax.yaxis.grid(True, color='#bbb', linestyle='--', alpha=0.8)
        self.ax.set_axisbelow(True)

        # Reset box plot animation artists
        self._box_playing_scatter = None
        self._box_playing_line = None
        self._box_pulse_rings = []
        self._box_time_bar = None
        self._box_time_text = None
        self._box_overlay_artists = []

        # Playing time bar - horizontal below boxes, shrinks left-to-right
        self._box_time_bar = Rectangle((0.5, -0.12), 6.0, 0.04, facecolor='#00ff00',
                                        edgecolor='black', linewidth=1, zorder=6, alpha=0.8)
        self.ax.add_patch(self._box_time_bar)
        self._box_time_text = self.ax.text(6.5, -0.105, '', ha='left', va='center',
                                            fontsize=9, color='black', fontweight='bold', zorder=7)
        # Hide bar initially if no track playing
        if self.current_song_idx is None or self.current_song_duration <= 0:
            self._box_time_bar.set_visible(False)
            self._box_time_text.set_visible(False)

        # Draw overlays (playing song, next neighbor)
        self._draw_box_plot_overlays()

        # Embed in tkinter
        if self.map_placeholder:
            try:
                self.map_placeholder.pack_forget()
            except:
                pass
        self.canvas = FigureCanvasTkAgg(self.current_fig, master=self.map_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.canvas.draw()

        # Start animation (pulse rings + time bar)
        self._animation_running = True
        self.ani = animation.FuncAnimation(self.current_fig, self._animate_box_plot,
                                           frames=60, interval=50, blit=False)

        self.status_var.set(f"Box Plot: {len(self.songs)} songs")
        self._log(f"Mood Map: Generated box plot with {len(self.songs)} songs", "INFO")

    def _draw_box_plot_overlays(self):
        """Draw playing song and next neighbor overlays on existing box plot"""
        if not hasattr(self, '_box_ranges') or not self._box_ranges:
            return

        feature_keys = ['bpm', 'loudness', 'noisiness', 'brightness', 'percussion', 'crispness']

        # Overlay current playing song values - blue
        if self.current_song_idx is not None and self.current_song_idx < len(self.songs):
            song = self.songs[self.current_song_idx]
            song_vals = []
            for i, key in enumerate(feature_keys):
                raw = song['features'].get(key, 0)
                vmin, vmax = self._box_ranges[i]
                if vmax > vmin:
                    song_vals.append((raw - vmin) / (vmax - vmin))
                else:
                    song_vals.append(0.5)

            x_pos = list(range(1, 7))
            self._box_playing_scatter = self.ax.scatter(
                x_pos, song_vals, c='blue', s=120, zorder=10,
                edgecolors='black', linewidths=1.5, marker='o')
            self._box_overlay_artists.append(self._box_playing_scatter)
            self._box_playing_line, = self.ax.plot(
                x_pos, song_vals, color='blue', linewidth=1.5, alpha=0.6, zorder=9)
            self._box_overlay_artists.append(self._box_playing_line)

            # Pulse rings - blue, one per marker, start invisible
            for x, y in zip(x_pos, song_vals):
                ring = Circle((x, y), 0.15, color='blue', fill=False,
                              linewidth=2, zorder=8, alpha=0)
                self.ax.add_patch(ring)
                self._box_pulse_rings.append(ring)
                self._box_overlay_artists.append(ring)

        # Overlay nearest neighbor values - red
        if self._current_voyager_id is not None:
            next_id, distance = self.backend.get_nearest_info(self._current_voyager_id)
            if next_id is not None:
                for s in self.songs:
                    if s['voyager_id'] == next_id:
                        neighbor_vals = []
                        for i, key in enumerate(feature_keys):
                            raw = s['features'].get(key, 0)
                            vmin, vmax = self._box_ranges[i]
                            if vmax > vmin:
                                neighbor_vals.append((raw - vmin) / (vmax - vmin))
                            else:
                                neighbor_vals.append(0.5)

                        x_pos = list(range(1, 7))
                        ns = self.ax.scatter(x_pos, neighbor_vals, c='red', s=120, zorder=10,
                                            edgecolors='black', linewidths=1.5, marker='o')
                        self._box_overlay_artists.append(ns)
                        nl, = self.ax.plot(x_pos, neighbor_vals, color='red', linewidth=1.5,
                                          alpha=0.6, zorder=9, linestyle='--')
                        self._box_overlay_artists.append(nl)

                        # Next label - top left, red, larger font
                        display = f"{s['artist']} - {s['track']}" if s['artist'] else s['track']
                        nt = self.ax.text(0.01, 1.02, f"Next: {display[:45]}",
                                          transform=self.ax.transAxes, fontsize=11, color='red',
                                          fontweight='bold', va='bottom', ha='left')
                        self._box_overlay_artists.append(nt)
                        break

    def _update_box_plot_overlays(self):
        """Lightweight update: remove old overlays and redraw on existing box plot"""
        # Remove old overlay artists
        for artist in self._box_overlay_artists:
            try:
                artist.remove()
            except Exception:
                pass
        self._box_overlay_artists = []
        self._box_playing_scatter = None
        self._box_playing_line = None
        self._box_pulse_rings = []

        # Redraw overlays
        self._draw_box_plot_overlays()

        # Full redraw to update blit cache
        if self.canvas:
            self.canvas.draw()

    def _animate_box_plot(self, frame):
        """Animation for box plot - pulse rings and playing time bar"""
        artists = list(self._box_pulse_rings)
        if self._box_playing_scatter:
            artists.append(self._box_playing_scatter)
        if self._box_playing_line:
            artists.append(self._box_playing_line)
        if self._box_time_bar:
            artists.append(self._box_time_bar)
        if self._box_time_text:
            artists.append(self._box_time_text)

        if not self._animation_running:
            return artists

        # Pulse effect: rings expand and fade out
        if self._box_pulse_rings:
            scale = (frame % 60) / 60.0
            for ring in self._box_pulse_rings:
                ring.set_radius(0.08 + (scale * 0.25))
                ring.set_alpha(0.7 * (1 - scale))

        # Playing time bar - shrinks left-to-right as track plays
        if self._box_time_bar and self.get_playback_position and self.current_song_duration > 0:
            try:
                position_ms, is_playing = self.get_playback_position()
                if is_playing and position_ms > 0:
                    position_sec = position_ms / 1000.0
                    remaining = max(0, self.current_song_duration - position_sec)
                    fraction = remaining / self.current_song_duration
                    bar_width = 6.0 * fraction
                    self._box_time_bar.set_width(bar_width)
                    self._box_time_bar.set_visible(True)
                    # Show mm:ss remaining at end of bar
                    mins = int(remaining) // 60
                    secs = int(remaining) % 60
                    self._box_time_text.set_text(f"{mins}:{secs:02d}")
                    self._box_time_text.set_position((0.5 + bar_width + 0.1, -0.105))
                    self._box_time_text.set_visible(True)
                else:
                    self._box_time_bar.set_visible(False)
                    self._box_time_text.set_visible(False)
            except Exception:
                self._box_time_bar.set_visible(False)
                self._box_time_text.set_visible(False)
        elif self._box_time_bar:
            self._box_time_bar.set_visible(False)
            if self._box_time_text:
                self._box_time_text.set_visible(False)

        return artists

    # ── Radar Plot ────────────────────────────────────────────────

    def _display_radar_plot(self):
        """Display radar (spider/web) chart for all 6 mood dimensions"""
        if not self.songs:
            self.status_var.set("No songs available")
            return

        self._clear_map(show_placeholder=False)

        dimensions = ['BPM', 'Loudness', 'Noisiness', 'Brightness', 'Percussion', 'Crispness']
        feature_keys = ['bpm', 'loudness', 'noisiness', 'brightness', 'percussion', 'crispness']

        # Compute per-feature min/max for normalization
        self._radar_ranges = []
        for key in feature_keys:
            vals = [s['features'].get(key, 0) for s in self.songs]
            self._radar_ranges.append((min(vals), max(vals)))

        # 6 angles at 60-degree intervals
        self._radar_angles = np.linspace(0, 2 * np.pi, 6, endpoint=False)

        # Create figure - dark background matching polar plot
        self.parent.update_idletasks()
        self.map_frame.update_idletasks()
        self.map_frame.update()
        frame_width = max(self.map_frame.winfo_width() - 20, 400)
        frame_height = max(self.map_frame.winfo_height() - 40, 400)
        dpi = 80
        fig_width = frame_width / dpi
        fig_height = frame_height / dpi
        self.current_fig = plt.figure(figsize=(fig_width, fig_height), facecolor='#2b2b2b', dpi=dpi)
        self.current_fig.subplots_adjust(left=0.05, right=0.95, top=0.92, bottom=0.08)
        self.ax = self.current_fig.add_subplot(111, projection='polar', facecolor='#1a1a1a')

        # Set 6 spoke positions - hide auto labels, place manually with per-label padding
        self.ax.set_xticks(self._radar_angles)
        self.ax.set_xticklabels([''] * 6)
        # Per-label radial padding: Loudness/Noisiness pushed further out,
        # Crispness/Percussion pulled slightly in
        label_pads = {
            'BPM': 1.18, 'Loudness': 1.25, 'Noisiness': 1.25,
            'Brightness': 1.18, 'Percussion': 1.13, 'Crispness': 1.13,
        }
        for angle, dim in zip(self._radar_angles, dimensions):
            self.ax.text(angle, label_pads[dim], dim, fontsize=12, color='#aaa',
                         fontweight='bold', ha='center', va='center')

        # Radial grid at 0.25, 0.5, 0.75, 1.0
        self.ax.set_rgrids([0.25, 0.5, 0.75, 1.0],
                           labels=['', '', '', ''])
        self.ax.yaxis.grid(True, color='#444', linewidth=0.8)
        self.ax.set_ylim(0, 1.05)

        # Tick marks on each spoke at 0.25, 0.5, 0.75, 1.0
        for angle in self._radar_angles:
            for r in [0.25, 0.5, 0.75, 1.0]:
                self.ax.plot([angle - 0.03, angle + 0.03], [r, r],
                             color='#666', linewidth=1.2, zorder=2)

        # Style polar spine (outer rim)
        self.ax.spines['polar'].set_linewidth(2.5)
        self.ax.spines['polar'].set_color('#444')
        self.ax.tick_params(axis='y', colors='#888', labelsize=7)
        self.ax.set_theta_offset(np.pi / 2)  # Start from top
        self.ax.set_theta_direction(-1)  # Clockwise

        # Progress Wedge around rim - starts invisible
        self._radar_progress_wedge = Wedge((0.5, 0.5), 0.52, 90, 90, width=0.02,
                                           color='cyan', transform=self.ax.transAxes,
                                           zorder=5, linewidth=2.5)
        self.ax.add_patch(self._radar_progress_wedge)
        self._radar_progress_wedge.set_visible(False)

        # Reset overlay state
        self._radar_overlay_artists = []
        self._radar_pulse_rings = []

        # Draw overlays (playing song, next neighbor)
        self._draw_radar_overlays()

        # Embed in tkinter
        if self.map_placeholder:
            try:
                self.map_placeholder.pack_forget()
            except:
                pass
        self.canvas = FigureCanvasTkAgg(self.current_fig, master=self.map_frame)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.canvas.draw()

        # Start animation (pulse rings + progress wedge)
        self._animation_running = True
        self.ani = animation.FuncAnimation(self.current_fig, self._animate_radar,
                                           frames=60, interval=50, blit=False)

        self.status_var.set(f"Radar Plot: {len(self.songs)} songs")
        self._log(f"Mood Map: Generated radar plot with {len(self.songs)} songs", "INFO")

    def _draw_radar_overlays(self):
        """Draw playing song and next neighbor overlays on radar plot"""
        if not hasattr(self, '_radar_ranges') or not self._radar_ranges:
            return

        feature_keys = ['bpm', 'loudness', 'noisiness', 'brightness', 'percussion', 'crispness']
        angles = self._radar_angles

        # Playing song - cyan filled polygon
        if self.current_song_idx is not None and self.current_song_idx < len(self.songs):
            song = self.songs[self.current_song_idx]
            norm_vals = []
            for i, key in enumerate(feature_keys):
                raw = song['features'].get(key, 0)
                vmin, vmax = self._radar_ranges[i]
                if vmax > vmin:
                    norm_vals.append((raw - vmin) / (vmax - vmin))
                else:
                    norm_vals.append(0.5)

            # Close the polygon (append first value)
            closed_angles = np.append(angles, angles[0])
            closed_vals = norm_vals + [norm_vals[0]]

            # Filled polygon
            fill = self.ax.fill(closed_angles, closed_vals, alpha=0.3, color='cyan', zorder=4)
            self._radar_overlay_artists.extend(fill)

            # Outline
            line, = self.ax.plot(closed_angles, closed_vals, color='cyan',
                                 linewidth=2, zorder=5)
            self._radar_overlay_artists.append(line)

            # Dots at each spoke
            scatter = self.ax.scatter(angles, norm_vals, c='cyan', s=80,
                                      edgecolors='white', linewidths=1, zorder=6)
            self._radar_overlay_artists.append(scatter)

            # Pulse rings at each dot position
            for a, v in zip(angles, norm_vals):
                ring = Circle((a, v), 0.05, color='cyan', fill=False,
                              linewidth=2, zorder=5, alpha=0)
                self.ax.add_patch(ring)
                self._radar_pulse_rings.append(ring)
                self._radar_overlay_artists.append(ring)

        # Next neighbor - gold dashed polygon
        if self._current_voyager_id is not None:
            next_id, distance = self.backend.get_nearest_info(self._current_voyager_id)
            if next_id is not None:
                for s in self.songs:
                    if s['voyager_id'] == next_id:
                        neighbor_vals = []
                        for i, key in enumerate(feature_keys):
                            raw = s['features'].get(key, 0)
                            vmin, vmax = self._radar_ranges[i]
                            if vmax > vmin:
                                neighbor_vals.append((raw - vmin) / (vmax - vmin))
                            else:
                                neighbor_vals.append(0.5)

                        closed_angles = np.append(angles, angles[0])
                        closed_vals = neighbor_vals + [neighbor_vals[0]]

                        # Filled polygon - gold, lighter
                        fill = self.ax.fill(closed_angles, closed_vals, alpha=0.2,
                                            color='#FFD700', zorder=3)
                        self._radar_overlay_artists.extend(fill)

                        # Dashed outline
                        line, = self.ax.plot(closed_angles, closed_vals, color='#FFD700',
                                             linewidth=2, linestyle='--', zorder=4)
                        self._radar_overlay_artists.append(line)

                        # Gold dots
                        scatter = self.ax.scatter(angles, neighbor_vals, c='#FFD700', s=80,
                                                  edgecolors='white', linewidths=1, zorder=5)
                        self._radar_overlay_artists.append(scatter)

                        # Next label - top center
                        display = f"{s['artist']} - {s['track']}" if s['artist'] else s['track']
                        next_text = f"Next: {display}"
                        # Truncate to fit ~50 chars, centered
                        if len(next_text) > 50:
                            next_text = next_text[:47] + "..."
                        nt = self.ax.text(0.5, 1.02, next_text,
                                          transform=self.ax.transAxes, fontsize=11,
                                          color='#FFD700', fontweight='bold',
                                          va='bottom', ha='center')
                        self._radar_overlay_artists.append(nt)
                        break

    def _update_radar_overlays(self):
        """Lightweight update: remove old overlays and redraw on existing radar plot"""
        for artist in self._radar_overlay_artists:
            try:
                artist.remove()
            except Exception:
                pass
        self._radar_overlay_artists = []
        self._radar_pulse_rings = []

        self._draw_radar_overlays()

        if self.canvas:
            self.canvas.draw()

    def _animate_radar(self, frame):
        """Animation for radar plot - pulse rings and progress wedge"""
        artists = list(self._radar_pulse_rings)
        if hasattr(self, '_radar_progress_wedge') and self._radar_progress_wedge:
            artists.append(self._radar_progress_wedge)

        if not self._animation_running:
            return artists

        # Pulse effect: rings expand and fade out
        if self._radar_pulse_rings:
            scale = (frame % 60) / 60.0
            for ring in self._radar_pulse_rings:
                ring.set_radius(0.05 + (scale * 0.20))
                ring.set_alpha(0.7 * (1 - scale))

        # Progress wedge - shrinks as track plays
        if hasattr(self, '_radar_progress_wedge') and self._radar_progress_wedge:
            if self.get_playback_position and self.current_song_duration > 0:
                try:
                    position_ms, is_playing = self.get_playback_position()
                    if is_playing and position_ms > 0:
                        position_sec = position_ms / 1000.0
                        progress_pct = (position_sec / self.current_song_duration) * 360
                        self._radar_progress_wedge.set_theta1(90)
                        self._radar_progress_wedge.set_theta2(90 - progress_pct)
                        self._radar_progress_wedge.set_visible(True)
                    else:
                        self._radar_progress_wedge.set_visible(False)
                except Exception:
                    self._radar_progress_wedge.set_visible(False)
            else:
                self._radar_progress_wedge.set_visible(False)

        return artists

    def _display_6d_plot(self):
        """Display 6D parallel coordinates plot using Plotly"""
        if not PLOTLY_AVAILABLE or not self.songs:
            return

        self._clear_map(show_placeholder=False)

        # Build dataframe-like structure for Plotly
        # Axis order: BPM first, then others
        dimensions = ['BPM', 'Loudness', 'Noisiness', 'Brightness', 'Percussion', 'Crispness']
        feature_keys = ['bpm', 'loudness', 'noisiness', 'brightness', 'percussion', 'crispness']

        # Get current and neighbor indices for highlighting
        playing_idx = self.current_song_idx
        neighbor_idx = None
        if self._current_voyager_id is not None:
            next_id, _ = self.backend.get_nearest_info(self._current_voyager_id)
            if next_id is not None:
                for i, s in enumerate(self.songs):
                    if s['voyager_id'] == next_id:
                        neighbor_idx = i
                        break

        # Create traces - we need separate traces for different line styles
        # Normal tracks (thin), playing track (thick solid), neighbor track (thick dashed)
        normal_data = {dim: [] for dim in dimensions}
        playing_data = {dim: [] for dim in dimensions}
        neighbor_data = {dim: [] for dim in dimensions}

        for i, song in enumerate(self.songs):
            target = normal_data
            if i == playing_idx:
                target = playing_data
            elif i == neighbor_idx:
                target = neighbor_data

            for dim, key in zip(dimensions, feature_keys):
                target[dim].append(song['features'].get(key, 0))

        # Create the figure with multiple traces
        fig = go.Figure()

        # Dimension configs for parallel coordinates
        dim_configs = []
        for dim, key in zip(dimensions, feature_keys):
            all_vals = [s['features'].get(key, 0) for s in self.songs]
            dim_configs.append(dict(
                label=dim,
                values=all_vals,
                range=[min(all_vals) * 0.9, max(all_vals) * 1.1] if all_vals else [0, 1]
            ))

        # Build line colors - normal=gray, playing=cyan, neighbor=gold
        line_colors = []
        line_widths = []
        for i in range(len(self.songs)):
            if i == playing_idx:
                line_colors.append('rgba(0, 255, 255, 1)')  # Cyan
                line_widths.append(4)
            elif i == neighbor_idx:
                line_colors.append('rgba(255, 215, 0, 1)')  # Gold
                line_widths.append(4)
            else:
                # Color by energy (BPM normalized) using viridis-like scale
                bpm = self.songs[i]['features'].get('bpm', 100)
                norm_bpm = max(0, min(1, (bpm - 60) / 120))  # Normalize 60-180 to 0-1
                # Viridis-ish: purple (low) to yellow (high)
                r = int(norm_bpm * 255)
                g = int(norm_bpm * 200 + 50)
                b = int((1 - norm_bpm) * 200 + 50)
                line_colors.append(f'rgba({r}, {g}, {b}, 0.4)')
                line_widths.append(1)

        # Plotly parcoords doesn't support per-line width, so we use color intensity
        # and add separate traces for highlighted lines
        # For simplicity, we'll use a single parcoords with color array

        # Get BPM values for coloring
        bpm_vals = [s['features'].get('bpm', 100) for s in self.songs]

        fig.add_trace(go.Parcoords(
            line=dict(
                color=bpm_vals,
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title=dict(text='BPM', side='right'))
            ),
            dimensions=[
                dict(label=dim, values=[s['features'].get(key, 0) for s in self.songs])
                for dim, key in zip(dimensions, feature_keys)
            ],
            labelangle=-30,
            labelside='top'
        ))

        # Add highlighted lines as scatter traces (overlay technique)
        # For playing track - thick cyan line
        if playing_idx is not None and playing_idx < len(self.songs):
            playing_song = self.songs[playing_idx]
            playing_vals = [playing_song['features'].get(key, 0) for key in feature_keys]
            # Add annotation for playing track
            fig.add_annotation(
                x=0, y=1.08, xref='paper', yref='paper',
                text=f"▶ Playing: {playing_song.get('track', 'Unknown')[:30]}",
                showarrow=False, font=dict(color='cyan', size=12),
                align='left'
            )

        if neighbor_idx is not None and neighbor_idx < len(self.songs):
            neighbor_song = self.songs[neighbor_idx]
            fig.add_annotation(
                x=0, y=1.04, xref='paper', yref='paper',
                text=f"→ Next: {neighbor_song.get('track', 'Unknown')[:30]}",
                showarrow=False, font=dict(color='gold', size=11),
                align='left'
            )

        fig.update_layout(
            title=dict(
                text='6D Audio Feature Analysis (Drag axes to reorder)',
                font=dict(color='#aaa', size=14)
            ),
            paper_bgcolor='#2b2b2b',
            plot_bgcolor='#1a1a1a',
            font=dict(color='#888'),
            margin=dict(l=80, r=80, t=100, b=40)
        )

        # Convert to HTML and save to temp file
        html_content = fig.to_html(full_html=True, include_plotlyjs='cdn')

        import tempfile
        import webbrowser
        temp_dir = tempfile.gettempdir()
        self._6d_html_path = os.path.join(temp_dir, 'mood_map_6d.html')
        with open(self._6d_html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        # Clear existing content
        if self.map_placeholder:
            try:
                self.map_placeholder.pack_forget()
            except:
                pass

        if self._html_frame is not None:
            self._html_frame.destroy()
            self._html_frame = None

        # Show info panel with "Open in Browser" button (tkinterweb can't handle Plotly JS)
        info_frame = ttk.Frame(self.map_frame)
        info_frame.pack(fill='both', expand=True)
        self._html_frame = info_frame  # Store reference for cleanup

        ttk.Label(info_frame, text="6D Parallel Coordinates Plot",
                  font=('Arial', 14, 'bold')).pack(pady=(50, 10))
        ttk.Label(info_frame, text=f"Data: {len(self.songs)} songs across 6 audio dimensions",
                  font=('Arial', 14)).pack(pady=5)
        ttk.Label(info_frame, text="BPM • Loudness • Noisiness • Brightness • Percussion • Crispness",
                  font=('Arial', 14)).pack(pady=5)

        if self.current_song_idx is not None:
            song = self.songs[self.current_song_idx]
            ttk.Label(info_frame, text=f"Playing: {song.get('track', 'Unknown')}",
                      font=('Arial', 14)).pack(pady=(20, 5))
            next_id, _ = self.backend.get_nearest_info(self._current_voyager_id)
            if next_id:
                for s in self.songs:
                    if s['voyager_id'] == next_id:
                        ttk.Label(info_frame, text=f"Next: {s.get('track', 'Unknown')}",
                                  font=('Arial', 14)).pack(pady=5)
                        break

        def open_in_webview():
            """Open 6D plot in lightweight pywebview window"""
            if WEBVIEW_AVAILABLE:
                # Launch webview in subprocess (must run on main thread of its own process)
                import subprocess
                import sys
                script = f'''
import webview
webview.create_window("6D Audio Analysis", "{self._6d_html_path}", width=1200, height=700)
webview.start()
'''
                subprocess.Popen([sys.executable, '-c', script],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                import webbrowser
                webbrowser.open(f'file://{self._6d_html_path}')

        btn_text = "Open Interactive Plot" if WEBVIEW_AVAILABLE else "Open in Browser"
        ttk.Button(info_frame, text=btn_text, command=open_in_webview).pack(pady=30)

        if not WEBVIEW_AVAILABLE:
            ttk.Label(info_frame, text="(pip install pywebview for faster popup)",
                      font=('Arial', 8), foreground='gray').pack()

        self.status_var.set(f"6D Plot: {len(self.songs)} songs")
        self._log(f"Mood Map: Generated 6D plot with {len(self.songs)} songs", "INFO")

    def _update_6d_highlight(self):
        """Update 6D plot highlighting when song changes"""
        if self.plot_type_var and self.plot_type_var.get() == "6D Plot" and self._html_frame is not None:
            self._display_6d_plot()

    # ── Neighbor Vector Line ──────────────────────────────────────

    def _draw_neighbor_line(self):
        """Draw dashed line from current song to its nearest neighbor on the polar plot"""
        self._remove_neighbor_line()

        # Need active map, canvas, and a playing song
        if self._current_voyager_id is None:
            return
        if self.canvas is None or not self._thetas:
            return

        next_id, distance = self.backend.get_nearest_info(self._current_voyager_id)
        if next_id is None:
            self._log(f"Mood Map: No nearest neighbor for ID {self._current_voyager_id}", "DEBUG")
            return

        # Find indices in self.songs for both current and neighbor
        current_idx = None
        neighbor_idx = None
        for i, s in enumerate(self.songs):
            if s['voyager_id'] == self._current_voyager_id:
                current_idx = i
            if s['voyager_id'] == next_id:
                neighbor_idx = i

        if current_idx is None or neighbor_idx is None:
            self._log(f"Mood Map: Could not find idx for current={self._current_voyager_id} or next={next_id}", "DEBUG")
            return
        if current_idx >= len(self._thetas) or neighbor_idx >= len(self._thetas):
            self._log(f"Mood Map: Index out of range: current={current_idx}, neighbor={neighbor_idx}, thetas={len(self._thetas)}", "DEBUG")
            return

        theta1, r1 = self._thetas[current_idx], self._radii[current_idx]
        theta2, r2 = self._thetas[neighbor_idx], self._radii[neighbor_idx]

        try:
            # Use higher zorder and brighter color to ensure visibility
            line, = self.ax.plot([theta1, theta2], [r1, r2], '--', color='#FFD700',
                                 linewidth=2.5, zorder=10, alpha=0.9)
            self._neighbor_line = line
            self.canvas.draw_idle()
            self._log(f"Mood Map: Drew neighbor line from idx {current_idx} to {neighbor_idx}", "DEBUG")
        except Exception as e:
            self._log(f"Mood Map: Error drawing neighbor line: {e}", "WARNING")

    def _remove_neighbor_line(self):
        """Remove existing neighbor vector line"""
        if self._neighbor_line is not None:
            try:
                self._neighbor_line.remove()
            except Exception:
                pass
            self._neighbor_line = None

    # ── Animation ─────────────────────────────────────────────────

    def _animate_ui(self, frame):
        """Animation function for pulse and progress ring"""
        artists = [self.pulse_patch, self.progress_wedge]

        if not self._animation_running:
            if self._neighbor_line is not None:
                artists.append(self._neighbor_line)
            return artists

        # Update Progress Ring
        if self.get_playback_position and self.current_song_duration > 0:
            try:
                position_ms, is_playing = self.get_playback_position()
                if is_playing and position_ms > 0:
                    position_sec = position_ms / 1000.0
                    progress_pct = (position_sec / self.current_song_duration) * 360
                    # Wedge uses degrees, starting from 90 (top) going clockwise
                    self.progress_wedge.set_theta1(90)
                    self.progress_wedge.set_theta2(90 - progress_pct)
                    self.progress_wedge.set_visible(True)
                else:
                    self.progress_wedge.set_visible(False)
            except Exception:
                self.progress_wedge.set_visible(False)
        else:
            self.progress_wedge.set_visible(False)

        # Update Pulse Effect
        if self.active_song_pos is not None:
            theta, radius = self.active_song_pos
            scale = (frame % 50) / 50.0
            self.pulse_patch.center = (theta, radius)
            self.pulse_patch.set_radius(0.05 + (scale * 0.2))
            self.pulse_patch.set_alpha(0.8 * (1 - scale))
        else:
            self.pulse_patch.set_alpha(0)

        # Include neighbor line in animated artists so it persists
        if self._neighbor_line is not None:
            artists.append(self._neighbor_line)

        return artists

    # ── Song Selection / Playback ─────────────────────────────────

    def _on_map_pick(self, event):
        """Handle click on map point"""
        if self._playing_lock:
            return
        if event.ind is None or len(event.ind) == 0:
            return

        idx = event.ind[0]
        if idx < len(self.songs):
            song = self.songs[idx]
            self._play_song_at_index(idx, song)

    def _on_song_select(self, event):
        """Handle song selection from list"""
        if self._playing_lock:
            return
        selection = self.song_tree.selection()
        if selection and self.songs:
            idx = int(selection[0])
            if idx < len(self.songs):
                song = self.songs[idx]
                self._play_song_at_index(idx, song)

    def _release_play_lock(self):
        """Release the play lock after debounce period"""
        self._playing_lock = False

    def _play_song_at_index(self, idx, song):
        """Play song at given index, update UI state, draw vector line"""
        # Skip if same song already playing (check before lock to allow re-click)
        if self._current_voyager_id == song['voyager_id'] and self.current_song_idx == idx:
            return
        if self._playing_lock:
            return
        self._playing_lock = True

        # Set current song info first
        self.current_song_duration = song['duration']
        self.current_song_idx = idx
        self._current_voyager_id = song['voyager_id']

        display = f"{song['artist']} - {song['track']}" if song['artist'] else song['track']
        bpm = int(song['features'].get('bpm', 0))

        # Set active position for pulse effect
        if idx < len(self._thetas) and idx < len(self._radii):
            self.active_song_pos = (self._thetas[idx], self._radii[idx])
            if hasattr(self, 'map_status'):
                self.map_status.set_text(f"{display[:35]} | {bpm} BPM")

        # Update visualization based on plot type
        plot_type = self.plot_type_var.get() if self.plot_type_var else "Polar Plot"
        if plot_type == "6D Plot":
            self._update_6d_highlight()
        elif plot_type == "Box Plot":
            self._update_box_plot_overlays()
        elif plot_type == "Radar Plot":
            self._update_radar_overlays()
        else:
            self._draw_neighbor_line()
            if self.canvas:
                self.canvas.draw_idle()

        # Highlight in treeview - unbind to prevent re-entrant _on_song_select
        self.song_tree.unbind('<<TreeviewSelect>>')
        try:
            self.song_tree.selection_set(str(idx))
            self.song_tree.see(str(idx))
        except Exception:
            pass
        self.song_tree.bind('<<TreeviewSelect>>', self._on_song_select)

        # Play the file
        if self.on_play_file:
            self.on_play_file(song['path'])

        # Start auto-next check loop
        self._start_check_loop()

        self._log(f"Mood Map: Playing {song['name']}", "INFO")

        # Release lock after 500ms to block any deferred re-entry
        self.parent.after(500, self._release_play_lock)

    def _play_by_voyager_id(self, voyager_id, from_auto_next=False):
        """Find song by Voyager ID and play it"""
        for i, s in enumerate(self.songs):
            if s['voyager_id'] == voyager_id:
                # For auto-next, force clear the lock to allow playback
                if from_auto_next:
                    self._playing_lock = False
                    self._current_voyager_id = None  # Clear to bypass duplicate check
                self._play_song_at_index(i, s)
                return
        self._log(f"Mood Map: Voyager ID {voyager_id} not found in song list", "WARNING")

    # ── Auto-Next VLC Polling ─────────────────────────────────────

    def _on_auto_next_toggle(self):
        """Handle auto-next checkbox toggle"""
        if self.auto_next_var.get() and self._current_voyager_id is not None:
            self._start_check_loop()
        elif not self.auto_next_var.get():
            self._stop_check_loop()

    def _start_check_loop(self):
        """Begin polling VLC state every 1000ms"""
        self._stop_check_loop()
        if self.auto_next_var and self.auto_next_var.get():
            self._check_loop_id = self.parent.after(1000, self._check_vlc_state)

    def _stop_check_loop(self):
        """Cancel auto-next polling"""
        if self._check_loop_id is not None:
            try:
                self.parent.after_cancel(self._check_loop_id)
            except Exception:
                pass
            self._check_loop_id = None

    def _check_vlc_state(self):
        """Check if VLC has ended playing; if auto-next is on, play nearest neighbor"""
        self._check_loop_id = None

        if not self.auto_next_var or not self.auto_next_var.get():
            return
        if self._current_voyager_id is None:
            return

        try:
            if self.get_player_state:
                state = self.get_player_state()
                # VLC State.Ended == 6, handle various return types
                state_val = None
                if state is not None:
                    if isinstance(state, bytes):
                        # Binary format: first byte is the state value
                        state_val = state[0] if len(state) > 0 else None
                    elif isinstance(state, int):
                        state_val = state
                    elif hasattr(state, 'value'):
                        # VLC State enum
                        state_val = state.value
                    else:
                        # Try int conversion
                        state_val = int(state)

                if state_val == 6:  # State.Ended
                    # Use get_nearest_info (same as line drawing) for consistency
                    next_id, _ = self.backend.get_nearest_info(self._current_voyager_id)
                    if next_id is not None:
                        self._log(f"Mood Map: Auto-next -> Voyager ID {next_id}", "INFO")
                        self._play_by_voyager_id(next_id, from_auto_next=True)
                        return
                    else:
                        self._log("Mood Map: No nearest neighbor found", "INFO")
                        return
        except Exception as e:
            self._log(f"Mood Map: Check VLC state error: {e}", "WARNING")

        # Continue polling
        self._check_loop_id = self.parent.after(1000, self._check_vlc_state)

    # ── Playback Controls ─────────────────────────────────────────

    def _stop_playback(self):
        """Stop current playback"""
        self.active_song_pos = None
        self.current_song_duration = 0
        self.current_song_idx = None
        self._current_voyager_id = None
        self._stop_check_loop()
        self._remove_neighbor_line()

        # Clear box plot overlays (pulse, scatter, lines, next text)
        for artist in self._box_overlay_artists:
            try:
                artist.remove()
            except Exception:
                pass
        self._box_overlay_artists = []
        self._box_playing_scatter = None
        self._box_playing_line = None
        self._box_pulse_rings = []
        # Hide time bar
        if self._box_time_bar:
            self._box_time_bar.set_visible(False)
        if self._box_time_text:
            self._box_time_text.set_visible(False)

        # Clear radar plot overlays
        for artist in self._radar_overlay_artists:
            try:
                artist.remove()
            except Exception:
                pass
        self._radar_overlay_artists = []
        self._radar_pulse_rings = []

        # Full redraw to update blit cache
        if self.canvas:
            self.canvas.draw()
        if self.on_stop:
            self.on_stop()
        self._log("Mood Map: Stopped playback", "INFO")

    # ── Map Cleanup ───────────────────────────────────────────────

    def _clear_map(self, show_placeholder=True, reset_playback=False):
        """Clear the current map"""
        self._animation_running = False
        if reset_playback:
            self.active_song_pos = None
            self.current_song_duration = 0
            self._stop_check_loop()
        self._remove_neighbor_line()

        if self.ani:
            self.ani.event_source.stop()
            self.ani = None

        if self.canvas:
            self.canvas.get_tk_widget().destroy()
            self.canvas = None
        if self.current_fig:
            plt.close(self.current_fig)
            self.current_fig = None

        # Clear HtmlFrame for 6D plot
        if self._html_frame is not None:
            self._html_frame.destroy()
            self._html_frame = None

        self._radii = []
        self._thetas = []

        # Clear box plot animation state
        self._box_playing_scatter = None
        self._box_playing_line = None
        self._box_pulse_rings = []
        self._box_time_bar = None
        self._box_time_text = None
        self._box_overlay_artists = []

        # Clear radar plot animation state
        self._radar_overlay_artists = []
        self._radar_pulse_rings = []

        # Hide existing placeholder if present
        if self.map_placeholder:
            try:
                self.map_placeholder.pack_forget()
            except:
                pass

        if show_placeholder:
            self.map_placeholder = ttk.Label(self.map_frame, text="Generate a map\nto view visualization",
                                             font=('Arial', 10), justify='center')
            self.map_placeholder.pack(fill='both', expand=True)

    def stop(self):
        """Stop animation on shutdown"""
        self._animation_running = False
        self._stop_check_loop()
        if self.ani:
            try:
                self.ani.event_source.stop()
            except Exception:
                pass
            self.ani = None
        if self.current_fig:
            try:
                plt.close(self.current_fig)
            except Exception:
                pass
            self.current_fig = None
        # Close all matplotlib figures
        try:
            plt.close('all')
        except Exception:
            pass
