#!/usr/bin/env python3
"""
Simple Internet Radio Player
A basic GUI application to play internet radio streams
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import vlc
import threading
import subprocess
import os
from datetime import datetime

class RadioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Internet Radio Player")
        self.root.geometry("600x550")
        
        # Initialize VLC
        self.instance = vlc.Instance()
        self.player = self.instance.media_player_new()
        self.is_playing = False
        self.current_station = None
        self.metadata_check_id = None
        
        # Recording variables
        self.is_recording = False
        self.recording_process = None
        self.recording_filename = None
        self.current_url = None
        self.recording_timer_id = None
        self.recording_start_time = None
        
        # Predefined radio stations
        self.stations = {
            "Nordic Lodge Copenhagen": "http://radio.streemlion.com:1160/stream",
            "Jazz24": "https://live.wostreaming.net/direct/ppm-jazz24aac-ibc1",
            "BBC Radio 1": "http://stream.live.vc.bbcmedia.co.uk/bbc_radio_one",
            "Classical KING FM": "https://classicalking.streamguys1.com/king-fm-mp3",
            "SomaFM Groove Salad": "https://ice1.somafm.com/groovesalad-128-mp3",
            "NTS Radio 1": "https://stream-relay-geo.ntslive.net/stream",
        }
        
        self.create_widgets()
        
    def create_widgets(self):
        # Title
        title_label = tk.Label(
            self.root, 
            text="Internet Radio Player", 
            font=("Arial", 16, "bold")
        )
        title_label.pack(pady=10)
        
        # Station selection frame
        station_frame = tk.LabelFrame(self.root, text="Select Station", padx=10, pady=10)
        station_frame.pack(padx=20, pady=10, fill="both", expand=True)
        
        # Station listbox
        self.station_listbox = tk.Listbox(station_frame, font=("Arial", 11))
        self.station_listbox.pack(fill="both", expand=True)
        
        for station_name in self.stations.keys():
            self.station_listbox.insert(tk.END, station_name)
        
        # Custom URL frame
        url_frame = tk.LabelFrame(self.root, text="Or Enter Custom URL", padx=10, pady=10)
        url_frame.pack(padx=20, pady=10, fill="x")
        
        self.url_entry = tk.Entry(url_frame, font=("Arial", 10))
        self.url_entry.pack(fill="x", pady=5)
        self.url_entry.insert(0, "http://")
        
        # Control buttons frame
        control_frame = tk.Frame(self.root)
        control_frame.pack(pady=10)
        
        self.play_button = tk.Button(
            control_frame,
            text="▶ Play",
            command=self.play,
            width=12,
            height=2,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 10, "bold")
        )
        self.play_button.grid(row=0, column=0, padx=5)
        
        self.stop_button = tk.Button(
            control_frame,
            text="⬛ Stop",
            command=self.stop,
            width=12,
            height=2,
            bg="#f44336",
            fg="white",
            font=("Arial", 10, "bold"),
            state="disabled"
        )
        self.stop_button.grid(row=0, column=1, padx=5)
        
        self.record_button = tk.Button(
            control_frame,
            text="⏺ Record",
            command=self.toggle_record,
            width=12,
            height=2,
            bg="#2196F3",
            fg="white",
            font=("Arial", 10, "bold"),
            state="disabled"
        )
        self.record_button.grid(row=0, column=2, padx=5)
        
        # Recording timer options
        timer_frame = tk.LabelFrame(self.root, text="Auto-Stop Recording After", padx=10, pady=5)
        timer_frame.pack(padx=20, pady=5, fill="x")
        
        self.timer_var = tk.IntVar(value=0)  # 0 means no timer
        
        timer_options_frame = tk.Frame(timer_frame)
        timer_options_frame.pack()
        
        tk.Radiobutton(
            timer_options_frame,
            text="No limit",
            variable=self.timer_var,
            value=0,
            font=("Arial", 9)
        ).grid(row=0, column=0, padx=10, pady=2)
        
        tk.Radiobutton(
            timer_options_frame,
            text="1 hour",
            variable=self.timer_var,
            value=1,
            font=("Arial", 9)
        ).grid(row=0, column=1, padx=10, pady=2)
        
        tk.Radiobutton(
            timer_options_frame,
            text="2 hours",
            variable=self.timer_var,
            value=2,
            font=("Arial", 9)
        ).grid(row=0, column=2, padx=10, pady=2)
        
        tk.Radiobutton(
            timer_options_frame,
            text="3 hours",
            variable=self.timer_var,
            value=3,
            font=("Arial", 9)
        ).grid(row=0, column=3, padx=10, pady=2)
        
        tk.Radiobutton(
            timer_options_frame,
            text="4 hours",
            variable=self.timer_var,
            value=4,
            font=("Arial", 9)
        ).grid(row=0, column=4, padx=10, pady=2)
        
        # Recording time display
        self.recording_time_label = tk.Label(
            timer_frame,
            text="",
            font=("Arial", 9),
            fg="red"
        )
        self.recording_time_label.pack(pady=2)
        
        # Status label
        self.status_label = tk.Label(
            self.root,
            text="Ready to play",
            font=("Arial", 10),
            fg="gray"
        )
        self.status_label.pack(pady=5)
        
        # Metadata display frame
        metadata_frame = tk.LabelFrame(self.root, text="Now Playing", padx=10, pady=10)
        metadata_frame.pack(padx=20, pady=5, fill="x")
        
        self.metadata_label = tk.Label(
            metadata_frame,
            text="No track information available",
            font=("Arial", 9),
            fg="blue",
            wraplength=450,
            justify="left"
        )
        self.metadata_label.pack(fill="x")
        
        # Volume control
        volume_frame = tk.Frame(self.root)
        volume_frame.pack(pady=10)
        
        tk.Label(volume_frame, text="Volume:").pack(side="left", padx=5)
        
        self.volume_slider = tk.Scale(
            volume_frame,
            from_=0,
            to=100,
            orient="horizontal",
            command=self.change_volume,
            length=200
        )
        self.volume_slider.set(70)
        self.volume_slider.pack(side="left")
        
    def play(self):
        # Get URL from either listbox or entry
        url = None
        
        # Check if custom URL is provided
        custom_url = self.url_entry.get().strip()
        if custom_url and custom_url != "http://":
            url = custom_url
            station_name = "Custom Stream"
        else:
            # Get selected station from listbox
            selection = self.station_listbox.curselection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a station or enter a URL")
                return
            
            station_name = self.station_listbox.get(selection[0])
            url = self.stations[station_name]
        
        if url:
            try:
                # Stop current playback if any
                if self.is_playing:
                    self.player.stop()
                
                # Create new media and play
                media = self.instance.media_new(url)
                self.player.set_media(media)
                self.player.play()
                
                # Update UI
                self.is_playing = True
                self.current_station = station_name
                self.current_url = url
                self.status_label.config(text=f"Now playing: {station_name}", fg="green")
                self.play_button.config(state="disabled")
                self.stop_button.config(state="normal")
                self.record_button.config(state="normal")
                
                # Set volume
                self.player.audio_set_volume(self.volume_slider.get())
                
                # Start checking for metadata
                self.check_metadata()
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to play stream:\n{str(e)}")
                self.status_label.config(text="Error playing stream", fg="red")
    
    def stop(self):
        if self.is_playing:
            # Stop recording if active
            if self.is_recording:
                self.stop_recording()
            
            self.player.stop()
            self.is_playing = False
            self.current_url = None
            self.status_label.config(text="Stopped", fg="gray")
            self.play_button.config(state="normal")
            self.stop_button.config(state="disabled")
            self.record_button.config(state="disabled")
            self.metadata_label.config(text="No track information available")
            
            # Cancel metadata checking
            if self.metadata_check_id:
                self.root.after_cancel(self.metadata_check_id)
                self.metadata_check_id = None
    
    def change_volume(self, value):
        if self.player:
            self.player.audio_set_volume(int(value))
    
    def check_metadata(self):
        """Check and display metadata from the stream"""
        if not self.is_playing:
            return
        
        try:
            media = self.player.get_media()
            if media:
                # Try to get various metadata fields
                title = media.get_meta(vlc.Meta.Title)
                artist = media.get_meta(vlc.Meta.Artist)
                now_playing = media.get_meta(vlc.Meta.NowPlaying)
                
                # Build metadata string
                metadata_parts = []
                
                if now_playing:
                    metadata_parts.append(now_playing)
                elif artist and title:
                    metadata_parts.append(f"{artist} - {title}")
                elif title:
                    metadata_parts.append(title)
                
                if metadata_parts:
                    metadata_text = " | ".join(metadata_parts)
                    self.metadata_label.config(text=metadata_text)
                else:
                    self.metadata_label.config(text="No track information available")
        except Exception as e:
            # Silently handle metadata errors
            pass
        
        # Schedule next metadata check (every 5 seconds)
        if self.is_playing:
            self.metadata_check_id = self.root.after(5000, self.check_metadata)
    
    def toggle_record(self):
        """Toggle recording on/off"""
        if self.is_recording:
            self.stop_recording()
        else:
            self.start_recording()
    
    def start_recording(self):
        """Start recording the stream to MP3"""
        if not self.is_playing or not self.current_url:
            messagebox.showwarning("Not Playing", "Please start playing a station first")
            return
        
        try:
            # Create filename with station name and timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            # Clean station name for filename (remove special characters)
            safe_station_name = "".join(c for c in self.current_station if c.isalnum() or c in (' ', '-', '_')).strip()
            safe_station_name = safe_station_name.replace(' ', '_')
            
            # Default to home directory for recordings
            recordings_dir = os.path.expanduser("~/Music/RadioRecordings")
            os.makedirs(recordings_dir, exist_ok=True)
            
            self.recording_filename = os.path.join(
                recordings_dir,
                f"{safe_station_name}_{timestamp}.mp3"
            )
            
            # Use ffmpeg to record the stream
            # Check if ffmpeg is available
            try:
                subprocess.run(['ffmpeg', '-version'], 
                             stdout=subprocess.DEVNULL, 
                             stderr=subprocess.DEVNULL,
                             check=True)
            except (subprocess.CalledProcessError, FileNotFoundError):
                messagebox.showerror(
                    "FFmpeg Not Found",
                    "FFmpeg is required for recording.\n\n"
                    "Install it with:\nsudo apt install ffmpeg"
                )
                return
            
            # Start recording process
            self.recording_process = subprocess.Popen([
                'ffmpeg',
                '-i', self.current_url,
                '-acodec', 'libmp3lame',
                '-ab', '192k',
                '-y',  # Overwrite output file if exists
                self.recording_filename
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            self.is_recording = True
            self.recording_start_time = datetime.now()
            self.record_button.config(text="⏹ Stop Rec", bg="#FF5722")
            self.status_label.config(
                text=f"Recording: {os.path.basename(self.recording_filename)}",
                fg="red"
            )
            
            # Start timer if selected
            timer_hours = self.timer_var.get()
            if timer_hours > 0:
                # Schedule auto-stop after selected hours
                timer_ms = timer_hours * 60 * 60 * 1000  # Convert hours to milliseconds
                self.recording_timer_id = self.root.after(timer_ms, self.auto_stop_recording)
                self.update_recording_time()
            
        except Exception as e:
            messagebox.showerror("Recording Error", f"Failed to start recording:\n{str(e)}")
    
    def stop_recording(self):
        """Stop the current recording"""
        if self.recording_process:
            self.recording_process.terminate()
            try:
                self.recording_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.recording_process.kill()
            
            self.recording_process = None
        
        # Cancel timer if active
        if self.recording_timer_id:
            self.root.after_cancel(self.recording_timer_id)
            self.recording_timer_id = None
        
        self.is_recording = False
        self.recording_start_time = None
        self.record_button.config(text="⏺ Record", bg="#2196F3")
        self.recording_time_label.config(text="")
        
        if self.recording_filename and os.path.exists(self.recording_filename):
            file_size = os.path.getsize(self.recording_filename) / (1024 * 1024)  # MB
            messagebox.showinfo(
                "Recording Saved",
                f"Recording saved to:\n{self.recording_filename}\n\n"
                f"Size: {file_size:.2f} MB"
            )
        
        if self.is_playing:
            self.status_label.config(text=f"Now playing: {self.current_station}", fg="green")
        else:
            self.status_label.config(text="Stopped", fg="gray")
        
        self.recording_filename = None
    
    def auto_stop_recording(self):
        """Automatically stop recording when timer expires"""
        if self.is_recording:
            messagebox.showinfo(
                "Recording Complete",
                f"Recording time limit reached ({self.timer_var.get()} hour(s)).\n"
                "Recording has been saved."
            )
            self.stop_recording()
    
    def update_recording_time(self):
        """Update the recording time display"""
        if not self.is_recording or not self.recording_start_time:
            return
        
        # Calculate elapsed time
        elapsed = datetime.now() - self.recording_start_time
        elapsed_seconds = int(elapsed.total_seconds())
        hours = elapsed_seconds // 3600
        minutes = (elapsed_seconds % 3600) // 60
        seconds = elapsed_seconds % 60
        
        # Calculate remaining time if timer is set
        timer_hours = self.timer_var.get()
        if timer_hours > 0:
            total_seconds = timer_hours * 3600
            remaining_seconds = total_seconds - elapsed_seconds
            if remaining_seconds > 0:
                rem_hours = remaining_seconds // 3600
                rem_minutes = (remaining_seconds % 3600) // 60
                rem_seconds = remaining_seconds % 60
                time_text = f"Recording: {hours:02d}:{minutes:02d}:{seconds:02d} | Remaining: {rem_hours:02d}:{rem_minutes:02d}:{rem_seconds:02d}"
            else:
                time_text = f"Recording: {hours:02d}:{minutes:02d}:{seconds:02d}"
        else:
            time_text = f"Recording: {hours:02d}:{minutes:02d}:{seconds:02d}"
        
        self.recording_time_label.config(text=time_text)
        
        # Schedule next update (every second)
        if self.is_recording:
            self.root.after(1000, self.update_recording_time)
    
    def on_closing(self):
        if self.is_recording:
            self.stop_recording()
        self.stop()
        self.root.destroy()

def main():
    root = tk.Tk()
    app = RadioPlayer(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()
