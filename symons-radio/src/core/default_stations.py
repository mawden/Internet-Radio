"""
Symon's Internet Radio Player v4.0.0 - Default Stations
Built-in radio stations configuration
"""

from typing import Dict, List


# Default stations included with the application
DEFAULT_STATIONS = {
    "Planet Rock": {
        "url": "https://edge-bauerall-01-gos2.sharp-stream.com/planetrock.mp3",
        "genre": "Classic Rock",
        "country": "UK",
        "bitrate": "128k",
        "description": "The best classic rock music"
    },
    "Absolute Classic Rock": {
        "url": "https://edge-bauerall-01-gos2.sharp-stream.com/absoluteclassicrock.mp3",
        "genre": "Classic Rock",
        "country": "UK",
        "bitrate": "128k",
        "description": "Non-stop classic rock hits"
    },
    "Kerrang! Radio": {
        "url": "https://edge-bauerall-01-gos2.sharp-stream.com/kerrang.mp3",
        "genre": "Rock/Metal",
        "country": "UK",
        "bitrate": "128k",
        "description": "Rock and metal music"
    },
    "Radio Paradise - Rock Mix (192k)": {
        "url": "http://stream.radioparadise.com/rock-192",
        "genre": "Rock Mix",
        "country": "US",
        "bitrate": "192k",
        "description": "Eclectic rock mix, listener supported"
    },
    "Radio Paradise - Rock Mix (128k)": {
        "url": "http://stream.radioparadise.com/rock-128",
        "genre": "Rock Mix",
        "country": "US",
        "bitrate": "128k",
        "description": "Eclectic rock mix, listener supported"
    },
    "Nordic Lodge Copenhagen": {
        "url": "http://radio.streemlion.com:1160/stream",
        "genre": "Downtempo/Trip-Hop",
        "country": "DK",
        "bitrate": "128k",
        "description": "Downtempo and trip-hop"
    },
    "1.FM Classic Rock": {
        "url": "http://stream.1fm.com/crock",
        "genre": "Classic Rock",
        "country": "US",
        "bitrate": "128k",
        "description": "Classic rock from 1.FM"
    }
}


# Genre keywords for auto-detection from station names
GENRE_KEYWORDS = {
    'Classic Rock': ['planet rock', 'classic rock', 'absolute classic'],
    'Rock/Metal': ['kerrang', 'metal', 'rock radio'],
    'Rock Mix': ['radio paradise', 'rock mix'],
    'Downtempo/Trip-Hop': ['nordic lodge', 'downtempo', 'trip-hop', 'chill'],
    'Jazz': ['jazz', 'smooth jazz'],
    'Pop': ['pop', 'top 40', 'hits'],
    'Electronic': ['electronic', 'dance', 'edm', 'techno'],
    'Classical': ['classical', 'symphony'],
    '80s': ['80s', 'eighties'],
    '90s': ['90s', 'nineties'],
    'Indie': ['indie', 'alternative'],
    'Country': ['country', 'nashville'],
    'Hip Hop': ['hip hop', 'rap', 'urban'],
    'Blues': ['blues'],
    'Folk': ['folk', 'acoustic'],
    'Reggae': ['reggae', 'ska'],
    'World': ['world', 'international']
}


def auto_detect_genre(station_name: str) -> str:
    """
    Auto-detect genre based on station name.
    
    Args:
        station_name: Name of the station
        
    Returns:
        Detected genre or empty string if no match
    """
    name_lower = station_name.lower()
    
    for genre, keywords in GENRE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in name_lower:
                return genre
    
    return ''


def get_all_genres() -> List[str]:
    """
    Get list of all available genres.
    
    Returns:
        Sorted list of genre names
    """
    return sorted(GENRE_KEYWORDS.keys())


def get_genre_keywords(genre: str) -> List[str]:
    """
    Get keywords associated with a genre.
    
    Args:
        genre: Genre name
        
    Returns:
        List of keywords for the genre
    """
    return GENRE_KEYWORDS.get(genre, [])
