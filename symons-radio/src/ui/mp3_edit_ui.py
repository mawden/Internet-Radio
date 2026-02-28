"""
Symon's Internet Radio Player v4.0.0 - MP3 Tag Editor UI
Edit ID3 metadata tags for tracks in library and split recordings
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
from typing import Optional, Callable
from .ui_base import BaseUIComponent
from core.audio_processor import AudioProcessor
from core.constants import RECORDINGS_DIR, LIBRARY_DIR
from core.utils import sanitize_filename


class MP3EditUI(BaseUIComponent):
    """MP3 tag editor interface"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_update_albums: Optional[Callable] = None
        self.on_rename_file: Optional[Callable] = None

        # State
        self.all_tracks = []  # List of dicts with file path + metadata
        self.selected_path = None  # Path of track being edited
        self.audio_processor = AudioProcessor(logger=logger)

        # Sort state
        self.sort_column = 'filename'
        self.sort_reverse = False

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the MP3 tag editor UI"""
        # Title row
        title_frame = ttk.Frame(self.parent)
        title_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(title_frame, text="MP3 Tag Editor", font=('Arial', 12, 'bold')).pack(side='left')
        ttk.Label(title_frame,
                  text=" - Edit ID3 metadata tags for tracks in your library and split recordings.",
                  font=('Arial', 9)).pack(side='left', padx=10)

        # Controls row
        controls_frame = ttk.Frame(self.parent)
        controls_frame.pack(fill='x', padx=10, pady=5)

        ttk.Label(controls_frame, text="Sort:").pack(side='left', padx=(0, 5))
        self.sort_var = tk.StringVar(value='Filename')
        sort_options = ['Filename', 'Track', 'Artist', 'Album', 'Genre', 'Duration', 'Size', 'Station']
        self.sort_combo = ttk.Combobox(controls_frame, textvariable=self.sort_var,
                                       values=sort_options, width=10, state='readonly')
        self.sort_combo.pack(side='left', padx=2)
        self.sort_combo.bind('<<ComboboxSelected>>', self._on_sort_change)

        ttk.Separator(controls_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        ttk.Button(controls_frame, text="Edit", command=self._on_edit, width=6).pack(side='left', padx=2)
        ttk.Button(controls_frame, text="Swap Artist/Track", command=self._on_swap, width=16).pack(side='left', padx=2)
        ttk.Button(controls_frame, text="Save", command=self._on_save, width=6).pack(side='left', padx=2)
        ttk.Button(controls_frame, text="Change Filename", command=self._on_change_filename, width=16).pack(side='left', padx=2)

        ttk.Separator(controls_frame, orient='vertical').pack(side='left', fill='y', padx=8)

        ttk.Button(controls_frame, text="Update Albums", command=self._on_update_albums, width=14).pack(side='left', padx=2)

        # Counter (right-aligned)
        self.counter_var = tk.StringVar(value="Total tracks: 0")
        ttk.Label(controls_frame, textvariable=self.counter_var, font=('Arial', 9)).pack(side='right', padx=5)

        # Edit row - entry fields for editing tags
        edit_frame = ttk.LabelFrame(self.parent, text="Edit Tags", padding=5)
        edit_frame.pack(fill='x', padx=10, pady=(0, 5))

        # Create labeled entries in a grid
        fields = [('Track', 'track_entry'), ('Artist', 'artist_entry'),
                  ('Album', 'album_entry'), ('Genre', 'genre_entry'),
                  ('Station', 'station_entry')]

        for i, (label, attr) in enumerate(fields):
            ttk.Label(edit_frame, text=f"{label}:").grid(row=0, column=i * 2, padx=(10 if i > 0 else 0, 2), sticky='e')
            entry = ttk.Entry(edit_frame, width=20)
            entry.grid(row=0, column=i * 2 + 1, padx=(0, 5), sticky='ew')
            setattr(self, attr, entry)

        # Make entry columns expandable
        for i in range(5):
            edit_frame.columnconfigure(i * 2 + 1, weight=1)

        # Treeview frame
        tree_frame = ttk.Frame(self.parent)
        tree_frame.pack(fill='both', expand=True, padx=10, pady=(0, 5))

        columns = ('filename', 'track', 'artist', 'album', 'genre', 'duration', 'size', 'station')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings')

        self.tree.heading('filename', text='Filename')
        self.tree.heading('track', text='Track')
        self.tree.heading('artist', text='Artist')
        self.tree.heading('album', text='Album')
        self.tree.heading('genre', text='Genre')
        self.tree.heading('duration', text='Duration')
        self.tree.heading('size', text='Size')
        self.tree.heading('station', text='Station')

        self.tree.column('filename', width=200, minwidth=120)
        self.tree.column('track', width=180, minwidth=100)
        self.tree.column('artist', width=150, minwidth=80)
        self.tree.column('album', width=150, minwidth=80)
        self.tree.column('genre', width=100, minwidth=60)
        self.tree.column('duration', width=70, minwidth=50, stretch=False)
        self.tree.column('size', width=70, minwidth=50, stretch=False)
        self.tree.column('station', width=120, minwidth=80)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Alternating row colors
        self.tree.tag_configure('oddrow', background='#e8e8e8', foreground='black')
        self.tree.tag_configure('evenrow', background='white', foreground='black')

        # Double-click to edit
        self.tree.bind('<Double-1>', lambda e: self._on_edit())

        # Scan and populate on build
        self._scan_tracks()

    # ── Track Scanning ────────────────────────────────────────────

    def _scan_tracks(self):
        """Scan Library and Split directories for MP3 files and read their tags"""
        self.all_tracks = []

        # Build list of directories to scan (Library + Split, not raw recordings)
        scan_dirs = []
        split_dir = os.path.join(RECORDINGS_DIR, 'Split')
        if os.path.exists(split_dir):
            scan_dirs.append(split_dir)
        if os.path.exists(LIBRARY_DIR):
            scan_dirs.append(LIBRARY_DIR)

        if not scan_dirs:
            self._log("MP3 Edit: No Library or Split directories found", "WARNING")
            self._populate_list()
            return

        # Scan in background thread
        self.counter_var.set("Scanning...")

        def scan_thread():
            tracks = []
            for scan_dir in scan_dirs:
                for root, dirs, files in os.walk(scan_dir):
                    for filename in files:
                        if not filename.lower().endswith('.mp3'):
                            continue

                        filepath = os.path.join(root, filename)

                        # Read tags (default to empty if unreadable)
                        try:
                            tags = self.audio_processor.read_id3_tags(filepath)
                        except Exception:
                            tags = {}

                        # Read duration (default to 0 if unreadable)
                        try:
                            duration = self.audio_processor.get_audio_duration(filepath)
                        except Exception:
                            duration = 0

                        # Format duration as MM:SS
                        mins = int(duration // 60)
                        secs = int(duration % 60)
                        duration_str = f"{mins}:{secs:02d}"

                        # Get file size
                        try:
                            size_bytes = os.path.getsize(filepath)
                        except Exception:
                            size_bytes = 0

                        # Format size
                        if size_bytes >= 1_000_000:
                            size_str = f"{size_bytes / 1_000_000:.1f}MB"
                        else:
                            size_str = f"{size_bytes / 1_000:.0f}KB"

                        tracks.append({
                            'path': filepath,
                            'filename': filename,
                            'track': tags.get('title', ''),
                            'artist': tags.get('artist', ''),
                            'album': tags.get('album', ''),
                            'genre': tags.get('genre', ''),
                            'station': tags.get('station', ''),
                            'duration': duration_str,
                            'duration_secs': duration,
                            'size': size_str,
                            'size_bytes': size_bytes,
                        })

            self.parent.after(0, lambda: self._scan_done(tracks))

        threading.Thread(target=scan_thread, daemon=True).start()

    def _scan_done(self, tracks):
        """Handle scan completion on main thread"""
        self.all_tracks = tracks
        self._sort_tracks()
        self._populate_list()
        self._log(f"MP3 Edit: Found {len(self.all_tracks)} tracks", "INFO")

    # ── List Population ───────────────────────────────────────────

    def _populate_list(self):
        """Fill treeview from self.all_tracks"""
        self.tree.delete(*self.tree.get_children())

        for i, track in enumerate(self.all_tracks):
            row_tag = 'evenrow' if i % 2 == 0 else 'oddrow'
            self.tree.insert('', 'end', iid=str(i),
                             values=(track['filename'],
                                     track['track'] or '-',
                                     track['artist'] or '-',
                                     track['album'] or '-',
                                     track['genre'] or '-',
                                     track['duration'],
                                     track['size'],
                                     track['station'] or '-'),
                             tags=(row_tag,))

        self.counter_var.set(f"Total tracks: {len(self.all_tracks)}")

    # ── Sorting ───────────────────────────────────────────────────

    def _on_sort_change(self, event=None):
        """Handle sort dropdown change"""
        sort_name = self.sort_var.get().lower()
        # Map display name to dict key
        key_map = {
            'filename': 'filename', 'track': 'track', 'artist': 'artist',
            'album': 'album', 'genre': 'genre', 'station': 'station',
            'duration': 'duration_secs', 'size': 'size_bytes',
        }
        new_column = key_map.get(sort_name, 'filename')

        if new_column == self.sort_column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = new_column
            self.sort_reverse = False

        self._sort_tracks()
        self._populate_list()

    def _sort_tracks(self):
        """Sort all_tracks by current sort column"""
        try:
            self.all_tracks.sort(
                key=lambda t: (t.get(self.sort_column) or ''),
                reverse=self.sort_reverse
            )
        except Exception:
            pass

    # ── Editing ───────────────────────────────────────────────────

    def _on_edit(self):
        """Fill edit entries from selected treeview row"""
        selection = self.tree.selection()
        if not selection:
            return

        idx = int(selection[0])
        if idx >= len(self.all_tracks):
            return

        track = self.all_tracks[idx]
        self.selected_path = track['path']

        # Update counter to show selected track
        self.counter_var.set(f"Editing track {idx + 1} of {len(self.all_tracks)}")

        # Fill entries
        self.track_entry.delete(0, tk.END)
        self.track_entry.insert(0, track['track'])

        self.artist_entry.delete(0, tk.END)
        self.artist_entry.insert(0, track['artist'])

        self.album_entry.delete(0, tk.END)
        self.album_entry.insert(0, track['album'])

        self.genre_entry.delete(0, tk.END)
        self.genre_entry.insert(0, track['genre'])

        self.station_entry.delete(0, tk.END)
        self.station_entry.insert(0, track['station'])

    def _on_swap(self):
        """Swap Artist and Track entry values"""
        track_val = self.track_entry.get()
        artist_val = self.artist_entry.get()

        self.track_entry.delete(0, tk.END)
        self.track_entry.insert(0, artist_val)

        self.artist_entry.delete(0, tk.END)
        self.artist_entry.insert(0, track_val)

    def _on_save(self):
        """Save edited tags to MP3 file"""
        if not self.selected_path:
            messagebox.showwarning("No Track Selected", "Select a track to edit first.")
            return

        if not os.path.exists(self.selected_path):
            messagebox.showerror("File Not Found", f"File no longer exists:\n{self.selected_path}")
            self.selected_path = None
            return

        title = self.track_entry.get().strip()
        artist = self.artist_entry.get().strip()
        album = self.album_entry.get().strip()
        genre = self.genre_entry.get().strip()
        station = self.station_entry.get().strip()

        success = self.audio_processor.add_id3_tags(
            self.selected_path,
            artist=artist,
            title=title,
            album=album,
            station=station,
            genre=genre,
        )

        if success:
            # Update the in-memory track data and treeview row
            for i, track in enumerate(self.all_tracks):
                if track['path'] == self.selected_path:
                    track['track'] = title
                    track['artist'] = artist
                    track['album'] = album
                    track['genre'] = genre
                    track['station'] = station

                    self.tree.item(str(i), values=(
                        track['filename'], title, artist, album, genre,
                        track['duration'], track['size'], station))
                    break

            self._log(f"MP3 Edit: Saved tags for {os.path.basename(self.selected_path)}", "INFO")

            # Clear entries and selection
            self._clear_entries()
            self.selected_path = None
        else:
            messagebox.showerror("Save Failed", "Failed to save ID3 tags. Check log for details.")

    def _on_change_filename(self):
        """Rename selected MP3 file on disk to match the Track entry field"""
        if not self.selected_path:
            messagebox.showwarning("No Track Selected", "Select a track to edit first.")
            return

        if not os.path.exists(self.selected_path):
            messagebox.showerror("File Not Found", f"File no longer exists:\n{self.selected_path}")
            self.selected_path = None
            return

        new_name = self.track_entry.get().strip()
        if not new_name:
            messagebox.showwarning("Empty Track Name", "Enter a track name before renaming.")
            return

        safe_name = sanitize_filename(new_name)
        if not safe_name:
            messagebox.showerror("Invalid Name", "The track name contains no valid filename characters.")
            return

        old_dir = os.path.dirname(self.selected_path)
        old_basename = os.path.basename(self.selected_path)
        new_basename = f"{safe_name}.mp3"

        if new_basename == old_basename:
            messagebox.showinfo("No Change", "The filename already matches the track name.")
            return

        new_path = os.path.join(old_dir, new_basename)

        if os.path.exists(new_path):
            messagebox.showerror("File Exists",
                                 f"A file already exists with that name:\n{new_basename}\n\n"
                                 "Please choose a different track name.")
            return

        try:
            # Rename MP3 file
            os.rename(self.selected_path, new_path)

            # Rename companion .txt files
            for suffix in ['.txt', '_tracks.txt']:
                old_txt = self.selected_path.replace('.mp3', suffix)
                new_txt = new_path.replace('.mp3', suffix)
                if os.path.exists(old_txt):
                    os.rename(old_txt, new_txt)

            # Update Voyager mood map index
            if self.on_rename_file:
                self.on_rename_file(self.selected_path, new_path)

            # Update in-memory track data and treeview row
            for i, track in enumerate(self.all_tracks):
                if track['path'] == self.selected_path:
                    track['path'] = new_path
                    track['filename'] = new_basename
                    self.tree.item(str(i), values=(
                        new_basename, track['track'], track['artist'],
                        track['album'], track['genre'], track['duration'],
                        track['size'], track['station']))
                    break

            self._log(f"MP3 Edit: Renamed '{old_basename}' -> '{new_basename}'", "INFO")
            self.selected_path = new_path

        except OSError as e:
            messagebox.showerror("Rename Error", f"Could not rename file:\n{str(e)}")
            self._log(f"MP3 Edit: Rename failed for {old_basename}: {e}", "ERROR")

    def _clear_entries(self):
        """Clear all edit entry fields and restore counter"""
        self.track_entry.delete(0, tk.END)
        self.artist_entry.delete(0, tk.END)
        self.album_entry.delete(0, tk.END)
        self.genre_entry.delete(0, tk.END)
        self.station_entry.delete(0, tk.END)
        self.counter_var.set(f"Total tracks: {len(self.all_tracks)}")

    # ── Update Albums ─────────────────────────────────────────────

    def _on_update_albums(self):
        """Trigger album enrichment (same as Library tab)"""
        if self.on_update_albums:
            self.on_update_albums()
        else:
            messagebox.showwarning("Not Available", "Album update not configured.")

    # ── Refresh ───────────────────────────────────────────────────

    def refresh(self):
        """Re-scan and repopulate track list"""
        self._clear_entries()
        self.selected_path = None
        self._scan_tracks()
