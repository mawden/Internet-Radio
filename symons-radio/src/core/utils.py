"""
Symon's Internet Radio Player v4.0.0 - Utilities
Helper functions and utilities used across the application
"""

import os
import re
from datetime import datetime
from typing import Optional, Tuple


def sanitize_filename(name: str, max_length: int = 100) -> str:
    """
    Convert a string to a safe filename by removing/replacing invalid characters.
    
    Args:
        name: The string to sanitize
        max_length: Maximum length for the filename
        
    Returns:
        Safe filename string
    """
    # Replace problematic characters
    safe = name.replace('/', '_').replace('\\', '_')
    safe = safe.replace(':', '-').replace('*', '')
    safe = safe.replace('?', '').replace('"', "'")
    safe = safe.replace('<', '').replace('>', '')
    safe = safe.replace('|', '_')
    
    # Remove multiple spaces
    safe = ' '.join(safe.split())
    
    # Truncate if too long
    if len(safe) > max_length:
        safe = safe[:max_length]
    
    return safe.strip()


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted string (e.g., "3:45", "1:23:45", "45s")
    """
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        mins = int(seconds / 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"
    else:
        hours = int(seconds / 3600)
        mins = int((seconds % 3600) / 60)
        return f"{hours}:{mins:02d}:00"


def format_file_size(bytes_size: int) -> str:
    """
    Format file size in bytes to human-readable string.
    
    Args:
        bytes_size: Size in bytes
        
    Returns:
        Formatted string (e.g., "1.5 MB", "350.2 KB")
    """
    if bytes_size < 1024 * 1024:
        return f"{bytes_size / 1024:.1f} KB"
    elif bytes_size < 1024 * 1024 * 1024:
        return f"{bytes_size / (1024 * 1024):.1f} MB"
    else:
        return f"{bytes_size / (1024 * 1024 * 1024):.2f} GB"


def parse_artist_track(metadata_string: str) -> Tuple[str, str]:
    """
    Parse "Artist - Track" format metadata string.
    
    Args:
        metadata_string: Metadata in "Artist - Track" format
        
    Returns:
        Tuple of (artist, track)
    """
    if ' - ' in metadata_string:
        parts = metadata_string.split(' - ', 1)
        return parts[0].strip(), parts[1].strip()
    return "", metadata_string.strip()


def get_timestamp(format_string: str = "%Y%m%d_%H%M%S") -> str:
    """
    Get current timestamp as formatted string.
    
    Args:
        format_string: strftime format string
        
    Returns:
        Formatted timestamp string
    """
    return datetime.now().strftime(format_string)


def ensure_directory_exists(directory: str) -> bool:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        directory: Path to directory
        
    Returns:
        True if directory exists or was created successfully
    """
    try:
        os.makedirs(directory, exist_ok=True)
        return True
    except Exception as e:
        print(f"Error creating directory {directory}: {e}")
        return False


def validate_url(url: str) -> bool:
    """
    Basic URL validation.
    
    Args:
        url: URL string to validate
        
    Returns:
        True if URL appears valid
    """
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    return url_pattern.match(url) is not None


def truncate_string(text: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate string to maximum length, adding suffix if truncated.
    
    Args:
        text: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated
        
    Returns:
        Truncated string
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def is_valid_time_format(time_str: str) -> bool:
    """
    Check if string is valid HH:MM time format.
    
    Args:
        time_str: Time string to validate
        
    Returns:
        True if valid HH:MM format
    """
    try:
        datetime.strptime(time_str, "%H:%M")
        return True
    except ValueError:
        return False


def parse_time_string(time_str: str) -> Optional[Tuple[int, int]]:
    """
    Parse HH:MM time string to (hour, minute) tuple.
    
    Args:
        time_str: Time string in HH:MM format
        
    Returns:
        Tuple of (hour, minute) or None if invalid
    """
    try:
        dt = datetime.strptime(time_str, "%H:%M")
        return dt.hour, dt.minute
    except ValueError:
        return None


def get_file_extension(filename: str) -> str:
    """
    Get file extension from filename.
    
    Args:
        filename: Filename or path
        
    Returns:
        File extension including dot (e.g., ".mp3")
    """
    return os.path.splitext(filename)[1].lower()


def is_audio_file(filename: str) -> bool:
    """
    Check if file is a supported audio file.
    
    Args:
        filename: Filename or path
        
    Returns:
        True if supported audio file
    """
    audio_extensions = {'.mp3', '.m4a', '.ogg', '.flac', '.wav'}
    return get_file_extension(filename) in audio_extensions
