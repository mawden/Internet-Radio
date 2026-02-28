"""
Symon's Internet Radio Player v4.0.0 - Artwork Fetcher
Fetches album artwork from iTunes API based on artist/track info
"""

import urllib.request
import urllib.parse
import json
import os
import hashlib
from typing import Optional
from io import BytesIO

# Cache directory for artwork
ARTWORK_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data', 'artwork_cache')


class ArtworkFetcher:
    """Fetches and caches album artwork from iTunes API"""

    def __init__(self, logger=None):
        self.logger = logger
        self.api_url = "https://itunes.apple.com/search"
        self._ensure_cache_dir()

    def _log(self, message: str, level: str = "DEBUG"):
        if self.logger:
            self.logger(message, level)

    def _ensure_cache_dir(self):
        """Ensure artwork cache directory exists"""
        try:
            os.makedirs(ARTWORK_CACHE_DIR, exist_ok=True)
        except Exception as e:
            self._log(f"Could not create artwork cache dir: {e}", "WARNING")

    def _get_cache_path(self, artist: str, track: str) -> str:
        """Generate cache file path for artist/track combo"""
        key = f"{artist}_{track}".lower()
        hash_key = hashlib.md5(key.encode()).hexdigest()
        return os.path.join(ARTWORK_CACHE_DIR, f"{hash_key}.jpg")

    def fetch_artwork(self, artist: str, track: str, size: int = 200) -> Optional[bytes]:
        """
        Fetch artwork for artist/track from iTunes API.

        Args:
            artist: Artist name
            track: Track name
            size: Desired image size (will request closest available)

        Returns:
            Image data as bytes, or None if not found
        """
        if not artist and not track:
            return None

        # Check cache first
        cache_path = self._get_cache_path(artist, track)
        if os.path.exists(cache_path):
            try:
                with open(cache_path, 'rb') as f:
                    self._log(f"Artwork loaded from cache: {artist} - {track}")
                    return f.read()
            except Exception:
                pass

        # Build search query
        search_term = f"{artist} {track}".strip()
        if not search_term:
            return None

        params = {
            'term': search_term,
            'media': 'music',
            'entity': 'song',
            'limit': 1
        }

        url = f"{self.api_url}?{urllib.parse.urlencode(params)}"

        try:
            self._log(f"Fetching artwork for: {artist} - {track}")

            # Fetch from iTunes API
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode('utf-8'))

            if data.get('resultCount', 0) > 0:
                result = data['results'][0]
                artwork_url = result.get('artworkUrl100', '')

                if artwork_url:
                    # Request larger size (100 -> 200 or custom)
                    artwork_url = artwork_url.replace('100x100', f'{size}x{size}')

                    # Download image
                    req = urllib.request.Request(artwork_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=5) as img_response:
                        image_data = img_response.read()

                    # Cache the image
                    try:
                        with open(cache_path, 'wb') as f:
                            f.write(image_data)
                    except Exception:
                        pass

                    self._log(f"Artwork fetched: {artist} - {track}")
                    return image_data

            self._log(f"No artwork found for: {artist} - {track}")
            return None

        except Exception as e:
            self._log(f"Error fetching artwork: {e}", "DEBUG")
            return None

    def clear_cache(self):
        """Clear all cached artwork"""
        try:
            for filename in os.listdir(ARTWORK_CACHE_DIR):
                filepath = os.path.join(ARTWORK_CACHE_DIR, filename)
                if os.path.isfile(filepath):
                    os.remove(filepath)
            self._log("Artwork cache cleared")
        except Exception as e:
            self._log(f"Error clearing artwork cache: {e}", "WARNING")
