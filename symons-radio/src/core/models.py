"""
Symon's Internet Radio Player v4.0.0 - Station Models
Data models for radio stations
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from datetime import datetime


@dataclass
class Station:
    """Represents a radio station with all its metadata"""
    
    name: str
    url: str
    genre: str = ""
    favorite: bool = False
    status: str = ""
    volume: int = 50  # Default volume 0-100
    custom: bool = False  # True if user-added station
    
    # Metadata
    description: str = ""
    country: str = ""
    language: str = ""
    bitrate: str = ""
    
    # Usage tracking
    last_played: Optional[datetime] = None
    play_count: int = 0

    # Metadata handling
    swap_artist_track: bool = False  # Swap artist/track if station reports them reversed
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert station to dictionary for JSON serialization"""
        data = {
            'url': self.url,
            'genre': self.genre,
            'favorite': self.favorite,
            'status': self.status,
            'volume': self.volume,
            'custom': self.custom
        }
        
        # Only include optional fields if set
        if self.description:
            data['description'] = self.description
        if self.country:
            data['country'] = self.country
        if self.language:
            data['language'] = self.language
        if self.bitrate:
            data['bitrate'] = self.bitrate
        if self.last_played:
            data['last_played'] = self.last_played.isoformat()
        if self.play_count > 0:
            data['play_count'] = self.play_count
        if self.swap_artist_track:
            data['swap_artist_track'] = self.swap_artist_track

        return data
    
    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> 'Station':
        """Create station from dictionary"""
        # Handle old format (just URL string)
        if isinstance(data, str):
            return cls(name=name, url=data, custom=True)
        
        # Extract last_played if present
        last_played = None
        if 'last_played' in data:
            try:
                last_played = datetime.fromisoformat(data['last_played'])
            except (ValueError, TypeError):
                pass
        
        return cls(
            name=name,
            url=data.get('url', ''),
            genre=data.get('genre', ''),
            favorite=data.get('favorite', False),
            status=data.get('status', ''),
            volume=data.get('volume', 50),
            custom=data.get('custom', False),
            description=data.get('description', ''),
            country=data.get('country', ''),
            language=data.get('language', ''),
            bitrate=data.get('bitrate', ''),
            last_played=last_played,
            play_count=data.get('play_count', 0),
            swap_artist_track=data.get('swap_artist_track', False)
        )
    
    def increment_play_count(self):
        """Increment play count and update last played time"""
        self.play_count += 1
        self.last_played = datetime.now()
    
    def is_online(self) -> bool:
        """Check if station status indicates it's online"""
        return self.status.lower() in ['online', 'ok', '']
    
    def __str__(self) -> str:
        """String representation"""
        fav = "★ " if self.favorite else ""
        return f"{fav}{self.name} ({self.genre})"
    
    def __repr__(self) -> str:
        """Detailed representation"""
        return f"Station(name='{self.name}', genre='{self.genre}', favorite={self.favorite})"


@dataclass
class StationFilter:
    """Filter criteria for station searches"""
    
    search_text: str = ""
    genre: str = ""
    favorites_only: bool = False
    online_only: bool = False
    custom_only: bool = False
    
    def matches(self, station: Station) -> bool:
        """Check if station matches filter criteria"""
        
        # Search text filter
        if self.search_text:
            search_lower = self.search_text.lower()
            if not (search_lower in station.name.lower() or 
                   search_lower in station.genre.lower() or
                   search_lower in station.description.lower()):
                return False
        
        # Genre filter
        if self.genre and station.genre != self.genre:
            return False
        
        # Favorites filter
        if self.favorites_only and not station.favorite:
            return False
        
        # Online filter
        if self.online_only and not station.is_online():
            return False
        
        # Custom filter
        if self.custom_only and not station.custom:
            return False
        
        return True
