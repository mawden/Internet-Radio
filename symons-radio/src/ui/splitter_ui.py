"""
Symon's Internet Radio Player v4.0.0 - Track Splitter UI
Split recordings into individual tracks using metadata timestamps
"""

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
from typing import Optional, Callable
from .ui_base import BaseUIComponent


class SplitterUI(BaseUIComponent):
    """Track splitter interface for splitting recordings into individual tracks"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_refresh: Optional[Callable] = None
        self.on_split: Optional[Callable] = None
        self.on_split_all: Optional[Callable] = None
        self.on_stop_split_all: Optional[Callable] = None
        self.on_reset_settings: Optional[Callable] = None

        # Settings variables (will be created in build)
        self.keep_original_var = None
        self.add_id3_var = None
        self.min_track_length_var = None
        self.split_threshold_var = None
        self.split_min_silence_var = None
        self.split_trim_start_var = None
        self.split_trim_end_var = None

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the splitter UI"""
        # Title
        title_label = ttk.Label(self.parent, text="Split Recordings into Individual Tracks",
                               font=('Arial', 12, 'bold'))
        title_label.pack(pady=10)

        # Instructions
        info_text = ("Split recordings into individual track files using metadata timestamps. "
                    "Each track saved as separate MP3 with ID3 tags.\n"
                    "Files organized by Station/Date in recordings/Split/ folder.")
        info_label = ttk.Label(self.parent, text=info_text, justify='left', wraplength=700)
        info_label.pack(padx=20, pady=5)

        # Recording selection frame
        select_frame = ttk.LabelFrame(self.parent, text="Select Recording to Split", padding=10)
        select_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # Listbox with scrollbar for recordings
        list_frame = ttk.Frame(select_frame)
        list_frame.pack(fill='both', expand=True)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side='right', fill='y')

        self.recordings_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set, height=8)
        self.recordings_listbox.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.recordings_listbox.yview)

        # Refresh and split buttons
        button_frame = ttk.Frame(select_frame)
        button_frame.pack(fill='x', pady=5)

        refresh_btn = ttk.Button(button_frame, text="Refresh List",
                                command=self._on_refresh_clicked)
        refresh_btn.pack(side='left', padx=5)

        split_btn = ttk.Button(button_frame, text="Split Selected Recording",
                              command=self._on_split_clicked)
        split_btn.pack(side='left', padx=5)

        self.split_all_btn = ttk.Button(button_frame, text="Split All Unsplit (0)",
                                        command=self._on_split_all_clicked)
        self.split_all_btn.pack(side='left', padx=5)

        self.stop_split_btn = ttk.Button(button_frame, text="Stop Split",
                                         command=self._on_stop_split_clicked)
        # Hidden by default — only shown during batch split

        # Combined options and settings frame
        combined_frame = ttk.Frame(self.parent)
        combined_frame.pack(fill='x', padx=10, pady=5)

        # Left side: Split Options
        options_frame = ttk.LabelFrame(combined_frame, text="Split Options", padding=10)
        options_frame.pack(side='left', fill='both', expand=True, padx=(0, 5))

        self.keep_original_var = tk.BooleanVar(value=True)
        keep_check = ttk.Checkbutton(options_frame, text="Keep original MP3 file after splitting",
                                     variable=self.keep_original_var)
        keep_check.pack(anchor='w', pady=2)

        self.add_id3_var = tk.BooleanVar(value=True)
        id3_check = ttk.Checkbutton(options_frame, text="Add ID3 tags (artist/title) to split files",
                                    variable=self.add_id3_var)
        id3_check.pack(anchor='w', pady=2)

        # Minimum track length
        min_length_frame = ttk.Frame(options_frame)
        min_length_frame.pack(anchor='w', pady=2)

        ttk.Label(min_length_frame, text="Min track length:", width=15).pack(side='left')
        self.min_track_length_var = tk.StringVar(value="10")
        ttk.Spinbox(min_length_frame, from_=0, to=120,
                   textvariable=self.min_track_length_var, width=5).pack(side='left', padx=2)
        ttk.Label(min_length_frame, text="seconds").pack(side='left')

        ttk.Label(options_frame, text="(0 = keep all tracks, even very short ones)",
                 foreground='gray', font=('Arial', 8)).pack(anchor='w', pady=(2, 0))

        # Right side: Track Split Settings
        settings_frame = ttk.LabelFrame(combined_frame, text="Track Split Settings", padding=10)
        settings_frame.pack(side='left', fill='both', expand=True, padx=(5, 0))

        # Row 1 - Silence threshold
        row1 = ttk.Frame(settings_frame)
        row1.pack(fill='x', pady=1)

        ttk.Label(row1, text="Silence threshold:", width=15).pack(side='left')
        self.split_threshold_var = tk.StringVar(value="-40")
        ttk.Spinbox(row1, from_=-60, to=-20, increment=5,
                   textvariable=self.split_threshold_var, width=6).pack(side='left', padx=2)
        ttk.Label(row1, text="dB").pack(side='left')

        # Row 2 - Min silence
        row2 = ttk.Frame(settings_frame)
        row2.pack(fill='x', pady=1)

        ttk.Label(row2, text="Min silence:", width=15).pack(side='left')
        self.split_min_silence_var = tk.StringVar(value="3")
        ttk.Spinbox(row2, from_=1, to=10,
                   textvariable=self.split_min_silence_var, width=6).pack(side='left', padx=2)
        ttk.Label(row2, text="seconds").pack(side='left')

        # Row 3 - Trim start
        row3 = ttk.Frame(settings_frame)
        row3.pack(fill='x', pady=1)

        ttk.Label(row3, text="Trim track start:", width=15).pack(side='left')
        self.split_trim_start_var = tk.StringVar(value="5")
        ttk.Spinbox(row3, from_=0, to=30,
                   textvariable=self.split_trim_start_var, width=6).pack(side='left', padx=2)
        ttk.Label(row3, text="seconds").pack(side='left')

        # Row 4 - Trim end
        row4 = ttk.Frame(settings_frame)
        row4.pack(fill='x', pady=1)

        ttk.Label(row4, text="Trim track end:", width=15).pack(side='left')
        self.split_trim_end_var = tk.StringVar(value="2")
        ttk.Spinbox(row4, from_=0, to=30,
                   textvariable=self.split_trim_end_var, width=6).pack(side='left', padx=2)
        ttk.Label(row4, text="seconds").pack(side='left')

        # Help text and reset button
        bottom_frame = ttk.Frame(settings_frame)
        bottom_frame.pack(fill='x', pady=(3, 0))

        ttk.Label(bottom_frame, text="Removes DJ talk/jingles",
                 foreground='gray', font=('Arial', 8)).pack(side='left')

        ttk.Button(bottom_frame, text="Reset Defaults",
                  command=self._on_reset_clicked, width=12).pack(side='right')

        # Progress frame
        progress_frame = ttk.LabelFrame(self.parent, text="Progress", padding=10)
        progress_frame.pack(fill='x', padx=10, pady=5)

        self.split_progress = ttk.Progressbar(progress_frame, mode='determinate')
        self.split_progress.pack(fill='x', pady=5)

        self.split_status = ttk.Label(progress_frame, text="Ready to split recordings", foreground="gray")
        self.split_status.pack()

    def _on_refresh_clicked(self):
        """Handle refresh button click"""
        if self.on_refresh:
            self.on_refresh()

    def _on_split_clicked(self):
        """Handle split button click"""
        selection = self.recordings_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a recording to split.")
            return

        if self.on_split:
            selected_text = self.recordings_listbox.get(selection[0])
            self.on_split(selected_text)

    def _on_split_all_clicked(self):
        """Handle split all unsplit button click"""
        if self.on_split_all:
            self.on_split_all()

    def _on_stop_split_clicked(self):
        """Handle stop split button click"""
        if self.on_stop_split_all:
            self.on_stop_split_all()

    def show_stop_button(self, show: bool):
        """Show or hide the stop split button"""
        if show:
            self.stop_split_btn.pack(side='left', padx=5)
        else:
            self.stop_split_btn.pack_forget()

    def update_split_all_count(self, count: int):
        """Update the unsplit count on the Split All button"""
        self.split_all_btn.config(text=f"Split All Unsplit ({count})")

    def _on_reset_clicked(self):
        """Reset settings to defaults"""
        self.split_threshold_var.set("-40")
        self.split_min_silence_var.set("3")
        self.split_trim_start_var.set("5")
        self.split_trim_end_var.set("2")
        self.min_track_length_var.set("10")
        messagebox.showinfo("Settings Reset", "Track split settings reset to defaults:\n\n"
                           "- Silence threshold: -40 dB\n"
                           "- Min silence: 3 seconds\n"
                           "- Trim track start: 5 seconds\n"
                           "- Trim track end: 2 seconds\n"
                           "- Min track length: 10 seconds")

    def update_recordings_list(self, recordings: list):
        """Update the recordings list. Accepts list of (text, status) tuples or plain strings.
        status: 'split', 'too_small', or 'unsplit'"""
        self.recordings_listbox.delete(0, tk.END)
        for i, rec in enumerate(recordings):
            if isinstance(rec, tuple):
                text, status = rec
            else:
                text, status = rec, 'unsplit'
            self.recordings_listbox.insert(tk.END, text)
            if status == 'split':
                self.recordings_listbox.itemconfig(i, fg='#888888')
            elif status == 'too_small':
                self.recordings_listbox.itemconfig(i, fg='#cc8800')

    def set_status(self, text: str, color: str = "gray"):
        """Update status label"""
        self.split_status.config(text=text, foreground=color)

    def set_progress(self, value: int, maximum: int = 100):
        """Update progress bar"""
        self.split_progress.config(maximum=maximum, value=value)

    def get_settings(self) -> dict:
        """Get current split settings"""
        return {
            'keep_original': self.keep_original_var.get(),
            'add_id3': self.add_id3_var.get(),
            'min_track_length': int(self.min_track_length_var.get()),
            'silence_threshold': int(self.split_threshold_var.get()),
            'min_silence': int(self.split_min_silence_var.get()),
            'trim_start': int(self.split_trim_start_var.get()),
            'trim_end': int(self.split_trim_end_var.get())
        }
