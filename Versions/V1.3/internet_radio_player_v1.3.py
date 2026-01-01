#!/usr/bin/env python3
"""
Symon's Internet Radio Player v1.3
A comprehensive internet radio player with recording, scheduling, and metadata tracking
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import vlc
import json
import os
from datetime import datetime, timedelta
import threading
import time
import pystray
from PIL import Image, ImageDraw
from pathlib import Path

class InternetRadioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Symon's Internet Radio v1.3")
        self.root.geometry("900x700")
        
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
        
        # Station management
        self.stations_file = "radio_stations.json"
        self.stations = self.load_stations()
        self.current_station = None
        self.current_metadata = ""
        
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
        
        # Help Tab
        self.help_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.help_frame, text='Help')
        self.setup_help_tab()
        
    def setup_player_tab(self):
        """Setup the main player interface"""
        # Station selection
        station_frame = ttk.LabelFrame(self.player_frame, text="Station Selection", padding=10)
        station_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(station_frame, text="Select Station:").grid(row=0, column=0, sticky='w', padx=5)
        self.station_combo = ttk.Combobox(station_frame, width=40, state='readonly')
        self.station_combo.grid(row=0, column=1, padx=5, pady=5)
        self.update_station_list()
        
        # Playback controls
        control_frame = ttk.Frame(self.player_frame)
        control_frame.pack(pady=10)
        
        self.play_btn = ttk.Button(control_frame, text="▶ Play", command=self.play_station, width=12)
        self.play_btn.grid(row=0, column=0, padx=5)
        
        self.stop_btn = ttk.Button(control_frame, text="⬛ Stop", command=self.stop_station, width=12)
        self.stop_btn.grid(row=0, column=1, padx=5)
        
        # Volume control
        volume_frame = ttk.LabelFrame(self.player_frame, text="Volume", padding=10)
        volume_frame.pack(fill='x', padx=10, pady=5)
        
        self.volume_scale = ttk.Scale(volume_frame, from_=0, to=100, orient='horizontal', 
                                      command=self.change_volume)
        self.volume_scale.set(80)
        self.volume_scale.pack(fill='x', padx=5, pady=5)
        
        # Now Playing display
        playing_frame = ttk.LabelFrame(self.player_frame, text="Now Playing", padding=10)
        playing_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.metadata_text = scrolledtext.ScrolledText(playing_frame, height=8, wrap='word')
        self.metadata_text.pack(fill='both', expand=True)
        self.metadata_text.insert('1.0', 'No station playing...')
        self.metadata_text.config(state='disabled')
        
        # Recording controls
        record_frame = ttk.LabelFrame(self.player_frame, text="Recording", padding=10)
        record_frame.pack(fill='x', padx=10, pady=5)
        
        btn_frame = ttk.Frame(record_frame)
        btn_frame.pack(fill='x')
        
        self.record_btn = ttk.Button(btn_frame, text="⏺ Start Recording", 
                                     command=self.toggle_recording, width=20)
        self.record_btn.grid(row=0, column=0, padx=5, pady=5)
        
        self.record_timer_btn = ttk.Button(btn_frame, text="⏲ Record with Timer", 
                                          command=self.show_timer_dialog, width=20)
        self.record_timer_btn.grid(row=0, column=1, padx=5, pady=5)
        
        self.record_status = ttk.Label(record_frame, text="Not recording", foreground="blue")
        self.record_status.pack(pady=5)
        
        # System tray button
        tray_frame = ttk.Frame(self.player_frame)
        tray_frame.pack(pady=5)
        
        self.tray_btn = ttk.Button(tray_frame, text="Minimize to Tray", 
                                   command=self.minimize_to_tray, width=20)
        self.tray_btn.pack()
        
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
        
    def setup_help_tab(self):
        """Setup the help interface"""
        help_text = scrolledtext.ScrolledText(self.help_frame, wrap='word', padx=10, pady=10)
        help_text.pack(fill='both', expand=True)
        
        help_content = """SYMON'S INTERNET RADIO PLAYER v1.3
========================================

FEATURES:
---------
✓ Stream internet radio stations
✓ Record audio to MP3 files
✓ Track information logging (NEW in v1.3!)
✓ Timed recordings
✓ Schedule recordings with day-of-week filtering
✓ Real-time metadata display
✓ Station management
✓ System tray integration
✓ Background operation

PLAYER TAB:
-----------
- Select a station from the dropdown
- Click Play to start streaming
- Click Stop to stop playback
- Adjust volume with the slider
- View current track information in the "Now Playing" area

RECORDING:
----------
Standard Recording:
1. Start playing a station
2. Click "Start Recording"
3. Recording saves to current directory with timestamp
4. Click "Stop Recording" when done
5. Track information is saved to a .txt file (NEW!)

Timed Recording:
1. Click "Record with Timer"
2. Set the duration (minutes and seconds)
3. Recording stops automatically after the set time
4. Track information is logged throughout the recording

Recording Files (NEW in v1.3):
- Audio: filename_YYYYMMDD_HHMMSS.mp3
- Track Info: filename_YYYYMMDD_HHMMSS.txt
- Both files saved in the same directory

TRACK INFORMATION LOGGING (NEW):
--------------------------------
When recording, the app now creates a companion text file that logs:
- Timestamp of each track change
- Track/artist information
- Station name
- Recording duration

This file uses the same base filename as your MP3 recording but
with a .txt extension, making it easy to match recordings with their
track listings.

STATIONS TAB:
-------------
- View all saved stations
- Add new stations (name and URL required)
- Edit existing stations
- Delete stations
- Double-click to select and play

SCHEDULE TAB:
-------------
Creating a Schedule:
1. Click "Add Schedule"
2. Set the time (24-hour format)
3. Set duration in minutes
4. Select station
5. Choose days of week (optional)
6. Select action (Play, Record, or Both)
7. Click Save

Managing Schedules:
- Edit: Select a schedule and click "Edit Schedule"
- Delete: Select a schedule and click "Delete Schedule"
- Schedules run automatically in the background
- Refresh to see current schedules

Day of Week Filtering:
- Leave all days unchecked = runs every day
- Check specific days = runs only on those days
- Mon=Monday, Tue=Tuesday, Wed=Wednesday, Thu=Thursday,
  Fri=Friday, Sat=Saturday, Sun=Sunday

SYSTEM TRAY:
------------
- Click "Minimize to Tray" to run in background
- Right-click tray icon for options:
  • Show Window - restore the main window
  • Exit - close the application
- Double-click tray icon to restore window
- Application continues playing/recording while in tray

TIPS:
-----
• Test stations before scheduling recordings
• Use the schedule feature for regular shows
• Recordings are saved with timestamp in filename
• Track info files help you identify recorded content
• Check "Now Playing" to verify stream information
• System tray lets you run the player in the background
• Scheduled recordings work even when minimized to tray
• Use day-of-week filters for weekly shows

TROUBLESHOOTING:
----------------
Stream Won't Play:
- Verify the station URL is correct
- Check your internet connection
- Try a different station
- Some streams may be geo-restricted

No Metadata Displayed:
- Not all stations provide metadata
- Metadata updates every 5 seconds
- Some stations only provide station name

Recording Issues:
- Ensure you have write permissions
- Check available disk space
- Verify VLC is properly installed
- Recording quality depends on stream quality

Schedule Not Running:
- Verify the time is correct (24-hour format)
- Check if day-of-week filter matches
- Ensure application is running
- Schedules are checked every minute

VERSION HISTORY:
----------------
v1.3 (Current):
- Added track information logging to text files
- Track info files use same base filename as recordings
- Updated application title to "Symon's Internet Radio"
- Added version number to title bar
- Improved recording file organization

v1.2:
- Added scheduling with day-of-week filtering
- System tray integration
- Schedule management interface
- Background operation support

v1.1:
- Added MP3 recording functionality
- Timed recording feature
- Improved metadata display

v1.0:
- Initial release
- Basic playback functionality
- Station management

ABOUT:
------
Symon's Internet Radio Player v1.3
A comprehensive tool for streaming and recording internet radio
Built with Python, Tkinter, and VLC

For questions or issues, please refer to the troubleshooting
section or check that all dependencies are installed.
"""
        
        help_text.insert('1.0', help_content)
        help_text.config(state='disabled')
        
    def load_stations(self):
        """Load stations from JSON file"""
        if os.path.exists(self.stations_file):
            try:
                with open(self.stations_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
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
    
    def play_station(self, station_name=None):
        """Play the selected radio station"""
        if station_name is None:
            station_name = self.station_combo.get()
        
        if not station_name:
            messagebox.showwarning("No Station", "Please select a station first.")
            return
        
        if station_name not in self.stations:
            messagebox.showerror("Error", f"Station '{station_name}' not found.")
            return
        
        url = self.stations[station_name]
        self.current_station = station_name
        
        try:
            media = self.instance.media_new(url)
            self.player.set_media(media)
            self.player.play()
            self.change_volume(self.volume_scale.get())
            
            self.update_metadata_display(f"Playing: {station_name}\nURL: {url}\n\nLoading metadata...")
            
        except Exception as e:
            messagebox.showerror("Playback Error", f"Could not play station: {str(e)}")
    
    def stop_station(self):
        """Stop playback"""
        self.player.stop()
        self.current_station = None
        self.update_metadata_display("Playback stopped.")
        
        if self.is_recording:
            self.stop_recording()
    
    def change_volume(self, value):
        """Change playback volume"""
        self.player.audio_set_volume(int(float(value)))
    
    def start_metadata_update(self):
        """Start the metadata update thread"""
        def update_loop():
            while True:
                if self.player.is_playing():
                    self.update_metadata()
                time.sleep(5)
        
        thread = threading.Thread(target=update_loop, daemon=True)
        thread.start()
    
    def update_metadata(self):
        """Update the metadata display"""
        try:
            media = self.player.get_media()
            if media:
                media.parse()
                title = media.get_meta(vlc.Meta.Title) or "Unknown"
                artist = media.get_meta(vlc.Meta.Artist) or "Unknown"
                now_playing = media.get_meta(vlc.Meta.NowPlaying) or ""
                
                if now_playing:
                    metadata = f"Now Playing: {now_playing}"
                elif artist != "Unknown" and title != "Unknown":
                    metadata = f"Artist: {artist}\nTrack: {title}"
                else:
                    metadata = f"Track: {title}"
                
                # Store the current metadata
                if metadata != self.current_metadata:
                    self.current_metadata = metadata
                    
                    # Log track info if recording
                    if self.is_recording:
                        self.log_track_info(metadata)
                
                display_text = f"Station: {self.current_station}\n\n{metadata}"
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
    
    def toggle_recording(self):
        """Toggle recording on/off"""
        if self.is_recording:
            self.stop_recording()
        else:
            self.start_recording()
    
    def start_recording(self, duration_minutes=None):
        """Start recording the current stream"""
        if not self.player.is_playing():
            messagebox.showwarning("Not Playing", "Please start playing a station first.")
            return
        
        if not self.current_station:
            messagebox.showwarning("No Station", "No station currently playing.")
            return
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c for c in self.current_station if c.isalnum() or c in (' ', '-', '_')).rstrip()
        base_filename = f"{safe_name}_{timestamp}"
        self.current_recording_file = f"{base_filename}.mp3"
        self.current_track_info_file = f"{base_filename}.txt"
        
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
        
        # Start recording thread
        self.record_thread = threading.Thread(
            target=self._record_stream, 
            args=(url, self.current_recording_file, duration_minutes),
            daemon=True
        )
        self.record_thread.start()
        
        # Update UI
        self.record_btn.config(text="⏹ Stop Recording")
        if duration_minutes:
            self.record_status.config(
                text=f"Recording to {self.current_recording_file}\n(Timer: {duration_minutes} min)",
                foreground="red"
            )
        else:
            self.record_status.config(
                text=f"Recording to {self.current_recording_file}",
                foreground="red"
            )
    
    def _record_stream(self, url, filename, duration_minutes):
        """Record stream using VLC (runs in separate thread)"""
        try:
            # Create a new VLC instance for recording
            record_instance = vlc.Instance('--no-xlib')
            record_player = record_instance.media_player_new()
            
            # Setup media with recording
            media = record_instance.media_new(url)
            media.add_option(f':sout=#transcode{{acodec=mp3,ab=128}}:std{{access=file,mux=raw,dst={filename}}}')
            
            record_player.set_media(media)
            record_player.play()
            
            # Record for specified duration or until stopped
            start_time = time.time()
            
            if duration_minutes:
                end_time = start_time + (duration_minutes * 60)
                while self.is_recording and time.time() < end_time:
                    time.sleep(1)
                    
                    # Update status with remaining time
                    if self.is_recording:
                        elapsed = time.time() - start_time
                        remaining = (duration_minutes * 60) - elapsed
                        mins, secs = divmod(int(remaining), 60)
                        self.record_status.config(
                            text=f"Recording to {filename}\nTime remaining: {mins:02d}:{secs:02d}",
                            foreground="red"
                        )
                
                # Timer finished
                if self.is_recording:
                    self.is_recording = False
                    record_player.stop()
                    self.save_track_info_file()
                    self.root.after(0, self._recording_complete)
            else:
                # Record until manually stopped
                while self.is_recording:
                    time.sleep(1)
                
                record_player.stop()
                self.save_track_info_file()
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Recording Error", f"Error during recording: {str(e)}"))
            self.is_recording = False
    
    def stop_recording(self):
        """Stop the current recording"""
        if self.is_recording:
            self.is_recording = False
            self.save_track_info_file()
            
            if self.record_thread:
                self.record_thread.join(timeout=2)
            
            self._recording_complete()
    
    def _recording_complete(self):
        """Handle recording completion"""
        self.record_btn.config(text="⏺ Start Recording")
        
        if os.path.exists(self.current_recording_file):
            file_size = os.path.getsize(self.current_recording_file)
            size_mb = file_size / (1024 * 1024)
            track_info_exists = os.path.exists(self.current_track_info_file)
            
            status_msg = f"Recording saved:\n{self.current_recording_file} ({size_mb:.2f} MB)"
            if track_info_exists:
                status_msg += f"\nTrack info: {self.current_track_info_file}"
            
            self.record_status.config(text=status_msg, foreground="green")
            messagebox.showinfo("Recording Complete", status_msg)
        else:
            self.record_status.config(text="Recording failed - file not created", foreground="red")
            messagebox.showerror("Recording Failed", "Recording file was not created.")
        
        self.current_recording_file = None
        self.current_track_info_file = None
        self.track_info_list = []
    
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
        dialog.geometry("450x500")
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
                    'action': action_var.get()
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
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=20)
        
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
                                    time.sleep(60)  # Wait a minute before allowing it to run again
                                    s['_running'] = False
                                
                                threading.Thread(target=reset_schedule, args=(schedule,), daemon=True).start()
                
                time.sleep(30)  # Check every 30 seconds
        
        self.schedule_thread = threading.Thread(target=check_schedules, daemon=True)
        self.schedule_thread.start()
    
    def execute_schedule(self, schedule):
        """Execute a scheduled action"""
        def run():
            station = schedule['station']
            action = schedule['action']
            duration = schedule['duration']
            
            # Play the station
            if action in ['play', 'both']:
                self.root.after(0, lambda: self.play_station(station))
                time.sleep(2)  # Wait for stream to start
            
            # Start recording
            if action in ['record', 'both']:
                self.root.after(0, lambda: self.start_recording(duration_minutes=duration))
            
            # If only playing, stop after duration
            if action == 'play':
                time.sleep(duration * 60)
                self.root.after(0, self.stop_station)
        
        threading.Thread(target=run, daemon=True).start()
    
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
        self.player.stop()
        
        if self.tray_icon:
            self.tray_icon.stop()
        
        self.root.destroy()

def main():
    root = tk.Tk()
    app = InternetRadioPlayer(root)
    root.mainloop()

if __name__ == "__main__":
    main()
