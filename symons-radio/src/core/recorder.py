"""
Symon's Internet Radio Player v4.0.0 - Recorder
Core recording functionality with FFmpeg and automatic reconnection
"""

import os
import subprocess
import time
import threading
from typing import Optional, Callable
from datetime import datetime
from dataclasses import dataclass
from .utils import sanitize_filename, get_timestamp


@dataclass
class RecordingState:
    """Current state of a recording"""
    is_recording: bool = False
    is_paused: bool = False
    start_time: Optional[float] = None
    pause_start_time: Optional[float] = None
    total_pause_time: float = 0
    current_file: Optional[str] = None
    base_name: Optional[str] = None
    duration_minutes: Optional[int] = None
    # Auto-split settings
    auto_split_enabled: bool = False
    split_duration_minutes: int = 60
    split_count: int = 0
    last_split_time: Optional[float] = None
    # Store URL for split resumption
    url: Optional[str] = None


class Recorder:
    """
    Manages audio stream recording with FFmpeg.
    Handles automatic reconnection, pause/resume, and file management.
    """
    
    def __init__(self, 
                 output_dir: str = "Recordings",
                 bitrate: str = "128k",
                 format: str = "mp3",
                 logger: Optional[Callable] = None):
        """
        Initialize recorder.
        
        Args:
            output_dir: Directory for recordings
            bitrate: Audio bitrate (e.g., "128k", "192k")
            format: Audio format (currently only "mp3")
            logger: Optional logging function
        """
        self.output_dir = output_dir
        self.bitrate = bitrate
        self.format = format
        self.logger = logger
        
        self.state = RecordingState()
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._status_callback: Optional[Callable] = None
        self._split_callback: Optional[Callable] = None

        # Reconnection parameters
        self.reconnect_check_interval = 2  # seconds
        self.reconnect_threshold = 3  # consecutive checks before pause
        
        # Ensure output directory exists
        os.makedirs(output_dir, exist_ok=True)
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def start_recording(self,
                       url: str,
                       station_name: str,
                       duration_minutes: Optional[int] = None,
                       check_playing_callback: Optional[Callable] = None,
                       status_callback: Optional[Callable] = None,
                       split_callback: Optional[Callable] = None,
                       auto_split: bool = False,
                       split_duration_minutes: int = 60) -> bool:
        """
        Start recording a stream.

        Args:
            url: Stream URL
            station_name: Station name for filename
            duration_minutes: Optional duration limit
            check_playing_callback: Callback to check if stream is playing
            status_callback: Callback for status updates (status_text, color)
            split_callback: Callback when split occurs (old_base_name, new_base_name)
            auto_split: Enable auto-split feature
            split_duration_minutes: Duration for each split segment

        Returns:
            True if recording started successfully
        """
        if self.state.is_recording:
            self._log("Already recording", "WARNING")
            return False

        # Generate filename
        safe_station = sanitize_filename(station_name)
        timestamp = get_timestamp()
        base_name = f"{safe_station}_{timestamp}"

        # If auto-split, add part number to filename (no zero-padding like v3.4.4)
        if auto_split:
            filename = os.path.join(self.output_dir, f"{base_name}_part1.{self.format}")
        else:
            filename = os.path.join(self.output_dir, f"{base_name}.{self.format}")

        current_time = time.time()

        # Initialize state
        self.state = RecordingState(
            is_recording=True,
            start_time=current_time,
            current_file=filename,
            base_name=base_name,
            duration_minutes=duration_minutes,
            auto_split_enabled=auto_split,
            split_duration_minutes=split_duration_minutes,
            split_count=1 if auto_split else 0,
            last_split_time=current_time if auto_split else None,
            url=url
        )

        self._status_callback = status_callback
        self._split_callback = split_callback

        # Start recording thread
        self._thread = threading.Thread(
            target=self._record_thread,
            args=(url, filename, check_playing_callback),
            daemon=True
        )
        self._thread.start()

        self._log(f"Recording started: {os.path.basename(filename)}", "INFO")
        return True
    
    def stop_recording(self) -> Optional[str]:
        """
        Stop current recording.
        
        Returns:
            Path to recorded file or None
        """
        if not self.state.is_recording:
            return None
        
        recorded_file = self.state.current_file
        self.state.is_recording = False
        
        # Stop FFmpeg process
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=2)
            except Exception as e:
                self._log(f"Error stopping FFmpeg: {e}", "ERROR")
                try:
                    self._process.kill()
                except:
                    pass
        
        # Wait for thread to finish
        if self._thread:
            self._thread.join(timeout=3)
        
        self._log(f"Recording stopped: {os.path.basename(recorded_file) if recorded_file else 'unknown'}", "INFO")
        return recorded_file
    
    def _record_thread(self, url: str, filename: str, check_playing_callback: Optional[Callable]):
        """
        Main recording thread with reconnection handling.
        
        Args:
            url: Stream URL
            filename: Output filename
            check_playing_callback: Callback to check stream status
        """
        consecutive_not_playing = 0
        last_playing_check = time.time()
        
        try:
            # Start FFmpeg
            if not self._start_ffmpeg(url, filename):
                return
            
            # Recording loop
            while self.state.is_recording:
                current_time = time.time()

                # Check duration limit
                if self.state.duration_minutes:
                    elapsed_minutes = (current_time - self.state.start_time) / 60
                    if elapsed_minutes >= self.state.duration_minutes + 0.5:  # 30 sec buffer
                        self._log("Duration limit reached", "INFO")
                        break

                # Check for auto-split
                if (self.state.auto_split_enabled and
                    self.state.last_split_time and
                    not self.state.is_paused):
                    split_elapsed = (current_time - self.state.last_split_time) / 60
                    if split_elapsed >= self.state.split_duration_minutes:
                        self._perform_split(url, current_time)

                # Check stream status periodically
                if check_playing_callback and current_time - last_playing_check >= self.reconnect_check_interval:
                    is_playing = check_playing_callback()
                    last_playing_check = current_time

                    if not is_playing:
                        consecutive_not_playing += 1
                    else:
                        consecutive_not_playing = 0

                    # Stream disconnected - pause recording
                    if consecutive_not_playing >= self.reconnect_threshold and not self.state.is_paused:
                        self._pause_recording(current_time)

                    # Stream reconnected - resume recording
                    elif consecutive_not_playing == 0 and self.state.is_paused:
                        self._resume_recording(url, current_time)

                # Update status display
                if not self.state.is_paused:
                    self._update_status(self.state.current_file)

                time.sleep(1)
        
        except Exception as e:
            self._log(f"Recording error: {e}", "ERROR")
        
        finally:
            # Cleanup
            if self._process:
                try:
                    self._process.terminate()
                    self._process.wait(timeout=2)
                except:
                    pass
    
    def _start_ffmpeg(self, url: str, filename: str) -> bool:
        """
        Start FFmpeg process.
        
        Args:
            url: Stream URL
            filename: Output filename
            
        Returns:
            True if started successfully
        """
        ffmpeg_cmd = [
            'ffmpeg',
            '-i', url,
            '-acodec', 'libmp3lame',
            '-ab', self.bitrate,
            '-f', self.format,
            '-y',  # Overwrite output file
            filename
        ]
        
        try:
            self._process = subprocess.Popen(
                ffmpeg_cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return True
        except Exception as e:
            self._log(f"FFmpeg start error: {e}", "ERROR")
            self.state.is_recording = False
            return False
    
    def _pause_recording(self, current_time: float):
        """Pause recording due to stream disconnect"""
        self.state.is_paused = True
        self.state.pause_start_time = current_time
        
        # Stop FFmpeg
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=2)
            except:
                pass
        
        if self._status_callback:
            self._status_callback(
                f"PAUSED - Waiting for reconnection... • {os.path.basename(self.state.current_file)}",
                "orange"
            )
        
        self._log("Recording paused - stream disconnected", "WARNING")
    
    def _resume_recording(self, url: str, current_time: float):
        """Resume recording after reconnection"""
        # Calculate pause duration
        if self.state.pause_start_time:
            pause_duration = current_time - self.state.pause_start_time
            self.state.total_pause_time += pause_duration
            self.state.pause_start_time = None
        
        self.state.is_paused = False
        
        # Create new file for resumed recording (MP3 doesn't support appending)
        elapsed_seconds = int(current_time - self.state.start_time)
        base_without_ext = self.state.current_file.rsplit('.', 1)[0]
        resume_filename = f"{base_without_ext}_resume{elapsed_seconds}.{self.format}"
        
        # Update current file
        self.state.current_file = resume_filename
        
        # Start new FFmpeg process
        self._start_ffmpeg(url, resume_filename)
        
        if self._status_callback:
            self._status_callback(
                f"Recording resumed • {os.path.basename(resume_filename)}",
                "red"
            )
        
        self._log(f"Recording resumed: {os.path.basename(resume_filename)}", "INFO")

    def _perform_split(self, url: str, current_time: float):
        """
        Perform auto-split: stop current recording and start new file.

        Args:
            url: Stream URL
            current_time: Current timestamp
        """
        # Stop current FFmpeg process
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=2)
            except Exception as e:
                self._log(f"Error stopping FFmpeg for split: {e}", "ERROR")
                try:
                    self._process.kill()
                except:
                    pass

        # Get old base name before incrementing (no zero-padding like v3.4.4)
        old_part_num = self.state.split_count
        old_base_name = f"{self.state.base_name}_part{old_part_num}"

        # Increment split count
        self.state.split_count += 1
        part_num = self.state.split_count

        # Generate new filename and base name (no zero-padding like v3.4.4)
        new_base_name = f"{self.state.base_name}_part{part_num}"
        new_filename = os.path.join(
            self.output_dir,
            f"{new_base_name}.{self.format}"
        )

        # Update state
        old_file = self.state.current_file
        self.state.current_file = new_filename
        self.state.last_split_time = current_time

        # Notify split callback (for track logger to create new file)
        if self._split_callback:
            try:
                self._split_callback(old_base_name, new_base_name)
            except Exception as e:
                self._log(f"Split callback error: {e}", "ERROR")

        # Start new FFmpeg process
        if self._start_ffmpeg(url, new_filename):
            self._log(f"Auto-split: Part {part_num} started - {os.path.basename(new_filename)}", "INFO")

            if self._status_callback:
                self._status_callback(
                    f"Recording Part {part_num} • {os.path.basename(new_filename)}",
                    "red"
                )
        else:
            self._log(f"Auto-split failed to start part {part_num}", "ERROR")

    def _update_status(self, filename: str):
        """Update recording status display"""
        if not self._status_callback or not self.state.start_time:
            return
        
        elapsed = time.time() - self.state.start_time - self.state.total_pause_time
        
        if self.state.duration_minutes:
            remaining = (self.state.duration_minutes * 60) - elapsed
            if remaining > 0:
                mins = int(remaining / 60)
                secs = int(remaining % 60)
                status = f"{os.path.basename(filename)} • Time remaining: {mins:02d}:{secs:02d}"
                self._status_callback(status, "red")
    
    def is_recording(self) -> bool:
        """Check if currently recording"""
        return self.state.is_recording
    
    def get_elapsed_time(self) -> float:
        """Get elapsed recording time in seconds (excluding pauses)"""
        if not self.state.start_time:
            return 0
        
        elapsed = time.time() - self.state.start_time - self.state.total_pause_time
        
        # If currently paused, don't count current pause
        if self.state.is_paused and self.state.pause_start_time:
            current_pause = time.time() - self.state.pause_start_time
            elapsed -= current_pause
        
        return elapsed
    
    def get_current_file(self) -> Optional[str]:
        """Get current recording file path"""
        return self.state.current_file
