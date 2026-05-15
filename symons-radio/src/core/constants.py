"""
Symon's Internet Radio Player v4.0.0 - Constants
Configuration values and application constants
"""

import os

# Application Info
APP_NAME = "Symon's Internet Radio"
APP_VERSION = "4.0.0"
APP_TITLE = f"{APP_NAME} v{APP_VERSION}"

# Window Configuration
WINDOW_WIDTH = 600
WINDOW_HEIGHT = 500
WINDOW_MIN_WIDTH = 550
WINDOW_MIN_HEIGHT = 450

# UI Colors
COLOR_RED_LIGHT = '#ffcccc'  # Scheduled recording background
COLOR_GREEN = 'green'
COLOR_RED = 'red'
COLOR_ORANGE = 'orange'
COLOR_GRAY = 'gray'

# Recording Defaults
DEFAULT_RECORDING_FORMAT = 'mp3'
DEFAULT_BITRATE = 128
DEFAULT_SPLIT_DURATION = 60  # minutes
DEFAULT_METADATA_CACHE_DURATION = 3600  # seconds

# File Paths - recordings/library in ~/Music (outside ~/Apps, not USB-synced)
_APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RECORDINGS_DIR = os.path.join(os.path.expanduser('~'), 'Music', 'Internet Radio', 'Recordings')
LIBRARY_DIR = os.path.join(os.path.expanduser('~'), 'Music', 'Internet Radio', 'Library')
STATIONS_FILE = 'stations.json'
NOTES_FILE = 'notes.json'
SCHEDULE_FILE = 'schedules.json'
VOLUME_FILE = 'station_volumes.json'
ERRORS_LOG = 'errors.json'

# Logging
LOG_MAX_SIZE_MB = 10.0
LOG_AUTO_DELETE = False
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Stream Monitoring
STREAM_CHECK_INTERVAL = 5  # seconds
RECONNECT_DELAY = 3  # seconds
MAX_CONSECUTIVE_NOT_PLAYING = 3

# Metadata
METADATA_UPDATE_INTERVAL = 3000  # milliseconds
METADATA_CACHE_FILE = '.metadata_cache.json'
ALBUM_ARTWORK_SIZE = (200, 200)

# Schedule
SCHEDULE_CHECK_INTERVAL = 30  # seconds
SCHEDULE_COOLDOWN = 90  # seconds (prevents re-trigger)

# UI Element Sizes
BUTTON_WIDTH = 15
VOLUME_SLIDER_LENGTH = 150
PROGRESS_BAR_WIDTH = 400

# File Size Limits
MAX_FILENAME_LENGTH = 255
TRACK_DISPLAY_MAX_LENGTH = 50
ARTIST_DISPLAY_MAX_LENGTH = 30
STATION_DISPLAY_MAX_LENGTH = 30

# Network
TIMEOUT_SECONDS = 10
ITUNES_API_URL = "https://itunes.apple.com/search"

# VLC Options
VLC_INSTANCE_OPTIONS = ['--no-xlib', '--aout=pulse']

# Status Messages
STATUS_READY = "Ready to record"
STATUS_RECORDING = "Recording"
STATUS_WAITING = "Waiting"
STATUS_STOPPED = "Stopped"
STATUS_PLAYING = "Playing"
STATUS_CONNECTING = "Connecting..."
STATUS_RECONNECTING = "Reconnecting..."

# Mood Map Voyager Persistence
MOOD_MAP_DATA_DIR = os.path.join(_APP_DIR, 'data')
MOOD_MAP_INDEX_FILE = os.path.join(_APP_DIR, 'data', 'mood_map_6d.vt')
MOOD_MAP_DATA_FILE = os.path.join(_APP_DIR, 'data', 'song_metadata.json')
MOOD_MAP_DIMENSIONS = 6
