#!/usr/bin/env python3
"""
Symon's Internet Radio Player v1.7.3
A comprehensive internet radio player with recording, scheduling, and metadata tracking
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import vlc
import json
import os
from datetime import datetime, timedelta
import threading
import time
import pystray
from PIL import Image, ImageDraw
from pathlib import Path
import logging
import shutil

class InternetRadioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Symon's Internet Radio v1.7.3")
        self.root.geometry("950x750")
        
        # VLC instance and player
        self.instance = vlc.Instance('--no-xlib')
        self.player = self.instance.media_player_new()
        
        # Recording variables
        self.is_recording = False
        self.record_thread = None
        self.record_start_time = None
        self.record_timer_duration = None
        self.current_recording_file = None
        self.current_track_info_file = None
        self.track_info_list = []
        self.auto_split_enabled = False
        self.split_duration_minutes = 60
        self.current_split_number = 1
        self.scheduled_record_only = False  # Track if this is a scheduled "record only"
        self.silent_mode_active = False  # Track if currently in silent mode
        
        # Stream monitoring
        self.stream_bitrate = "Unknown"
        self.stream_status = "Disconnected"
        self.last_successful_play = None
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        self.monitor_thread = None
        self.monitoring = False
        
        # Audio settings
        self.eq_enabled = False
        self.eq_preset = "Flat"
        
        # Station management
        self.stations_file = "radio_stations.json"
        self.stations = self.load_stations()
        self.current_station = None
        self.current_metadata = ""
        
        # Recording directory setup
        self.app_dir = os.path.dirname(os.path.abspath(__file__)) if __file__ else os.getcwd()
        self.recordings_dir = os.path.join(self.app_dir, "recordings")
        os.makedirs(self.recordings_dir, exist_ok=True)
        
        # Logging setup
        self.log_file = os.path.join(self.app_dir, "radio_player.log")
        self.setup_logging()
        self.log("Application started", "INFO")
        
        # Backup directory
        self.backup_dir = os.path.join(self.app_dir, "backups")
        os.makedirs(self.backup_dir, exist_ok=True)
        self.last_backup_date = None
        
        # Bandwidth monitoring
        self.bytes_downloaded = 0
        self.session_start_time = datetime.now()
        self.bandwidth_monitor_active = False
        
        # Stream health monitoring
        self.stream_health_errors = 0
        self.last_stream_check = None
        
        # Schedule management
        self.schedule_file = "radio_schedule.json"
        self.schedules = self.load_schedules()
        self.schedule_thread = None
        self.schedule_running = False
        
        # System tray
        self.tray_icon = None
        self.minimized_to_tray = False
        
        self.setup_ui()
        self.start_metadata_update()
        self.start_schedule_checker()
        self.start_stream_monitor()
        self.start_spectrum_analyzer()
        self.start_technical_monitoring()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
    def setup_ui(self):
        """Setup the user interface"""
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Player Tab
        self.player_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.player_frame, text='Player')
        self.setup_player_tab()
        
        # Stations Tab
        self.stations_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.stations_frame, text='Stations')
        self.setup_stations_tab()
        
        # Schedule Tab
        self.schedule_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.schedule_frame, text='Schedule')
        self.setup_schedule_tab()
        
        # Track Splitter Tab
        self.splitter_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.splitter_frame, text='Track Splitter')
        self.setup_splitter_tab()
        
        # Audio Tab
        self.audio_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.audio_frame, text='Audio')
        self.setup_audio_tab()
        
        # Settings Tab
        self.settings_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.settings_frame, text='Settings')
        self.setup_settings_tab()
        
        # Help Tab
        self.help_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.help_frame, text='Help')
        self.setup_help_tab()
        
    def setup_player_tab(self):
        """Setup the main player interface"""
        # Station selection with play/stop buttons inline
        station_frame = ttk.LabelFrame(self.player_frame, text="Station Selection", padding=10)
        station_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(station_frame, text="Select Station:").grid(row=0, column=0, sticky='w', padx=5)
        self.station_combo = ttk.Combobox(station_frame, width=35, state='readonly')
        self.station_combo.grid(row=0, column=1, padx=5, pady=5)
        self.update_station_list()
        
        # Play/Stop buttons inline on the right
        self.play_btn = ttk.Button(station_frame, text="▶ Play", command=self.play_station, width=12)
        self.play_btn.grid(row=0, column=2, padx=5)
        
        self.stop_btn = ttk.Button(station_frame, text="⬛ Stop", command=self.stop_station, width=12)
        self.stop_btn.grid(row=0, column=3, padx=5)
        
        # Stream status indicator - compact single row
        status_frame = ttk.LabelFrame(self.player_frame, text="Stream Status", padding=10)
        status_frame.pack(fill='x', padx=10, pady=5)
        
        status_info_frame = ttk.Frame(status_frame)
        status_info_frame.pack(fill='x')
        
        ttk.Label(status_info_frame, text="Status:").grid(row=0, column=0, sticky='w', padx=5)
        self.status_label = ttk.Label(status_info_frame, text="Disconnected", foreground="gray")
        self.status_label.grid(row=0, column=1, sticky='w', padx=5)
        
        ttk.Label(status_info_frame, text="Bitrate:").grid(row=0, column=2, sticky='w', padx=15)
        self.bitrate_label = ttk.Label(status_info_frame, text="Unknown")
        self.bitrate_label.grid(row=0, column=3, sticky='w', padx=5)
        
        # Bandwidth monitoring (inline)
        ttk.Label(status_info_frame, text="Data:").grid(row=0, column=4, sticky='w', padx=15)
        self.bandwidth_label = ttk.Label(status_info_frame, text="0.0 MB (0.0 MB/hr)", foreground="blue")
        self.bandwidth_label.grid(row=0, column=5, sticky='w', padx=5)
        
        # Volume control - shorter with % display and tray button inline
        volume_frame = ttk.LabelFrame(self.player_frame, text="Volume", padding=10)
        volume_frame.pack(fill='x', padx=10, pady=5)
        
        volume_control_frame = ttk.Frame(volume_frame)
        volume_control_frame.pack(fill='x')
        
        self.volume_scale = ttk.Scale(volume_control_frame, from_=0, to=100, orient='horizontal', 
                                      command=self.update_volume, length=200)
        self.volume_scale.set(80)
        self.volume_scale.pack(side='left', padx=5)
        
        self.volume_label = ttk.Label(volume_control_frame, text="80%", width=5)
        self.volume_label.pack(side='left', padx=5)
        
        # Minimize to Tray button inline
        self.tray_btn = ttk.Button(volume_control_frame, text="Minimize to Tray", 
                                   command=self.minimize_to_tray, width=18)
        self.tray_btn.pack(side='left', padx=20)
        
        # Now Playing display with spectrum analyzer
        playing_frame = ttk.LabelFrame(self.player_frame, text="Now Playing", padding=10)
        playing_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Spectrum analyzer at the top - longer display
        self.spectrum_canvas = tk.Canvas(playing_frame, height=50, bg='black', highlightthickness=0)
        self.spectrum_canvas.pack(fill='x', pady=(0, 5))
        
        # Initialize spectrum bars
        self.num_bars = 64  # More bars for longer display
        self.spectrum_bars = []
        self.spectrum_heights = [0] * self.num_bars
        self.spectrum_mode = tk.StringVar(value="bars")  # bars, wave, or blocks
        self.create_spectrum_bars()
        
        # Now Playing text (no scrollbar, fixed 4 lines)
        self.metadata_text = tk.Text(playing_frame, height=4, wrap='word', 
                                     relief='sunken', borderwidth=1)
        self.metadata_text.pack(fill='x', expand=False)
        self.metadata_text.insert('1.0', 'No station playing...')
        self.metadata_text.config(state='disabled')
        
        # Recording controls - compact layout
        record_frame = ttk.LabelFrame(self.player_frame, text="Recording", padding=10)
        record_frame.pack(fill='x', padx=10, pady=5)
        
        # First row: recording buttons and auto-split inline
        btn_frame = ttk.Frame(record_frame)
        btn_frame.pack(fill='x')
        
        self.record_btn = ttk.Button(btn_frame, text="⏺ Start Recording", 
                                     command=self.toggle_recording, width=18)
        self.record_btn.grid(row=0, column=0, padx=5, pady=5)
        
        self.record_timer_btn = ttk.Button(btn_frame, text="⏲ Record with Timer", 
                                          command=self.show_timer_dialog, width=18)
        self.record_timer_btn.grid(row=0, column=1, padx=5, pady=5)
        
        # Auto-split inline on the right
        self.auto_split_var = tk.BooleanVar(value=False)
        self.auto_split_check = ttk.Checkbutton(btn_frame, text="Auto-split every", 
                                                variable=self.auto_split_var,
                                                command=self.toggle_auto_split)
        self.auto_split_check.grid(row=0, column=2, padx=(20, 5))
        
        self.split_duration_var = tk.StringVar(value="60")
        self.split_duration_entry = ttk.Entry(btn_frame, textvariable=self.split_duration_var, width=5)
        self.split_duration_entry.grid(row=0, column=3, padx=2)
        self.split_duration_entry.config(state='disabled')
        
        ttk.Label(btn_frame, text="min").grid(row=0, column=4, padx=2)
        
        # Recording status with time remaining - use frame for side-by-side display
        status_frame = ttk.Frame(record_frame)
        status_frame.pack(pady=5, fill='x')
        
        self.record_status = ttk.Label(status_frame, text="Not recording", foreground="blue")
        self.record_status.pack(side='left')
        
        self.record_timer_label = ttk.Label(status_frame, text="", foreground="black", 
                                           font=('Arial', 9, 'bold'))
        self.record_timer_label.pack(side='right', padx=10)
        
    def setup_splitter_tab(self):
        """Setup the track splitter interface"""
        # Title
        title_label = ttk.Label(self.splitter_frame, text="Split Recordings into Individual Tracks", 
                               font=('Arial', 12, 'bold'))
        title_label.pack(pady=10)
        
        # Instructions - compact 2-line description
        info_text = "Split recordings into individual track files using metadata timestamps. Each track saved as separate MP3 with ID3 tags.\nFiles organized by Station/Date in recordings/Split/ folder."
        
        info_label = ttk.Label(self.splitter_frame, text=info_text, justify='left')
        info_label.pack(padx=20, pady=5)
        
        # Recording selection frame
        select_frame = ttk.LabelFrame(self.splitter_frame, text="Select Recording to Split", padding=10)
        select_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Listbox with scrollbar for recordings
        list_frame = ttk.Frame(select_frame)
        list_frame.pack(fill='both', expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.recordings_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set, height=10)
        self.recordings_listbox.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.recordings_listbox.yview)
        
        # Refresh and split buttons
        button_frame = ttk.Frame(select_frame)
        button_frame.pack(fill='x', pady=5)
        
        refresh_btn = ttk.Button(button_frame, text="🔄 Refresh List", command=self.refresh_recordings_list)
        refresh_btn.pack(side='left', padx=5)
        
        split_btn = ttk.Button(button_frame, text="✂ Split Selected Recording", command=self.split_selected_recording)
        split_btn.pack(side='left', padx=5)
        
        # Options frame
        options_frame = ttk.LabelFrame(self.splitter_frame, text="Split Options", padding=10)
        options_frame.pack(fill='x', padx=10, pady=5)
        
        self.keep_original_var = tk.BooleanVar(value=True)
        keep_check = ttk.Checkbutton(options_frame, text="Keep original MP3 file after splitting", 
                                     variable=self.keep_original_var)
        keep_check.pack(anchor='w')
        
        self.add_id3_var = tk.BooleanVar(value=True)
        id3_check = ttk.Checkbutton(options_frame, text="Add ID3 tags (artist/title) to split files", 
                                    variable=self.add_id3_var)
        id3_check.pack(anchor='w')
        
        # Progress frame
        progress_frame = ttk.LabelFrame(self.splitter_frame, text="Progress", padding=10)
        progress_frame.pack(fill='x', padx=10, pady=5)
        
        self.split_progress = ttk.Progressbar(progress_frame, mode='determinate')
        self.split_progress.pack(fill='x', pady=5)
        
        self.split_status = ttk.Label(progress_frame, text="Ready to split recordings", foreground="gray")
        self.split_status.pack()
        
        # Initial refresh
        self.refresh_recordings_list()
    
    def setup_audio_tab(self):
        """Setup the audio controls tab"""
        # Equalizer section
        eq_frame = ttk.LabelFrame(self.audio_frame, text="Equalizer", padding=15)
        eq_frame.pack(fill='x', padx=10, pady=10)
        
        # Enable/disable
        self.eq_enable_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(eq_frame, text="Enable Equalizer", variable=self.eq_enable_var,
                       command=self.toggle_equalizer).pack(anchor='w', pady=5)
        
        # Preset selection
        preset_frame = ttk.Frame(eq_frame)
        preset_frame.pack(fill='x', pady=10)
        
        ttk.Label(preset_frame, text="Preset:").pack(side='left', padx=5)
        
        self.eq_preset_var = tk.StringVar(value="Flat")
        presets = ["Flat", "Rock", "Pop", "Classical", "Jazz", "Speech", "Bass Boost", "Treble Boost"]
        self.eq_preset_combo = ttk.Combobox(preset_frame, textvariable=self.eq_preset_var, 
                                            values=presets, state='readonly', width=15)
        self.eq_preset_combo.pack(side='left', padx=5)
        self.eq_preset_combo.bind('<<ComboboxSelected>>', self.apply_eq_preset)
        self.eq_preset_combo.config(state='disabled')
        
        # Manual EQ sliders
        sliders_frame = ttk.LabelFrame(eq_frame, text="Manual Adjustment", padding=10)
        sliders_frame.pack(fill='x', pady=10)
        
        self.eq_sliders = {}
        bands = [("60Hz", 0), ("170Hz", 1), ("310Hz", 2), ("600Hz", 3), 
                 ("1kHz", 4), ("3kHz", 5), ("6kHz", 6), ("12kHz", 7), ("14kHz", 8), ("16kHz", 9)]
        
        for i, (label, band_id) in enumerate(bands):
            frame = ttk.Frame(sliders_frame)
            frame.grid(row=0, column=i, padx=5)
            
            slider = ttk.Scale(frame, from_=20, to=-20, orient='vertical', length=100,
                              command=lambda v, b=band_id: self.adjust_eq_band(b, v))
            slider.set(0)
            slider.pack()
            slider.config(state='disabled')
            
            ttk.Label(frame, text=label, font=('TkDefaultFont', 8)).pack()
            
            self.eq_sliders[band_id] = slider
        
        # Connection settings
        connection_frame = ttk.LabelFrame(self.audio_frame, text="Connection Settings", padding=15)
        connection_frame.pack(fill='x', padx=10, pady=10)
        
        ttk.Label(connection_frame, text="Auto-reconnect on connection loss:").grid(row=0, column=0, sticky='w', pady=5)
        
        self.reconnect_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(connection_frame, text="Enable", variable=self.reconnect_var).grid(row=0, column=1, sticky='w', padx=10)
        
        ttk.Label(connection_frame, text="Maximum reconnection attempts:").grid(row=1, column=0, sticky='w', pady=5)
        
        self.max_attempts_var = tk.StringVar(value="5")
        attempts_spin = ttk.Spinbox(connection_frame, from_=1, to=20, textvariable=self.max_attempts_var, width=10)
        attempts_spin.grid(row=1, column=1, sticky='w', padx=10)
        
        ttk.Label(connection_frame, text="Retry delay (seconds):").grid(row=2, column=0, sticky='w', pady=5)
        
        self.retry_delay_var = tk.StringVar(value="3")
        delay_spin = ttk.Spinbox(connection_frame, from_=1, to=30, textvariable=self.retry_delay_var, width=10)
        delay_spin.grid(row=2, column=1, sticky='w', padx=10)
        
        # Info label
        info_label = ttk.Label(connection_frame, 
                               text="Auto-reconnect will attempt to restore connection if stream drops.\nRecordings will continue across brief disconnections.",
                               foreground="gray", font=('TkDefaultFont', 9, 'italic'))
        info_label.grid(row=3, column=0, columnspan=2, sticky='w', pady=10)
        
    def toggle_auto_split(self):
        """Toggle auto-split recording feature"""
        if self.auto_split_var.get():
            self.split_duration_entry.config(state='normal')
        else:
            self.split_duration_entry.config(state='disabled')
    
    def toggle_equalizer(self):
        """Toggle equalizer on/off"""
        if self.eq_enable_var.get():
            self.eq_preset_combo.config(state='readonly')
            for slider in self.eq_sliders.values():
                slider.config(state='normal')
            self.apply_eq_preset(None)
        else:
            self.eq_preset_combo.config(state='disabled')
            for slider in self.eq_sliders.values():
                slider.config(state='disabled')
            # Reset EQ
            try:
                equalizer = vlc.libvlc_audio_equalizer_new()
                if equalizer:
                    self.player.set_equalizer(None)
            except:
                pass
    
    def apply_eq_preset(self, event):
        """Apply equalizer preset"""
        if not self.eq_enable_var.get():
            return
        
        preset = self.eq_preset_var.get()
        
        # Define preset values (10 bands, range -20 to +20)
        presets = {
            "Flat": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            "Rock": [8, 5, -6, -8, -3, 4, 9, 11, 11, 11],
            "Pop": [-2, 5, 7, 8, 5, 0, -2, -2, -2, -2],
            "Classical": [0, 0, 0, 0, 0, 0, -7, -7, -7, -10],
            "Jazz": [0, 0, 0, 3, 4, 4, 0, 2, 4, 6],
            "Speech": [-6, -6, 0, 4, 7, 7, 6, 2, 0, -4],
            "Bass Boost": [10, 8, 6, 0, 0, 0, 0, 0, 0, 0],
            "Treble Boost": [0, 0, 0, 0, 0, 0, 6, 8, 10, 10]
        }
        
        values = presets.get(preset, [0]*10)
        
        # Update sliders
        for band_id, value in enumerate(values):
            self.eq_sliders[band_id].set(value)
        
        # Apply to player
        self.apply_equalizer_settings(values)
    
    def adjust_eq_band(self, band_id, value):
        """Adjust individual EQ band"""
        if not self.eq_enable_var.get():
            return
        
        values = [self.eq_sliders[i].get() for i in range(10)]
        self.apply_equalizer_settings(values)
    
    def apply_equalizer_settings(self, values):
        """Apply equalizer settings to player"""
        try:
            equalizer = vlc.libvlc_audio_equalizer_new()
            if equalizer:
                for i, value in enumerate(values):
                    vlc.libvlc_audio_equalizer_set_amp_at_index(equalizer, float(value), i)
                self.player.set_equalizer(equalizer)
        except Exception as e:
            print(f"EQ error: {e}")
    
    def start_stream_monitor(self):
        """Start monitoring stream status"""
        self.monitoring = True
        
        def monitor_loop():
            while self.monitoring:
                if self.player.is_playing():
                    # Update status
                    self.stream_status = "Connected"
                    self.status_label.config(text="Connected", foreground="green")
                    self.reconnect_attempts = 0
                    
                    # Try to get bitrate
                    try:
                        media = self.player.get_media()
                        if media:
                            stats = self.player.get_stats()
                            if hasattr(stats, 'demux_bitrate'):
                                bitrate_kbps = stats.demux_bitrate / 1000
                                if bitrate_kbps > 0:
                                    self.stream_bitrate = f"{int(bitrate_kbps)} kbps"
                                    self.bitrate_label.config(text=self.stream_bitrate)
                    except:
                        pass
                    
                    self.last_successful_play = time.time()
                    
                elif self.current_station and self.last_successful_play:
                    # Stream was playing but now stopped
                    time_since_last = time.time() - self.last_successful_play
                    
                    if time_since_last > 5 and self.reconnect_var.get():
                        self.stream_status = "Reconnecting..."
                        self.status_label.config(text="Reconnecting...", foreground="orange")
                        self.attempt_reconnect()
                
                time.sleep(2)
        
        self.monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self.monitor_thread.start()
    
    def attempt_reconnect(self):
        """Attempt to reconnect to stream"""
        # During recording, keep trying indefinitely
        if not self.is_recording:
            # Not recording - use normal max attempts limit
            if self.reconnect_attempts >= int(self.max_attempts_var.get()):
                self.stream_status = "Connection Failed"
                self.status_label.config(text="Connection Failed", foreground="red")
                messagebox.showerror("Connection Lost", 
                                   f"Failed to reconnect to {self.current_station} after {self.reconnect_attempts} attempts.")
                return
        
        self.reconnect_attempts += 1
        
        # Show different status during recording
        if self.is_recording:
            self.status_label.config(
                text=f"Reconnecting... (Recording active, attempt {self.reconnect_attempts})", 
                foreground="orange"
            )
        
        time.sleep(int(self.retry_delay_var.get()))
        
        try:
            if self.current_station:
                # Preserve silent mode state when reconnecting
                self.play_station(self.current_station, silent_mode=self.silent_mode_active)
        except:
            pass
    
    def setup_stations_tab(self):
        """Setup the stations management interface"""
        # Station list
        list_frame = ttk.Frame(self.stations_frame)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Listbox with scrollbar
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side='right', fill='y')
        
        self.station_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set)
        self.station_listbox.pack(side='left', fill='both', expand=True)
        scrollbar.config(command=self.station_listbox.yview)
        
        self.update_station_listbox()
        
        # Buttons
        btn_frame = ttk.Frame(self.stations_frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Station", command=self.add_station).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Station", command=self.edit_station).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Station", command=self.delete_station).pack(side='left', padx=5)
        
        # Import/Export buttons (NEW)
        ttk.Separator(btn_frame, orient='vertical').pack(side='left', padx=10, fill='y')
        ttk.Button(btn_frame, text="Export Stations", command=self.export_stations).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Import Stations", command=self.import_stations).pack(side='left', padx=5)
        
    def export_stations(self):
        """Export stations to a text file"""
        if not self.stations:
            messagebox.showwarning("No Stations", "There are no stations to export.")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Export Stations",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile="radio_stations.txt"
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write("# Symon's Internet Radio - Station List\n")
                    f.write("# Format: Station Name | Stream URL\n")
                    f.write("# Lines starting with # are comments and will be ignored\n")
                    f.write(f"# Exported: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("#" + "="*70 + "\n\n")
                    
                    for name, url in sorted(self.stations.items()):
                        f.write(f"{name} | {url}\n")
                
                messagebox.showinfo("Export Successful", 
                                  f"Exported {len(self.stations)} stations to:\n{filename}")
            except Exception as e:
                messagebox.showerror("Export Failed", f"Error exporting stations:\n{str(e)}")
    
    def import_stations(self):
        """Import stations from a text or JSON file"""
        filename = filedialog.askopenfilename(
            title="Import Stations",
            filetypes=[("JSON files", "*.json"), ("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                imported = 0
                skipped = 0
                errors = []
                
                # Check if it's a JSON file
                if filename.lower().endswith('.json'):
                    import json
                    with open(filename, 'r', encoding='utf-8') as f:
                        new_stations = json.load(f)
                    
                    # Import each station from JSON
                    for name, url in new_stations.items():
                        if name in self.stations:
                            skipped += 1
                        else:
                            self.stations[name] = url
                            imported += 1
                    
                    # Save and update
                    self.save_stations()
                    self.update_station_list()
                    self.update_station_listbox()  # Update Stations tab display
                    
                    messagebox.showinfo(
                        "Import Complete",
                        f"Successfully imported {imported} station(s).\n"
                        f"Skipped {skipped} duplicate(s)."
                    )
                    return
                
                # Original text file import
                with open(filename, 'r', encoding='utf-8') as f:
                    for line_num, line in enumerate(f, 1):
                        line = line.strip()
                        
                        # Skip empty lines and comments
                        if not line or line.startswith('#'):
                            continue
                        
                        # Parse line
                        if '|' in line:
                            parts = line.split('|', 1)
                            if len(parts) == 2:
                                name = parts[0].strip()
                                url = parts[1].strip()
                                
                                if name and url:
                                    if name in self.stations:
                                        # Ask user if they want to overwrite
                                        response = messagebox.askyesnocancel(
                                            "Station Exists",
                                            f"Station '{name}' already exists.\n\nOverwrite with new URL?\n\nOld: {self.stations[name]}\nNew: {url}"
                                        )
                                        
                                        if response is None:  # Cancel
                                            break
                                        elif response:  # Yes
                                            self.stations[name] = url
                                            imported += 1
                                        else:  # No
                                            skipped += 1
                                    else:
                                        self.stations[name] = url
                                        imported += 1
                                else:
                                    errors.append(f"Line {line_num}: Empty name or URL")
                            else:
                                errors.append(f"Line {line_num}: Invalid format")
                        else:
                            skipped += 1
                
                # Show results
                message = f"Import completed:\n\n"
                message += f"✓ Imported: {imported} stations\n"
                if skipped > 0:
                    message += f"⊗ Skipped: {skipped} stations (already exist)\n"
                if errors:
                    message += f"\n⚠ Errors: {len(errors)}\n"
                    message += "\n".join(errors[:5])  # Show first 5 errors
                    if len(errors) > 5:
                        message += f"\n... and {len(errors) - 5} more errors"
                
                if imported > 0 or skipped > 0:
                    messagebox.showinfo("Import Results", message)
                else:
                    messagebox.showwarning("Import Failed", message)
                    
            except Exception as e:
                messagebox.showerror("Import Failed", f"Error importing stations:\n{str(e)}")
    
    def setup_schedule_tab(self):
        """Setup the scheduling interface"""
        # Schedule list
        list_frame = ttk.Frame(self.schedule_frame)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview for schedules
        columns = ('Time', 'Duration', 'Station', 'Days', 'Action')
        self.schedule_tree = ttk.Treeview(list_frame, columns=columns, show='tree headings', height=15)
        
        self.schedule_tree.heading('#0', text='ID')
        self.schedule_tree.column('#0', width=50)
        
        for col in columns:
            self.schedule_tree.heading(col, text=col)
            self.schedule_tree.column(col, width=120)
        
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.schedule_tree.yview)
        self.schedule_tree.configure(yscrollcommand=scrollbar.set)
        
        self.schedule_tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        self.update_schedule_tree()
        
        # Buttons
        btn_frame = ttk.Frame(self.schedule_frame)
        btn_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Button(btn_frame, text="Add Schedule", command=self.add_schedule).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Edit Schedule", command=self.edit_schedule).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Delete Schedule", command=self.delete_schedule).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Refresh", command=self.update_schedule_tree).pack(side='left', padx=5)
        
    def setup_settings_tab(self):
        """Setup the settings interface"""
        # Title
        title_label = ttk.Label(self.settings_frame, text="Application Settings", 
                               font=('Arial', 14, 'bold'))
        title_label.pack(pady=10)
        
        # Description
        desc_label = ttk.Label(self.settings_frame, 
                              text="Configure optional features and preferences",
                              font=('Arial', 9))
        desc_label.pack(pady=(0, 20))
        
        # Spectrum Analyzer Settings
        spectrum_frame = ttk.LabelFrame(self.settings_frame, text="Spectrum Analyzer", padding=20)
        spectrum_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(spectrum_frame, text="Visualization Mode:", font=('Arial', 10, 'bold')).grid(row=0, column=0, sticky='w', pady=(0, 10))
        
        # Mode descriptions
        modes_info = ttk.Frame(spectrum_frame)
        modes_info.grid(row=1, column=0, columnspan=3, sticky='w', pady=(0, 15))
        
        ttk.Label(modes_info, text="• Bars: Classic vertical bar graph (default)", 
                 foreground='gray').pack(anchor='w', padx=20)
        ttk.Label(modes_info, text="• Wave: Smooth flowing waveform", 
                 foreground='gray').pack(anchor='w', padx=20)
        ttk.Label(modes_info, text="• Blocks: LED/VU meter style with stacked blocks", 
                 foreground='gray').pack(anchor='w', padx=20)
        
        # Mode selector buttons
        mode_buttons = ttk.Frame(spectrum_frame)
        mode_buttons.grid(row=2, column=0, columnspan=3, pady=10)
        
        ttk.Radiobutton(mode_buttons, text="Bars", variable=self.spectrum_mode, 
                       value="bars", command=self.change_spectrum_mode).pack(side='left', padx=10)
        ttk.Radiobutton(mode_buttons, text="Wave", variable=self.spectrum_mode, 
                       value="wave", command=self.change_spectrum_mode).pack(side='left', padx=10)
        ttk.Radiobutton(mode_buttons, text="Blocks", variable=self.spectrum_mode, 
                       value="blocks", command=self.change_spectrum_mode).pack(side='left', padx=10)
        
        # Current mode display
        self.spectrum_mode_label = ttk.Label(spectrum_frame, text="Current mode: Bars", 
                                            font=('Arial', 9), foreground='blue')
        self.spectrum_mode_label.grid(row=3, column=0, columnspan=3, pady=(10, 0))
        
        # Appearance Settings
        appearance_frame = ttk.LabelFrame(self.settings_frame, text="Appearance", padding=20)
        appearance_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(appearance_frame, text="Theme:", font=('Arial', 10, 'bold')).grid(row=0, column=0, sticky='w', pady=(0, 10))
        
        # Dark mode checkbox
        self.dark_mode_var = tk.BooleanVar(value=False)
        self.dark_mode_check = ttk.Checkbutton(appearance_frame, text="Enable Dark Mode", 
                                                variable=self.dark_mode_var,
                                                command=self.toggle_dark_mode)
        self.dark_mode_check.grid(row=1, column=0, sticky='w', padx=20, pady=5)
        
        ttk.Label(appearance_frame, text="Switch between light and dark themes", 
                 foreground='gray', font=('Arial', 9)).grid(row=2, column=0, sticky='w', padx=20)
        
        # Alarm Clock Settings
        alarm_frame = ttk.LabelFrame(self.settings_frame, text="Alarm Clock", padding=20)
        alarm_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(alarm_frame, text="Gradual wake-up settings for scheduled alarms", 
                 font=('Arial', 9), foreground='gray').pack(anchor='w', pady=(0, 10))
        
        # Wake up time
        wakeup_frame = ttk.Frame(alarm_frame)
        wakeup_frame.pack(fill='x', pady=5)
        
        ttk.Label(wakeup_frame, text="Wake-up Duration:", width=20).pack(side='left')
        self.alarm_wakeup_var = tk.StringVar(value="10")
        self.alarm_wakeup_entry = ttk.Entry(wakeup_frame, textvariable=self.alarm_wakeup_var, width=8)
        self.alarm_wakeup_entry.pack(side='left', padx=5)
        ttk.Label(wakeup_frame, text="minutes").pack(side='left')
        ttk.Label(wakeup_frame, text="(Time to reach target volume)", 
                 foreground='gray', font=('Arial', 8)).pack(side='left', padx=10)
        
        # Target volume
        volume_frame = ttk.Frame(alarm_frame)
        volume_frame.pack(fill='x', pady=5)
        
        ttk.Label(volume_frame, text="Target Volume:", width=20).pack(side='left')
        self.alarm_volume_var = tk.StringVar(value="50")
        self.alarm_volume_entry = ttk.Entry(volume_frame, textvariable=self.alarm_volume_var, width=8)
        self.alarm_volume_entry.pack(side='left', padx=5)
        ttk.Label(volume_frame, text="%").pack(side='left')
        ttk.Label(volume_frame, text="(Final volume level)", 
                 foreground='gray', font=('Arial', 8)).pack(side='left', padx=10)
        
        # How it works
        info_frame = ttk.Frame(alarm_frame)
        info_frame.pack(fill='x', pady=(10, 0))
        
        ttk.Label(info_frame, text="How it works:", font=('Arial', 9, 'bold')).pack(anchor='w')
        ttk.Label(info_frame, text="1. Station starts at 0% volume", 
                 foreground='gray', font=('Arial', 8)).pack(anchor='w', padx=10)
        ttk.Label(info_frame, text="2. Volume gradually increases over wake-up duration", 
                 foreground='gray', font=('Arial', 8)).pack(anchor='w', padx=10)
        ttk.Label(info_frame, text="3. Reaches target volume and continues playing", 
                 foreground='gray', font=('Arial', 8)).pack(anchor='w', padx=10)
        
        # Placeholder for future settings
        future_frame = ttk.LabelFrame(self.settings_frame, text="Future Settings", padding=20)
        future_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(future_frame, text="Additional settings will be added in future updates:", 
                 font=('Arial', 9)).pack(anchor='w')
        ttk.Label(future_frame, text="• Notification preferences", 
                 foreground='gray', font=('Arial', 9)).pack(anchor='w', padx=20, pady=2)
        ttk.Label(future_frame, text="• Recording quality presets", 
                 foreground='gray', font=('Arial', 9)).pack(anchor='w', padx=20, pady=2)
        ttk.Label(future_frame, text="• Keyboard shortcuts configuration", 
                 foreground='gray', font=('Arial', 9)).pack(anchor='w', padx=20, pady=2)
        
    def change_spectrum_mode(self):
        """Change the spectrum analyzer visualization mode"""
        mode = self.spectrum_mode.get()
        mode_names = {"bars": "Bars", "wave": "Wave", "blocks": "Blocks"}
        self.spectrum_mode_label.config(text=f"Current mode: {mode_names.get(mode, 'Bars')}")
        self.log(f"Spectrum mode changed to: {mode}", "INFO")
        
        # Clear canvas and reset spectrum bars for the new mode
        try:
            self.spectrum_canvas.delete('all')
            if mode == "blocks":
                # Initialize as list of lists for blocks mode
                self.spectrum_bars = [[] for _ in range(self.num_bars)]
            else:
                # Initialize as simple list for bars/wave mode
                self.spectrum_bars = []
            self.spectrum_heights = [0] * self.num_bars
        except:
            pass
    
    def toggle_dark_mode(self):
        """Toggle between light and dark mode"""
        is_dark = self.dark_mode_var.get()
        
        if is_dark:
            # Dark mode colors
            bg_color = '#2b2b2b'
            fg_color = '#ffffff'
            frame_bg = '#3c3c3c'
            entry_bg = '#404040'
            entry_fg = '#ffffff'
            select_bg = '#505050'
        else:
            # Light mode colors (default)
            bg_color = '#f0f0f0'
            fg_color = '#000000'
            frame_bg = '#ffffff'
            entry_bg = '#ffffff'
            entry_fg = '#000000'
            select_bg = '#e0e0e0'
        
        try:
            # Update main window
            self.root.configure(bg=bg_color)
            
            # Update all frames
            for widget in self.root.winfo_children():
                self._apply_theme_recursive(widget, bg_color, fg_color, frame_bg, 
                                            entry_bg, entry_fg, select_bg)
            
            # Update spectrum canvas
            if hasattr(self, 'spectrum_canvas'):
                self.spectrum_canvas.configure(bg='#000000' if is_dark else '#000000')
            
            self.log(f"Dark mode: {'enabled' if is_dark else 'disabled'}", "INFO")
        except Exception as e:
            self.log(f"Error applying theme: {e}", "ERROR")
    
    def _apply_theme_recursive(self, widget, bg, fg, frame_bg, entry_bg, entry_fg, select_bg):
        """Recursively apply theme to all widgets"""
        try:
            widget_type = widget.winfo_class()
            
            # Frame-like widgets
            if widget_type in ('Frame', 'Labelframe', 'TFrame', 'TLabelframe'):
                try:
                    widget.configure(bg=frame_bg)
                except:
                    pass
            
            # Label widgets
            elif widget_type in ('Label', 'TLabel'):
                try:
                    widget.configure(bg=frame_bg, fg=fg)
                except:
                    pass
            
            # Text/Entry widgets
            elif widget_type in ('Text', 'Entry', 'TEntry'):
                try:
                    widget.configure(bg=entry_bg, fg=entry_fg, insertbackground=entry_fg)
                except:
                    pass
            
            # Listbox
            elif widget_type == 'Listbox':
                try:
                    widget.configure(bg=entry_bg, fg=entry_fg, selectbackground=select_bg)
                except:
                    pass
            
            # Canvas
            elif widget_type == 'Canvas':
                # Keep spectrum canvas black
                if widget != getattr(self, 'spectrum_canvas', None):
                    try:
                        widget.configure(bg=frame_bg)
                    except:
                        pass
            
            # Recursively apply to children
            for child in widget.winfo_children():
                self._apply_theme_recursive(child, bg, fg, frame_bg, entry_bg, entry_fg, select_bg)
        except:
            pass
        
    def setup_help_tab(self):
        """Setup the help interface"""
        help_text = scrolledtext.ScrolledText(self.help_frame, wrap='word', padx=10, pady=10)
        help_text.pack(fill='both', expand=True)
        
        help_content = """SYMON'S INTERNET RADIO PLAYER v1.6.6
========================================

NEW IN v1.6.0 - MAJOR FEATURE RELEASE:
-------------------------------------
✓ NEW: Track Splitter - Split recordings into individual track files!
✓ NEW: Automatic track extraction from metadata
✓ NEW: ID3 tag support (artist/title)
✓ NEW: Organized by Station/Date folders
✓ NEW: Progress indicator during splitting
✓ Option to keep or delete original file
✓ Creates professional music library from recordings

NEW IN v1.5.12:
--------------
✓ FIXED: Metadata now updates more frequently (every 3 seconds)
✓ FIXED: GUI shows current track properly
✓ FIXED: Track info text file captures more track changes
✓ Periodic logging now every 2 minutes (was 5 minutes)
✓ Forced fresh metadata parsing
✓ Better track change detection


✓ Silent mode flag properly tracked and maintained

✓ FIXED: Recordings start immediately without user interaction
✓ Scheduled recordings complete silently in background
✓ Manual recordings still show completion messages
✓ Better user experience for automated recordings

NEW IN v1.5.8:
--------------
✓ FIXED: "Record Only" now truly silent (audio muted)
✓ FIXED: Track info now captures periodic updates every 5 minutes
✓ FIXED: Better track logging prevents duplicates
✓ "Record Only" schedules no longer play audio through speakers
✓ Comprehensive track info even with unchanging metadata

NEW IN v1.5.7:
--------------
✓ FIXED: Recordings now run for full scheduled duration
✓ FIXED: No more duplicate MP3 files created
✓ FIXED: Track info text files now created properly
✓ FIXED: FFmpeg process no longer restarts inappropriately
✓ Improved connection loss detection (6-second delay)

NEW IN v1.5.6:
--------------
✓ FIXED: Scheduler waits for stream to start before recording
✓ FIXED: No more "please start playing" error during scheduled recordings  
✓ FIXED: Stop Recording button now stops station for "Record Only" schedules
✓ FIXED: Improved scheduler reliability and timing

NEW IN v1.5.5:
--------------
✓ FIXED: Scheduled "Record Only" now stops station after recording
✓ FIXED: Duplicate recording starts prevented
✓ FIXED: Timed recordings now stop properly at specified time
✓ FIXED: Stop Recording button now works for scheduled recordings
✓ Scheduler behavior clarified in UI

NEW IN v1.5.4:
--------------
✓ MAJOR FIX: Recording now PAUSES during disconnection, RESUMES when reconnected
✓ No more silent gaps in recordings
✓ FFmpeg restarts automatically when stream reconnects
✓ Timer accounts for pause time (recording time = actual audio captured)
✓ Status shows "Recording PAUSED" during disconnection
✓ Perfect recordings even with unstable connections

NEW IN v1.5.3:
--------------
✓ FIXED: Auto-reconnect now runs indefinitely during recordings
✓ Recording continues even if stream temporarily drops
✓ Connection attempts unlimited until recording ends
✓ Better reliability for long/overnight recordings

NEW IN v1.5.2:
--------------
✓ FIXED: Scheduler now starts playing station before recording
✓ "Record Only" schedules now work correctly
✓ All schedule actions now start playback automatically

NEW IN v1.5.1:
--------------
✓ FIXED: Recording now creates proper MP3 files (not zero-byte files)
✓ Uses FFmpeg for reliable recording (with urllib fallback)
✓ Better error handling for recording failures
✓ Improved recording quality and stability

NEW IN v1.5:
------------
✓ Pre-loaded with popular rock radio stations
✓ Export stations to text file
✓ Import stations from text file
✓ Easy backup and sharing of station lists
✓ Added Nordic Lodge Copenhagen (Chill/Downtempo)

FEATURES:
---------
✓ Stream internet radio stations
✓ Record audio to MP3 files  
✓ Track information logging
✓ Auto-split long recordings
✓ Timed recordings
✓ Schedule recordings with day-of-week filtering
✓ Real-time metadata display
✓ Stream status monitoring
✓ Audio equalizer
✓ Auto-reconnect
✓ Station management with import/export (NEW!)
✓ System tray integration
✓ Background operation

STATION MANAGEMENT (NEW):
-------------------------
The app now comes pre-loaded with popular rock stations:
- Planet Rock (UK)
- Absolute Classic Rock (UK)
- Kerrang! Radio (UK)
- Radio Paradise Rock Mix (US)
- Nordic Lodge Copenhagen (Denmark) - Downtempo/Chill
- 1.FM Classic Rock (International)

Export Stations:
1. Click "Export Stations" button
2. Choose where to save the file
3. File contains all station names and URLs
4. Use for backup or sharing with others

Import Stations:
1. Click "Import Stations" button
2. Select a station list file (.txt)
3. Choose to overwrite or skip existing stations
4. New stations are added automatically

Station File Format:
The text file uses a simple format:
  Station Name | Stream URL

Example:
  Planet Rock | https://edge-bauerall-01-gos2.sharp-stream.com/planetrock.mp3
  My Local Station | http://stream.example.com/radio.mp3

Lines starting with # are comments and ignored.

RECORDING:
----------
All recordings are saved to a "recordings" subfolder in the 
application directory for easy organization.

IMPORTANT - FFmpeg Required:
Recording requires FFmpeg to be installed on your system.
- Ubuntu/Debian: sudo apt-get install ffmpeg
- If FFmpeg is not found, the app will try an alternative method
- For best results, install FFmpeg before recording

Standard Recording:
1. Start playing a station
2. Click "Start Recording"
3. Recording saves to recordings folder with timestamp
4. Click "Stop Recording" when done
5. Track information is saved to a .txt file

Auto-Split Recording:
1. Check "Auto-split recordings every X minutes"
2. Set split duration (e.g., 60 minutes)
3. Start recording
4. New files created automatically at intervals
5. Perfect for long recordings or overnight sessions

Recording Files:
- All files saved in "recordings" subfolder
- Audio: filename_YYYYMMDD_HHMMSS.mp3
- With auto-split: filename_YYYYMMDD_HHMMSS_partN.mp3
- Track Info: filename_YYYYMMDD_HHMMSS.txt (or _partN.txt)
- Recordings folder created automatically on first use
- Recording PAUSES during disconnection, RESUMES when reconnected
- Timer adjusted for pause time (you get full audio duration)

STREAM STATUS:
--------------
The Player tab shows:
- Connection Status: Connected/Reconnecting/Failed
- Bitrate: Streaming quality in kbps
- Status changes color: Green (OK), Orange (Reconnecting), Red (Failed)

AUDIO TAB:
----------
Equalizer:
- 10-band EQ from 60Hz to 16kHz
- 8 presets: Flat, Rock, Pop, Classical, Jazz, Speech, Bass Boost, Treble Boost
- Manual adjustment of individual bands

Connection Settings:
- Enable/disable auto-reconnect
- Set retry attempts and delays
- Automatic recovery from connection issues
- IMPORTANT: During recording, reconnection attempts are UNLIMITED
- Recording will continue even if stream temporarily drops
- Auto-reconnect keeps trying until recording ends or you stop it

TIPS:
-----
• "Record Only" schedules play during recording, then stop station (NEW!)
• Use "Play and Record" to keep station playing after recording (NEW!)
• Recording pauses during disconnection, resumes automatically
• No more silent gaps in your recordings
• Timer adjusted for pause time - you get full duration
• Auto-reconnect runs indefinitely during recordings
• Long recordings are now resilient to temporary connection drops
• Scheduler automatically starts playback before recording
• Export stations regularly for backup
• Share station lists with other users
• Import/export maintains all your favorite stations
• All recordings saved to "recordings" subfolder
• Use auto-split for recordings over 1 hour
• Monitor stream status for connection quality
• Try different EQ presets for optimal sound

VERSION HISTORY:
----------------
v1.6.0 (Current) - MAJOR FEATURE RELEASE:
- NEW: Track Splitter feature - split recordings into individual tracks
- NEW: Automatic track extraction from metadata timestamps
- NEW: ID3 tag support with artist and title information
- NEW: Files organized in Station/Date folder structure
- NEW: Progress indicator shows splitting status
- NEW: Option to keep or delete original recording
- NEW: Creates professional music library from radio recordings
- Requires: mutagen library for ID3 tags (optional)

v1.6.0:
- FIXED: Metadata updates more frequently (every 3 seconds vs 5)
- FIXED: GUI displays current track properly
- FIXED: Track info captures more track changes
- Periodic logging reduced to 2 minutes (from 5 minutes)
- Forced fresh metadata parsing with network flag
- Better track change detection and logging

v1.5.11:
- FIXED: "Play and Record" no longer blocked after "Record Only"
- FIXED: is_recording flag properly cleared between schedules
- FIXED: TypeError when _recording_complete called with None path
- FIXED: Recursive call loop in _recording_complete
- Better state management for consecutive schedules
- Schedules can now run back-to-back without conflicts

v1.5.10:
- FIXED: "Record Only" stays silent for entire recording duration
- FIXED: Volume no longer restored during auto-reconnection
- FIXED: Silent mode persists through entire recording session
- Added silent_mode_active flag for proper state tracking
- change_volume now respects silent mode
- Reconnection preserves silent mode state

v1.5.9:
- FIXED: Scheduled recordings no longer show blocking messages
- FIXED: Recordings start without requiring user clicks
- Scheduled recordings complete silently
- Manual recordings still show completion dialogs
- Better unattended recording experience

v1.5.8:
- FIXED: "Record Only" now truly silent (audio muted during recording)
- FIXED: Track info captures periodic updates every 5 minutes
- FIXED: Better track logging avoids duplicates
- "Record Only" schedules operate silently
- Comprehensive track info even when metadata unchanging

v1.5.7:
- FIXED: Recordings run for full scheduled duration
- FIXED: No duplicate MP3 files created
- FIXED: Track info files created properly
- FIXED: FFmpeg doesn't restart inappropriately
- Improved disconnect detection (6-second delay prevents false positives)
- Better recording stability

v1.5.6:
- FIXED: Scheduler now waits for stream to start before recording
- FIXED: No more "please start playing" error messages
- FIXED: Stop Recording button stops station for "Record Only"
- FIXED: Better synchronization between playback and recording start
- Improved scheduler timing and reliability

v1.5.5:
- FIXED: "Record Only" schedules now stop station after recording
- FIXED: Duplicate recording starts prevented
- FIXED: Timed recordings stop properly at specified time
- FIXED: Stop Recording button works for scheduled recordings
- Improved scheduler reliability and behavior

v1.5.4:
- MAJOR FIX: Recording pauses during disconnection, resumes on reconnection
- FFmpeg process restarts automatically when stream reconnects
- Timer adjusted for pause time (you get full recording duration)
- Status displays "Recording PAUSED" during disconnection
- No more silent gaps in recordings
- Perfect quality even with unstable connections

v1.5.3:
- FIXED: Auto-reconnect runs indefinitely during recordings
- Recording survives temporary connection drops
- Unlimited reconnection attempts while recording
- Better status display during reconnection
- Improved reliability for scheduled/timed recordings

v1.5.2:
- FIXED: Scheduler now starts playback before recording
- "Record Only" schedules work correctly
- All scheduled actions start station automatically
- Increased startup wait time for better reliability

v1.5.1:
- FIXED: Recording creates proper MP3 files (not zero-byte)
- Uses FFmpeg for reliable recording
- Improved error handling and fallback methods
- Better recording stability

v1.5:
- Pre-loaded with popular rock stations
- Added station export to text file
- Added station import from text file
- Easy backup and sharing of stations
- Added Nordic Lodge Copenhagen
- Improved station management

v1.4:
- Added auto-split recording feature
- Added stream quality indicator
- Added equalizer with presets
- Added auto-reconnect
- Fixed: Recordings save to "recordings" subfolder

v1.3:
- Added track information logging
- Updated application title

v1.2:
- Added scheduling
- System tray integration

v1.1:
- Added recording functionality

v1.0:
- Initial release

ABOUT:
------
Symon's Internet Radio Player v1.5.9
Built with Python, Tkinter, VLC, and FFmpeg
Recording requires FFmpeg (sudo apt-get install ffmpeg)
"""
        
        help_text.insert('1.0', help_content)
        help_text.config(state='disabled')
        
    def load_stations(self):
        """Load stations from JSON file with default stations"""
        # Default stations to pre-load
        default_stations = {
            "Planet Rock": "https://edge-bauerall-01-gos2.sharp-stream.com/planetrock.mp3",
            "Absolute Classic Rock": "https://edge-bauerall-01-gos2.sharp-stream.com/absoluteclassicrock.mp3",
            "Kerrang! Radio": "https://edge-bauerall-01-gos2.sharp-stream.com/kerrang.mp3",
            "Radio Paradise - Rock Mix (192k)": "http://stream.radioparadise.com/rock-192",
            "Radio Paradise - Rock Mix (128k)": "http://stream.radioparadise.com/rock-128",
            "Nordic Lodge Copenhagen": "http://radio.streemlion.com:1160/stream",
            "1.FM Classic Rock": "http://stream.1fm.com/crock"
        }
        
        if os.path.exists(self.stations_file):
            try:
                with open(self.stations_file, 'r') as f:
                    loaded_stations = json.load(f)
                    # If file exists but is empty, use defaults
                    if not loaded_stations:
                        return default_stations
                    return loaded_stations
            except:
                # If file is corrupt, use defaults
                return default_stations
        else:
            # No file exists, create with defaults
            with open(self.stations_file, 'w') as f:
                json.dump(default_stations, f, indent=2)
            return default_stations
    
    def save_stations(self):
        """Save stations to JSON file"""
        with open(self.stations_file, 'w') as f:
            json.dump(self.stations, f, indent=2)
    
    def load_schedules(self):
        """Load schedules from JSON file"""
        if os.path.exists(self.schedule_file):
            try:
                with open(self.schedule_file, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []
    
    def save_schedules(self):
        """Save schedules to JSON file"""
        with open(self.schedule_file, 'w') as f:
            json.dump(self.schedules, f, indent=2)
    
    def update_station_list(self):
        """Update the station combo box"""
        station_names = list(self.stations.keys())
        self.station_combo['values'] = station_names
        if station_names and not self.station_combo.get():
            self.station_combo.set(station_names[0])
    
    def update_station_listbox(self):
        """Update the station listbox"""
        self.station_listbox.delete(0, tk.END)
        for name in sorted(self.stations.keys()):
            self.station_listbox.insert(tk.END, name)
    
    def play_station(self, station_name=None, silent_mode=False):
        """Play the selected radio station"""
        if station_name is None:
            station_name = self.station_combo.get()
        
        if not station_name:
            messagebox.showwarning("No Station", "Please select a station first.")
            return
        
        if station_name not in self.stations:
            messagebox.showerror("Error", f"Station '{station_name}' not found.")
            self.log(f"Station not found: {station_name}", "ERROR")
            return
        
        url = self.stations[station_name]
        self.current_station = station_name
        
        try:
            media = self.instance.media_new(url)
            self.player.set_media(media)
            self.player.play()
            
            # Set silent mode flag and mute if needed
            self.silent_mode_active = silent_mode
            
            # Mute if silent mode (for record-only schedules)
            if silent_mode:
                self.player.audio_set_volume(0)
            else:
                self.change_volume(self.volume_scale.get())
            
            # Apply equalizer if enabled (only if not silent)
            if self.eq_enable_var.get() and not silent_mode:
                self.apply_eq_preset(None)
            
            self.update_metadata_display(f"Station: {station_name}\nLoading track info...")
            self.last_successful_play = time.time()
            
            # Start bandwidth monitoring
            self.bandwidth_monitor_active = True
            self.log(f"Started playing: {station_name} (Silent: {silent_mode})", "INFO")
            
        except Exception as e:
            messagebox.showerror("Playback Error", f"Could not play station: {str(e)}")
            self.log(f"Playback error for {station_name}: {str(e)}", "ERROR")
    
    def stop_station(self):
        """Stop playback"""
        station_name = self.current_station
        self.player.stop()
        self.current_station = None
        self.last_successful_play = None
        self.stream_status = "Disconnected"
        self.status_label.config(text="Disconnected", foreground="gray")
        self.bitrate_label.config(text="Unknown")
        self.update_metadata_display("Playback stopped.")
        self.silent_mode_active = False  # Clear silent mode flag
        
        # Stop bandwidth monitoring
        self.bandwidth_monitor_active = False
        self.log(f"Stopped playing: {station_name}", "INFO")
        
        if self.is_recording:
            self.stop_recording()
    
    def update_volume(self, value):
        """Update volume and display percentage"""
        volume = int(float(value))
        if hasattr(self, 'volume_label'):
            self.volume_label.config(text=f"{volume}%")
        self.change_volume(value)
    
    def change_volume(self, value):
        """Change playback volume"""
        # Don't change volume if in silent mode
        if not self.silent_mode_active:
            self.player.audio_set_volume(int(float(value)))
    
    def start_metadata_update(self):
        """Start the metadata update thread"""
        def update_loop():
            last_periodic_log = time.time()
            while True:
                if self.player.is_playing():
                    self.update_metadata()
                    
                    # Periodic logging during recording (every 2 minutes)
                    if self.is_recording:
                        current_time = time.time()
                        if current_time - last_periodic_log >= 120:  # 2 minutes
                            # Force a log entry even if metadata hasn't changed
                            if self.current_metadata:
                                self.log_track_info(f"{self.current_metadata} [Periodic Update]")
                            last_periodic_log = current_time
                
                time.sleep(3)  # Check every 3 seconds instead of 5
        
        thread = threading.Thread(target=update_loop, daemon=True)
        thread.start()
    
    def update_metadata(self):
        """Update the metadata display"""
        try:
            media = self.player.get_media()
            if media:
                # Force fresh parse with async flag
                media.parse_with_options(vlc.MediaParseFlag.network, 0)
                
                title = media.get_meta(vlc.Meta.Title) or "Unknown"
                artist = media.get_meta(vlc.Meta.Artist) or "Unknown"
                now_playing = media.get_meta(vlc.Meta.NowPlaying) or ""
                
                if now_playing:
                    metadata = f"Now Playing: {now_playing}"
                elif artist != "Unknown" and title != "Unknown":
                    metadata = f"Artist: {artist}\nTrack: {title}"
                else:
                    metadata = f"Track: {title}"
                
                # Store the current metadata and check for changes
                if metadata != self.current_metadata:
                    self.current_metadata = metadata
                    
                    # Log track info if recording
                    if self.is_recording:
                        self.log_track_info(metadata)
                
                display_text = f"Station: {self.current_station}\n{metadata}"
                self.update_metadata_display(display_text)
        except Exception as e:
            pass
    
    def log_track_info(self, metadata):
        """Log track information to the text file"""
        if self.current_track_info_file:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            duration = ""
            if self.record_start_time:
                elapsed = datetime.now() - self.record_start_time
                duration = f" (Recording: {str(elapsed).split('.')[0]})"
            
            entry = f"[{timestamp}]{duration}\n{metadata}\n{'-'*50}\n"
            
            # Avoid duplicate consecutive entries
            if not self.track_info_list or self.track_info_list[-1] != entry:
                self.track_info_list.append(entry)
    
    def save_track_info_file(self):
        """Save all track information to the text file"""
        if self.current_track_info_file and self.track_info_list:
            try:
                with open(self.current_track_info_file, 'w', encoding='utf-8') as f:
                    f.write(f"TRACK INFORMATION LOG\n")
                    f.write(f"Station: {self.current_station}\n")
                    f.write(f"Recording started: {self.record_start_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Recording ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    if self.auto_split_var.get():
                        f.write(f"Part: {self.current_split_number}\n")
                    f.write(f"{'='*50}\n\n")
                    
                    for entry in self.track_info_list:
                        f.write(entry + "\n")
            except Exception as e:
                print(f"Error saving track info: {e}")
    
    def update_metadata_display(self, text):
        """Update the metadata text widget"""
        self.metadata_text.config(state='normal')
        self.metadata_text.delete('1.0', tk.END)
        self.metadata_text.insert('1.0', text)
        self.metadata_text.config(state='disabled')
    
    def create_spectrum_bars(self):
        """Create the spectrum analyzer bars"""
        # Will create bars dynamically based on canvas width
        pass  # Bars created in update_spectrum
    
    def start_spectrum_analyzer(self):
        """Start the spectrum analyzer update loop"""
        import random
        import math
        
        def update_spectrum():
            while True:
                try:
                    # Get canvas width dynamically
                    canvas_width = self.spectrum_canvas.winfo_width()
                    if canvas_width <= 1:
                        canvas_width = 600  # Default
                    
                    canvas_height = 50
                    mode = self.spectrum_mode.get() if hasattr(self, 'spectrum_mode') else "bars"
                    
                    if self.player.is_playing():
                        if mode == "bars":
                            # Traditional bar graph
                            bar_width = (canvas_width / self.num_bars) - 1
                            
                            for i in range(self.num_bars):
                                # Smooth animation
                                target = random.randint(10, canvas_height - 5) + math.sin(i * 0.2) * 8
                                self.spectrum_heights[i] = self.spectrum_heights[i] * 0.7 + target * 0.3
                                
                                height = int(self.spectrum_heights[i])
                                x = i * (canvas_width / self.num_bars)
                                
                                # Color gradient
                                if height < 15:
                                    color = '#00ff00'
                                elif height < 30:
                                    color = '#88ff00'
                                elif height < 40:
                                    color = '#ffff00'
                                else:
                                    color = '#ff8800'
                                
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
                        
                        elif mode == "wave":
                            # Waveform display - flowing sine wave
                            self.spectrum_canvas.delete('wave')
                            
                            points = []
                            time_offset = time.time() * 2  # Animate the wave
                            
                            for i in range(self.num_bars):
                                # Create flowing sine wave with random variation
                                wave_val = math.sin((i * 0.15) + time_offset) * 15
                                noise = random.uniform(-3, 3)
                                target = wave_val + noise
                                
                                # Smooth transition
                                self.spectrum_heights[i] = self.spectrum_heights[i] * 0.7 + target * 0.3
                                
                                x = i * (canvas_width / self.num_bars)
                                y = (canvas_height / 2) + self.spectrum_heights[i]
                                points.extend([x, y])
                            
                            if len(points) >= 4:  # Need at least 2 points
                                self.spectrum_canvas.create_line(*points, fill='#00ff00',
                                                                width=3, smooth=True, tags='wave')
                        
                        elif mode == "blocks":
                            # Block/LED style
                            block_width = (canvas_width / self.num_bars) - 2
                            block_height = 4
                            
                            # Initialize spectrum_bars as list of lists if needed
                            if not self.spectrum_bars or not isinstance(self.spectrum_bars[0] if self.spectrum_bars else None, list):
                                self.spectrum_bars = [[] for _ in range(self.num_bars)]
                            
                            for i in range(self.num_bars):
                                target = random.randint(2, 10)
                                self.spectrum_heights[i] = self.spectrum_heights[i] * 0.6 + target * 0.4
                                
                                num_blocks = int(self.spectrum_heights[i])
                                x = i * (canvas_width / self.num_bars)
                                
                                # Clear old blocks for this column
                                if i < len(self.spectrum_bars):
                                    if isinstance(self.spectrum_bars[i], list):
                                        for item in self.spectrum_bars[i]:
                                            try:
                                                self.spectrum_canvas.delete(item)
                                            except:
                                                pass
                                    self.spectrum_bars[i] = []
                                else:
                                    while len(self.spectrum_bars) <= i:
                                        self.spectrum_bars.append([])
                                
                                # Draw blocks from bottom
                                for b in range(num_blocks):
                                    y = canvas_height - (b * (block_height + 1)) - block_height
                                    
                                    if b < 3:
                                        color = '#00ff00'
                                    elif b < 6:
                                        color = '#ffff00'
                                    else:
                                        color = '#ff0000'
                                    
                                    try:
                                        block = self.spectrum_canvas.create_rectangle(
                                            x, y, x + block_width, y + block_height,
                                            fill=color, outline=''
                                        )
                                        self.spectrum_bars[i].append(block)
                                    except:
                                        pass
                    
                    else:
                        # Decay when not playing
                        for i in range(self.num_bars):
                            self.spectrum_heights[i] *= 0.85
                        
                        # Dim display
                        if mode == "bars":
                            for i, bar in enumerate(self.spectrum_bars):
                                if isinstance(bar, int):
                                    height = int(self.spectrum_heights[i])
                                    x = i * (canvas_width / self.num_bars)
                                    bar_width = (canvas_width / self.num_bars) - 1
                                    self.spectrum_canvas.coords(bar, x, canvas_height - height,
                                                               x + bar_width, canvas_height)
                                    self.spectrum_canvas.itemconfig(bar, fill='#002200')
                        elif mode == "wave":
                            self.spectrum_canvas.delete('wave')
                        elif mode == "blocks":
                            for blocks in self.spectrum_bars:
                                if isinstance(blocks, list):
                                    for block in blocks:
                                        self.spectrum_canvas.delete(block)
                    
                except Exception as e:
                    pass
                
                time.sleep(0.05)  # 20 FPS
        
        thread = threading.Thread(target=update_spectrum, daemon=True)
        thread.start()
    
    def toggle_recording(self):
        """Toggle recording on/off"""
        if self.is_recording:
            self.stop_recording()
        else:
            self.start_recording()
    
    def start_recording(self, duration_minutes=None, scheduled_record_only=False):
        """Start recording the current stream"""
        # Prevent duplicate recording starts
        if self.is_recording:
            print("Already recording - ignoring duplicate start request")
            return
        
        if not self.player.is_playing():
            messagebox.showwarning("Not Playing", "Please start playing a station first.")
            return
        
        if not self.current_station:
            messagebox.showwarning("No Station", "No station currently playing.")
            return
        
        # Track if this is a scheduled record-only
        self.scheduled_record_only = scheduled_record_only
        
        # Generate base filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c for c in self.current_station if c.isalnum() or c in (' ', '-', '_')).rstrip()
        
        # Check if auto-split is enabled
        self.auto_split_enabled = self.auto_split_var.get()
        if self.auto_split_enabled:
            try:
                self.split_duration_minutes = int(self.split_duration_var.get())
            except:
                self.split_duration_minutes = 60
            self.current_split_number = 1
            base_filename = f"{safe_name}_{timestamp}_part{self.current_split_number}"
        else:
            base_filename = f"{safe_name}_{timestamp}"
        
        # Create full paths in recordings directory
        self.current_recording_file = os.path.join(self.recordings_dir, f"{base_filename}.mp3")
        self.current_track_info_file = os.path.join(self.recordings_dir, f"{base_filename}.txt")
        
        # Initialize track info list
        self.track_info_list = []
        self.record_start_time = datetime.now()
        
        # Log initial track info
        if self.current_metadata:
            self.log_track_info(self.current_metadata)
        
        # Get current media URL
        media = self.player.get_media()
        url = media.get_mrl() if media else None
        
        if not url:
            messagebox.showerror("Error", "Could not get stream URL.")
            return
        
        self.is_recording = True
        self.record_timer_duration = duration_minutes
        self.log(f"Recording started: {self.current_station} -> {os.path.basename(self.current_recording_file)}", "INFO")
        
        # Start recording thread
        self.record_thread = threading.Thread(
            target=self._record_stream, 
            args=(url, self.current_recording_file, duration_minutes, safe_name, timestamp),
            daemon=True
        )
        self.record_thread.start()
        
        # Start timer display thread
        self.update_recording_timer()
        
        # Update UI
        self.record_btn.config(text="⏹ Stop Recording")
        filename_only = os.path.basename(self.current_recording_file)
        status_text = f"Recording to {filename_only}"
        if duration_minutes:
            status_text += f"\n(Timer: {duration_minutes} min)"
        if self.auto_split_enabled:
            status_text += f"\n(Auto-split: {self.split_duration_minutes} min)"
        self.record_status.config(text=status_text, foreground="red")
    
    def update_recording_timer(self):
        """Update recording time remaining display"""
        def timer_loop():
            while self.is_recording:
                try:
                    if self.record_start_time and self.record_timer_duration:
                        # Calculate elapsed and remaining time
                        elapsed = (datetime.now() - self.record_start_time).total_seconds()
                        total_seconds = self.record_timer_duration * 60
                        remaining_seconds = total_seconds - elapsed
                        
                        if remaining_seconds > 0:
                            # Format as HH:MM:SS or MM:SS
                            hours = int(remaining_seconds // 3600)
                            minutes = int((remaining_seconds % 3600) // 60)
                            seconds = int(remaining_seconds % 60)
                            
                            if hours > 0:
                                time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                            else:
                                time_str = f"{minutes:02d}:{seconds:02d}"
                            
                            self.root.after(0, lambda: self.record_timer_label.config(
                                text=f"Time remaining: {time_str}"
                            ))
                        else:
                            self.root.after(0, lambda: self.record_timer_label.config(text=""))
                    else:
                        # No timer, show elapsed time
                        if self.record_start_time:
                            elapsed = (datetime.now() - self.record_start_time).total_seconds()
                            hours = int(elapsed // 3600)
                            minutes = int((elapsed % 3600) // 60)
                            seconds = int(elapsed % 60)
                            
                            if hours > 0:
                                time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                            else:
                                time_str = f"{minutes:02d}:{seconds:02d}"
                            
                            self.root.after(0, lambda: self.record_timer_label.config(
                                text=f"Recording: {time_str}"
                            ))
                    
                    time.sleep(1)
                except:
                    break
        
        threading.Thread(target=timer_loop, daemon=True).start()
    
    def _record_stream(self, url, filename, duration_minutes, base_name, timestamp):
        """Record stream with automatic reconnection handling (runs in separate thread)"""
        try:
            import subprocess
            
            # Recording state tracking
            process = None
            recording_paused = False
            pause_start_time = None
            total_pause_time = 0
            last_playing_check = time.time()
            consecutive_not_playing = 0
            
            # Try ffmpeg first
            try:
                # Record for specified duration or until stopped
                start_time = time.time()
                split_start_time = start_time
                
                # Start initial FFmpeg process
                ffmpeg_cmd = [
                    'ffmpeg',
                    '-i', url,
                    '-acodec', 'libmp3lame',
                    '-ab', '128k',
                    '-f', 'mp3',
                    '-y',
                    filename
                ]
                
                try:
                    process = subprocess.Popen(
                        ffmpeg_cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                except Exception as e:
                    print(f"FFmpeg start error: {e}")
                    self.root.after(0, lambda: messagebox.showerror(
                        "Recording Error",
                        f"Failed to start recording: {str(e)}"
                    ))
                    self.is_recording = False
                    return
                
                while self.is_recording:
                    current_time = time.time()
                    
                    # Check if player is actually playing (stream connected)
                    # Only check every 2 seconds to avoid over-checking
                    if current_time - last_playing_check >= 2:
                        is_playing = self.player.is_playing()
                        last_playing_check = current_time
                        
                        if not is_playing:
                            consecutive_not_playing += 1
                        else:
                            consecutive_not_playing = 0
                        
                        # Only consider it a disconnect after 3 consecutive checks (6 seconds)
                        if consecutive_not_playing >= 3 and not recording_paused:
                            # Stream dropped - pause recording
                            recording_paused = True
                            pause_start_time = current_time
                            
                            # Terminate FFmpeg process
                            if process:
                                try:
                                    process.terminate()
                                    process.wait(timeout=2)
                                except:
                                    pass
                            
                            # Update status to show paused
                            self.root.after(0, lambda: self.record_status.config(
                                text=f"Recording PAUSED\nWaiting for reconnection...\n{os.path.basename(self.current_recording_file)}",
                                foreground="orange"
                            ))
                        
                        # Stream reconnected - resume recording
                        elif consecutive_not_playing == 0 and recording_paused:
                            # Calculate pause duration
                            if pause_start_time:
                                pause_duration = current_time - pause_start_time
                                total_pause_time += pause_duration
                                pause_start_time = None
                            
                            recording_paused = False
                            
                            # Create new file for resumed recording (can't append to MP3)
                            resume_suffix = f"_resume{int(current_time - start_time)}"
                            base_without_ext = filename.rsplit('.', 1)[0]
                            resume_filename = f"{base_without_ext}{resume_suffix}.mp3"
                            
                            # Update current recording file
                            old_file = self.current_recording_file
                            self.current_recording_file = resume_filename
                            
                            # Get current URL
                            current_url = self.player.get_media().get_mrl() if self.player.get_media() else url
                            
                            # Start new FFmpeg process
                            ffmpeg_cmd = [
                                'ffmpeg',
                                '-i', current_url,
                                '-acodec', 'libmp3lame',
                                '-ab', '128k',
                                '-f', 'mp3',
                                '-y',
                                resume_filename
                            ]
                            
                            try:
                                process = subprocess.Popen(
                                    ffmpeg_cmd,
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL
                                )
                                
                                # Update status
                                self.root.after(0, lambda: self.record_status.config(
                                    text=f"Recording resumed\n{os.path.basename(resume_filename)}",
                                    foreground="red"
                                ))
                            except Exception as e:
                                print(f"FFmpeg resume error: {e}")
                                time.sleep(2)
                                continue
                    
                    # Check if we need to split (only when actively recording)
                    if self.auto_split_enabled and not recording_paused:
                        # Adjust elapsed time by subtracting pause time
                        adjusted_time = current_time - split_start_time - total_pause_time
                        split_elapsed = adjusted_time / 60
                        
                        if split_elapsed >= self.split_duration_minutes:
                            # Stop current recording
                            if process:
                                process.terminate()
                                process.wait(timeout=5)
                            self.save_track_info_file()
                            
                            # Start new split
                            self.current_split_number += 1
                            new_filename = os.path.join(self.recordings_dir, f"{base_name}_{timestamp}_part{self.current_split_number}.mp3")
                            new_track_file = os.path.join(self.recordings_dir, f"{base_name}_{timestamp}_part{self.current_split_number}.txt")
                            
                            self.current_recording_file = new_filename
                            self.current_track_info_file = new_track_file
                            self.track_info_list = []
                            
                            if self.current_metadata:
                                self.log_track_info(self.current_metadata)
                            
                            # Reset for new split
                            process = None
                            recording_paused = False
                            split_start_time = current_time
                            total_pause_time = 0
                            
                            filename_only = os.path.basename(new_filename)
                            self.root.after(0, lambda: self.record_status.config(
                                text=f"Recording to {filename_only}\n(Part {self.current_split_number})",
                                foreground="red"
                            ))
                    
                    # Check timer duration (adjusted for pause time)
                    if duration_minutes:
                        adjusted_elapsed = (current_time - start_time - total_pause_time) / 60
                        
                        if adjusted_elapsed >= duration_minutes:
                            self.is_recording = False
                            break
                        
                        # Update status with remaining time
                        remaining = (duration_minutes * 60) - (current_time - start_time - total_pause_time)
                        mins, secs = divmod(int(remaining), 60)
                        filename_only = os.path.basename(self.current_recording_file)
                        
                        if recording_paused:
                            status = f"Recording PAUSED\nWaiting for reconnection...\n{filename_only}"
                        else:
                            status = f"Recording to {filename_only}\nTime remaining: {mins:02d}:{secs:02d}"
                            if self.auto_split_enabled:
                                status += f"\n(Part {self.current_split_number})"
                        
                        self.root.after(0, lambda s=status: self.record_status.config(
                            text=s, 
                            foreground="orange" if recording_paused else "red"
                        ))
                    
                    time.sleep(1)
                
                # Stop recording
                if process:
                    process.terminate()
                    process.wait(timeout=5)
                self.save_track_info_file()
                
                # Always call completion for timed recordings
                if duration_minutes:
                    self.is_recording = False
                    self.root.after(0, self._recording_complete)
                
            except FileNotFoundError:
                # ffmpeg not found, fall back to urllib method
                self.root.after(0, lambda: messagebox.showinfo(
                    "FFmpeg Required",
                    "FFmpeg is not installed. Installing it will enable recording.\n\n"
                    "Ubuntu/Debian: sudo apt-get install ffmpeg\n"
                    "Trying alternative method..."
                ))
                
                # Try urllib method as fallback (simpler, no reconnection handling)
                import urllib.request
                
                start_time = time.time()
                split_start_time = start_time
                
                with urllib.request.urlopen(url) as response:
                    with open(filename, 'wb') as out_file:
                        while self.is_recording:
                            current_time = time.time()
                            
                            # Check if we need to split
                            if self.auto_split_enabled:
                                split_elapsed = (current_time - split_start_time) / 60
                                
                                if split_elapsed >= self.split_duration_minutes:
                                    out_file.close()
                                    self.save_track_info_file()
                                    
                                    self.current_split_number += 1
                                    new_filename = os.path.join(self.recordings_dir, f"{base_name}_{timestamp}_part{self.current_split_number}.mp3")
                                    new_track_file = os.path.join(self.recordings_dir, f"{base_name}_{timestamp}_part{self.current_split_number}.txt")
                                    
                                    self.current_recording_file = new_filename
                                    self.current_track_info_file = new_track_file
                                    self.track_info_list = []
                                    
                                    if self.current_metadata:
                                        self.log_track_info(self.current_metadata)
                                    
                                    out_file = open(new_filename, 'wb')
                                    split_start_time = current_time
                                    
                                    filename_only = os.path.basename(new_filename)
                                    self.root.after(0, lambda: self.record_status.config(
                                        text=f"Recording to {filename_only}\n(Part {self.current_split_number})",
                                        foreground="red"
                                    ))
                            
                            # Check timer
                            if duration_minutes:
                                total_elapsed = (current_time - start_time) / 60
                                if total_elapsed >= duration_minutes:
                                    self.is_recording = False
                                    break
                                
                                remaining = (duration_minutes * 60) - (current_time - start_time)
                                mins, secs = divmod(int(remaining), 60)
                                filename_only = os.path.basename(self.current_recording_file)
                                status = f"Recording to {filename_only}\nTime remaining: {mins:02d}:{secs:02d}"
                                if self.auto_split_enabled:
                                    status += f"\n(Part {self.current_split_number})"
                                self.root.after(0, lambda s=status: self.record_status.config(text=s, foreground="red"))
                            
                            # Read chunks
                            chunk = response.read(8192)
                            if not chunk:
                                break
                            out_file.write(chunk)
                
                self.save_track_info_file()
                if duration_minutes and self.is_recording:
                    self.is_recording = False
                    self.root.after(0, self._recording_complete)
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Recording Error", f"Error during recording: {str(e)}"))
            self.is_recording = False
    
    def stop_recording(self):
        """Stop the current recording"""
        if self.is_recording:
            was_scheduled_record_only = self.scheduled_record_only
            
            self.is_recording = False
            self.log(f"Recording stopped: {os.path.basename(self.current_recording_file) if self.current_recording_file else 'unknown'}", "INFO")
            self.save_track_info_file()
            
            if self.record_thread:
                self.record_thread.join(timeout=2)
            
            self._recording_complete()
            
            # If this was a scheduled "record only", stop the station
            if was_scheduled_record_only:
                self.stop_station()
                self.scheduled_record_only = False
    
    def _recording_complete(self):
        """Handle recording completion"""
        self.record_btn.config(text="⏺ Start Recording")
        
        # Clear timer display
        if hasattr(self, 'record_timer_label'):
            self.record_timer_label.config(text="")
        
        # Check if recording file path is valid
        if self.current_recording_file and os.path.exists(self.current_recording_file):
            file_size = os.path.getsize(self.current_recording_file)
            size_mb = file_size / (1024 * 1024)
            track_info_exists = self.current_track_info_file and os.path.exists(self.current_track_info_file)
            
            filename_only = os.path.basename(self.current_recording_file)
            status_msg = f"Recording saved:\n{filename_only} ({size_mb:.2f} MB)"
            if track_info_exists:
                trackinfo_only = os.path.basename(self.current_track_info_file)
                status_msg += f"\nTrack info: {trackinfo_only}"
            if self.auto_split_enabled and self.current_split_number > 1:
                status_msg += f"\nTotal parts: {self.current_split_number}"
            status_msg += f"\n\nLocation: {self.recordings_dir}"
            
            self.record_status.config(text=status_msg, foreground="green")
            
            # Only show messagebox for manual recordings, not scheduled ones
            if not self.scheduled_record_only:
                messagebox.showinfo("Recording Complete", status_msg)
        elif self.current_recording_file:
            # File path was set but file doesn't exist
            self.record_status.config(text="Recording failed - file not created", foreground="red")
            # Only show error for manual recordings
            if not self.scheduled_record_only:
                messagebox.showerror("Recording Failed", "Recording file was not created.")
        else:
            # No recording file path - likely already cleaned up
            self.record_status.config(text="Ready to record", foreground="gray")
        
        self.current_recording_file = None
        self.current_track_info_file = None
        self.track_info_list = []
        self.current_split_number = 1
        
        # Make sure is_recording is cleared
        self.is_recording = False
        
        # Stop station if this was a scheduled "record only"
        # Clear flag BEFORE calling stop_station to avoid recursion
        if self.scheduled_record_only:
            self.scheduled_record_only = False
            self.stop_station()
    
    def show_timer_dialog(self):
        """Show dialog for timed recording"""
        if not self.player.is_playing():
            messagebox.showwarning("Not Playing", "Please start playing a station first.")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Timed Recording")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Set recording duration:").pack(pady=10)
        
        time_frame = ttk.Frame(dialog)
        time_frame.pack(pady=10)
        
        ttk.Label(time_frame, text="Minutes:").grid(row=0, column=0, padx=5)
        minutes_var = tk.StringVar(value="60")
        minutes_entry = ttk.Entry(time_frame, textvariable=minutes_var, width=10)
        minutes_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(time_frame, text="Seconds:").grid(row=1, column=0, padx=5)
        seconds_var = tk.StringVar(value="0")
        seconds_entry = ttk.Entry(time_frame, textvariable=seconds_var, width=10)
        seconds_entry.grid(row=1, column=1, padx=5)
        
        def start_timed_recording():
            try:
                minutes = int(minutes_var.get())
                seconds = int(seconds_var.get())
                total_minutes = minutes + (seconds / 60)
                
                if total_minutes <= 0:
                    messagebox.showerror("Invalid Time", "Duration must be greater than 0.")
                    return
                
                dialog.destroy()
                self.start_recording(duration_minutes=total_minutes)
                
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter valid numbers.")
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="Start Recording", command=start_timed_recording).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)
    
    def add_station(self):
        """Add a new station"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Station")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Station Name:").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        name_entry = ttk.Entry(dialog, width=40)
        name_entry.grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Stream URL:").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        url_entry = ttk.Entry(dialog, width=40)
        url_entry.grid(row=1, column=1, padx=10, pady=5)
        
        def save_station():
            name = name_entry.get().strip()
            url = url_entry.get().strip()
            
            if not name or not url:
                messagebox.showerror("Error", "Please enter both name and URL.")
                return
            
            if name in self.stations:
                messagebox.showerror("Error", "Station name already exists.")
                return
            
            self.stations[name] = url
            self.save_stations()
            self.update_station_list()
            self.update_station_listbox()
            dialog.destroy()
            messagebox.showinfo("Success", f"Station '{name}' added successfully.")
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=10)
        
        ttk.Button(btn_frame, text="Save", command=save_station).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)
    
    def edit_station(self):
        """Edit selected station"""
        selection = self.station_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a station to edit.")
            return
        
        name = self.station_listbox.get(selection[0])
        url = self.stations[name]
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Station")
        dialog.geometry("400x150")
        dialog.transient(self.root)
        dialog.grab_set()
        
        ttk.Label(dialog, text="Station Name:").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        name_entry = ttk.Entry(dialog, width=40)
        name_entry.insert(0, name)
        name_entry.grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Stream URL:").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        url_entry = ttk.Entry(dialog, width=40)
        url_entry.insert(0, url)
        url_entry.grid(row=1, column=1, padx=10, pady=5)
        
        def save_changes():
            new_name = name_entry.get().strip()
            new_url = url_entry.get().strip()
            
            if not new_name or not new_url:
                messagebox.showerror("Error", "Please enter both name and URL.")
                return
            
            if new_name != name and new_name in self.stations:
                messagebox.showerror("Error", "Station name already exists.")
                return
            
            del self.stations[name]
            self.stations[new_name] = new_url
            self.save_stations()
            self.update_station_list()
            self.update_station_listbox()
            dialog.destroy()
            messagebox.showinfo("Success", "Station updated successfully.")
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=10)
        
        ttk.Button(btn_frame, text="Save", command=save_changes).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)
    
    def delete_station(self):
        """Delete selected station"""
        selection = self.station_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a station to delete.")
            return
        
        name = self.station_listbox.get(selection[0])
        
        if messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete '{name}'?"):
            del self.stations[name]
            self.save_stations()
            self.update_station_list()
            self.update_station_listbox()
            messagebox.showinfo("Success", f"Station '{name}' deleted successfully.")
    
    def add_schedule(self):
        """Add a new schedule"""
        self._show_schedule_dialog()
    
    def edit_schedule(self):
        """Edit selected schedule"""
        selection = self.schedule_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a schedule to edit.")
            return
        
        item = self.schedule_tree.item(selection[0])
        schedule_id = int(item['text'])
        
        # Find the schedule
        schedule = None
        for s in self.schedules:
            if s.get('id') == schedule_id:
                schedule = s
                break
        
        if schedule:
            self._show_schedule_dialog(schedule)
    
    def _show_schedule_dialog(self, schedule=None):
        """Show dialog for adding/editing schedule"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Schedule" if schedule else "Add Schedule")
        dialog.geometry("450x550")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Time
        ttk.Label(dialog, text="Time (HH:MM):").grid(row=0, column=0, sticky='w', padx=10, pady=5)
        time_frame = ttk.Frame(dialog)
        time_frame.grid(row=0, column=1, sticky='w', padx=10, pady=5)
        
        hour_var = tk.StringVar(value=schedule['time'].split(':')[0] if schedule else "09")
        minute_var = tk.StringVar(value=schedule['time'].split(':')[1] if schedule else "00")
        
        ttk.Entry(time_frame, textvariable=hour_var, width=5).pack(side='left')
        ttk.Label(time_frame, text=":").pack(side='left')
        ttk.Entry(time_frame, textvariable=minute_var, width=5).pack(side='left')
        
        # Duration
        ttk.Label(dialog, text="Duration (minutes):").grid(row=1, column=0, sticky='w', padx=10, pady=5)
        duration_var = tk.StringVar(value=str(schedule['duration']) if schedule else "60")
        ttk.Entry(dialog, textvariable=duration_var, width=10).grid(row=1, column=1, sticky='w', padx=10, pady=5)
        
        # Station
        ttk.Label(dialog, text="Station:").grid(row=2, column=0, sticky='w', padx=10, pady=5)
        station_combo = ttk.Combobox(dialog, values=list(self.stations.keys()), width=30, state='readonly')
        if schedule:
            station_combo.set(schedule['station'])
        elif self.stations:
            station_combo.set(list(self.stations.keys())[0])
        station_combo.grid(row=2, column=1, sticky='w', padx=10, pady=5)
        
        # Days of week
        ttk.Label(dialog, text="Days of Week:").grid(row=3, column=0, sticky='nw', padx=10, pady=5)
        days_frame = ttk.Frame(dialog)
        days_frame.grid(row=3, column=1, sticky='w', padx=10, pady=5)
        
        days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        day_vars = {}
        
        for i, day in enumerate(days):
            var = tk.BooleanVar(value=schedule and day in schedule.get('days', []))
            day_vars[day] = var
            ttk.Checkbutton(days_frame, text=day, variable=var).grid(row=i, column=0, sticky='w')
        
        ttk.Label(days_frame, text="(leave all unchecked for every day)", 
                 font=('TkDefaultFont', 8, 'italic')).grid(row=len(days), column=0, sticky='w', pady=5)
        
        # Action
        ttk.Label(dialog, text="Action:").grid(row=4, column=0, sticky='w', padx=10, pady=5)
        action_var = tk.StringVar(value=schedule['action'] if schedule else "record")
        action_frame = ttk.Frame(dialog)
        action_frame.grid(row=4, column=1, sticky='w', padx=10, pady=5)
        
        ttk.Radiobutton(action_frame, text="Play Only", variable=action_var, value="play").pack(anchor='w')
        ttk.Radiobutton(action_frame, text="Record Only", variable=action_var, value="record").pack(anchor='w')
        ttk.Radiobutton(action_frame, text="Play and Record", variable=action_var, value="both").pack(anchor='w')
        
        # Alarm Clock option
        ttk.Label(dialog, text="Alarm Clock:").grid(row=5, column=0, sticky='w', padx=10, pady=5)
        alarm_var = tk.BooleanVar(value=schedule.get('alarm_clock', False) if schedule else False)
        alarm_check = ttk.Checkbutton(dialog, text="Use as alarm clock (gradual wake-up)", 
                                     variable=alarm_var)
        alarm_check.grid(row=5, column=1, sticky='w', padx=10, pady=5)
        
        ttk.Label(dialog, text="(Volume will gradually increase from 0%)", 
                 font=('TkDefaultFont', 8, 'italic'), foreground='gray').grid(row=6, column=1, sticky='w', padx=10)
        
        def save_schedule():
            try:
                hour = int(hour_var.get())
                minute = int(minute_var.get())
                duration = int(duration_var.get())
                
                if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                    messagebox.showerror("Invalid Time", "Please enter valid time (00:00 - 23:59).")
                    return
                
                if duration <= 0:
                    messagebox.showerror("Invalid Duration", "Duration must be greater than 0.")
                    return
                
                station = station_combo.get()
                if not station:
                    messagebox.showerror("No Station", "Please select a station.")
                    return
                
                # Get selected days
                selected_days = [day for day, var in day_vars.items() if var.get()]
                
                new_schedule = {
                    'time': f"{hour:02d}:{minute:02d}",
                    'duration': duration,
                    'station': station,
                    'days': selected_days,
                    'action': action_var.get(),
                    'alarm_clock': alarm_var.get()
                }
                
                if schedule:
                    new_schedule['id'] = schedule['id']
                    # Replace existing schedule
                    for i, s in enumerate(self.schedules):
                        if s.get('id') == schedule['id']:
                            self.schedules[i] = new_schedule
                            break
                else:
                    # Add new schedule with unique ID
                    new_schedule['id'] = max([s.get('id', 0) for s in self.schedules], default=0) + 1
                    self.schedules.append(new_schedule)
                
                self.save_schedules()
                self.update_schedule_tree()
                dialog.destroy()
                messagebox.showinfo("Success", "Schedule saved successfully.")
                
            except ValueError:
                messagebox.showerror("Invalid Input", "Please enter valid numbers.")
        
        # Buttons at bottom (row 7)
        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=20)
        
        ttk.Button(btn_frame, text="Save", command=save_schedule).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)
    
    def delete_schedule(self):
        """Delete selected schedule"""
        selection = self.schedule_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a schedule to delete.")
            return
        
        item = self.schedule_tree.item(selection[0])
        schedule_id = int(item['text'])
        
        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this schedule?"):
            self.schedules = [s for s in self.schedules if s.get('id') != schedule_id]
            self.save_schedules()
            self.update_schedule_tree()
            messagebox.showinfo("Success", "Schedule deleted successfully.")
    
    def update_schedule_tree(self):
        """Update the schedule tree view"""
        # Clear existing items
        for item in self.schedule_tree.get_children():
            self.schedule_tree.delete(item)
        
        # Add schedules
        for schedule in sorted(self.schedules, key=lambda x: x['time']):
            days_str = ', '.join(schedule.get('days', [])) if schedule.get('days') else 'Every day'
            
            self.schedule_tree.insert('', 'end', 
                                     text=str(schedule.get('id', '')),
                                     values=(
                                         schedule['time'],
                                         f"{schedule['duration']} min",
                                         schedule['station'],
                                         days_str,
                                         schedule['action'].capitalize()
                                     ))
    
    def start_schedule_checker(self):
        """Start the schedule checker thread"""
        self.schedule_running = True
        
        def check_schedules():
            while self.schedule_running:
                now = datetime.now()
                current_time = now.strftime("%H:%M")
                current_day = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][now.weekday()]
                
                for schedule in self.schedules:
                    if schedule['time'] == current_time:
                        # Check if this schedule should run today
                        days = schedule.get('days', [])
                        if not days or current_day in days:
                            # Check if not already running
                            if not hasattr(schedule, '_running') or not schedule['_running']:
                                schedule['_running'] = True
                                self.execute_schedule(schedule)
                                
                                # Reset after duration
                                def reset_schedule(s):
                                    time.sleep(60)
                                    s['_running'] = False
                                
                                threading.Thread(target=reset_schedule, args=(schedule,), daemon=True).start()
                
                time.sleep(30)
        
        self.schedule_thread = threading.Thread(target=check_schedules, daemon=True)
        self.schedule_thread.start()
    
    def execute_schedule(self, schedule):
        """Execute a scheduled action"""
        def run():
            station = schedule['station']
            action = schedule['action']
            duration = schedule['duration']
            is_alarm = schedule.get('alarm_clock', False)
            
            # Check if already recording - don't start duplicate
            if self.is_recording:
                print(f"Schedule skipped - already recording")
                return
            
            # Determine if this is record-only (needs silent mode)
            is_record_only = (action == 'record')
            
            # For alarm clock, start at 0 volume
            if is_alarm:
                # Store current volume to restore later if needed
                original_volume = self.volume_scale.get()
                self.root.after(0, lambda: self.volume_scale.set(0))
                self.root.after(0, lambda: self.update_volume(0))
            
            # Always play the station first (needed for recording)
            # Use silent mode (muted) for record-only BUT NOT for alarm clock
            self.root.after(0, lambda: self.play_station(station, silent_mode=(is_record_only and not is_alarm)))
            
            # Wait for stream to actually start playing
            max_wait = 10  # Maximum 10 seconds to wait
            waited = 0
            while not self.player.is_playing() and waited < max_wait:
                time.sleep(0.5)
                waited += 0.5
            
            if not self.player.is_playing():
                print(f"Schedule failed - station didn't start playing")
                return
            
            # If this is an alarm clock, gradually increase volume
            if is_alarm:
                try:
                    wakeup_minutes = int(self.alarm_wakeup_var.get())
                    target_volume = int(self.alarm_volume_var.get())
                except:
                    wakeup_minutes = 10
                    target_volume = 50
                
                # Gradual volume increase
                self.log(f"Alarm clock started: {station}, wake-up over {wakeup_minutes} min to {target_volume}%", "INFO")
                threading.Thread(target=self._gradual_volume_increase, 
                               args=(wakeup_minutes, target_volume), 
                               daemon=True).start()
            
            # Stream is now playing, start recording if needed
            if action in ['record', 'both']:
                # Pass flag to indicate this is a scheduled "record only"
                is_record_only = (action == 'record')
                self.root.after(0, lambda: self.start_recording(
                    duration_minutes=duration, 
                    scheduled_record_only=is_record_only
                ))
                
                # Wait for recording to complete
                # Check every second if recording has stopped
                elapsed = 0
                while self.is_recording and elapsed < (duration * 60) + 30:
                    time.sleep(1)
                    elapsed += 1
                
                # For "record" action (but NOT alarm), stop station after recording completes
                if action == 'record' and not is_alarm:
                    self.root.after(0, self.stop_station)
            
            # If only playing (no recording) and NOT alarm, stop after duration
            elif action == 'play' and not is_alarm:
                time.sleep(duration * 60)
                self.root.after(0, self.stop_station)
            
            # Note: Alarm clock continues playing indefinitely
        
        threading.Thread(target=run, daemon=True).start()
    
    def _gradual_volume_increase(self, wakeup_minutes, target_volume):
        """Gradually increase volume from 0 to target over specified time"""
        total_seconds = wakeup_minutes * 60
        steps = total_seconds  # Update every second
        
        for step in range(steps + 1):
            if not self.player.is_playing():
                break  # Stop if playback stopped
            
            # Calculate current volume (linear increase)
            current_volume = int((step / steps) * target_volume)
            
            # Update volume
            self.root.after(0, lambda v=current_volume: self.volume_scale.set(v))
            self.root.after(0, lambda v=current_volume: self.update_volume(v))
            
            time.sleep(1)  # Wait 1 second between updates
        
        self.log(f"Alarm wake-up complete: reached {target_volume}% volume", "INFO")
    
    def minimize_to_tray(self):
        """Minimize application to system tray"""
        self.root.withdraw()
        self.minimized_to_tray = True
        
        if not self.tray_icon:
            self.create_tray_icon()
    
    def create_tray_icon(self):
        """Create system tray icon"""
        # Create an icon image
        image = Image.new('RGB', (64, 64), color='blue')
        draw = ImageDraw.Draw(image)
        draw.rectangle([16, 16, 48, 48], fill='white')
        draw.polygon([(24, 20), (24, 44), (44, 32)], fill='blue')
        
        menu = pystray.Menu(
            pystray.MenuItem('Show Window', self.show_window),
            pystray.MenuItem('Exit', self.quit_application)
        )
        
        self.tray_icon = pystray.Icon("radio_player", image, "Internet Radio Player", menu)
        
        # Run in separate thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()
    
    def show_window(self):
        """Restore window from tray"""
        self.root.deiconify()
        self.minimized_to_tray = False
    
    def setup_logging(self):
        """Setup detailed error logging"""
        logging.basicConfig(
            filename=self.log_file,
            level=logging.DEBUG,
            format='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def log(self, message, level="INFO"):
        """Log a message to file"""
        try:
            if level == "DEBUG":
                logging.debug(message)
            elif level == "INFO":
                logging.info(message)
            elif level == "WARNING":
                logging.warning(message)
            elif level == "ERROR":
                logging.error(message)
            elif level == "CRITICAL":
                logging.critical(message)
        except Exception as e:
            print(f"Logging error: {e}")
    
    def auto_backup_settings(self):
        """Automatically backup settings daily"""
        try:
            today = datetime.now().date()
            
            # Check if we need a backup
            if self.last_backup_date == today:
                return
            
            # Create timestamped backup filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Backup stations
            if os.path.exists(self.stations_file):
                backup_stations = os.path.join(self.backup_dir, f"stations_{timestamp}.json")
                shutil.copy2(self.stations_file, backup_stations)
                self.log(f"Backed up stations to {backup_stations}", "INFO")
            
            # Backup schedules
            if os.path.exists(self.schedule_file):
                backup_schedule = os.path.join(self.backup_dir, f"schedule_{timestamp}.json")
                shutil.copy2(self.schedule_file, backup_schedule)
                self.log(f"Backed up schedule to {backup_schedule}", "INFO")
            
            # Clean old backups (keep last 7 days)
            self.cleanup_old_backups()
            
            self.last_backup_date = today
            
        except Exception as e:
            self.log(f"Backup error: {e}", "ERROR")
    
    def cleanup_old_backups(self):
        """Remove backups older than 7 days"""
        try:
            cutoff_date = datetime.now() - timedelta(days=7)
            
            for filename in os.listdir(self.backup_dir):
                filepath = os.path.join(self.backup_dir, filename)
                if os.path.isfile(filepath):
                    file_time = datetime.fromtimestamp(os.path.getmtime(filepath))
                    if file_time < cutoff_date:
                        os.remove(filepath)
                        self.log(f"Removed old backup: {filename}", "DEBUG")
        except Exception as e:
            self.log(f"Backup cleanup error: {e}", "ERROR")
    
    def monitor_stream_health(self):
        """Monitor if stream is healthy"""
        try:
            if self.player.is_playing():
                # Check if stream is actually delivering data
                state = self.player.get_state()
                
                if state == vlc.State.Error:
                    self.stream_health_errors += 1
                    self.log(f"Stream error detected (count: {self.stream_health_errors})", "WARNING")
                    
                    if self.stream_health_errors >= 3:
                        self.root.after(0, lambda: self.show_stream_error())
                        self.stream_health_errors = 0
                else:
                    # Stream is healthy, reset error count
                    if self.stream_health_errors > 0:
                        self.stream_health_errors = max(0, self.stream_health_errors - 1)
                
                self.last_stream_check = datetime.now()
        except Exception as e:
            self.log(f"Stream health monitoring error: {e}", "ERROR")
    
    def show_stream_error(self):
        """Show alert for stream problems"""
        if messagebox.askyesno("Stream Problem Detected",
                              f"The stream '{self.current_station}' appears to be offline or having issues.\n\n"
                              "Would you like to try reconnecting?"):
            self.stop_station()
            time.sleep(1)
            self.play_station()
    
    def update_bandwidth_stats(self):
        """Update bandwidth statistics"""
        try:
            if self.player.is_playing() and self.bandwidth_monitor_active:
                # Estimate bandwidth based on bitrate
                # This is approximate since VLC doesn't expose exact byte counts easily
                bitrate_kbps = 128  # Default estimate
                
                # Try to get actual bitrate
                media = self.player.get_media()
                if media:
                    # Estimate from stream info
                    bitrate_kbps = 128  # Conservative estimate
                
                # Calculate bytes per second
                bytes_per_second = (bitrate_kbps * 1024) / 8
                
                # Add to total
                self.bytes_downloaded += bytes_per_second
                
                # Update display
                self.update_bandwidth_display()
        except Exception as e:
            self.log(f"Bandwidth monitoring error: {e}", "ERROR")
    
    def update_bandwidth_display(self):
        """Update bandwidth usage display"""
        try:
            if hasattr(self, 'bandwidth_label'):
                # Calculate total MB
                mb_downloaded = self.bytes_downloaded / (1024 * 1024)
                
                # Calculate session duration
                duration = datetime.now() - self.session_start_time
                hours = duration.total_seconds() / 3600
                
                # Calculate average rate
                if hours > 0:
                    mb_per_hour = mb_downloaded / hours
                    self.bandwidth_label.config(
                        text=f"{mb_downloaded:.1f} MB ({mb_per_hour:.1f} MB/hr)"
                    )
        except Exception as e:
            self.log(f"Bandwidth display error: {e}", "ERROR")
    
    def start_technical_monitoring(self):
        """Start background monitoring tasks"""
        def monitoring_loop():
            while True:
                try:
                    # Auto-backup check (once per hour)
                    self.auto_backup_settings()
                    
                    # Stream health check (every 30 seconds)
                    self.monitor_stream_health()
                    
                    # Bandwidth update (every second when active)
                    if self.bandwidth_monitor_active:
                        self.update_bandwidth_stats()
                    
                    time.sleep(30)  # Check every 30 seconds
                except Exception as e:
                    self.log(f"Monitoring loop error: {e}", "ERROR")
                    time.sleep(30)
        
        thread = threading.Thread(target=monitoring_loop, daemon=True)
        thread.start()
        self.log("Technical monitoring started", "INFO")
    
    def quit_application(self):
        """Quit the application"""
        if self.tray_icon:
            self.tray_icon.stop()
        self.on_closing()
    
    def on_closing(self):
        """Handle window close event"""
        if self.is_recording:
            if messagebox.askyesno("Recording in Progress", 
                                  "A recording is in progress. Stop recording and exit?"):
                self.stop_recording()
            else:
                return
        
        self.schedule_running = False
        self.monitoring = False
        self.player.stop()
        
        if self.tray_icon:
            self.tray_icon.stop()
        
        self.root.destroy()
    
    def refresh_recordings_list(self):
        """Refresh the list of available recordings"""
        self.recordings_listbox.delete(0, tk.END)
        
        # Find all MP3 files in recordings directory that have corresponding .txt files
        if not os.path.exists(self.recordings_dir):
            return
        
        recordings = []
        for file in os.listdir(self.recordings_dir):
            if file.endswith('.mp3'):
                txt_file = file.replace('.mp3', '.txt')
                txt_path = os.path.join(self.recordings_dir, txt_file)
                if os.path.exists(txt_path):
                    mp3_path = os.path.join(self.recordings_dir, file)
                    # Get file info
                    size_mb = os.path.getsize(mp3_path) / (1024 * 1024)
                    recordings.append((file, size_mb, txt_path))
        
        # Sort by name (which includes timestamp)
        recordings.sort(reverse=True)
        
        # Add to listbox
        for filename, size_mb, _ in recordings:
            display = f"{filename} ({size_mb:.1f} MB)"
            self.recordings_listbox.insert(tk.END, display)
        
        if recordings:
            self.split_status.config(text=f"Found {len(recordings)} recordings ready to split", foreground="blue")
        else:
            self.split_status.config(text="No recordings with metadata found", foreground="gray")
    
    def split_selected_recording(self):
        """Split the selected recording into individual tracks"""
        selection = self.recordings_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a recording to split.")
            return
        
        # Get selected filename
        selected_text = self.recordings_listbox.get(selection[0])
        filename = selected_text.split(' (')[0]  # Remove size info
        
        mp3_path = os.path.join(self.recordings_dir, filename)
        txt_path = mp3_path.replace('.mp3', '.txt')
        
        # Confirm action
        msg = f"Split '{filename}' into individual track files?\n\n"
        msg += f"Original file will be {'kept' if self.keep_original_var.get() else 'deleted'}."
        
        if not messagebox.askyesno("Confirm Split", msg):
            return
        
        # Run splitting in separate thread
        thread = threading.Thread(target=self._split_recording_thread, 
                                 args=(mp3_path, txt_path), daemon=True)
        thread.start()
    
    def _split_recording_thread(self, mp3_path, txt_path):
        """Thread function to split recording"""
        try:
            # Parse track info from txt file
            tracks = self.parse_track_info(txt_path)
            
            if len(tracks) < 2:
                self.root.after(0, lambda: messagebox.showinfo(
                    "No Tracks Found",
                    "This recording doesn't have enough track changes to split.\n"
                    "At least 2 different tracks are needed."
                ))
                return
            
            # Create output directory: Station/Date/
            station_name, date_str = self.extract_station_and_date(mp3_path)
            output_base = os.path.join(self.recordings_dir, "Split", station_name, date_str)
            os.makedirs(output_base, exist_ok=True)
            
            # Update UI
            total_tracks = len(tracks)
            self.root.after(0, lambda: self.split_progress.config(maximum=total_tracks))
            self.root.after(0, lambda: self.split_status.config(
                text=f"Splitting {total_tracks} tracks...", foreground="orange"
            ))
            
            # Split each track
            for i, track in enumerate(tracks):
                # Update progress
                self.root.after(0, lambda i=i: self.split_progress.config(value=i))
                self.root.after(0, lambda i=i, t=total_tracks: self.split_status.config(
                    text=f"Splitting track {i+1} of {t}...", foreground="orange"
                ))
                
                # Calculate start and end times
                start_time = track['elapsed_seconds']
                end_time = tracks[i+1]['elapsed_seconds'] if i+1 < len(tracks) else None
                
                # Create safe filename
                safe_title = self.sanitize_filename(track['title'])
                output_file = os.path.join(output_base, f"{i+1:02d}_{safe_title}.mp3")
                
                # Use FFmpeg to extract segment
                self.ffmpeg_split(mp3_path, start_time, end_time, output_file)
                
                # Add ID3 tags if enabled
                if self.add_id3_var.get():
                    self.add_id3_tags(output_file, track.get('artist', ''), track['title'])
            
            # Delete original if requested
            if not self.keep_original_var.get():
                os.remove(mp3_path)
                os.remove(txt_path)
            
            # Update UI
            self.root.after(0, lambda: self.split_progress.config(value=total_tracks))
            self.root.after(0, lambda: self.split_status.config(
                text=f"✓ Split complete! {total_tracks} tracks saved to:\n{output_base}", 
                foreground="green"
            ))
            self.root.after(0, lambda: messagebox.showinfo(
                "Split Complete",
                f"Successfully split recording into {total_tracks} tracks!\n\n"
                f"Location: {output_base}"
            ))
            self.root.after(0, self.refresh_recordings_list)
            
        except Exception as e:
            self.root.after(0, lambda: self.split_status.config(
                text=f"✗ Error: {str(e)}", foreground="red"
            ))
            self.root.after(0, lambda: messagebox.showerror("Split Error", f"Error splitting recording:\n{str(e)}"))
    
    def parse_track_info(self, txt_path):
        """Parse track information from metadata text file"""
        tracks = []
        
        with open(txt_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        for i, line in enumerate(lines):
            # Look for timestamp lines like: [2024-12-30 22:25:59] (Recording: 0:03:48)
            if line.startswith('[') and 'Recording:' in line:
                try:
                    # Extract timestamp and elapsed time
                    parts = line.split('(Recording: ')
                    if len(parts) < 2:
                        continue
                    
                    elapsed_str = parts[1].split(')')[0]  # "0:03:48"
                    
                    # Convert elapsed time to seconds
                    time_parts = elapsed_str.split(':')
                    if len(time_parts) == 3:
                        hours, mins, secs = time_parts
                        elapsed_seconds = int(hours) * 3600 + int(mins) * 60 + int(secs)
                    else:
                        continue
                    
                    # Get track info from next line
                    if i + 1 < len(lines):
                        track_line = lines[i + 1].strip()
                        
                        # Skip periodic updates (we only want actual track changes)
                        if '[Periodic Update]' in track_line:
                            continue
                        
                        # Parse track info
                        artist = ""
                        title = track_line
                        
                        if track_line.startswith('Now Playing: '):
                            track_line = track_line.replace('Now Playing: ', '')
                            # Format: "Song Title - Artist"
                            if ' - ' in track_line:
                                parts = track_line.rsplit(' - ', 1)
                                title = parts[0].strip()
                                artist = parts[1].strip()
                            else:
                                title = track_line
                        elif track_line.startswith('Track: '):
                            title = track_line.replace('Track: ', '')
                        elif track_line.startswith('Artist: '):
                            # Multi-line format
                            artist = track_line.replace('Artist: ', '')
                            if i + 2 < len(lines) and lines[i + 2].startswith('Track: '):
                                title = lines[i + 2].replace('Track: ', '').strip()
                        
                        # Avoid duplicate consecutive tracks
                        if not tracks or tracks[-1]['title'] != title:
                            tracks.append({
                                'elapsed_seconds': elapsed_seconds,
                                'title': title,
                                'artist': artist
                            })
                
                except Exception as e:
                    print(f"Error parsing line {i}: {e}")
                    continue
        
        return tracks
    
    def extract_station_and_date(self, mp3_path):
        """Extract station name and date from filename"""
        # Filename format: StationName_YYYYMMDD_HHMMSS.mp3
        filename = os.path.basename(mp3_path)
        base = filename.replace('.mp3', '')
        
        # Split by underscore
        parts = base.split('_')
        
        if len(parts) >= 2:
            # Last part is time, second-to-last is date
            date_str = parts[-2] if len(parts) >= 2 else "Unknown_Date"
            station_name = '_'.join(parts[:-2]) if len(parts) > 2 else "Unknown_Station"
        else:
            station_name = "Unknown_Station"
            date_str = "Unknown_Date"
        
        return station_name, date_str
    
    def sanitize_filename(self, filename):
        """Create a safe filename from track title"""
        # Remove or replace problematic characters
        filename = filename.replace('/', '_')
        filename = filename.replace('\\', '_')
        filename = filename.replace(':', '_')
        filename = filename.replace('*', '_')
        filename = filename.replace('?', '_')
        filename = filename.replace('"', '_')
        filename = filename.replace('<', '_')
        filename = filename.replace('>', '_')
        filename = filename.replace('|', '_')
        
        # Limit length
        if len(filename) > 100:
            filename = filename[:100]
        
        return filename
    
    def ffmpeg_split(self, input_file, start_seconds, end_seconds, output_file):
        """Use FFmpeg to extract a segment from the MP3"""
        import subprocess
        
        cmd = ['ffmpeg', '-i', input_file]
        
        # Add start time
        cmd.extend(['-ss', str(start_seconds)])
        
        # Add duration if not the last track
        if end_seconds is not None:
            duration = end_seconds - start_seconds
            cmd.extend(['-t', str(duration)])
        
        # Copy audio codec (no re-encoding for speed)
        cmd.extend(['-acodec', 'copy'])
        
        # Overwrite output file
        cmd.extend(['-y', output_file])
        
        # Run FFmpeg
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    def add_id3_tags(self, mp3_file, artist, title):
        """Add ID3 tags to MP3 file"""
        try:
            from mutagen.id3 import ID3, TIT2, TPE1
            
            # Create ID3 tag if doesn't exist
            try:
                tags = ID3(mp3_file)
            except:
                tags = ID3()
            
            # Add title
            if title:
                tags["TIT2"] = TIT2(encoding=3, text=title)
            
            # Add artist
            if artist:
                tags["TPE1"] = TPE1(encoding=3, text=artist)
            
            # Save tags
            tags.save(mp3_file)
            
        except ImportError:
            # mutagen not installed, skip ID3 tagging
            print("Warning: mutagen not installed, skipping ID3 tags")
            pass
        except Exception as e:
            print(f"Error adding ID3 tags: {e}")

def main():
    root = tk.Tk()
    app = InternetRadioPlayer(root)
    root.mainloop()

if __name__ == "__main__":
    main()
