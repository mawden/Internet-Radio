"""
Symon's Internet Radio Player v4.0.0 - Metadata Parser
Handles parsing and processing of stream metadata from various radio stations
"""

import vlc
from typing import Dict, Optional, Tuple
from dataclasses import dataclass


@dataclass
class Metadata:
    """Container for parsed metadata"""
    station: str = ""
    artist: str = ""
    track: str = ""
    album: str = ""
    genre: str = ""
    
    def is_empty(self) -> bool:
        """Check if metadata has any content"""
        return not any([self.artist, self.track, self.album, self.genre])
    
    def to_display_string(self) -> str:
        """Format metadata for display"""
        return f"{self.artist} - {self.track}" if self.artist and self.track else self.track or "Waiting for track info..."
    
    def to_dict(self) -> Dict[str, str]:
        """Convert to dictionary"""
        return {
            'station': self.station,
            'artist': self.artist,
            'track': self.track,
            'album': self.album,
            'genre': self.genre
        }


class MetadataParser:
    """
    Parses stream metadata from VLC media objects.
    Handles station-specific quirks and metadata formats.
    """
    
    def __init__(self, logger=None):
        """
        Initialize metadata parser.
        
        Args:
            logger: Optional logging function
        """
        self.logger = logger
        self._last_good_metadata = None
    
    def _log(self, message: str, level: str = "DEBUG"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def parse(self, media: vlc.Media, station_name: str, swap_artist_track: bool = False) -> Metadata:
        """
        Parse metadata from VLC media object.

        Args:
            media: VLC Media object
            station_name: Name of the current station
            swap_artist_track: Whether to swap artist and track fields

        Returns:
            Parsed Metadata object
        """
        if not media:
            return Metadata(station=station_name)
        
        # Force fresh parse
        media.parse_with_options(vlc.MediaParseFlag.network, 0)
        
        # Get raw metadata from VLC
        title = media.get_meta(vlc.Meta.Title) or ""
        artist_raw = media.get_meta(vlc.Meta.Artist) or ""
        now_playing = media.get_meta(vlc.Meta.NowPlaying) or ""
        album_raw = media.get_meta(vlc.Meta.Album) or ""
        genre_raw = media.get_meta(vlc.Meta.Genre) or ""
        
        self._log(f"Raw metadata - Title: '{title}', Artist: '{artist_raw}', "
                 f"NowPlaying: '{now_playing}', Album: '{album_raw}', Genre: '{genre_raw}'")
        
        # Check if title is just the station name
        title_is_station = self._is_station_name(title, station_name)
        
        # Parse into structured metadata
        metadata = Metadata(station=station_name)
        
        # Priority 1: NowPlaying field (most reliable)
        if now_playing and now_playing.strip() and not title_is_station:
            metadata.artist, metadata.track = self._parse_artist_track(now_playing)
        
        # Priority 2: Separate Artist and Title fields
        elif artist_raw and artist_raw != "Unknown" and title and title != "Unknown" and not title_is_station:
            # Handle stations with reversed metadata (configurable per station)
            if swap_artist_track:
                metadata.artist = title  # Title field contains artist
                metadata.track = artist_raw  # Artist field contains track
                self._log(f"Swapped metadata for station: "
                         f"Artist='{metadata.artist}', Track='{metadata.track}'")
            else:
                metadata.artist = artist_raw
                metadata.track = title
        
        # Priority 3: Title field only
        elif title and title != "Unknown" and not title_is_station:
            metadata.artist, metadata.track = self._parse_artist_track(title)
        
        # Parse album and genre
        if album_raw and album_raw != "Unknown" and album_raw.strip():
            metadata.album = album_raw.strip()
        
        if genre_raw and genre_raw != "Unknown" and genre_raw.strip():
            metadata.genre = genre_raw.strip()
        
        # Metadata persistence - keep last good metadata if current is empty
        if metadata.is_empty() and self._last_good_metadata and not self._last_good_metadata.is_empty():
            self._log(f"Keeping last good metadata: {self._last_good_metadata.to_display_string()}")
            return self._last_good_metadata
        
        # Store good metadata for future use
        if not metadata.is_empty():
            self._last_good_metadata = metadata
        
        return metadata
    
    def _is_station_name(self, title: str, station_name: str) -> bool:
        """
        Check if title field is just the station name.
        
        Args:
            title: Title field content
            station_name: Current station name
            
        Returns:
            True if title appears to be station name
        """
        if not title or not station_name:
            return False
        
        station_lower = station_name.lower()
        title_lower = title.lower()
        
        # Exact match
        if title_lower == station_lower:
            return True
        
        # Contains match
        if station_lower in title_lower or title_lower in station_lower:
            return True
        
        # Abbreviated match (e.g., "KEXP" vs "KEXP 90.3")
        if len(title) < 10 and station_lower.startswith(title_lower):
            return True
        
        return False
    
    def _parse_artist_track(self, text: str) -> Tuple[str, str]:
        """
        Parse "Artist - Track" format string.
        
        Args:
            text: String to parse
            
        Returns:
            Tuple of (artist, track)
        """
        if ' - ' in text:
            parts = text.split(' - ', 1)
            return parts[0].strip(), parts[1].strip()
        return "", text.strip()
    
    def reset(self):
        """Reset parser state"""
        self._last_good_metadata = None
