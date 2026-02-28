"""
Symon's Internet Radio Player v4.0.0 - Library UI
Recording library interface with playback controls and file operations
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable, List, Dict
from .ui_base import BaseUIComponent


class LibraryUI(BaseUIComponent):
    """Recording library interface with full playback and management features"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_play = None
        self.on_stop = None
        self.on_delete = None
        self.on_refresh = None
        self.on_rename = None
        self.on_show_in_folder = None
        self.on_open_folder = None
        self.on_sort_filter_changed = None
        self.on_clean_small = None
        self.on_enrich_metadata = None
        self.on_save_trimmed = None
        self.on_volume_change = None
        self.on_test_track_display = None

        # Playback state
        self.is_playing = False

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the library UI"""
        # Title
        title_label = ttk.Label(self.parent, text="Recording Library",
                               font=('Arial', 14, 'bold'))
        title_label.pack(pady=(10, 5))

        # Controls frame - Filter, Sort, Refresh
        controls_frame = ttk.Frame(self.parent)
        controls_frame.pack(fill='x', padx=10, pady=5)

        # Filter
        ttk.Label(controls_frame, text="Filter:").pack(side='left', padx=5)
        self.filter_var = tk.StringVar(value="all")
        filter_combo = ttk.Combobox(controls_frame, textvariable=self.filter_var,
                                    values=["all", "today", "this week", "this month"],
                                    state='readonly', width=12)
        filter_combo.pack(side='left', padx=5)
        filter_combo.bind('<<ComboboxSelected>>', lambda e: self._on_sort_filter_changed())

        # Sort
        ttk.Label(controls_frame, text="Sort:").pack(side='left', padx=(20, 5))
        self.sort_var = tk.StringVar(value="Newest First")
        sort_combo = ttk.Combobox(controls_frame, textvariable=self.sort_var,
                                  values=["Newest First", "Oldest First", "Filename", "Track", "Artist", "Album", "Time", "Size", "Station"],
                                  state='readonly', width=12)
        sort_combo.pack(side='left', padx=5)
        sort_combo.bind('<<ComboboxSelected>>', lambda e: self._on_sort_filter_changed())

        # Refresh button
        ttk.Button(controls_frame, text="Refresh", command=self._on_refresh,
                  width=10).pack(side='left', padx=(20, 5))

        # Open folder button
        ttk.Button(controls_frame, text="Open Folder",
                  command=self._on_open_folder,
                  width=12).pack(side='left', padx=5)

        # Show filename column checkbox
        self.show_filename_var = tk.BooleanVar(value=False)
        self.filename_checkbox = ttk.Checkbutton(controls_frame, text="Show Filename",
                                                  variable=self.show_filename_var,
                                                  command=self._toggle_filename_column)
        self.filename_checkbox.pack(side='left', padx=(20, 5))

        # Stats label
        self.stats_label = ttk.Label(controls_frame, text="0 recordings", foreground="gray")
        self.stats_label.pack(side='right', padx=10)

        # List frame with scrollbars
        list_frame = ttk.Frame(self.parent)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # Vertical scrollbar
        v_scrollbar = ttk.Scrollbar(list_frame, orient='vertical')
        v_scrollbar.pack(side='right', fill='y')

        # Horizontal scrollbar
        h_scrollbar = ttk.Scrollbar(list_frame, orient='horizontal')
        h_scrollbar.pack(side='bottom', fill='x')

        # Treeview for recordings - added filename column
        columns = ('filename', 'track', 'artist', 'album', 'time', 'size', 'station')
        self.tree = ttk.Treeview(list_frame, columns=columns, show='headings',
                                height=15,
                                yscrollcommand=v_scrollbar.set,
                                xscrollcommand=h_scrollbar.set)
        v_scrollbar.config(command=self.tree.yview)
        h_scrollbar.config(command=self.tree.xview)
        self.tree.pack(fill='both', expand=True)

        # Force row colors to ensure visibility
        self.tree.tag_configure('oddrow', background='#e8e8e8', foreground='black')
        self.tree.tag_configure('evenrow', background='white', foreground='black')

        # Column headings
        self.tree.heading('filename', text='Filename')
        self.tree.heading('track', text='Track')
        self.tree.heading('artist', text='Artist')
        self.tree.heading('album', text='Album')
        self.tree.heading('time', text='Time')
        self.tree.heading('size', text='Size')
        self.tree.heading('station', text='Station')

        # Column widths - filename hidden by default (width=0)
        self.tree.column('filename', width=0, minwidth=0, stretch=False)
        self.tree.column('track', width=300, minwidth=100)
        self.tree.column('artist', width=150, minwidth=80)
        self.tree.column('album', width=120, minwidth=80)
        self.tree.column('time', width=60, minwidth=60, stretch=False)
        self.tree.column('size', width=70, minwidth=70, stretch=False)
        self.tree.column('station', width=150, minwidth=80)

        # Double-click to play
        self.tree.bind('<Double-1>', lambda e: self._on_play())

        self.register_widget('tree', self.tree)

        # Playback controls
        playback_frame = ttk.LabelFrame(self.parent, text="Playback Controls", padding=10)
        playback_frame.pack(fill='x', padx=10, pady=5)

        controls_row = ttk.Frame(playback_frame)
        controls_row.pack(fill='x')

        self.play_btn = ttk.Button(controls_row, text="Play Selected",
                                   command=self._on_play, width=14)
        self.play_btn.pack(side='left', padx=5)

        self.stop_btn = ttk.Button(controls_row, text="Stop",
                                   command=self._on_stop, width=10, state='disabled')
        self.stop_btn.pack(side='left', padx=5)

        # Volume
        ttk.Label(controls_row, text="Volume:").pack(side='left', padx=(20, 5))
        self.volume_scale = ttk.Scale(controls_row, from_=0, to=100, orient='horizontal',
                                     length=120)
        self.volume_scale.pack(side='left', padx=5)

        self.volume_label = ttk.Label(controls_row, text="50%", width=5)
        self.volume_label.pack(side='left', padx=5)

        # Set volume and callback after label is created
        self.volume_scale.config(command=self._on_volume_changed)
        self.volume_scale.set(50)

        # Trim controls
        ttk.Label(controls_row, text="Trim:", font=('Arial', 9, 'bold')).pack(side='left', padx=(20, 5))

        ttk.Label(controls_row, text="Start:").pack(side='left', padx=(5, 2))
        self.trim_start_var = tk.StringVar(value="0")
        ttk.Spinbox(controls_row, from_=0, to=60, increment=1,
                   textvariable=self.trim_start_var, width=4).pack(side='left', padx=2)
        ttk.Label(controls_row, text="s").pack(side='left')

        # Position display
        self.position_label = ttk.Label(controls_row, text="--:-- / --:--",
                                       font=('Arial', 9), width=12)
        self.position_label.pack(side='left', padx=(10, 10))

        ttk.Label(controls_row, text="End:").pack(side='left', padx=(5, 2))
        self.trim_end_var = tk.StringVar(value="0")
        ttk.Spinbox(controls_row, from_=0, to=60, increment=1,
                   textvariable=self.trim_end_var, width=4).pack(side='left', padx=2)
        ttk.Label(controls_row, text="s").pack(side='left')

        # Reverse position display (time from end)
        self.reverse_position_label = ttk.Label(controls_row, text="-:--",
                                                font=('Arial', 9), width=6)
        self.reverse_position_label.pack(side='left', padx=(10, 5))

        # Now playing label
        self.playing_label = ttk.Label(playback_frame, text="No recording playing",
                                      foreground="gray", font=('Arial', 9, 'italic'))
        self.playing_label.pack(anchor='w', pady=(5, 0))

        # File operations
        ops_frame = ttk.LabelFrame(self.parent, text="File Operations", padding=10)
        ops_frame.pack(fill='x', padx=10, pady=5)

        ttk.Button(ops_frame, text="Delete Selected", command=self._on_delete,
                  width=14).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Rename", command=self._on_rename,
                  width=10).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Show in Folder",
                  command=self._on_show_in_folder,
                  width=12).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Clean Small Files",
                  command=self._on_clean_small,
                  width=14).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Enrich Metadata",
                  command=self._on_enrich_metadata,
                  width=14).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Save Trimmed Track",
                  command=self._on_save_trimmed,
                  width=18).pack(side='left', padx=5)

        ttk.Button(ops_frame, text="Test Track Display",
                  command=self._on_test_track_display,
                  width=16).pack(side='left', padx=5)

        # Enrich status label
        self.enrich_status = ttk.Label(ops_frame, text="", foreground="gray",
                                       font=('Arial', 9))
        self.enrich_status.pack(side='left', padx=10)

    # Event handlers
    def _on_play(self):
        """Handle play button click"""
        sel = self.get_selected()
        if sel and self.on_play:
            self.on_play(sel)

    def _on_stop(self):
        """Handle stop button click"""
        if self.on_stop:
            self.on_stop()

    def _on_delete(self):
        """Handle delete button click"""
        sel = self.get_selected()
        if sel and self.on_delete:
            if self.ask_yes_no("Delete Recording", f"Delete '{sel['filename']}'?\n\nThis cannot be undone."):
                self.on_delete(sel)

    def _on_refresh(self):
        """Handle refresh"""
        if self.on_refresh:
            self.on_refresh()

    def _on_sort_filter_changed(self):
        """Handle sort/filter change (no rescan)"""
        if self.on_sort_filter_changed:
            self.on_sort_filter_changed()
        elif self.on_refresh:
            self.on_refresh()  # Fallback if callback not set

    def _on_rename(self):
        """Handle rename button click"""
        sel = self.get_selected()
        if sel and self.on_rename:
            self.on_rename(sel)

    def _on_show_in_folder(self):
        """Handle show in folder button click"""
        sel = self.get_selected()
        if sel and self.on_show_in_folder:
            self.on_show_in_folder(sel)

    def _on_open_folder(self):
        """Handle open folder button click"""
        if self.on_open_folder:
            self.on_open_folder()

    def _on_clean_small(self):
        """Handle clean small files button click"""
        if self.on_clean_small:
            self.on_clean_small()

    def _on_enrich_metadata(self):
        """Handle enrich metadata button click"""
        if self.on_enrich_metadata:
            self.on_enrich_metadata()

    def _on_save_trimmed(self):
        """Handle save trimmed track button click"""
        if self.on_save_trimmed:
            self.on_save_trimmed()

    def _on_test_track_display(self):
        """Handle test track display button click"""
        sel = self.get_selected()
        if sel and self.on_test_track_display:
            self.on_test_track_display(sel)

    def _on_volume_changed(self, value):
        """Handle volume change"""
        volume = int(float(value))
        self.volume_label.config(text=f"{volume}%")
        if self.on_volume_change:
            self.on_volume_change(volume)

    def _toggle_filename_column(self):
        """Toggle filename column visibility"""
        if self.show_filename_var.get():
            # Show filename column
            self.tree.column('filename', width=300, minwidth=150)
        else:
            # Hide filename column
            self.tree.column('filename', width=0, minwidth=0)

    # Public methods
    def update_recordings(self, recordings: List[Dict]):
        """Update the recordings list"""

        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Initialize filepath map
        self._filepath_map = {}

        # Insert new items
        for i, rec in enumerate(recordings):
            row_tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            try:
                filename = rec.get('filename', 'Unknown')
                filepath = rec.get('filepath', '')

                # Split tracks (in /Split/ folder) show ID3 track name
                # Regular recordings show filename
                if '/Split/' in filepath:
                    # Use ID3 track name for split tracks
                    track = rec.get('track', filename.replace('.mp3', ''))
                else:
                    # Use filename for regular recordings
                    track = filename.replace('.mp3', '') if filename else 'Unknown'

                artist = rec.get('artist', '')
                album = rec.get('album', '')
                time_val = rec.get('time', '')
                size = rec.get('size', '')
                station = rec.get('station', '')

                item_id = self.tree.insert('', 'end',
                               values=(filename, track, artist, album, time_val, size, station),
                               tags=(row_tag,))
                self._filepath_map[item_id] = filepath
            except Exception as e:
                print(f"Library insert error: {e}")

        # Update stats and scroll to top
        count = len(self.tree.get_children())
        self.stats_label.config(text=f"{len(recordings)} recordings")
        if count > 0:
            self.tree.yview_moveto(0)

    def get_selected(self) -> Optional[Dict]:
        """Get selected recording info"""
        sel = self.tree.selection()
        if not sel:
            return None

        item = sel[0]
        values = self.tree.item(item, 'values')

        # Get filepath from map
        filepath = ''
        if hasattr(self, '_filepath_map'):
            filepath = self._filepath_map.get(item, '')

        # Column order: filename, track, artist, album, time, size, station
        return {
            'filename': values[0] if values else '',
            'track': values[1] if len(values) > 1 else '',
            'artist': values[2] if len(values) > 2 else '',
            'album': values[3] if len(values) > 3 else '',
            'time': values[4] if len(values) > 4 else '',
            'size': values[5] if len(values) > 5 else '',
            'station': values[6] if len(values) > 6 else '',
            'filepath': filepath
        }

    def get_filter(self) -> str:
        """Get current filter value"""
        return self.filter_var.get()

    def get_sort(self) -> str:
        """Get current sort value"""
        return self.sort_var.get()

    def get_trim_settings(self) -> tuple:
        """Get trim start and end values"""
        try:
            start = int(self.trim_start_var.get())
            end = int(self.trim_end_var.get())
        except ValueError:
            start, end = 0, 0
        return start, end

    def set_playing_state(self, is_playing: bool, track_name: str = ""):
        """Update playback state display"""
        self.is_playing = is_playing
        if is_playing:
            self.play_btn.config(text="Pause")
            self.stop_btn.config(state='normal')
            self.playing_label.config(text=f"Playing: {track_name}", foreground="green")
        else:
            self.play_btn.config(text="Play Selected")
            self.stop_btn.config(state='disabled')
            self.playing_label.config(text="No recording playing", foreground="gray")

    def update_position(self, current: str, total: str, remaining: str = "-:--"):
        """Update position display including reverse timer"""
        self.position_label.config(text=f"{current} / {total}")
        self.reverse_position_label.config(text=f"-{remaining}")

    def get_volume(self) -> int:
        """Get current volume"""
        return int(self.volume_scale.get())

    def set_enrich_status(self, text: str, color: str = "gray"):
        """Update enrich metadata status label"""
        self.enrich_status.config(text=text, foreground=color)
