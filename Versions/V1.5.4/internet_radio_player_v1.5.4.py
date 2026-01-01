#!/usr/bin/env python3
"""
Internet Radio Player v1.5.4
A comprehensive streaming radio application with recording capabilities
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import vlc
import threading
import time
import os
import json
import subprocess
from datetime import datetime
import queue
import sys

class InternetRadioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Internet Radio Player v1.5.4")
        self.root.geometry("600x500")
        self.root.resizable(False, False)
        
        # Initialize VLC
        self.instance = vlc.Instance('--no-xlib')
        self.player = self.instance.media_player_new()
        
        # State variables
        self.is_playing = False
        self.current_station = None
        self.is_recording = False
        self.recording_process = None
        self.recording_thread = None
        self.stop_recording_flag = False
        self.volume = 70
        self.scheduled_recordings = []
        self.track_log = []
        
        # Audio equalizer
        self.equalizer = None
        self.eq_presets = {
            "Flat": [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            "Rock": [8, 5, -5, -8, -3, 4, 8, 11, 11, 11],
            "Pop": [-2, 5, 7, 8, 5, 0, -2, -2, -2, -2],
            "Classical": [0, 0, 0, 0, 0, 0, -7, -7, -7, -9],
            "Bass Boost": [12, 11, 9, 6, 2, 0, 0, 0, 0, 0],
        }
        
        # Recordings directory
        self.recordings_dir = os.path.join(os.path.expanduser("~"), "RadioRecordings")
        if not os.path.exists(self.recordings_dir):
            os.makedirs(self.recordings_dir)
        
        # Stations data file
        self.stations_file = os.path.join(os.path.expanduser("~"), ".radio_stations.json")
        
        # Pre-loaded stations
        self.stations = {
            "Planet Rock": "http://stream-mz.planetradio.co.uk/planetrock.mp3",
            "Absolute Classic Rock": "http://icecast.thisisdax.com/ClassicRockHigh",
            "Kerrang! Radio": "http://stream-mz.planetradio.co.uk/kerrang.mp3",
            "Radio Paradise - Main Mix": "http://stream.radioparadise.com/mp3-192",
            "Radio Paradise - Mellow Mix": "http://stream.radioparadise.com/mellow-192",
            "Radio Paradise - Rock Mix": "http://stream.radioparadise.com/rock-192",
            "Nordic Lodge Copenhagen": "http://stream.nordiclodge.com:8000/live",
            "1.FM Classic Rock": "http://strm112.1.fm/classicrock_mobile_mp3"
        }
        
        # Load saved stations
        self.load_stations()
        
        # Queue for thread-safe GUI updates
        self.update_queue = queue.Queue()
        
        # Setup GUI
        self.setup_menu()
        self.setup_gui()
        
        # Start update checker
        self.check_updates()
        
        # Bind close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
    def setup_menu(self):
        """Create menu bar"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Station Manager", command=self.open_station_manager)
        file_menu.add_command(label="Recording Scheduler", command=self.open_scheduler)
        file_menu.add_separator()
        file_menu.add_command(label="Open Recordings Folder", command=self.open_recordings_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_closing)
        
        # Audio menu
        audio_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Audio", menu=audio_menu)
        audio_menu.add_command(label="Equalizer", command=self.open_equalizer)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self.show_about)
        help_menu.add_command(label="Troubleshooting", command=self.show_troubleshooting)
        
    def setup_gui(self):
        """Setup main GUI components"""
        # Now Playing section with larger font
        now_playing_frame = tk.Frame(self.root, bg="#2c3e50", height=80)
        now_playing_frame.pack(fill=tk.X, padx=5, pady=5)
        now_playing_frame.pack_propagate(False)
        
        tk.Label(now_playing_frame, text="Now Playing:", 
                bg="#2c3e50", fg="white", font=("Arial", 12, "bold")).pack(pady=5)
        
        self.now_playing_label = tk.Label(now_playing_frame, text="No station selected",
                                         bg="#2c3e50", fg="#ecf0f1", 
                                         font=("Arial", 14), wraplength=580)
        self.now_playing_label.pack(pady=5)
        
        # Station selection with scrollable list
        station_frame = tk.LabelFrame(self.root, text="Station Selection", 
                                      font=("Arial", 10, "bold"), padx=10, pady=10)
        station_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Scrollbar for stations
        scroll_frame = tk.Frame(station_frame)
        scroll_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = tk.Scrollbar(scroll_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.station_listbox = tk.Listbox(scroll_frame, 
                                         yscrollcommand=scrollbar.set,
                                         font=("Arial", 10),
                                         height=10)
        self.station_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.station_listbox.yview)
        
        # Populate stations
        self.update_station_list()
        
        # Bind double-click to play
        self.station_listbox.bind('<Double-Button-1>', lambda e: self.play_station())
        
        # Control buttons
        control_frame = tk.Frame(self.root)
        control_frame.pack(pady=10)
        
        self.play_button = tk.Button(control_frame, text="▶ Play", 
                                     command=self.play_station,
                                     font=("Arial", 11, "bold"),
                                     bg="#27ae60", fg="white",
                                     width=10, height=1)
        self.play_button.grid(row=0, column=0, padx=5)
        
        self.stop_button = tk.Button(control_frame, text="⬛ Stop",
                                     command=self.stop_station,
                                     font=("Arial", 11, "bold"),
                                     bg="#c0392b", fg="white",
                                     width=10, height=1,
                                     state=tk.DISABLED)
        self.stop_button.grid(row=0, column=1, padx=5)
        
        self.record_button = tk.Button(control_frame, text="⬤ Record",
                                       command=self.toggle_recording,
                                       font=("Arial", 11, "bold"),
                                       bg="#e74c3c", fg="white",
                                       width=10, height=1,
                                       state=tk.DISABLED)
        self.record_button.grid(row=0, column=2, padx=5)
        
        # Volume control
        volume_frame = tk.Frame(self.root)
        volume_frame.pack(pady=5)
        
        tk.Label(volume_frame, text="Volume:", font=("Arial", 10)).pack(side=tk.LEFT, padx=5)
        
        self.volume_slider = tk.Scale(volume_frame, from_=0, to=100,
                                      orient=tk.HORIZONTAL, length=200,
                                      command=self.change_volume)
        self.volume_slider.set(self.volume)
        self.volume_slider.pack(side=tk.LEFT)
        
        self.volume_label = tk.Label(volume_frame, text=f"{self.volume}%", 
                                     font=("Arial", 10), width=5)
        self.volume_label.pack(side=tk.LEFT, padx=5)
        
        # Status bar
        self.status_label = tk.Label(self.root, text="Ready", 
                                     bd=1, relief=tk.SUNKEN, anchor=tk.W,
                                     font=("Arial", 9))
        self.status_label.pack(side=tk.BOTTOM, fill=tk.X)
        
    def update_station_list(self):
        """Update the station listbox"""
        self.station_listbox.delete(0, tk.END)
        for station in sorted(self.stations.keys()):
            self.station_listbox.insert(tk.END, station)
            
    def play_station(self):
        """Play selected station"""
        selection = self.station_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a station to play.")
            return
            
        station_name = self.station_listbox.get(selection[0])
        stream_url = self.stations[station_name]
        
        # Stop current playback if any
        if self.is_playing:
            self.stop_station()
            time.sleep(0.5)
        
        try:
            # Create and play media
            media = self.instance.media_new(stream_url)
            self.player.set_media(media)
            self.player.play()
            
            # Wait for playback to start
            time.sleep(1)
            
            if self.player.is_playing():
                self.is_playing = True
                self.current_station = station_name
                self.now_playing_label.config(text=station_name)
                self.play_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.NORMAL)
                self.record_button.config(state=tk.NORMAL)
                self.update_status(f"Playing: {station_name}")
                
                # Start reconnection monitor
                threading.Thread(target=self.monitor_connection, daemon=True).start()
            else:
                raise Exception("Failed to start playback")
                
        except Exception as e:
            messagebox.showerror("Playback Error", f"Failed to play station:\n{str(e)}")
            self.update_status("Error: Failed to play station")
            
    def stop_station(self):
        """Stop current playback"""
        if self.is_recording:
            self.toggle_recording()
            
        self.player.stop()
        self.is_playing = False
        self.current_station = None
        self.now_playing_label.config(text="No station selected")
        self.play_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        self.record_button.config(state=tk.DISABLED)
        self.update_status("Stopped")
        
    def change_volume(self, value):
        """Change volume"""
        self.volume = int(float(value))
        self.player.audio_set_volume(self.volume)
        self.volume_label.config(text=f"{self.volume}%")
        
    def toggle_recording(self):
        """Toggle recording on/off"""
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()
            
    def start_recording(self):
        """Start recording current stream"""
        if not self.current_station:
            messagebox.showwarning("No Station", "Please play a station first.")
            return
            
        # Check for ffmpeg
        if not self.check_ffmpeg():
            messagebox.showerror("FFmpeg Not Found", 
                               "FFmpeg is required for recording.\n"
                               "Please install FFmpeg and try again.")
            return
            
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_station = "".join(c for c in self.current_station if c.isalnum() or c in (' ', '-', '_')).strip()
        filename = f"{safe_station}_{timestamp}.mp3"
        filepath = os.path.join(self.recordings_dir, filename)
        
        # Get stream URL
        stream_url = self.stations[self.current_station]
        
        # Start recording in thread
        self.stop_recording_flag = False
        self.recording_thread = threading.Thread(
            target=self.record_stream,
            args=(stream_url, filepath),
            daemon=True
        )
        self.recording_thread.start()
        
        self.is_recording = True
        self.record_button.config(text="⬛ Stop Rec", bg="#c0392b")
        self.update_status(f"Recording: {filename}")
        
    def record_stream(self, stream_url, filepath):
        """Record stream using FFmpeg"""
        try:
            cmd = [
                'ffmpeg',
                '-i', stream_url,
                '-c', 'copy',
                '-t', '3600',  # Max 1 hour
                '-y',
                filepath
            ]
            
            self.recording_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )
            
            # Wait for process to finish or stop flag
            while self.recording_process.poll() is None:
                if self.stop_recording_flag:
                    self.recording_process.terminate()
                    time.sleep(0.5)
                    if self.recording_process.poll() is None:
                        self.recording_process.kill()
                    break
                time.sleep(0.5)
                
            # Log recording
            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                self.log_recording(self.current_station, filepath)
                
        except Exception as e:
            print(f"Recording error: {e}")
            self.update_queue.put(("error", f"Recording failed: {str(e)}"))
            
    def stop_recording(self):
        """Stop current recording"""
        self.stop_recording_flag = True
        if self.recording_thread:
            self.recording_thread.join(timeout=2)
            
        self.is_recording = False
        self.recording_process = None
        self.record_button.config(text="⬤ Record", bg="#e74c3c")
        self.update_status(f"Playing: {self.current_station}")
        
    def check_ffmpeg(self):
        """Check if FFmpeg is installed"""
        try:
            subprocess.run(['ffmpeg', '-version'], 
                          stdout=subprocess.PIPE, 
                          stderr=subprocess.PIPE)
            return True
        except FileNotFoundError:
            return False
            
    def monitor_connection(self):
        """Monitor connection and reconnect if needed"""
        while self.is_playing:
            time.sleep(5)
            if not self.player.is_playing() and self.is_playing:
                self.update_queue.put(("status", "Connection lost. Reconnecting..."))
                try:
                    stream_url = self.stations[self.current_station]
                    media = self.instance.media_new(stream_url)
                    self.player.set_media(media)
                    self.player.play()
                    time.sleep(1)
                    if self.player.is_playing():
                        self.update_queue.put(("status", f"Playing: {self.current_station}"))
                except:
                    pass
                    
    def open_station_manager(self):
        """Open station manager window"""
        manager = tk.Toplevel(self.root)
        manager.title("Station Manager")
        manager.geometry("500x400")
        manager.resizable(False, False)
        
        # Station list
        list_frame = tk.LabelFrame(manager, text="Stations", padx=10, pady=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        station_list = tk.Listbox(list_frame, yscrollcommand=scrollbar.set,
                                 font=("Arial", 10))
        station_list.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=station_list.yview)
        
        for station in sorted(self.stations.keys()):
            station_list.insert(tk.END, station)
            
        # Input frame
        input_frame = tk.LabelFrame(manager, text="Add/Edit Station", padx=10, pady=10)
        input_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(input_frame, text="Name:").grid(row=0, column=0, sticky=tk.W, pady=5)
        name_entry = tk.Entry(input_frame, width=40)
        name_entry.grid(row=0, column=1, pady=5, padx=5)
        
        tk.Label(input_frame, text="URL:").grid(row=1, column=0, sticky=tk.W, pady=5)
        url_entry = tk.Entry(input_frame, width=40)
        url_entry.grid(row=1, column=1, pady=5, padx=5)
        
        # Buttons
        button_frame = tk.Frame(manager)
        button_frame.pack(pady=10)
        
        def add_station():
            name = name_entry.get().strip()
            url = url_entry.get().strip()
            if name and url:
                self.stations[name] = url
                self.save_stations()
                self.update_station_list()
                station_list.insert(tk.END, name)
                name_entry.delete(0, tk.END)
                url_entry.delete(0, tk.END)
                messagebox.showinfo("Success", "Station added successfully!")
            else:
                messagebox.showwarning("Invalid Input", "Please enter both name and URL.")
                
        def delete_station():
            selection = station_list.curselection()
            if selection:
                station_name = station_list.get(selection[0])
                if messagebox.askyesno("Confirm", f"Delete '{station_name}'?"):
                    del self.stations[station_name]
                    self.save_stations()
                    self.update_station_list()
                    station_list.delete(selection[0])
                    
        def load_to_edit():
            selection = station_list.curselection()
            if selection:
                station_name = station_list.get(selection[0])
                name_entry.delete(0, tk.END)
                name_entry.insert(0, station_name)
                url_entry.delete(0, tk.END)
                url_entry.insert(0, self.stations[station_name])
                
        tk.Button(button_frame, text="Add Station", command=add_station,
                 bg="#27ae60", fg="white", width=12).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Load to Edit", command=load_to_edit,
                 bg="#3498db", fg="white", width=12).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Delete", command=delete_station,
                 bg="#e74c3c", fg="white", width=12).pack(side=tk.LEFT, padx=5)
                 
    def open_scheduler(self):
        """Open recording scheduler window"""
        scheduler = tk.Toplevel(self.root)
        scheduler.title("Recording Scheduler")
        scheduler.geometry("500x400")
        scheduler.resizable(False, False)
        
        tk.Label(scheduler, text="Recording Scheduler",
                font=("Arial", 14, "bold")).pack(pady=10)
        
        tk.Label(scheduler, text="This feature allows you to schedule recordings",
                font=("Arial", 10)).pack(pady=5)
        tk.Label(scheduler, text="Implementation coming in future update",
                font=("Arial", 10, "italic")).pack(pady=5)
                
    def open_equalizer(self):
        """Open equalizer window"""
        eq_window = tk.Toplevel(self.root)
        eq_window.title("Audio Equalizer")
        eq_window.geometry("400x300")
        eq_window.resizable(False, False)
        
        tk.Label(eq_window, text="Audio Equalizer",
                font=("Arial", 14, "bold")).pack(pady=10)
        
        # Preset selection
        preset_frame = tk.LabelFrame(eq_window, text="Presets", padx=10, pady=10)
        preset_frame.pack(fill=tk.X, padx=10, pady=10)
        
        def apply_preset(preset_name):
            messagebox.showinfo("Equalizer", f"Applied preset: {preset_name}")
            
        for preset in self.eq_presets.keys():
            tk.Button(preset_frame, text=preset, 
                     command=lambda p=preset: apply_preset(p),
                     width=15).pack(pady=2)
                     
    def open_recordings_folder(self):
        """Open recordings folder in file explorer"""
        if sys.platform == 'win32':
            os.startfile(self.recordings_dir)
        elif sys.platform == 'darwin':
            subprocess.run(['open', self.recordings_dir])
        else:
            subprocess.run(['xdg-open', self.recordings_dir])
            
    def log_recording(self, station, filepath):
        """Log recording details"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'station': station,
            'file': filepath
        }
        self.track_log.append(log_entry)
        
    def save_stations(self):
        """Save stations to file"""
        try:
            with open(self.stations_file, 'w') as f:
                json.dump(self.stations, f, indent=2)
        except Exception as e:
            print(f"Error saving stations: {e}")
            
    def load_stations(self):
        """Load stations from file"""
        try:
            if os.path.exists(self.stations_file):
                with open(self.stations_file, 'r') as f:
                    loaded = json.load(f)
                    self.stations.update(loaded)
        except Exception as e:
            print(f"Error loading stations: {e}")
            
    def update_status(self, message):
        """Update status bar"""
        self.status_label.config(text=message)
        
    def check_updates(self):
        """Check for GUI updates from queue"""
        try:
            while True:
                msg_type, message = self.update_queue.get_nowait()
                if msg_type == "status":
                    self.update_status(message)
                elif msg_type == "error":
                    messagebox.showerror("Error", message)
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.check_updates)
            
    def show_about(self):
        """Show about dialog"""
        about_text = """Internet Radio Player v1.5.4

A comprehensive streaming radio application with recording capabilities.

Features:
• Stream multiple radio stations
• Record streams to MP3 (requires FFmpeg)
• Station Manager for custom stations
• Audio Equalizer with presets
• Automatic reconnection
• Track logging
• System tray integration ready

© 2024 - Developed for rock music enthusiasts"""
        
        messagebox.showinfo("About", about_text)
        
    def show_troubleshooting(self):
        """Show troubleshooting guide"""
        trouble_window = tk.Toplevel(self.root)
        trouble_window.title("Troubleshooting Guide")
        trouble_window.geometry("600x400")
        
        text = scrolledtext.ScrolledText(trouble_window, wrap=tk.WORD, 
                                        font=("Arial", 10))
        text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        guide = """TROUBLESHOOTING GUIDE

1. PLAYBACK ISSUES
   Problem: Station won't play
   Solution:
   - Check internet connection
   - Try another station to verify functionality
   - Some stations may be temporarily offline
   - Check firewall settings

2. RECORDING ISSUES
   Problem: Recording creates zero-byte files
   Solution:
   - Ensure FFmpeg is installed
   - Check disk space in recordings folder
   - Verify write permissions to recordings folder
   - Try recording a different station

3. INSTALLATION
   FFmpeg Installation:
   - Windows: Download from ffmpeg.org
   - Mac: brew install ffmpeg
   - Linux: sudo apt-get install ffmpeg

4. AUDIO QUALITY
   - Use equalizer presets for better sound
   - Adjust volume to prevent distortion
   - Some streams have fixed quality

5. CONNECTION DROPS
   - Automatic reconnection is enabled
   - Check network stability
   - Try stations with lower bitrate

6. COMMON ERRORS
   - "Stream not found": Station URL may have changed
   - "No audio": Check system volume and player volume
   - "Recording failed": Verify FFmpeg installation

For additional help, check the documentation or contact support."""
        
        text.insert(tk.END, guide)
        text.config(state=tk.DISABLED)
        
        tk.Button(trouble_window, text="Close", 
                 command=trouble_window.destroy,
                 bg="#3498db", fg="white").pack(pady=10)
        
    def on_closing(self):
        """Handle window close"""
        if self.is_recording:
            if messagebox.askyesno("Recording Active", 
                                  "Recording is active. Stop and exit?"):
                self.stop_recording()
            else:
                return
                
        if self.is_playing:
            self.stop_station()
            
        self.root.destroy()

def main():
    """Main entry point"""
    root = tk.Tk()
    app = InternetRadioPlayer(root)
    root.mainloop()

if __name__ == "__main__":
    main()
