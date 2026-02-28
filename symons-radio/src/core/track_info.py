"""
Symon's Internet Radio Player v4.0.0 - Track Info Logger
Logs track metadata during recording for later splitting
"""

import os
from typing import List, Optional, Dict, Any
from datetime import datetime
from dataclasses import dataclass, field
from .utils import sanitize_filename


@dataclass
class TrackEntry:
    """Single track entry with timestamp"""
    timestamp: datetime
    elapsed_seconds: int
    metadata: str
    artist: str = ""
    track: str = ""
    album: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'timestamp': self.timestamp.isoformat(),
            'elapsed_seconds': self.elapsed_seconds,
            'metadata': self.metadata,
            'artist': self.artist,
            'track': self.track,
            'album': self.album
        }


class TrackInfoLogger:
    """
    Logs track information during recording.
    Creates both human-readable text file and structured data.
    """
    
    def __init__(self, output_dir: str = "Recordings", logger=None):
        """
        Initialize track info logger.
        
        Args:
            output_dir: Directory for track info files
            logger: Optional logging function
        """
        self.output_dir = output_dir
        self.logger = logger
        
        self._current_file: Optional[str] = None
        self._entries: List[str] = []
        self._track_list: List[TrackEntry] = []
        self._recording_start: Optional[datetime] = None
        self._last_metadata: Optional[str] = None
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def start_logging(self, base_filename: str):
        """
        Start logging track info for a recording.

        Args:
            base_filename: Base name for track info file (without extension)
        """
        # Create text file for human-readable track info
        # Use same naming convention as v3.4.4: {base_filename}.txt
        txt_filename = f"{base_filename}.txt"
        self._current_file = os.path.join(self.output_dir, txt_filename)
        
        # Initialize state
        self._entries = []
        self._track_list = []
        self._recording_start = datetime.now()
        self._last_metadata = None
        
        # Write header
        header = f"Track Information for {base_filename}\n"
        header += f"Recording started: {self._recording_start.strftime('%Y-%m-%d %H:%M:%S')}\n"
        header += "=" * 50 + "\n\n"
        self._entries.append(header)
        
        self._log(f"Started track logging: {os.path.basename(self._current_file)}", "INFO")
    
    def log_track(self, metadata: str, artist: str = "", track: str = "", album: str = ""):
        """
        Log current track information.
        
        Args:
            metadata: Formatted metadata string
            artist: Artist name
            track: Track name
            album: Album name
        """
        if not self._current_file or not self._recording_start:
            return
        
        # Avoid duplicate consecutive entries
        if metadata == self._last_metadata:
            return
        
        self._last_metadata = metadata
        
        # Calculate elapsed time
        elapsed = datetime.now() - self._recording_start
        elapsed_str = str(elapsed).split('.')[0]  # Remove microseconds
        elapsed_seconds = int(elapsed.total_seconds())
        
        # Create timestamped entry
        timestamp = datetime.now()
        timestamp_str = timestamp.strftime("%Y-%m-%d %H:%M:%S")
        
        entry = f"[{timestamp_str}] (Recording: {elapsed_str})\n"
        entry += f"{metadata}\n"
        entry += "-" * 50 + "\n"
        
        self._entries.append(entry)
        
        # Also store structured data for splitting
        track_entry = TrackEntry(
            timestamp=timestamp,
            elapsed_seconds=elapsed_seconds,
            metadata=metadata,
            artist=artist,
            track=track,
            album=album
        )
        self._track_list.append(track_entry)
    
    def log_periodic_update(self, metadata: str):
        """
        Log periodic metadata update (less intrusive).
        
        Args:
            metadata: Metadata string
        """
        if not self._current_file or not self._recording_start:
            return
        
        elapsed = datetime.now() - self._recording_start
        elapsed_str = str(elapsed).split('.')[0]
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        entry = f"[{timestamp_str}] (Recording: {elapsed_str})\n"
        entry += f"{metadata} [Periodic Update]\n"
        entry += "-" * 50 + "\n"
        
        self._entries.append(entry)
    
    def stop_logging(self) -> Optional[str]:
        """
        Stop logging and save to file.
        
        Returns:
            Path to saved track info file or None
        """
        if not self._current_file or not self._entries:
            return None
        
        try:
            # Write all entries to file
            with open(self._current_file, 'w', encoding='utf-8') as f:
                f.writelines(self._entries)
            
            self._log(f"Track info saved: {os.path.basename(self._current_file)}", "INFO")
            
            saved_file = self._current_file
            self._current_file = None
            self._entries = []
            
            return saved_file
            
        except Exception as e:
            self._log(f"Error saving track info: {e}", "ERROR")
            return None
    
    def get_track_list(self) -> List[TrackEntry]:
        """
        Get structured list of all tracks.
        
        Returns:
            List of TrackEntry objects
        """
        return self._track_list.copy()
    
    def get_track_count(self) -> int:
        """Get number of unique tracks logged"""
        return len(self._track_list)
    
    def is_logging(self) -> bool:
        """Check if currently logging"""
        return self._current_file is not None
    
    def parse_track_info_file(self, txt_path: str) -> List[Dict[str, Any]]:
        """
        Parse track information from saved text file.
        This is used by the track splitter to reconstruct track boundaries.
        
        Args:
            txt_path: Path to track info text file
            
        Returns:
            List of track dictionaries with timing and metadata
        """
        tracks = []
        
        try:
            with open(txt_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            for i, line in enumerate(lines):
                # Look for timestamp lines like: [2024-12-30 22:25:59] (Recording: 0:03:48)
                if line.startswith('[') and 'Recording:' in line:
                    try:
                        # Extract elapsed time
                        parts = line.split('(Recording: ')
                        if len(parts) < 2:
                            continue
                        
                        elapsed_str = parts[1].split(')')[0]  # "0:03:48"
                        
                        # Convert to seconds
                        time_parts = elapsed_str.split(':')
                        if len(time_parts) == 3:
                            hours, mins, secs = map(int, time_parts)
                            elapsed_seconds = hours * 3600 + mins * 60 + secs
                        else:
                            continue
                        
                        # Get track info from next line
                        if i + 1 < len(lines):
                            track_line = lines[i + 1].strip()
                            
                            # Skip periodic updates
                            if '[Periodic Update]' in track_line:
                                continue
                            
                            # Parse track info
                            artist = ""
                            title = track_line
                            
                            # Handle different formats
                            if track_line.startswith('Now Playing: '):
                                track_line = track_line.replace('Now Playing: ', '')
                            
                            # Parse "Artist - Track" format
                            if ' - ' in track_line:
                                parts = track_line.split(' - ', 1)
                                artist = parts[0].strip()
                                title = parts[1].strip()
                            
                            # Avoid duplicate consecutive tracks
                            if not tracks or tracks[-1]['title'] != title:
                                tracks.append({
                                    'elapsed_seconds': elapsed_seconds,
                                    'title': title,
                                    'artist': artist
                                })
                    
                    except Exception as e:
                        self._log(f"Error parsing line {i}: {e}", "DEBUG")
                        continue
            
            self._log(f"Parsed {len(tracks)} tracks from {os.path.basename(txt_path)}", "INFO")
            return tracks
        
        except Exception as e:
            self._log(f"Error parsing track info file: {e}", "ERROR")
            return []
