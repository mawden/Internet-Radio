#!/usr/bin/env python3
"""
Simple Internet Radio Player
A basic GUI application to play internet radio streams
"""

import tkinter as tk
from tkinter import ttk, messagebox
import vlc
import threading

class RadioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("Internet Radio Player")
        self.root.geometry("500x470")
        
        # Initialize VLC
        self.instance = vlc.Instance()
        self.player = self.instance.media_player_new()
        self.is_playing = False
        self.current_station = None
        self.metadata_check_id = None
        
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
                self.status_label.config(text=f"Now playing: {station_name}", fg="green")
                self.play_button.config(state="disabled")
                self.stop_button.config(state="normal")
                
                # Set volume
                self.player.audio_set_volume(self.volume_slider.get())
                
                # Start checking for metadata
                self.check_metadata()
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to play stream:\n{str(e)}")
                self.status_label.config(text="Error playing stream", fg="red")
    
    def stop(self):
        if self.is_playing:
            self.player.stop()
            self.is_playing = False
            self.status_label.config(text="Stopped", fg="gray")
            self.play_button.config(state="normal")
            self.stop_button.config(state="disabled")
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
    
    def on_closing(self):
        self.stop()
        self.root.destroy()

def main():
    root = tk.Tk()
    app = RadioPlayer(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()
