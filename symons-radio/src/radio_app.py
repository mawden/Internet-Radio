"""
Symon's Internet Radio Player v4.0.0 - Main Application
Integrates all components into a cohesive application
"""

import tkinter as tk
from tkinter import ttk
import threading
import os
import shutil
import json
import subprocess
from pathlib import Path
from typing import Optional
import vlc
from audio_selector import get_audio_devices, get_platform
from nas_path_manager import get_db_path  # requires Apps/Common in sys.path (set by main.py)

# Core modules
from core.constants import *
from core.utils import *
from core.models import Station
from core.station_manager import StationManager
from core.metadata_parser import MetadataParser, Metadata
from core.recorder import Recorder
from core.track_info import TrackInfoLogger
from core.audio_processor import AudioProcessor
from core.scheduler import Scheduler
from core.alarm_clock import AlarmClock
from core.artwork_fetcher import ArtworkFetcher


class RadioPlayerApp:
    """
    Main application class that integrates all components.
    Coordinates between UI, player, recorder, scheduler, and other systems.
    """
    
    def __init__(self, root: tk.Tk):
        """
        Initialize the radio player application.
        
        Args:
            root: Tkinter root window
        """
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        
        # Application state
        self.current_station: Optional[Station] = None
        self.is_playing = False
        self.is_recording = False
        self._split_all_stop_requested = False
        self._library_cache = []
        
        # Error handler
        from ui.error_handler import ErrorHandler
        self.error_handler = ErrorHandler(logger=self.log, parent=root)
        
        # Setup daily logging first
        self._setup_logging()

        # Initialize core components
        self._init_core_components()

        # Initialize UI
        self._init_ui()

        # Start systems
        self._start_systems()

        # Log startup
        self.log("Application initialized", "INFO")

    def _setup_logging(self):
        """Setup daily log files with automatic cleanup"""
        from datetime import datetime, timedelta

        # Create logs directory
        self.log_dir = os.path.join(os.path.dirname(__file__), 'logs')
        os.makedirs(self.log_dir, exist_ok=True)

        # Get today's log file
        today = datetime.now().strftime('%Y-%m-%d')
        self.log_file = os.path.join(self.log_dir, f"radio_player_{today}.log")

        # Create log file if it doesn't exist
        if not os.path.exists(self.log_file):
            with open(self.log_file, 'w') as f:
                f.write(f"# Radio Player Log - Started {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # Cleanup old logs (older than 30 days)
        self._cleanup_old_logs(days_to_keep=30)

    def _cleanup_old_logs(self, days_to_keep=30):
        """Delete log files older than specified days"""
        from datetime import datetime, timedelta

        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)

            if not os.path.exists(self.log_dir):
                return

            for filename in os.listdir(self.log_dir):
                if filename.startswith("radio_player_") and filename.endswith(".log"):
                    filepath = os.path.join(self.log_dir, filename)

                    # Get file modification time
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))

                    # Delete if older than cutoff
                    if file_mtime < cutoff_date:
                        os.remove(filepath)
                        print(f"Deleted old log file: {filename}")
        except Exception as e:
            print(f"Error cleaning up old logs: {e}")
    
    def _init_core_components(self):
        """Initialize all core (non-UI) components"""
        
        # Ensure directories exist
        ensure_directory_exists(RECORDINGS_DIR)
        ensure_directory_exists(LIBRARY_DIR)
        
        # VLC player — enumerate audio devices; use first as startup default
        self._audio_devices = get_audio_devices()
        self._current_audio_device = self._audio_devices[0] if self._audio_devices else None
        self.vlc_instance = self._create_vlc_instance(self._current_audio_device)
        self.player = self.vlc_instance.media_player_new()
        
        # Station management — stations.json follows the user (NAS / travel / local).
        # All other data (recordings, library, mood map) remains machine-local.
        _stations_dir = get_db_path("internet_radio").parent
        _stations_path = str(_stations_dir / "stations.json")

        # One-time migration: copy stations.json from the old in-app location if the
        # new path doesn't exist yet and the old file does.
        _old_stations = Path(__file__).parent.parent / "stations.json"
        if not (_stations_dir / "stations.json").exists() and _old_stations.exists():
            shutil.copy2(_old_stations, _stations_path)
            self.log(f"Migrated stations.json to {_stations_path}", "INFO")

        self.station_manager = StationManager(
            stations_file=_stations_path,
            logger=self.log
        )
        
        # Metadata parsing
        self.metadata_parser = MetadataParser(logger=self.log)
        self.current_metadata: Optional[Metadata] = None
        
        # Recording system
        self.recorder = Recorder(
            output_dir=RECORDINGS_DIR,
            bitrate=f"{DEFAULT_BITRATE}k",
            logger=self.log
        )
        
        self.track_logger = TrackInfoLogger(
            output_dir=RECORDINGS_DIR,
            logger=self.log
        )
        
        self.audio_processor = AudioProcessor(logger=self.log)
        self.artwork_fetcher = ArtworkFetcher(logger=self.log)
        
        # Scheduling system
        self.scheduler = Scheduler(
            schedule_file=SCHEDULE_FILE,
            check_interval=SCHEDULE_CHECK_INTERVAL,
            cooldown_seconds=SCHEDULE_COOLDOWN,
            logger=self.log
        )
        
        self.alarm_clock = AlarmClock(
            set_volume_callback=self.set_volume,
            logger=self.log
        )
        
        # Metadata monitoring
        self._metadata_monitor_active = False
        self._metadata_thread: Optional[threading.Thread] = None

        # Silent keepalive stream — holds PipeWire audio device open so Bluetooth
        # speakers don't disconnect during the brief gap between station switches.
        self._audio_keepalive_proc = None
        if get_platform() == 'linux' and self._current_audio_device:
            self._start_audio_keepalive()

        self.log("Core components initialized", "INFO")

    def _create_vlc_instance(self, device=None):
        """Create a VLC instance targeting the given device."""
        args = [a for a in VLC_INSTANCE_OPTIONS if not a.startswith('--aout=')]

        if device:
            p = device.get('platform', get_platform())
            if p == 'linux':
                output_type = device.get('output_type', 'pulse')
                if output_type == 'pulse':
                    # Set PipeWire/PulseAudio default sink so VLC routes there.
                    # PULSE_SINK is unreliable inside the same process; using
                    # pactl set-default-sink is the correct cross-process method.
                    sink = device.get('sink_name', '')
                    if sink:
                        subprocess.run(
                            ['pactl', 'set-default-sink', sink],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                        )
                    args.append('--aout=pulse')
                else:
                    args.append('--aout=alsa')
                    args.append(f'--alsa-audio-device={device.get("alsa_key", "default")}')
            elif p == 'windows':
                args.append('--aout=mmdevapi')
                name = device.get('device_name', '')
                if name:
                    args.append(f'--mmdevapi-audio-device={name}')
            elif p == 'macos':
                args.append('--aout=auhal')
                name = device.get('device_name', '')
                if name:
                    args.append(f'--auhal-audio-device={name}')
        else:
            args = list(VLC_INSTANCE_OPTIONS)

        return vlc.Instance(*args)

    def _start_audio_keepalive(self):
        """Play a silent stream via paplay to keep the PipeWire sink active."""
        self._stop_audio_keepalive()
        sink = (self._current_audio_device or {}).get('sink_name', '')
        cmd = ['paplay', '--raw', '--channels=2', '--rate=44100', '--format=s16le']
        if sink:
            cmd += ['--device', sink]
        cmd.append('/dev/zero')
        try:
            self._audio_keepalive_proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except FileNotFoundError:
            self._audio_keepalive_proc = None

    def _stop_audio_keepalive(self):
        """Terminate the silent keepalive stream."""
        if self._audio_keepalive_proc:
            try:
                self._audio_keepalive_proc.terminate()
                self._audio_keepalive_proc.wait(timeout=2)
            except Exception:
                pass
            self._audio_keepalive_proc = None

    def _load_profile(self):
        """Load profile.json to determine which tabs to enable."""
        profile_file = os.path.normpath(
            os.path.join(os.path.dirname(__file__), '..', 'profile.json')
        )
        all_tabs = [
            'Player', 'Library', 'Schedule', 'Stations', 'Station Discovery',
            'Track Splitter', 'Analyse', 'Mood Map', 'MP3 Edit', 'Audio',
            'Settings', 'Log',
        ]
        try:
            if os.path.exists(profile_file):
                with open(profile_file) as f:
                    data = json.load(f)
                self._profile_name = data.get('profile_name', 'default')
                self._enabled_tabs = set(data.get('enabled_tabs', all_tabs))
            else:
                self._profile_name = 'default'
                self._enabled_tabs = set(all_tabs)
        except Exception as e:
            self.log(f"Profile load error (using defaults): {e}", "WARNING")
            self._profile_name = 'default'
            self._enabled_tabs = set(all_tabs)

        self.log(f"Profile '{self._profile_name}': {sorted(self._enabled_tabs)}", "INFO")

    def _init_ui(self):
        """Initialize user interface"""

        self._load_profile()

        # Create menu bar
        self._create_menu_bar()

        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)

        # Build only the tabs enabled in the active profile
        tab_definitions = [
            ('player_frame',    'Player',            self._build_player_ui),
            ('library_frame',   'Library',           self._build_library_ui),
            ('schedule_frame',  'Schedule',          self._build_schedule_ui),
            ('stations_frame',  'Stations',          self._build_stations_ui),
            ('discovery_frame', 'Station Discovery', self._build_discovery_ui),
            ('splitter_frame',  'Track Splitter',    self._build_splitter_ui),
            ('analyse_frame',   'Analyse',           self._build_analyse_ui),
            ('mood_map_frame',  'Mood Map',          self._build_mood_map_ui),
            ('mp3_edit_frame',  'MP3 Edit',          self._build_mp3_edit_ui),
            ('audio_frame',     'Audio',             self._build_audio_ui),
            ('settings_frame',  'Settings',          self._build_settings_ui),
            ('log_frame',       'Log',               self._build_log_ui),
        ]

        for frame_attr, tab_label, build_fn in tab_definitions:
            if tab_label in self._enabled_tabs:
                frame = ttk.Frame(self.notebook)
                setattr(self, frame_attr, frame)
                self.notebook.add(frame, text=tab_label)
                build_fn()

        # Setup keyboard shortcuts
        self._setup_keyboard_shortcuts()

        self.log("UI initialized", "INFO")
    
    def _setup_keyboard_shortcuts(self):
        """Setup keyboard shortcuts"""
        # Mute toggle (bind to all widgets to prevent button activation)
        self.root.bind_all('<space>', self._handle_space_key)

        # Play/Stop
        self.root.bind('<Control-p>', lambda e: self._toggle_playback())

        # Volume
        self.root.bind('<Control-Up>', lambda e: self._adjust_volume(5))
        self.root.bind('<Control-Down>', lambda e: self._adjust_volume(-5))
        self.root.bind('<Up>', self._handle_up_key)
        self.root.bind('<Down>', self._handle_down_key)
        self.root.bind('<plus>', lambda e: self._adjust_volume(5))
        self.root.bind('<minus>', lambda e: self._adjust_volume(-5))
        self.root.bind('<KP_Add>', lambda e: self._adjust_volume(5))
        self.root.bind('<KP_Subtract>', lambda e: self._adjust_volume(-5))

        # Recording
        self.root.bind('<Control-r>', lambda e: self.toggle_recording())

        # Other
        self.root.bind('<Control-q>', lambda e: self.shutdown())
        self.root.bind('<F5>', lambda e: self._refresh_current_view())
        self.root.bind('<Control-m>', lambda e: self.minimize_to_tray())

        # Export layout for Figma
        self.root.bind('<Control-Shift-L>', lambda e: self._export_tab_layouts_for_figma())
        self.root.bind('<Control-Shift-l>', lambda e: self._export_tab_layouts_for_figma())

        # Save window sizes for tabs
        self.root.bind('<Control-Shift-W>', lambda e: self._save_tab_window_size())
        self.root.bind('<Control-Shift-w>', lambda e: self._save_tab_window_size())

        self.log("Keyboard shortcuts enabled", "DEBUG")

        # Load saved tab sizes and setup tab change handler
        self._load_tab_window_sizes()
        self.notebook.bind('<<NotebookTabChanged>>', self._on_tab_changed)

        # Start global hotkeys (work when minimized to tray)
        self._setup_global_hotkeys()

    def _setup_global_hotkeys(self):
        """Setup global hotkeys that work when minimized to tray"""
        try:
            from pynput import keyboard

            self._minimized_to_tray = False

            def on_press(key):
                try:
                    # Only handle global hotkeys when minimized to tray
                    if not self._minimized_to_tray:
                        # Still handle media keys when visible
                        if hasattr(keyboard.Key, 'media_play_pause') and key == keyboard.Key.media_play_pause:
                            self.root.after(0, self._toggle_playback)
                        elif hasattr(keyboard.Key, 'media_volume_up') and key == keyboard.Key.media_volume_up:
                            self.root.after(0, lambda: self._adjust_volume(5))
                        elif hasattr(keyboard.Key, 'media_volume_down') and key == keyboard.Key.media_volume_down:
                            self.root.after(0, lambda: self._adjust_volume(-5))
                        return

                    # When minimized: Space = Play/Pause
                    if key == keyboard.Key.space:
                        self.root.after(0, self._toggle_playback)
                        return

                    # When minimized: Up/Down = Volume
                    if key == keyboard.Key.up:
                        self.root.after(0, lambda: self._adjust_volume(5))
                    elif key == keyboard.Key.down:
                        self.root.after(0, lambda: self._adjust_volume(-5))

                    # Media keys always work
                    if hasattr(keyboard.Key, 'media_play_pause') and key == keyboard.Key.media_play_pause:
                        self.root.after(0, self._toggle_playback)
                    elif hasattr(keyboard.Key, 'media_volume_up') and key == keyboard.Key.media_volume_up:
                        self.root.after(0, lambda: self._adjust_volume(5))
                    elif hasattr(keyboard.Key, 'media_volume_down') and key == keyboard.Key.media_volume_down:
                        self.root.after(0, lambda: self._adjust_volume(-5))

                except Exception as e:
                    pass  # Ignore errors in hotkey handler

            # Start listener in background thread
            self._global_hotkey_listener = keyboard.Listener(on_press=on_press)
            self._global_hotkey_listener.daemon = True
            self._global_hotkey_listener.start()

            self.log("Global hotkeys enabled (Space=Play/Pause, Up/Down=Volume when minimized)", "INFO")

        except ImportError:
            self.log("pynput not installed - global hotkeys disabled", "WARNING")
        except Exception as e:
            self.log(f"Failed to setup global hotkeys: {e}", "WARNING")

    def _toggle_playback(self):
        """Toggle play/stop"""
        if self.is_playing:
            self.stop_playback()
        elif self.current_station:
            self.play_station(self.current_station.name)
        elif hasattr(self, 'player_ui') and self.player_ui.station_combo.get():
            self.play_station(self.player_ui.station_combo.get())

    def _handle_up_key(self, event):
        """Handle Up key - adjust volume only if no widget needs arrow keys"""
        if self._widget_uses_arrow_keys(event.widget):
            return  # Let widget handle it
        self._adjust_volume(5)
        return "break"

    def _handle_down_key(self, event):
        """Handle Down key - adjust volume only if no widget needs arrow keys"""
        if self._widget_uses_arrow_keys(event.widget):
            return  # Let widget handle it
        self._adjust_volume(-5)
        return "break"

    def _widget_uses_arrow_keys(self, widget):
        """Check if widget uses arrow keys for navigation"""
        widget_class = widget.winfo_class()
        # Widgets that use arrow keys: Combobox, Listbox, Treeview, Entry, Text, Spinbox
        arrow_widgets = ('TCombobox', 'Combobox', 'Listbox', 'Treeview',
                        'TEntry', 'Entry', 'Text', 'TSpinbox', 'Spinbox')
        return widget_class in arrow_widgets

    def _handle_space_key(self, event):
        """Handle space key - mute toggle, prevent button activation"""
        self._toggle_mute()
        return "break"  # Prevent default button activation

    def _toggle_mute(self):
        """Toggle mute"""
        if not hasattr(self, '_is_muted'):
            self._is_muted = False
            self._pre_mute_volume = 50

        if self._is_muted:
            # Unmute - restore previous volume
            self.player.audio_set_volume(self._pre_mute_volume)
            if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
                self.player_ui.volume_scale.set(self._pre_mute_volume)
            self._is_muted = False
            self.log(f"Unmuted - Volume: {self._pre_mute_volume}%", "INFO")
        else:
            # Mute - save current volume and set to 0
            if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
                self._pre_mute_volume = int(self.player_ui.volume_scale.get())
            else:
                self._pre_mute_volume = self.player.audio_get_volume()
            self.player.audio_set_volume(0)
            if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
                self.player_ui.volume_scale.set(0)
            self._is_muted = True
            self.log("Muted", "INFO")

    def _adjust_volume(self, delta: int):
        """Adjust volume by delta"""
        if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
            current = int(self.player_ui.volume_scale.get())
            new_vol = max(0, min(100, current + delta))
            self.player_ui.volume_scale.set(new_vol)
            self.set_volume(new_vol)

    def _create_menu_bar(self):
        """Create application menu bar"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Open Recordings Folder", command=self._open_recordings_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.shutdown, accelerator="Ctrl+Q")
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="View", menu=view_menu)
        view_menu.add_command(label="Refresh", command=self._refresh_current_view, accelerator="F5")
        view_menu.add_separator()
        view_menu.add_checkbutton(label="Show Log", command=self._toggle_log_tab)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="Help", command=self._show_help, accelerator="F1")
        help_menu.add_command(label="Keyboard Shortcuts", command=self._show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self._show_about)
    
    def _build_player_ui(self):
        """Build player tab UI"""
        from ui.player_ui import PlayerUI
        
        self.player_ui = PlayerUI(self.player_frame, logger=self.log)
        self.player_ui.set_callbacks(
            on_play=self.play_station,
            on_stop=self.stop_playback,
            on_record_toggle=self.toggle_recording,
            on_timed_record=self.show_timed_record_dialog,
            on_minimize_to_tray=self.minimize_to_tray,
            on_volume_change=self.set_volume,
            on_station_select=self.play_station
        )
        self.player_ui.build()
        
        # Update station lists
        stations = [s.name for s in self.station_manager.get_all_stations()]
        favorites = [s.name for s in self.station_manager.get_favorites()]
        self.player_ui.update_stations(stations)
        self.player_ui.update_favorites(favorites)
    
    def _build_library_ui(self):
        """Build library tab UI"""
        from ui.library_ui import LibraryUI

        self.library_ui = LibraryUI(self.library_frame, logger=self.log)
        self.library_ui.set_callbacks(
            on_play=self._play_recording,
            on_stop=self._stop_library_playback,
            on_delete=self._delete_recording,
            on_refresh=self._refresh_library,
            on_sort_filter_changed=self._apply_library_sort_filter,
            on_rename=self._rename_recording,
            on_show_in_folder=self._show_recording_in_folder,
            on_open_folder=self._open_recordings_folder,
            on_clean_small=self._clean_small_files,
            on_enrich_metadata=self._enrich_metadata,
            on_save_trimmed=self._save_trimmed_track,
            on_volume_change=self._set_library_volume,
            on_test_track_display=self._test_track_display
        )
        self.library_ui.build()

        # Delay library refresh until UI is rendered
        self.root.after(500, self._refresh_library)

        # Library playback player (separate from main player)
        self._library_player = self.vlc_instance.media_player_new()
        self._library_playing = False
    
    def _build_schedule_ui(self):
        """Build schedule tab UI"""
        from ui.schedule_ui import ScheduleUI
        
        self.schedule_ui = ScheduleUI(self.schedule_frame, logger=self.log)
        self.schedule_ui.set_callbacks(
            on_add=self._add_schedule,
            on_edit=self._edit_schedule,
            on_delete=self._delete_schedule,
            on_refresh=self._refresh_schedules
        )
        self.schedule_ui.build()
        self._refresh_schedules()
    
    def _build_stations_ui(self):
        """Build stations tab UI"""
        from ui.stations_ui import StationsUI

        self.stations_ui = StationsUI(self.stations_frame, logger=self.log)
        self.stations_ui.set_callbacks(
            on_play_station=self.play_station,
            on_add_station=self._add_new_station,
            on_edit_station=self._edit_station,
            on_delete_station=self._delete_station,
            on_toggle_favorite=self._toggle_station_favorite,
            on_import_stations=self._import_stations,
            on_export_stations=self._export_stations,
            on_check_status=self._check_station_status,
            on_refresh=self._refresh_stations_list
        )
        self.stations_ui.build()
        self._refresh_stations_list()

    def _refresh_stations_list(self):
        """Refresh the stations list in the Stations tab"""
        stations_data = []
        for station in self.station_manager.get_all_stations():
            stations_data.append({
                'name': station.name,
                'url': station.url,
                'genre': station.genre,
                'country': station.country,
                'status': station.status,
                'favorite': station.favorite,
                'play_count': station.play_count
            })
        if hasattr(self, 'stations_ui'):
            self.stations_ui.update_stations(stations_data)

    def _check_station_status(self, station_name: str = None):
        """Check if station(s) are online"""
        import urllib.request

        def check_single_station(name: str, url: str):
            """Check a single station's status"""
            try:
                req = urllib.request.Request(url, method='HEAD')
                req.add_header('User-Agent', 'SymonsInternetRadio/4.0.0')
                with urllib.request.urlopen(req, timeout=5) as response:
                    status = 'online' if response.status == 200 else 'offline'
            except Exception:
                status = 'offline'

            # Update station manager
            self.station_manager.update_station_status(name, status)

            # Update UI from main thread
            self.root.after(0, lambda: self._update_station_status_display(name, status))
            return status

        def check_stations_thread():
            """Background thread to check stations"""
            if station_name:
                # Check single station
                station = self.station_manager.get_station(station_name)
                if station:
                    self.log(f"Checking status: {station_name}", "INFO")
                    check_single_station(station_name, station.url)
            else:
                # Check all stations
                stations = self.station_manager.get_all_stations()
                total = len(stations)
                self.log(f"Checking status of {total} stations...", "INFO")

                # Show progress indicator
                self.root.after(0, lambda: self.stations_ui.show_progress(total))

                for i, station in enumerate(stations):
                    # Update progress
                    self.root.after(0, lambda idx=i+1, name=station.name:
                                   self.stations_ui.update_progress(idx, total, name))
                    check_single_station(station.name, station.url)

                # Hide progress indicator and resort by status (online first)
                self.root.after(0, lambda: self.stations_ui.hide_progress())
                self.root.after(0, lambda: self._refresh_stations_list())
                self.root.after(50, lambda: self.stations_ui.sort_by_status())
                self.log("Status check complete", "INFO")

        # Run in background thread
        thread = threading.Thread(target=check_stations_thread, daemon=True)
        thread.start()

        if station_name:
            self.log(f"Checking status of {station_name}...", "INFO")
        else:
            self.log("Checking status of all stations (this may take a moment)...", "INFO")

    def _update_station_status_display(self, station_name: str, status: str):
        """Update the status display in the Stations tab"""
        if hasattr(self, 'stations_ui'):
            self.stations_ui.update_station_status(station_name, status)

    def _add_new_station(self, station_data: dict):
        """Add a new station from dialog"""
        name = station_data['name']
        url = station_data['url']
        genre = station_data.get('genre', '')
        country = station_data.get('country', '')
        favorite = station_data.get('favorite', False)

        self.station_manager.add_station(name, url, genre, country=country, favorite=favorite)
        self._refresh_stations_list()
        self._update_player_dropdowns()
        self.log(f"Added station: {name}", "INFO")

    def _edit_station(self, old_name: str, station_data: dict):
        """Edit an existing station"""
        new_name = station_data['name']
        # If name changed, remove old and add new
        if old_name != new_name:
            self.station_manager.remove_station(old_name)
            self._add_new_station(station_data)
        else:
            # Update existing station
            self.station_manager.update_station(
                old_name,
                url=station_data['url'],
                genre=station_data.get('genre', ''),
                country=station_data.get('country', ''),
                favorite=station_data.get('favorite', False)
            )
            self._refresh_stations_list()
            self._update_player_dropdowns()
        self.log(f"Updated station: {new_name}", "INFO")

    def _delete_station(self, station_name: str):
        """Delete a station"""
        self.station_manager.remove_station(station_name)
        self._refresh_stations_list()
        self._update_player_dropdowns()
        self.log(f"Deleted station: {station_name}", "INFO")

    def _toggle_station_favorite(self, station_name: str):
        """Toggle favorite status of a station"""
        station = self.station_manager.get_station(station_name)
        if station:
            station.favorite = not station.favorite
            self.station_manager.save_stations()
            self._refresh_stations_list()
            self._update_player_dropdowns()

    def _import_stations(self, filepath: str):
        """Import stations from a JSON file"""
        try:
            count = self.station_manager.import_stations(filepath)

            self._refresh_stations_list()
            self._update_player_dropdowns()
            self.log(f"Imported {count} stations from {filepath}", "INFO")
            from tkinter import messagebox
            messagebox.showinfo("Import Complete", f"Imported {count} stations.")

        except Exception as e:
            self.log(f"Error importing stations: {e}", "ERROR")
            from tkinter import messagebox
            messagebox.showerror("Import Error", f"Failed to import stations:\n{str(e)}")

    def _export_stations(self, filepath: str):
        """Export stations to a JSON file"""
        try:
            success = self.station_manager.export_stations(filepath)

            if success:
                count = len(self.station_manager)
                self.log(f"Exported stations to {filepath}", "INFO")
                from tkinter import messagebox
                messagebox.showinfo("Export Complete", f"Exported {count} stations.")
            else:
                raise Exception("Export failed")

        except Exception as e:
            self.log(f"Error exporting stations: {e}", "ERROR")
            from tkinter import messagebox
            messagebox.showerror("Export Error", f"Failed to export stations:\n{str(e)}")

    def _update_player_dropdowns(self):
        """Update station dropdowns in Player tab"""
        stations = [s.name for s in self.station_manager.get_all_stations()]
        favorites = [s.name for s in self.station_manager.get_favorites()]
        if hasattr(self, 'player_ui'):
            self.player_ui.update_stations(stations)
            self.player_ui.update_favorites(favorites)

    def _build_discovery_ui(self):
        """Build station discovery tab UI"""
        from ui.discovery_ui import DiscoveryUI

        self.discovery_ui = DiscoveryUI(self.discovery_frame, logger=self.log)
        self.discovery_ui.set_callbacks(
            on_preview_station=self._preview_discovered_station,
            on_stop_preview=self._stop_preview,
            on_add_station=self._add_discovered_station
        )
        self.discovery_ui.build()

    def _preview_discovered_station(self, station_data: dict):
        """Preview a station from discovery"""
        try:
            url = station_data['url']
            name = station_data['name']

            # Stop current playback
            if self.is_playing:
                self.stop_playback()

            # Play the station
            media = self.vlc_instance.media_new(url)
            self.player.set_media(media)
            self.player.play()

            # Apply current volume
            self.player.audio_set_volume(50)

            self.log(f"Previewing discovered station: {name}", "INFO")

        except Exception as e:
            self.log(f"Error previewing station: {e}", "ERROR")
            from tkinter import messagebox
            messagebox.showerror("Preview Error", f"Could not preview station:\n{str(e)}")

    def _stop_preview(self):
        """Stop preview playback"""
        self.player.stop()
        self.log("Preview stopped", "INFO")

    def _add_discovered_station(self, station_data: dict) -> bool:
        """Add a discovered station to the station list"""
        try:
            name = station_data['name']
            url = station_data['url']
            genre = station_data.get('genre', '')
            country = station_data.get('country', '')

            # Check if station already exists
            existing = self.station_manager.get_station(name)
            if existing:
                from tkinter import messagebox
                response = messagebox.askyesno("Station Exists",
                                               f"'{name}' already exists.\n\nUpdate its URL?")
                if not response:
                    return False
                # Update existing station
                self.station_manager.update_station(name, url=url, genre=genre, country=country)
            else:
                # Add new station
                self.station_manager.add_station(name, url, genre, country=country)

            # Update player UI dropdowns
            self._update_player_dropdowns()
            # Refresh stations list
            self._refresh_stations_list()

            self.log(f"Added discovered station: {name}", "INFO")
            return True

        except Exception as e:
            self.log(f"Error adding station: {e}", "ERROR")
            return False

    def _build_splitter_ui(self):
        """Build track splitter tab UI"""
        from ui.splitter_ui import SplitterUI

        self.splitter_ui = SplitterUI(self.splitter_frame, logger=self.log)
        self.splitter_ui.set_callbacks(
            on_refresh=self._refresh_splitter_recordings,
            on_split=self._split_selected_recording,
            on_split_all=self._split_all_unsplit_recordings,
            on_stop_split_all=self._stop_split_all_recordings
        )
        self.splitter_ui.build()

        # Initial refresh
        self.root.after(500, self._refresh_splitter_recordings)

    def _refresh_splitter_recordings(self):
        """Refresh the list of recordings available for splitting"""
        from itertools import groupby

        recordings = []

        if not os.path.exists(RECORDINGS_DIR):
            self.splitter_ui.update_recordings_list([])
            self.splitter_ui.set_status("No recordings directory found", "gray")
            return

        # Find MP3 files with corresponding .txt metadata files
        for filename in os.listdir(RECORDINGS_DIR):
            if filename.endswith('.mp3'):
                # Check for both naming conventions: .txt and _tracks.txt
                txt_file1 = filename.replace('.mp3', '.txt')
                txt_file2 = filename.replace('.mp3', '_tracks.txt')
                txt_path1 = os.path.join(RECORDINGS_DIR, txt_file1)
                txt_path2 = os.path.join(RECORDINGS_DIR, txt_file2)

                txt_path = None
                if os.path.exists(txt_path1):
                    txt_path = txt_path1
                elif os.path.exists(txt_path2):
                    txt_path = txt_path2

                if txt_path:
                    mp3_path = os.path.join(RECORDINGS_DIR, filename)
                    size_mb = os.path.getsize(mp3_path) / (1024 * 1024)

                    # Extract timestamp for sorting
                    file_without_ext = filename.replace('.mp3', '')
                    part_num = 0
                    if '_part' in file_without_ext:
                        try:
                            part_str = file_without_ext.split('_part')[-1]
                            part_num = int(part_str)
                            file_without_ext = '_part'.join(file_without_ext.split('_part')[:-1])
                        except:
                            pass

                    parts = file_without_ext.rsplit('_', 2)
                    timestamp = parts[-2] + '_' + parts[-1] if len(parts) >= 2 else file_without_ext

                    # Check if already split
                    station_name, date_str = self._extract_station_and_date(mp3_path)
                    output_dir = os.path.join(RECORDINGS_DIR, "Split", station_name, date_str)
                    is_split = os.path.exists(output_dir) and any(f.endswith('.mp3') for f in os.listdir(output_dir))

                    # Check track count to detect too-small recordings
                    status = 'unsplit'
                    if is_split:
                        status = 'split'
                    else:
                        try:
                            tracks = self._parse_track_info(txt_path)
                            if len(tracks) < 2:
                                status = 'too_small'
                        except Exception:
                            pass

                    recordings.append((filename, size_mb, timestamp, part_num, status))

        # Sort by timestamp (newest first), then by part number
        recordings.sort(key=lambda x: (x[2], x[3]), reverse=True)

        # Group by timestamp and sort parts ascending within each group
        grouped = []
        for timestamp, group in groupby(recordings, key=lambda x: x[2]):
            group_list = list(group)
            group_list.sort(key=lambda x: x[3])
            grouped.extend(group_list)

        # Format for display with split status
        display_list = []
        split_count = 0
        too_small_count = 0
        unsplit_count = 0
        for rec in grouped:
            status = rec[4]
            if status == 'split':
                split_count += 1
                text = f"{rec[0]} ({rec[1]:.1f} MB) [SPLIT]"
            elif status == 'too_small':
                too_small_count += 1
                text = f"{rec[0]} ({rec[1]:.1f} MB) [TOO SMALL]"
            else:
                unsplit_count += 1
                text = f"{rec[0]} ({rec[1]:.1f} MB)"
            display_list.append((text, status))

        self.splitter_ui.update_recordings_list(display_list)
        self.splitter_ui.update_split_all_count(unsplit_count)

        if recordings:
            self.splitter_ui.set_status(
                f"Found {len(recordings)} recordings ({split_count} already split)", "black")
        else:
            self.splitter_ui.set_status("No recordings with metadata found", "gray")

    def _split_selected_recording(self, selected_text: str):
        """Split the selected recording into individual tracks"""
        filename = selected_text.split(' (')[0]  # Remove size info

        mp3_path = os.path.join(RECORDINGS_DIR, filename)

        # Check for both naming conventions
        txt_path1 = mp3_path.replace('.mp3', '.txt')
        txt_path2 = mp3_path.replace('.mp3', '_tracks.txt')

        if os.path.exists(txt_path1):
            txt_path = txt_path1
        elif os.path.exists(txt_path2):
            txt_path = txt_path2
        else:
            txt_path = None

        if not os.path.exists(mp3_path) or not txt_path:
            from tkinter import messagebox
            messagebox.showerror("File Not Found", "Recording or metadata file not found.")
            return

        # Check if already split
        station_name, date_str = self._extract_station_and_date(mp3_path)
        output_dir = os.path.join(RECORDINGS_DIR, "Split", station_name, date_str)
        if os.path.exists(output_dir) and any(f.endswith('.mp3') for f in os.listdir(output_dir)):
            existing_count = sum(1 for f in os.listdir(output_dir) if f.endswith('.mp3'))
            from tkinter import messagebox
            if not messagebox.askyesno(
                "Already Split",
                f"This recording has already been split.\n\n"
                f"Found {existing_count} existing tracks in:\n"
                f"Split/{station_name}/{date_str}/\n\n"
                f"Split again? (existing files may be overwritten)"):
                return

        settings = self.splitter_ui.get_settings()

        # Confirm action
        msg = f"Split '{filename}' into individual track files?\n\n"
        msg += f"Original file will be {'kept' if settings['keep_original'] else 'deleted'}."

        from tkinter import messagebox
        if not messagebox.askyesno("Confirm Split", msg):
            return

        # Run splitting in separate thread
        thread = threading.Thread(
            target=self._split_recording_thread,
            args=(mp3_path, txt_path, settings),
            daemon=True
        )
        thread.start()

    def _split_recording_thread(self, mp3_path: str, txt_path: str, settings: dict):
        """Thread function to split recording"""
        import subprocess
        from tkinter import messagebox

        try:
            # Parse track info from txt file
            tracks = self._parse_track_info(txt_path)

            if len(tracks) < 2:
                self.root.after(0, lambda: messagebox.showinfo(
                    "No Tracks Found",
                    "This recording doesn't have enough track changes to split.\n"
                    "At least 2 different tracks are needed."
                ))
                return

            # Filter out very short tracks
            min_length = settings['min_track_length']
            filtered_tracks = []

            for i, track in enumerate(tracks):
                start_time = track['elapsed_seconds']
                end_time = tracks[i+1]['elapsed_seconds'] if i+1 < len(tracks) else None

                if end_time is not None:
                    duration = end_time - start_time
                    if duration < min_length and min_length > 0:
                        continue

                filtered_tracks.append(track)

            if len(filtered_tracks) < 1:
                msg = f"All tracks were too short (< {min_length} seconds).\n\n"
                msg += "Try reducing the 'Min track length' setting."
                self.root.after(0, lambda: messagebox.showwarning("No Valid Tracks", msg))
                return

            # Create output directory: Split/Station/Date/
            station_name, date_str = self._extract_station_and_date(mp3_path)
            output_base = os.path.join(RECORDINGS_DIR, "Split", station_name, date_str)
            os.makedirs(output_base, exist_ok=True)

            # Update UI
            total_tracks = len(filtered_tracks)
            self.root.after(0, lambda: self.splitter_ui.set_progress(0, total_tracks))
            self.root.after(0, lambda: self.splitter_ui.set_status(
                f"Splitting {total_tracks} tracks...", "blue"
            ))

            # Split each track
            successful_splits = 0

            for i, track in enumerate(filtered_tracks):
                self.root.after(0, lambda i=i: self.splitter_ui.set_progress(i, total_tracks))
                self.root.after(0, lambda i=i, t=total_tracks: self.splitter_ui.set_status(
                    f"Splitting track {i+1} of {t}...", "blue"
                ))

                try:
                    orig_index = tracks.index(track)
                    start_time = track['elapsed_seconds']
                    end_time = tracks[orig_index+1]['elapsed_seconds'] if orig_index+1 < len(tracks) else None

                    # Apply trim settings
                    start_time += settings['trim_start']
                    if end_time is not None:
                        end_time -= settings['trim_end']
                        if end_time <= start_time:
                            continue

                    track_title = track.get('title', 'Unknown_Track')
                    track_artist = track.get('artist', '')

                    safe_title = self._sanitize_filename(track_title)
                    output_file = os.path.join(output_base, f"{i+1:02d}_{safe_title}.mp3")

                    # Use FFmpeg to extract segment
                    self._ffmpeg_split(mp3_path, start_time, end_time, output_file)

                    if os.path.exists(output_file) and os.path.getsize(output_file) > 0:
                        successful_splits += 1

                        # Add ID3 tags if enabled
                        if settings['add_id3']:
                            self._add_split_id3_tags(output_file, track_artist, track_title, station_name)

                except Exception as e:
                    self.log(f"Error splitting track {i+1}: {e}", "ERROR")

            # Delete original if requested
            if not settings['keep_original']:
                os.remove(mp3_path)
                os.remove(txt_path)

            # Update UI
            self.root.after(0, lambda: self.splitter_ui.set_progress(total_tracks, total_tracks))
            self.root.after(0, lambda: self.splitter_ui.set_status(
                f"Split complete! {successful_splits} tracks saved to {output_base}", "green"
            ))

            # Show result
            summary = f"Successfully split {successful_splits} tracks!\n\nLocation:\n{output_base}"
            self.root.after(0, lambda: messagebox.showinfo("Split Complete", summary))

            # Refresh list
            self.root.after(0, self._refresh_splitter_recordings)

        except Exception as e:
            self.root.after(0, lambda: self.splitter_ui.set_status(f"Error: {str(e)}", "red"))
            self.root.after(0, lambda: messagebox.showerror("Split Error", f"Error splitting recording:\n{str(e)}"))

    def _split_all_unsplit_recordings(self):
        """Split all recordings that haven't been split yet"""
        from tkinter import messagebox

        if not os.path.exists(RECORDINGS_DIR):
            messagebox.showinfo("No Recordings", "No recordings directory found.")
            return

        # Collect unsplit recordings (MP3+TXT pairs that haven't been split and have enough tracks)
        unsplit = []
        for filename in os.listdir(RECORDINGS_DIR):
            if filename.endswith('.mp3'):
                txt_path1 = os.path.join(RECORDINGS_DIR, filename.replace('.mp3', '.txt'))
                txt_path2 = os.path.join(RECORDINGS_DIR, filename.replace('.mp3', '_tracks.txt'))

                txt_path = None
                if os.path.exists(txt_path1):
                    txt_path = txt_path1
                elif os.path.exists(txt_path2):
                    txt_path = txt_path2

                if txt_path:
                    mp3_path = os.path.join(RECORDINGS_DIR, filename)
                    station_name, date_str = self._extract_station_and_date(mp3_path)
                    output_dir = os.path.join(RECORDINGS_DIR, "Split", station_name, date_str)
                    is_split = os.path.exists(output_dir) and any(
                        f.endswith('.mp3') for f in os.listdir(output_dir))
                    if not is_split:
                        # Skip recordings with too few tracks
                        try:
                            tracks = self._parse_track_info(txt_path)
                            if len(tracks) < 2:
                                continue
                        except Exception:
                            continue
                        unsplit.append((mp3_path, txt_path))

        if not unsplit:
            messagebox.showinfo("All Split", "All recordings have already been split.")
            return

        settings = self.splitter_ui.get_settings()
        self._split_all_stop_requested = False
        self.splitter_ui.show_stop_button(True)

        thread = threading.Thread(
            target=self._split_all_unsplit_thread,
            args=(unsplit, settings),
            daemon=True
        )
        thread.start()

    def _stop_split_all_recordings(self):
        """Request stop of the batch split operation"""
        self._split_all_stop_requested = True
        self.splitter_ui.set_status("Stopping after current recording...", "orange")

    def _split_all_unsplit_thread(self, unsplit_list: list, settings: dict):
        """Thread function to split all unsplit recordings sequentially"""
        from tkinter import messagebox

        total = len(unsplit_list)
        successful = 0
        failed = 0
        stopped = False

        for idx, (mp3_path, txt_path) in enumerate(unsplit_list):
            if self._split_all_stop_requested:
                stopped = True
                break

            filename = os.path.basename(mp3_path)
            self.root.after(0, lambda idx=idx, fn=filename, t=total: self.splitter_ui.set_status(
                f"Splitting {idx+1} of {t}: {fn}", "blue"
            ))
            self.root.after(0, lambda idx=idx, t=total: self.splitter_ui.set_progress(idx, t))

            try:
                self._split_recording_thread(mp3_path, txt_path, settings)
                successful += 1
            except Exception as e:
                self.log(f"Error batch-splitting {filename}: {e}", "ERROR")
                failed += 1

        self.root.after(0, lambda: self.splitter_ui.show_stop_button(False))
        self.root.after(0, lambda: self.splitter_ui.set_progress(total, total))

        if stopped:
            status_msg = f"Batch split stopped. {successful} of {total} recordings processed"
            self.root.after(0, lambda: self.splitter_ui.set_status(status_msg, "orange"))
        else:
            status_msg = f"Batch split complete! {successful} of {total} recordings processed"
            self.root.after(0, lambda: self.splitter_ui.set_status(status_msg, "green"))

        summary = f"Batch split {'stopped' if stopped else 'complete'}!\n\n"
        summary += f"Processed: {successful} of {total} recordings"
        if failed > 0:
            summary += f"\nFailed: {failed}"
        if stopped:
            summary += f"\nRemaining: {total - successful - failed}"
        self.root.after(0, lambda: messagebox.showinfo("Batch Split Complete", summary))

        # Refresh list to show updated split status
        self.root.after(0, self._refresh_splitter_recordings)

    def _parse_track_info(self, txt_path: str) -> list:
        """Parse track information from metadata text file"""
        tracks = []

        with open(txt_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            if line.startswith('[') and 'Recording:' in line:
                try:
                    parts = line.split('(Recording: ')
                    if len(parts) < 2:
                        continue

                    elapsed_str = parts[1].split(')')[0]
                    time_parts = elapsed_str.split(':')
                    if len(time_parts) == 3:
                        hours, mins, secs = time_parts
                        elapsed_seconds = int(hours) * 3600 + int(mins) * 60 + int(secs)
                    else:
                        continue

                    if i + 1 < len(lines):
                        track_line = lines[i + 1].strip()

                        if '[Periodic Update]' in track_line:
                            continue

                        artist = ""
                        title = track_line

                        if track_line.startswith('Now Playing: '):
                            track_line = track_line.replace('Now Playing: ', '')

                        if ' - ' in track_line:
                            parts = track_line.split(' - ', 1)
                            artist = parts[0].strip()
                            title = parts[1].strip()

                        if not tracks or tracks[-1]['title'] != title:
                            tracks.append({
                                'elapsed_seconds': elapsed_seconds,
                                'title': title,
                                'artist': artist
                            })

                except Exception as e:
                    continue

        return tracks

    def _extract_station_and_date(self, mp3_path: str) -> tuple:
        """Extract station name and date from filename"""
        filename = os.path.basename(mp3_path)
        base = filename.replace('.mp3', '')

        # Remove part number if present
        if '_part' in base:
            base = '_part'.join(base.split('_part')[:-1])

        parts = base.split('_')

        if len(parts) >= 2:
            date_str = parts[-2] if len(parts) >= 2 else "Unknown_Date"
            station_name = '_'.join(parts[:-2]) if len(parts) > 2 else "Unknown_Station"
        else:
            station_name = "Unknown_Station"
            date_str = "Unknown_Date"

        return station_name, date_str

    def _sanitize_filename(self, filename: str) -> str:
        """Create a safe filename from track title"""
        for char in ['/', '\\', ':', '*', '?', '"', '<', '>', '|']:
            filename = filename.replace(char, '_')
        if len(filename) > 100:
            filename = filename[:100]
        return filename

    def _ffmpeg_split(self, input_file: str, start_seconds: float, end_seconds: float, output_file: str):
        """Use FFmpeg to extract a segment from the MP3"""
        import subprocess

        cmd = ['ffmpeg', '-i', input_file, '-ss', str(start_seconds)]

        if end_seconds is not None:
            duration = end_seconds - start_seconds
            cmd.extend(['-t', str(duration)])

        cmd.extend(['-acodec', 'copy', '-y', output_file])

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    def _add_split_id3_tags(self, mp3_file: str, artist: str, title: str, station: str = None):
        """Add ID3 tags to split MP3 file"""
        try:
            from mutagen.id3 import ID3, TIT2, TPE1, TRSN, TPE2

            try:
                tags = ID3(mp3_file)
            except:
                tags = ID3()

            if title:
                tags["TIT2"] = TIT2(encoding=3, text=title)
            if artist:
                tags["TPE1"] = TPE1(encoding=3, text=artist)
            if station:
                tags["TRSN"] = TRSN(encoding=3, text=station)
                tags["TPE2"] = TPE2(encoding=3, text=station)

            tags.save(mp3_file)

        except ImportError:
            self.log("mutagen not installed - skipping ID3 tags", "WARNING")
        except Exception as e:
            self.log(f"Error adding ID3 tags: {e}", "DEBUG")

    def _build_analyse_ui(self):
        """Build the gap analysis UI"""
        from ui.analyse_ui import AnalyseUI

        self.analyse_ui = AnalyseUI(self.analyse_frame, self.log)
        self.analyse_ui.set_callbacks(
            on_browse=self._analyse_browse_directory,
            on_run_analysis=self._run_gap_analysis,
            on_station_select=self._analyse_station_select,
            on_view_plots=self._analyse_view_plots,
            on_apply_threshold=self._analyse_apply_threshold,
            on_export=self._analyse_export_results
        )
        self.analyse_ui.build()
        self.analyse_ui.set_directory(RECORDINGS_DIR)

        # Store analysis results
        self._analysis_results = None

    def _analyse_browse_directory(self):
        """Select directory for gap analysis"""
        from tkinter import filedialog
        directory = filedialog.askdirectory(
            title="Select Recordings Directory",
            initialdir=self.analyse_ui.get_directory()
        )
        if directory:
            self.analyse_ui.set_directory(directory)

    def _run_gap_analysis(self):
        """Run gap analysis on recordings"""
        from tkinter import messagebox
        import threading

        recordings_dir = self.analyse_ui.get_directory()
        if not os.path.isdir(recordings_dir):
            messagebox.showwarning("Invalid Directory", "Please select a valid recordings directory.")
            return

        # Run analysis in thread
        thread = threading.Thread(target=self._run_gap_analysis_thread,
                                 args=(recordings_dir,), daemon=True)
        thread.start()

    def _run_gap_analysis_thread(self, recordings_dir):
        """Thread function to run gap analysis"""
        from tkinter import messagebox
        from collections import defaultdict
        from datetime import datetime
        import re

        try:
            # Update UI
            self.root.after(0, self.analyse_ui.start_progress)
            self.root.after(0, lambda: self.analyse_ui.set_status("Analyzing recordings...", "blue"))

            # Initialize
            results = defaultdict(lambda: defaultdict(list))
            station_data = {}

            # Find all .txt files
            txt_files = []
            for root, dirs, files in os.walk(recordings_dir):
                for f in files:
                    if f.endswith('.txt'):
                        txt_files.append(os.path.join(root, f))

            if not txt_files:
                self.root.after(0, self.analyse_ui.stop_progress)
                self.root.after(0, lambda: self.analyse_ui.set_status("No metadata files found", "red"))
                self.root.after(0, lambda: messagebox.showwarning(
                    "No Data", "No metadata (.txt) files found in the recordings directory."
                ))
                return

            self.root.after(0, lambda: self.analyse_ui.set_status(
                f"Processing {len(txt_files)} files...", "blue"
            ))

            processed = 0

            # Process each metadata file
            for filepath in txt_files:
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                    filename = os.path.basename(filepath)
                    station_name = filename.split('_')[0] if '_' in filename else 'Unknown'

                    # Extract date from filename
                    date_match = re.search(r'_(\d{8})_', filename)
                    if date_match:
                        date_str = date_match.group(1)
                        record_date = datetime.strptime(date_str, '%Y%m%d').strftime('%Y-%m-%d')
                    else:
                        record_date = 'Unknown'

                    # Parse track entries
                    pattern = r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] \(Recording: (\d+:\d{2}:\d{2})\)'
                    matches = list(re.finditer(pattern, content))

                    if len(matches) < 2:
                        continue

                    # Extract track timing
                    tracks = []
                    for match in matches:
                        elapsed_str = match.group(2)
                        parts = elapsed_str.split(':')
                        if len(parts) == 3:
                            hours, minutes, seconds = map(int, parts)
                            elapsed_seconds = hours * 3600 + minutes * 60 + seconds
                            tracks.append(elapsed_seconds)

                    # Calculate gaps
                    gaps = []
                    for i in range(len(tracks) - 1):
                        gap = tracks[i + 1] - tracks[i]
                        if gap > 0:
                            gaps.append(gap)

                    if gaps:
                        results[station_name][record_date].extend(gaps)
                        processed += 1

                except Exception as e:
                    self.log(f"Error processing {filepath}: {e}", "DEBUG")
                    continue

            if processed == 0:
                self.root.after(0, self.analyse_ui.stop_progress)
                self.root.after(0, lambda: self.analyse_ui.set_status("No valid track data found", "red"))
                self.root.after(0, lambda: messagebox.showwarning(
                    "No Data",
                    "No valid track timing data found in metadata files.\n\n"
                    "Ensure recordings have metadata with track timestamps."
                ))
                return

            # Calculate statistics
            try:
                import numpy as np
            except ImportError:
                self.root.after(0, self.analyse_ui.stop_progress)
                self.root.after(0, lambda: messagebox.showerror(
                    "Module Missing",
                    "numpy is required for gap analysis.\n\nInstall with: pip install numpy"
                ))
                return

            for station, dates in results.items():
                station_stats = {'dates': {}, 'overall': {}}
                all_gaps = []

                for date, gaps in dates.items():
                    if gaps:
                        date_stats = {
                            'num_gaps': len(gaps),
                            'avg_gap': float(np.mean(gaps)),
                            'min_gap': float(np.min(gaps)),
                            'max_gap': float(np.max(gaps)),
                            'std_dev': float(np.std(gaps)),
                            'median': float(np.median(gaps)),
                            'percentile_25': float(np.percentile(gaps, 25)),
                            'percentile_75': float(np.percentile(gaps, 75)),
                            'percentile_90': float(np.percentile(gaps, 90)),
                            'percentile_95': float(np.percentile(gaps, 95))
                        }
                        station_stats['dates'][date] = date_stats
                        all_gaps.extend(gaps)

                if all_gaps:
                    station_stats['overall'] = {
                        'total_gaps': len(all_gaps),
                        'avg_gap': float(np.mean(all_gaps)),
                        'min_gap': float(np.min(all_gaps)),
                        'max_gap': float(np.max(all_gaps)),
                        'std_dev': float(np.std(all_gaps)),
                        'median': float(np.median(all_gaps)),
                        'percentile_25': float(np.percentile(all_gaps, 25)),
                        'percentile_75': float(np.percentile(all_gaps, 75)),
                        'percentile_90': float(np.percentile(all_gaps, 90)),
                        'percentile_95': float(np.percentile(all_gaps, 95))
                    }

                station_data[station] = station_stats

            # Store results
            self._analysis_results = {'raw_results': results, 'station_data': station_data}

            # Update UI
            self.root.after(0, self.analyse_ui.stop_progress)
            self.root.after(0, lambda: self.analyse_ui.set_status(
                f"Analysis complete! Found {len(station_data)} station(s)", "green"
            ))

            # Populate station list
            station_list = [f"{name} ({len(data['dates'])} dates)"
                          for name, data in sorted(station_data.items())]
            self.root.after(0, lambda: self.analyse_ui.populate_stations(station_list))

            summary = f"Analysis Complete!\n\nStations analyzed: {len(station_data)}\n"
            summary += f"Metadata files processed: {processed}\n\n"
            summary += "Select a station from the list to view statistics."
            self.root.after(0, lambda: messagebox.showinfo("Analysis Complete", summary))

        except Exception as e:
            self.root.after(0, self.analyse_ui.stop_progress)
            self.root.after(0, lambda: self.analyse_ui.set_status(f"Error: {str(e)[:50]}", "red"))
            self.root.after(0, lambda: messagebox.showerror(
                "Analysis Error", f"Error during gap analysis:\n\n{str(e)}"
            ))
            self.log(f"Error in gap analysis: {e}", "ERROR")

    def _analyse_station_select(self, station_name):
        """Handle station selection in analysis"""
        if not self._analysis_results:
            return

        station_data = self._analysis_results['station_data']
        if station_name in station_data:
            self._display_station_statistics(station_name, station_data[station_name])

    def _display_station_statistics(self, station_name, data):
        """Display detailed statistics for a station"""
        output = []
        output.append("=" * 70)
        output.append(f"TRACK GAP ANALYSIS: {station_name}")
        output.append("=" * 70)
        output.append("")
        output.append(f"Total Recordings: {len(data['dates'])}")
        output.append("")
        output.append("GAP STATISTICS BY DATE:")
        output.append("-" * 70)
        output.append(f"{'Date':<12} {'Gaps':<6} {'Avg Gap':<9} {'Min Gap':<9} {'Max Gap':<9} {'Std Dev':<9}")
        output.append("-" * 70)

        sorted_dates = sorted(data['dates'].items())
        for date, stats in sorted_dates:
            output.append(
                f"{date:<12} "
                f"{stats['num_gaps']:<6} "
                f"{stats['avg_gap']:>7.2f}s "
                f"{stats['min_gap']:>7.2f}s "
                f"{stats['max_gap']:>7.2f}s "
                f"{stats['std_dev']:>7.2f}s"
            )

        output.append("-" * 70)
        output.append("")

        if 'overall' in data and data['overall']:
            overall = data['overall']
            output.append("OVERALL STATISTICS:")
            output.append(f"  Total Gaps: {overall['total_gaps']}")
            output.append(f"  Average: {overall['avg_gap']:.2f}s")
            output.append(f"  Median: {overall['median']:.2f}s")
            output.append(f"  Min: {overall['min_gap']:.2f}s")
            output.append(f"  Max: {overall['max_gap']:.2f}s")
            output.append(f"  Std Dev: {overall['std_dev']:.2f}s")
            output.append("")
            output.append("PERCENTILES:")
            output.append(f"  25th: {overall['percentile_25']:.2f}s")
            output.append(f"  50th (Median): {overall['median']:.2f}s")
            output.append(f"  75th: {overall['percentile_75']:.2f}s")
            output.append(f"  90th: {overall['percentile_90']:.2f}s")
            output.append(f"  95th: {overall['percentile_95']:.2f}s")
            output.append("")
            output.append(f"RECOMMENDED THRESHOLD: {overall['median']:.2f}s (median)")
            output.append("")
            output.append("Use 'Apply to Track Splitter' button to set this threshold")

        self.analyse_ui.set_results_text("\n".join(output))

    def _analyse_view_plots(self):
        """View analysis plots"""
        from tkinter import messagebox

        station_name = self.analyse_ui.get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station first.")
            return

        if not self._analysis_results:
            return

        station_data = self._analysis_results['station_data']
        if station_name not in station_data:
            return

        try:
            import matplotlib
            matplotlib.use('TkAgg')
            import matplotlib.pyplot as plt
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
            from matplotlib.figure import Figure
        except ImportError:
            messagebox.showerror(
                "Module Missing",
                "matplotlib is required for plotting.\n\nInstall with: pip install matplotlib"
            )
            return

        data = station_data[station_name]
        sorted_dates = sorted(data['dates'].items())

        if not sorted_dates:
            messagebox.showwarning("No Data", "No date data available for plotting.")
            return

        dates = [d[0] for d in sorted_dates]
        avg_gaps = [d[1]['avg_gap'] for d in sorted_dates]
        min_gaps = [d[1]['min_gap'] for d in sorted_dates]
        max_gaps = [d[1]['max_gap'] for d in sorted_dates]

        # Create plot window
        plot_window = tk.Toplevel(self.root)
        plot_window.title(f"Gap Trends - {station_name}")
        plot_window.geometry("900x550")

        fig = Figure(figsize=(9, 5))
        ax = fig.add_subplot(111)

        ax.plot(dates, avg_gaps, 'b-o', label='Average Gap', linewidth=2, markersize=6)
        ax.plot(dates, min_gaps, 'g--', label='Min Gap', linewidth=1.5)
        ax.plot(dates, max_gaps, 'r--', label='Max Gap', linewidth=1.5)

        ax.set_xlabel('Recording Date', fontsize=11)
        ax.set_ylabel('Gap Duration (seconds)', fontsize=11)
        ax.set_title(f'Track Gap Trends - {station_name}', fontsize=13, fontweight='bold')
        ax.legend(loc='upper right')
        ax.grid(True, alpha=0.3)

        for label in ax.get_xticklabels():
            label.set_rotation(45)
            label.set_ha('right')

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=plot_window)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        toolbar = NavigationToolbar2Tk(canvas, plot_window)
        toolbar.update()

        ttk.Button(plot_window, text="Close", command=plot_window.destroy).pack(pady=5)

    def _analyse_apply_threshold(self):
        """Apply recommended threshold to Track Splitter"""
        from tkinter import messagebox

        station_name = self.analyse_ui.get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station first.")
            return

        if not self._analysis_results:
            return

        station_data = self._analysis_results['station_data']
        if station_name not in station_data:
            return

        overall = station_data[station_name].get('overall', {})
        recommended = overall.get('median', 3.0)

        # Apply to splitter UI
        if hasattr(self, 'splitter_ui'):
            self.splitter_ui.split_min_silence_var.set(str(int(recommended)))

        # Switch to Track Splitter tab
        self.notebook.select(self.splitter_frame)

        messagebox.showinfo(
            "Threshold Applied",
            f"Set Min Silence Duration to {recommended:.1f}s\n\n"
            f"Based on median gap for {station_name}.\n"
            f"Go to Track Splitter tab to use this setting."
        )

    def _analyse_export_results(self):
        """Export analysis results"""
        from tkinter import messagebox, filedialog

        station_name = self.analyse_ui.get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station first.")
            return

        if not self._analysis_results:
            return

        station_data = self._analysis_results['station_data']
        if station_name not in station_data:
            return

        filename = filedialog.asksaveasfilename(
            title="Export Results",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"gap_analysis_{station_name}.txt"
        )

        if filename:
            try:
                data = station_data[station_name]
                with open(filename, 'w') as f:
                    f.write(f"Gap Analysis Results for {station_name}\n")
                    f.write("=" * 50 + "\n\n")

                    for date, stats in sorted(data['dates'].items()):
                        f.write(f"Date: {date}\n")
                        f.write(f"  Gaps: {stats['num_gaps']}, Avg: {stats['avg_gap']:.2f}s, ")
                        f.write(f"Min: {stats['min_gap']:.2f}s, Max: {stats['max_gap']:.2f}s\n")

                    if 'overall' in data:
                        overall = data['overall']
                        f.write(f"\nOverall Statistics:\n")
                        f.write(f"  Total Gaps: {overall['total_gaps']}\n")
                        f.write(f"  Average: {overall['avg_gap']:.2f}s\n")
                        f.write(f"  Median: {overall['median']:.2f}s\n")
                        f.write(f"  Recommended Threshold: {overall['median']:.2f}s\n")

                messagebox.showinfo("Export Complete", f"Results saved to:\n{filename}")
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export:\n{e}")

    def _build_mood_map_ui(self):
        """Build mood map tab UI"""
        from ui.mood_map_ui import MoodMapUI

        self.mood_map_ui = MoodMapUI(self.mood_map_frame, logger=self.log)
        self.mood_map_ui.set_callbacks(
            on_play_file=self._mood_map_play_file,
            on_stop=self._mood_map_stop,
            on_volume_change=self._mood_map_volume_change,
            get_playback_position=self._mood_map_get_position,
            get_player_state=self._mood_map_get_player_state
        )
        self.mood_map_ui.build()

    def _mood_map_play_file(self, filepath):
        """Play a file from the mood map"""
        if os.path.exists(filepath):
            self.log(f"Mood Map: Playing {os.path.basename(filepath)}", "INFO")
            try:
                media = self.vlc_instance.media_new(filepath)
                self.player.set_media(media)
                self.player.play()
                self.is_recording_playback = True
                self.playback_filepath = filepath

                # Update UI
                filename = os.path.basename(filepath)
                self.player_ui.get_widget('status_label').config(text=f"Playing: {filename}", foreground="green")
            except Exception as e:
                self.log(f"Mood Map: Error playing file: {e}", "ERROR")

    def _mood_map_stop(self):
        """Stop playback from mood map"""
        self.player.stop()
        self.is_recording_playback = False
        self.player_ui.get_widget('status_label').config(text="Stopped", foreground="gray")

    def _mood_map_volume_change(self, volume):
        """Handle volume change from mood map"""
        self.player.audio_set_volume(volume)

    def _mood_map_get_position(self):
        """Get current playback position for mood map progress ring"""
        try:
            is_playing = self.player.is_playing()
            position_ms = self.player.get_time()  # Returns time in ms
            return (position_ms, is_playing)
        except:
            return (0, False)

    def _mood_map_get_player_state(self):
        """Get VLC player state for auto-next detection"""
        try:
            return self.player.get_state()
        except:
            return None

    def _build_mp3_edit_ui(self):
        """Build MP3 tag editor tab UI"""
        from ui.mp3_edit_ui import MP3EditUI

        self.mp3_edit_ui = MP3EditUI(self.mp3_edit_frame, logger=self.log)
        self.mp3_edit_ui.set_callbacks(
            on_update_albums=lambda: self._enrich_metadata(source='mp3_edit'),
            on_rename_file=self._mp3_edit_rename_file,
        )
        self.mp3_edit_ui.build()

    def _mp3_edit_rename_file(self, old_path: str, new_path: str):
        """Update Voyager mood map index after a file rename"""
        try:
            if hasattr(self, 'mood_map_ui') and self.mood_map_ui.backend:
                updated = self.mood_map_ui.backend.update_file_path(old_path, new_path)
                if updated:
                    self.log("Voyager index updated for renamed file", "INFO")
                else:
                    self.log("File not in Voyager index (no update needed)", "DEBUG")
        except Exception as e:
            self.log(f"Error updating Voyager index after rename: {e}", "ERROR")

    def _build_audio_ui(self):
        """Build audio tab UI with equalizer and effects"""
        from ui.audio_ui import AudioUI

        self.audio_ui = AudioUI(self.audio_frame, logger=self.log)
        self.audio_ui.set_callbacks(
            on_eq_changed=self._on_eq_changed,
            on_eq_enabled=self._on_eq_enabled,
            on_effect_changed=self._on_effect_changed,
            on_save_station_eq=self._save_station_eq_settings,
            on_clear_station_eq=self._clear_station_eq_settings,
            on_calibrate_volume=self._calibrate_station_volume,
            on_normalization_toggle=self._toggle_volume_normalization,
            on_volume_changed=self._on_norm_volume_changed
        )
        self.audio_ui.build()

        # Initialize station EQ settings storage
        self._station_eq_settings = self._load_all_station_eq_settings()

        # Initialize station volume settings
        self._station_volumes = self._load_station_volumes()
        self._volume_normalization_enabled = True

    def _on_eq_enabled(self, enabled: bool):
        """Handle EQ enable/disable"""
        try:
            if enabled:
                # Create and apply equalizer
                eq = vlc.AudioEqualizer()
                self.player.set_equalizer(eq)
                self._current_eq = eq
                self.log("Equalizer enabled", "INFO")
            else:
                # Disable equalizer
                self.player.set_equalizer(None)
                self._current_eq = None
                self.log("Equalizer disabled", "INFO")
        except Exception as e:
            self.log(f"Error toggling equalizer: {e}", "ERROR")

    def _on_eq_changed(self, values: list):
        """Handle EQ values changed"""
        try:
            if hasattr(self, '_current_eq') and self._current_eq:
                for i, value in enumerate(values):
                    # VLC EQ uses amplitude values
                    self._current_eq.set_amp_at_index(float(value), i)
                self.player.set_equalizer(self._current_eq)
        except Exception as e:
            self.log(f"Error applying EQ: {e}", "DEBUG")

    def _on_effect_changed(self, effect: str, value):
        """Handle audio effect change"""
        self.log(f"Audio effect {effect}: {value}", "DEBUG")
        # Note: VLC python bindings have limited support for these effects
        # They would require custom audio filters which are complex to implement

    def _load_all_station_eq_settings(self) -> dict:
        """Load all station EQ settings from file"""
        eq_file = os.path.join(os.path.dirname(__file__), 'data', 'station_eq_settings.json')
        try:
            if os.path.exists(eq_file):
                with open(eq_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            self.log(f"Error loading station EQ settings: {e}", "DEBUG")
        return {}

    def _save_all_station_eq_settings(self):
        """Save all station EQ settings to file"""
        eq_file = os.path.join(os.path.dirname(__file__), 'data', 'station_eq_settings.json')
        try:
            os.makedirs(os.path.dirname(eq_file), exist_ok=True)
            with open(eq_file, 'w') as f:
                json.dump(self._station_eq_settings, f, indent=2)
        except Exception as e:
            self.log(f"Error saving station EQ settings: {e}", "ERROR")

    def _save_station_eq_settings(self, station_name: str, eq_values: list):
        """Save EQ settings for a specific station"""
        if not hasattr(self, '_station_eq_settings'):
            self._station_eq_settings = {}
        self._station_eq_settings[station_name] = eq_values
        self._save_all_station_eq_settings()
        self.log(f"Saved EQ settings for {station_name}", "INFO")

    def _clear_station_eq_settings(self, station_name: str):
        """Clear EQ settings for a specific station"""
        if hasattr(self, '_station_eq_settings') and station_name in self._station_eq_settings:
            del self._station_eq_settings[station_name]
            self._save_all_station_eq_settings()
            self.log(f"Cleared EQ settings for {station_name}", "INFO")

    def _load_station_eq_settings(self, station_name: str):
        """Load and apply EQ settings for a specific station"""
        if hasattr(self, '_station_eq_settings') and station_name in self._station_eq_settings:
            eq_values = self._station_eq_settings[station_name]
            if hasattr(self, 'audio_ui'):
                self.audio_ui.set_eq_values(eq_values)
                self.log(f"Loaded EQ settings for {station_name}", "INFO")

    def _load_station_volumes(self) -> dict:
        """Load station volume settings from file"""
        volumes_file = os.path.join(os.path.dirname(__file__), 'data', 'station_volumes.json')
        try:
            if os.path.exists(volumes_file):
                with open(volumes_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            self.log(f"Error loading station volumes: {e}", "DEBUG")
        return {}

    def _save_station_volumes(self):
        """Save station volume settings to file"""
        volumes_file = os.path.join(os.path.dirname(__file__), 'data', 'station_volumes.json')
        try:
            os.makedirs(os.path.dirname(volumes_file), exist_ok=True)
            with open(volumes_file, 'w') as f:
                json.dump(self._station_volumes, f, indent=2)
        except Exception as e:
            self.log(f"Error saving station volumes: {e}", "ERROR")

    def _calibrate_station_volume(self, station_name: str, volume: int):
        """Calibrate volume for a specific station"""
        from tkinter import messagebox
        if not station_name:
            messagebox.showwarning("No Station", "Please play a station first.")
            return

        if not hasattr(self, '_station_volumes'):
            self._station_volumes = {}

        self._station_volumes[station_name] = volume
        self._save_station_volumes()

        messagebox.showinfo("Volume Calibrated",
                           f"Volume {volume}% set for {station_name}\n\n"
                           "This volume will be used when normalization is enabled.")

        self.log(f"Calibrated volume {volume}% for {station_name}", "INFO")

    def _toggle_volume_normalization(self, enabled: bool):
        """Toggle volume normalization"""
        self._volume_normalization_enabled = enabled
        self.log(f"Volume normalization {'enabled' if enabled else 'disabled'}", "INFO")
        # If enabled and a station is playing, apply its calibrated volume
        if enabled and self.current_station:
            self._apply_station_volume(self.current_station.name)

    def _on_norm_volume_changed(self, volume: int):
        """Handle volume change from normalization slider"""
        # Skip if we're programmatically applying volume
        if getattr(self, '_applying_volume', False):
            return
        self.player.audio_set_volume(volume)
        # Also update the main player UI volume slider
        if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
            self.player_ui.volume_scale.set(volume)

    def _apply_station_volume(self, station_name: str):
        """Apply calibrated volume for a station if normalization is enabled"""
        self.log(f"_apply_station_volume called for '{station_name}', normalization={getattr(self, '_volume_normalization_enabled', False)}", "DEBUG")
        self.log(f"Saved volumes: {getattr(self, '_station_volumes', {})}", "DEBUG")

        if not getattr(self, '_volume_normalization_enabled', False):
            self.log("Normalization disabled, skipping volume apply", "DEBUG")
            return

        if hasattr(self, '_station_volumes') and station_name in self._station_volumes:
            volume = self._station_volumes[station_name]
            self._applying_volume = True  # Prevent callback interference
            try:
                self.player.audio_set_volume(volume)
                # Update player UI volume slider
                if hasattr(self, 'player_ui') and hasattr(self.player_ui, 'volume_scale'):
                    self.player_ui.volume_scale.set(volume)
                # Update audio UI normalization volume slider
                if hasattr(self, 'audio_ui'):
                    if hasattr(self.audio_ui, 'norm_volume_var'):
                        self.audio_ui.norm_volume_var.set(volume)
                    if hasattr(self.audio_ui, 'norm_volume_slider'):
                        self.audio_ui.norm_volume_slider.set(volume)
                    if hasattr(self.audio_ui, 'norm_volume_label'):
                        self.audio_ui.norm_volume_label.config(text=f"{volume}%")
            finally:
                self._applying_volume = False
            self.log(f"Applied calibrated volume {volume}% for {station_name}", "INFO")

    def _build_settings_ui(self):
        """Build settings tab UI"""
        from ui.settings_ui import SettingsUI

        self.settings_ui = SettingsUI(self.settings_frame, logger=self.log)
        self.settings_ui.set_callbacks(
            on_save_settings=self._save_settings,
            on_delete_log=self._delete_log_file,
            on_audio_device_change=self._on_audio_device_changed,
        )
        self.settings_ui.build()

        # Load saved settings if they exist
        self._load_settings()

        # Apply saved audio device (may differ from first device used at init)
        self._apply_saved_audio_device()

    def _save_settings(self, settings: dict):
        """Save settings to file"""
        import json
        settings_file = 'app_settings.json'
        try:
            with open(settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
            self.log("Settings saved to file", "INFO")
        except Exception as e:
            self.log(f"Error saving settings: {e}", "ERROR")

    def _load_settings(self):
        """Load settings from file"""
        import json
        settings_file = 'app_settings.json'
        try:
            if os.path.exists(settings_file):
                with open(settings_file, 'r') as f:
                    settings = json.load(f)
                self.settings_ui.load_settings(settings)
                self.log("Settings loaded from file", "INFO")
        except Exception as e:
            self.log(f"Error loading settings: {e}", "ERROR")

    def _apply_saved_audio_device(self):
        """On startup, switch VLC to the user's saved audio device if it differs from the default."""
        if not hasattr(self, 'settings_ui') or not self.settings_ui.audio_selector_frame:
            return
        saved_var = self.settings_ui.settings_vars.get('audio_device')
        if not saved_var:
            return
        saved_label = saved_var.get()
        if not saved_label:
            return
        for device in self._audio_devices:
            if device['label'] == saved_label:
                if device is not self._current_audio_device:
                    self._rebuild_vlc_for_device(device)
                break

    def _rebuild_vlc_for_device(self, device):
        """Release the current VLC instance and create a new one for the given device."""
        self._current_audio_device = device

        try:
            self.player.stop()
            self.player.release()
        except Exception:
            pass

        if hasattr(self, '_library_player'):
            try:
                self._library_player.stop()
                self._library_player.release()
            except Exception:
                pass

        try:
            self.vlc_instance.release()
        except Exception:
            pass

        self.vlc_instance = self._create_vlc_instance(device)
        self.player = self.vlc_instance.media_player_new()
        if hasattr(self, '_library_player'):
            self._library_player = self.vlc_instance.media_player_new()

    def _on_audio_device_changed(self, device):
        """Handle audio output device change from Settings tab."""
        # Skip if the same device is already active — compare by sink_name (pulse)
        # or alsa_key/device_name (other backends)
        if self._current_audio_device:
            cur = self._current_audio_device
            if (device.get('sink_name') and
                    device.get('sink_name') == cur.get('sink_name')):
                return
            if (not device.get('sink_name') and
                    device.get('alsa_key') == cur.get('alsa_key') and
                    device.get('device_name') == cur.get('device_name') and
                    device.get('label') == cur.get('label')):
                return

        was_playing = self.is_playing
        saved_station = self.current_station

        if was_playing:
            self.stop_playback()

        if hasattr(self, '_library_player'):
            self._stop_library_playback()

        self._rebuild_vlc_for_device(device)
        if get_platform() == 'linux':
            self._start_audio_keepalive()

        if was_playing and saved_station:
            self.play_station(saved_station.name)

        self.log(f"Audio output changed to: {device['label']}", "INFO")

    def _delete_log_file(self):
        """Delete the log file"""
        log_file = 'radio_player.log'
        try:
            if os.path.exists(log_file):
                os.remove(log_file)
                self.log("Log file deleted", "INFO")
        except Exception as e:
            self.log(f"Error deleting log file: {e}", "ERROR")

    def _build_log_ui(self):
        """Build log tab UI with file viewer and filtering"""
        from tkinter import scrolledtext

        # Title
        title_label = ttk.Label(self.log_frame, text="Application Log Files",
                               font=('Arial', 12, 'bold'))
        title_label.pack(pady=10)

        # Instructions
        info_text = "View application logs for debugging and monitoring. Logs contain INFO, WARNING, and ERROR messages."
        info_label = ttk.Label(self.log_frame, text=info_text, justify='left', foreground='gray')
        info_label.pack(padx=20, pady=5)

        # Main container - split into left (list) and right (content)
        main_container = ttk.Frame(self.log_frame)
        main_container.pack(fill='both', expand=True, padx=10, pady=5)

        # Left side - Log file list
        left_frame = ttk.LabelFrame(main_container, text="Log Files", padding=10)
        left_frame.pack(side='left', fill='y', padx=(0, 5))

        # Listbox with scrollbar for log files
        list_frame = ttk.Frame(left_frame)
        list_frame.pack(fill='both', expand=True)

        scrollbar_list = ttk.Scrollbar(list_frame)
        scrollbar_list.pack(side='right', fill='y')

        self.log_files_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar_list.set,
                                            width=25, height=15)
        self.log_files_listbox.pack(side='left', fill='both', expand=True)
        scrollbar_list.config(command=self.log_files_listbox.yview)

        # Bind selection event
        self.log_files_listbox.bind('<<ListboxSelect>>', self._on_log_file_selected)

        # Buttons under list
        button_frame = ttk.Frame(left_frame)
        button_frame.pack(fill='x', pady=(10, 0))

        ttk.Button(button_frame, text="Refresh",
                  command=self._refresh_log_files_list, width=12).pack(fill='x', pady=2)

        ttk.Button(button_frame, text="Delete",
                  command=self._delete_selected_log, width=12).pack(fill='x', pady=2)

        ttk.Button(button_frame, text="Clear All",
                  command=self._clear_all_logs, width=12).pack(fill='x', pady=2)

        # Right side - Log content display
        right_frame = ttk.LabelFrame(main_container, text="Log Content", padding=10)
        right_frame.pack(side='left', fill='both', expand=True)

        # Info bar
        info_bar = ttk.Frame(right_frame)
        info_bar.pack(fill='x', pady=(0, 5))

        self.log_info_label = ttk.Label(info_bar, text="Select a log file to view",
                                       foreground="gray", font=('Arial', 9))
        self.log_info_label.pack(side='left')

        # Search/filter frame
        search_frame = ttk.Frame(right_frame)
        search_frame.pack(fill='x', pady=(0, 5))

        ttk.Label(search_frame, text="Filter:").pack(side='left', padx=(0, 5))

        self.log_filter_var = tk.StringVar(value="all")
        filter_combo = ttk.Combobox(search_frame, textvariable=self.log_filter_var,
                                    values=["all", "ERROR", "WARNING", "INFO", "DEBUG"],
                                    state='readonly', width=10)
        filter_combo.pack(side='left', padx=5)
        filter_combo.bind('<<ComboboxSelected>>', lambda e: self._filter_log_content())

        ttk.Label(search_frame, text="Search:").pack(side='left', padx=(20, 5))
        self.log_search_var = tk.StringVar()
        search_entry = ttk.Entry(search_frame, textvariable=self.log_search_var, width=25)
        search_entry.pack(side='left', padx=5)
        search_entry.bind('<KeyRelease>', lambda e: self._filter_log_content())

        ttk.Button(search_frame, text="Clear",
                  command=self._clear_log_filter, width=8).pack(side='left', padx=5)

        # Scrolled text for log content with syntax highlighting
        text_frame = ttk.Frame(right_frame)
        text_frame.pack(fill='both', expand=True)

        self.log_content_text = scrolledtext.ScrolledText(text_frame, wrap='none',
                                                          font=('Courier', 10),
                                                          width=80, height=20,
                                                          bg='black', fg='#FFD700',
                                                          insertbackground='yellow')
        self.log_content_text.pack(fill='both', expand=True)

        # Configure tags for syntax highlighting
        self.log_content_text.tag_config('ERROR', foreground='#FF4444', font=('Courier', 10, 'bold'))
        self.log_content_text.tag_config('WARNING', foreground='#FFA500', font=('Courier', 10, 'bold'))
        self.log_content_text.tag_config('INFO', foreground='#FFD700', font=('Courier', 10))
        self.log_content_text.tag_config('DEBUG', foreground='#00BFFF', font=('Courier', 10))

        # Status bar
        status_frame = ttk.Frame(right_frame)
        status_frame.pack(fill='x', pady=(5, 0))

        self.log_status_label = ttk.Label(status_frame, text="Ready", foreground="gray")
        self.log_status_label.pack(side='left')

        self.log_line_count_label = ttk.Label(status_frame, text="0 lines", foreground="gray")
        self.log_line_count_label.pack(side='right')

        # Store current log content for filtering
        self._current_log_content = ""
        self._current_log_file = None

        # Also keep the simple log_text for real-time logging
        self.log_text = self.log_content_text

        # Initial refresh
        self.root.after(500, self._refresh_log_files_list)

    def _refresh_log_files_list(self):
        """Refresh the list of log files"""
        from datetime import datetime

        self.log_files_listbox.delete(0, tk.END)

        try:
            log_files = []

            # Check for daily logs in the app's logs directory
            if hasattr(self, 'log_dir') and os.path.exists(self.log_dir):
                for filename in os.listdir(self.log_dir):
                    if filename.startswith("radio_player_") and filename.endswith(".log"):
                        filepath = os.path.join(self.log_dir, filename)
                        if os.path.isfile(filepath):
                            size = os.path.getsize(filepath)
                            log_files.append((filepath, size, filename))

            # Also check for old-style single log file in src directory
            old_log = os.path.join(os.path.dirname(__file__), 'radio_player.log')
            if os.path.exists(old_log):
                size = os.path.getsize(old_log)
                log_files.append((old_log, size, 'radio_player.log (old)'))

            # Check current working directory too
            cwd_log = os.path.join(os.getcwd(), 'radio_player.log')
            if os.path.exists(cwd_log) and cwd_log != old_log:
                size = os.path.getsize(cwd_log)
                log_files.append((cwd_log, size, 'radio_player.log'))

            # Sort by modification time (newest first)
            log_files.sort(key=lambda x: os.path.getmtime(x[0]) if os.path.exists(x[0]) else 0, reverse=True)

            # Add to listbox
            self._log_file_paths = {}
            for filepath, size, display_name in log_files:
                mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                size_kb = size / 1024
                display = f"{display_name} ({size_kb:.1f} KB)"
                self.log_files_listbox.insert(tk.END, display)
                self._log_file_paths[display] = filepath

            # Select first item if available
            if log_files:
                self.log_files_listbox.selection_set(0)
                self._on_log_file_selected(None)
            else:
                self.log_info_label.config(text="No log files found")

        except Exception as e:
            self.log_status_label.config(text=f"Error: {str(e)}", foreground="red")

    def _on_log_file_selected(self, event):
        """Handle log file selection"""
        selection = self.log_files_listbox.curselection()
        if not selection:
            return

        selected_text = self.log_files_listbox.get(selection[0])
        filepath = self._log_file_paths.get(selected_text)

        if not filepath or not os.path.exists(filepath):
            return

        self._current_log_file = filepath

        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            self._current_log_content = content
            self._display_log_content(content)

            # Update info label
            lines = content.count('\n')
            size = os.path.getsize(filepath)
            size_kb = size / 1024
            self.log_info_label.config(
                text=f"File: {os.path.basename(filepath)} | Size: {size_kb:.1f} KB | Lines: {lines}"
            )
            self.log_line_count_label.config(text=f"{lines} lines")
            self.log_status_label.config(text="Log loaded", foreground="green")

        except Exception as e:
            self.log_status_label.config(text=f"Error: {str(e)}", foreground="red")

    def _display_log_content(self, content):
        """Display log content with syntax highlighting"""
        self.log_content_text.config(state='normal')
        self.log_content_text.delete('1.0', tk.END)

        lines = content.split('\n')
        for line in lines:
            line_upper = line.upper()
            if '[ERROR]' in line_upper or ' - ERROR - ' in line_upper:
                self.log_content_text.insert(tk.END, line + '\n', 'ERROR')
            elif '[WARNING]' in line_upper or ' - WARNING - ' in line_upper:
                self.log_content_text.insert(tk.END, line + '\n', 'WARNING')
            elif '[INFO]' in line_upper or ' - INFO - ' in line_upper:
                self.log_content_text.insert(tk.END, line + '\n', 'INFO')
            elif '[DEBUG]' in line_upper or ' - DEBUG - ' in line_upper:
                self.log_content_text.insert(tk.END, line + '\n', 'DEBUG')
            else:
                self.log_content_text.insert(tk.END, line + '\n')

        self.log_content_text.config(state='disabled')

    def _filter_log_content(self):
        """Filter log content based on level and search text"""
        if not self._current_log_content:
            return

        filter_level = self.log_filter_var.get()
        search_text = self.log_search_var.get().lower()

        lines = self._current_log_content.split('\n')
        filtered_lines = []

        for line in lines:
            if not line.strip():
                continue

            # Filter by level
            if filter_level != "all":
                level_found = (
                    f'[{filter_level}]' in line.upper() or
                    f' - {filter_level} - ' in line.upper()
                )
                if not level_found:
                    continue

            # Filter by search text
            if search_text and search_text not in line.lower():
                continue

            filtered_lines.append(line)

        filtered_content = '\n'.join(filtered_lines)
        self._display_log_content(filtered_content)

        # Update status
        total_lines = len([l for l in lines if l.strip()])
        filtered_count = len(filtered_lines)
        self.log_line_count_label.config(text=f"{filtered_count} / {total_lines} lines")

        if search_text or filter_level != "all":
            self.log_status_label.config(text="Filtered", foreground="blue")
        else:
            self.log_status_label.config(text="Showing all", foreground="green")

    def _clear_log_filter(self):
        """Clear log filters"""
        self.log_filter_var.set("all")
        self.log_search_var.set("")
        if self._current_log_content:
            self._display_log_content(self._current_log_content)
            lines = self._current_log_content.count('\n')
            self.log_line_count_label.config(text=f"{lines} lines")
            self.log_status_label.config(text="Filter cleared", foreground="green")

    def _delete_selected_log(self):
        """Delete the selected log file"""
        from tkinter import messagebox

        selection = self.log_files_listbox.curselection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a log file to delete.")
            return

        selected_text = self.log_files_listbox.get(selection[0])
        filepath = self._log_file_paths.get(selected_text)

        if not filepath:
            return

        result = messagebox.askyesno("Delete Log File",
                                     f"Are you sure you want to delete:\n{os.path.basename(filepath)}?\n\n"
                                     "This action cannot be undone.")

        if result:
            try:
                os.remove(filepath)
                self.log_status_label.config(text="Log deleted", foreground="green")
                self._refresh_log_files_list()
            except Exception as e:
                messagebox.showerror("Delete Error", f"Failed to delete log file:\n{str(e)}")

    def _clear_all_logs(self):
        """Clear all log files"""
        from tkinter import messagebox

        result = messagebox.askyesno("Clear All Logs",
                                     "This will delete all log files.\n\n"
                                     "Are you sure?")

        if result:
            try:
                deleted_count = 0
                for display, filepath in self._log_file_paths.items():
                    if os.path.exists(filepath):
                        os.remove(filepath)
                        deleted_count += 1

                messagebox.showinfo("Logs Cleared",
                                   f"Deleted {deleted_count} log file(s).")

                self._refresh_log_files_list()
                self.log_content_text.config(state='normal')
                self.log_content_text.delete('1.0', tk.END)
                self.log_content_text.config(state='disabled')
                self._current_log_content = ""
                self.log_status_label.config(text="All logs cleared", foreground="green")

            except Exception as e:
                messagebox.showerror("Clear Error", f"Failed to clear logs:\n{str(e)}")
    
    def _start_systems(self):
        """Start background systems"""
        
        # Start scheduler
        self.scheduler.start(execute_callback=self.execute_schedule)
        
        self.log("Background systems started", "INFO")
    
    # ═══════════════════════════════════════════════════════════
    # PLAYBACK CONTROL
    # ═══════════════════════════════════════════════════════════
    
    def play_station(self, station_name: str, silent_mode: bool = False):
        """
        Play a radio station.
        
        Args:
            station_name: Name of station to play
            silent_mode: If True, mute audio (for recording only)
        """
        station = self.station_manager.get_station(station_name)
        if not station:
            self.log(f"Station not found: {station_name}", "ERROR")
            return

        # Warn if station is known to be offline
        from tkinter import messagebox
        if station.status.lower() in ['offline', 'error', 'failed']:
            if not messagebox.askyesno(
                "Station Offline",
                f"'{station_name}' appears to be offline.\n\n"
                f"Try to play anyway?"):
                return

        # When switching stations keep the audio device open (avoids Bluetooth
        # disconnects caused by PipeWire suspending the sink on stream close).
        # Only stop the metadata monitor; the player itself keeps running.
        if self.is_playing:
            self._stop_metadata_monitor()
            self.current_station = None
            self.is_playing = False

        # Create media
        media = self.vlc_instance.media_new(station.url)
        self.player.set_media(media)
        
        # Set volume
        if silent_mode:
            self.player.audio_set_volume(0)
        else:
            self.player.audio_set_volume(50)
        
        # Start playback
        self.player.play()

        # Reset stream data counter
        import time
        self._stream_data_received = 0
        self._stream_start_time = time.time()

        # Update state
        self.current_station = station
        self.is_playing = True
        
        # Update UI
        if hasattr(self, 'player_ui'):
            self.player_ui.set_playing_state(True)

        # Remove focus from combobox so Up/Down keys adjust volume
        self.root.focus_set()

        # Update audio UI with current station
        if hasattr(self, 'audio_ui'):
            self.audio_ui.set_station_name(station_name)
            self._load_station_eq_settings(station_name)

        # Apply calibrated volume if normalization enabled
        self._apply_station_volume(station_name)

        # Start metadata monitoring
        self._start_metadata_monitor()
        
        # Record play
        self.station_manager.record_play(station_name)
        
        self.log(f"Playing: {station_name}", "INFO")
    
    def stop_playback(self):
        """Stop current playback"""
        if not self.is_playing:
            return
        
        # Stop player
        self.player.stop()
        
        # Stop metadata monitoring
        self._stop_metadata_monitor()
        
        # Update state
        self.is_playing = False
        self.current_station = None
        
        # Update UI
        if hasattr(self, 'player_ui'):
            self.player_ui.set_playing_state(False)

        # Clear audio UI station
        if hasattr(self, 'audio_ui'):
            self.audio_ui.set_station_name(None)

        self.log("Playback stopped", "INFO")
    
    def set_volume(self, volume: int):
        """
        Set playback volume.
        
        Args:
            volume: Volume level (0-100)
        """
        volume = max(0, min(100, volume))
        self.player.audio_set_volume(volume)
        self.log(f"Volume set to {volume}%", "DEBUG")
    
    def play_first_station(self):
        """Play first available station (for demo)"""
        stations = self.station_manager.get_all_stations()
        if stations:
            self.play_station(stations[0].name)
    
    # ═══════════════════════════════════════════════════════════
    # RECORDING CONTROL
    # ═══════════════════════════════════════════════════════════
    
    def start_recording(self, duration_minutes: Optional[int] = None, scheduled: bool = False,
                        auto_split: bool = False, split_duration_minutes: int = 60):
        """
        Start recording current stream.

        Args:
            duration_minutes: Optional duration limit
            scheduled: True if triggered by schedule
            auto_split: Enable auto-split feature
            split_duration_minutes: Duration for each split segment
        """
        from datetime import datetime
        from tkinter import messagebox

        if not self.is_playing or not self.current_station:
            self.log("Cannot record - no station playing", "WARNING")
            messagebox.showwarning("Cannot Record", "Please play a station first before recording.")
            return

        if self.is_recording:
            self.log("Already recording", "WARNING")
            return

        # Get auto-split settings from UI if not provided
        if not auto_split and hasattr(self, 'player_ui'):
            auto_split, split_duration_minutes = self.player_ui.get_split_settings()

        # Start recording
        success = self.recorder.start_recording(
            url=self.current_station.url,
            station_name=self.current_station.name,
            duration_minutes=duration_minutes,
            check_playing_callback=self._is_stream_playing,
            status_callback=self._update_recording_status,
            split_callback=self._on_recording_split,
            auto_split=auto_split,
            split_duration_minutes=split_duration_minutes
        )

        if success:
            self.is_recording = True
            self._record_start_time = datetime.now()
            self._record_duration_minutes = duration_minutes

            # Update UI
            if hasattr(self, 'player_ui'):
                self.player_ui.set_recording_state(True)

            # Remove focus from combobox so Up/Down keys adjust volume
            self.root.focus_set()

            # Start track logging - use part1 base name if auto-split (v3.4.4 convention)
            if self.recorder.state.base_name:
                if auto_split:
                    track_base = f"{self.recorder.state.base_name}_part1"
                else:
                    track_base = self.recorder.state.base_name
                self.track_logger.start_logging(track_base)

            # Start recording timer display
            self._start_recording_timer()

            # Log with auto-split info
            if auto_split:
                self.log(f"Recording started: {self.current_station.name} (auto-split every {split_duration_minutes} min)", "INFO")
            else:
                self.log(f"Recording started: {self.current_station.name}", "INFO")

    def _on_recording_split(self, old_base_name: str, new_base_name: str):
        """
        Handle recording split - save current track log and start new one.

        Args:
            old_base_name: Base name of completed part (e.g., Station_20260201_120000_part001)
            new_base_name: Base name of new part (e.g., Station_20260201_120000_part002)
        """
        # Stop current track logging (saves txt file for completed part)
        self.track_logger.stop_logging()

        # Start new track logging for the new part
        self.track_logger.start_logging(new_base_name)

        self.log(f"Split: Track log saved for {old_base_name}, started {new_base_name}", "INFO")

    def stop_recording(self):
        """Stop current recording"""
        from tkinter import messagebox
        import glob

        if not self.is_recording:
            return

        # Stop recording timer
        self._stop_recording_timer()

        # Get base name before stopping (for finding all parts)
        base_name = self.recorder.state.base_name
        was_auto_split = self.recorder.state.auto_split_enabled

        # Stop recording
        recorded_file = self.recorder.stop_recording()
        track_file = self.track_logger.stop_logging()

        # Collect all recorded files
        recorded_files = []
        total_size = 0

        if base_name:
            # Find all files matching the base name pattern
            pattern = os.path.join(RECORDINGS_DIR, f"{base_name}*.mp3")
            matching_files = glob.glob(pattern)

            for filepath in sorted(matching_files):
                if os.path.exists(filepath):
                    size = os.path.getsize(filepath)
                    recorded_files.append({
                        'path': filepath,
                        'name': os.path.basename(filepath),
                        'size': size / (1024 * 1024)  # MB
                    })
                    total_size += size

                    # Add ID3 tags if we have metadata
                    if self.current_metadata:
                        self.audio_processor.add_id3_tags(
                            filepath,
                            artist=self.current_metadata.artist,
                            title=self.current_metadata.track,
                            album=self.current_metadata.album,
                            station=self.current_metadata.station
                        )

        self.is_recording = False

        # Update UI
        if hasattr(self, 'player_ui'):
            self.player_ui.set_recording_state(False)
            self.player_ui.set_record_timer_display("")

        # Show confirmation immediately (before library refresh)
        if recorded_files:
            total_size_mb = total_size / (1024 * 1024)
            self._show_recording_saved_dialog(recorded_files, total_size_mb)
            self.log(f"Recording saved: {len(recorded_files)} file(s), {total_size_mb:.1f} MB total", "INFO")
        else:
            self.log("Recording stopped", "INFO")

        # Refresh library after popup (deferred so it doesn't block)
        self.root.after(500, self._refresh_library)

    def _show_recording_saved_dialog(self, files: list, total_size: float):
        """Show custom recording saved dialog with all recorded files"""
        from tkinter import Toplevel, Listbox, Scrollbar

        dialog = Toplevel(self.root)
        dialog.title("Recording Saved")
        dialog.transient(self.root)
        dialog.grab_set()

        # Calculate width based on longest filename
        max_filename_len = max(len(f['name']) for f in files) if files else 20
        min_width = 350
        filename_width = max_filename_len * 8 + 100
        width = max(min_width, filename_width)

        # Height based on number of files (more files = taller dialog)
        num_files = len(files)
        if num_files == 1:
            height = 160
        elif num_files <= 5:
            height = 220 + (num_files * 22)
        else:
            height = 350  # Use scrollable list for many files

        # Center on parent
        x = self.root.winfo_x() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - height) // 2
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.resizable(False, False)

        # Content
        ttk.Label(dialog, text="Recording saved successfully!",
                  font=('Arial', 10, 'bold')).pack(pady=(15, 10))

        if num_files == 1:
            # Single file - simple display
            ttk.Label(dialog, text=f"File: {files[0]['name']}").pack(pady=2)
            ttk.Label(dialog, text=f"Size: {files[0]['size']:.1f} MB").pack(pady=2)
        else:
            # Multiple files - show list
            ttk.Label(dialog, text=f"{num_files} files recorded:").pack(pady=2)

            # Create listbox with scrollbar - fixed height
            list_frame = ttk.Frame(dialog)
            list_frame.pack(fill='x', padx=20, pady=5)

            scrollbar = Scrollbar(list_frame)
            scrollbar.pack(side='right', fill='y')

            list_height = min(num_files, 6)  # Max 6 visible rows
            listbox = Listbox(list_frame, yscrollcommand=scrollbar.set, font=('Arial', 10), height=list_height)
            listbox.pack(side='left', fill='x', expand=True)
            scrollbar.config(command=listbox.yview)

            for f in files:
                listbox.insert('end', f"  {f['name']} ({f['size']:.1f} MB)")

            ttk.Label(dialog, text=f"Total: {total_size:.1f} MB").pack(pady=5)

        # OK button at bottom
        ttk.Button(dialog, text="OK", command=dialog.destroy, width=10).pack(side='bottom', pady=15)

        dialog.focus_set()
        dialog.wait_window()
    
    def toggle_recording(self):
        """Toggle recording on/off"""
        if self.is_recording:
            self.stop_recording()
        else:
            self.start_recording()

    def _start_recording_timer(self):
        """Start the recording timer display update"""
        self._recording_timer_active = True
        self._update_recording_timer()

    def _stop_recording_timer(self):
        """Stop the recording timer display update"""
        self._recording_timer_active = False

    def _update_recording_timer(self):
        """Update recording timer display"""
        from datetime import datetime

        if not getattr(self, '_recording_timer_active', False) or not self.is_recording:
            return

        try:
            if hasattr(self, '_record_start_time') and self._record_start_time:
                elapsed = (datetime.now() - self._record_start_time).total_seconds()
                elapsed_mins = int(elapsed // 60)
                elapsed_secs = int(elapsed % 60)

                # Build timer text
                timer_text = ""

                if hasattr(self, '_record_duration_minutes') and self._record_duration_minutes:
                    # Timed recording - show remaining
                    total_secs = self._record_duration_minutes * 60
                    remaining = max(0, total_secs - elapsed)
                    rem_mins = int(remaining // 60)
                    rem_secs = int(remaining % 60)
                    timer_text = f"⏺ {elapsed_mins:02d}:{elapsed_secs:02d} (Remaining: {rem_mins:02d}:{rem_secs:02d})"

                    # Auto-stop when time is up
                    if remaining <= 0:
                        self.log("Timed recording complete - stopping", "INFO")
                        self.root.after(100, self.stop_recording)
                        return
                else:
                    # Unlimited recording - show elapsed
                    timer_text = f"⏺ Recording: {elapsed_mins:02d}:{elapsed_secs:02d}"

                # Add split info if auto-split enabled
                if (hasattr(self, 'recorder') and self.recorder.state.auto_split_enabled):
                    part_num = self.recorder.state.split_count
                    split_duration = self.recorder.state.split_duration_minutes * 60
                    if self.recorder.state.last_split_time:
                        import time
                        split_elapsed = time.time() - self.recorder.state.last_split_time
                        split_remaining = max(0, split_duration - split_elapsed)
                        split_rem_mins = int(split_remaining // 60)
                        split_rem_secs = int(split_remaining % 60)
                        timer_text += f" | Part {part_num} (next: {split_rem_mins}:{split_rem_secs:02d})"

                if hasattr(self, 'player_ui'):
                    self.player_ui.set_record_timer_display(timer_text)

                # Schedule next update
                self.root.after(1000, self._update_recording_timer)
        except Exception as e:
            self.log(f"Timer update error: {e}", "DEBUG")
    
    def _is_stream_playing(self) -> bool:
        """Check if stream is available (for recorder reconnection logic)"""
        # If user deliberately stopped playback while recording,
        # check FFmpeg process health instead of VLC state
        if not self.is_playing and self.is_recording:
            if hasattr(self, 'recorder') and self.recorder._process:
                return self.recorder._process.poll() is None  # None = still running
            return True
        # Normal case: use VLC state — include Buffering/Opening as "alive"
        # (is_playing() returns False during buffering, causing false disconnects)
        try:
            state = self.player.get_state()
            return state in (vlc.State.Playing, vlc.State.Buffering, vlc.State.Opening)
        except Exception:
            return self.player.is_playing()
    
    def _update_recording_status(self, status_text: str, color: str):
        """
        Update recording status display.

        Args:
            status_text: Status message
            color: Color for status
        """
        self.log(f"Recording status: {status_text}", "DEBUG")
        # TODO: Update UI component

    def show_timed_record_dialog(self):
        """Show dialog for timed recording"""
        from tkinter import Toplevel, messagebox

        if not self.current_station:
            messagebox.showwarning("No Station", "Please play a station first.")
            return

        dialog = Toplevel(self.root)
        dialog.title("Timed Recording")
        dialog.geometry("300x150")
        dialog.transient(self.root)
        dialog.grab_set()

        ttk.Label(dialog, text="Set recording duration:").pack(pady=10)

        time_frame = ttk.Frame(dialog)
        time_frame.pack(pady=10)

        ttk.Label(time_frame, text="Hours:").pack(side='left', padx=5)
        hours_var = tk.StringVar(value="0")
        hours_entry = ttk.Entry(time_frame, textvariable=hours_var, width=4)
        hours_entry.pack(side='left', padx=2)

        ttk.Label(time_frame, text="Minutes:").pack(side='left', padx=5)
        mins_var = tk.StringVar(value="30")
        mins_entry = ttk.Entry(time_frame, textvariable=mins_var, width=4)
        mins_entry.pack(side='left', padx=2)

        def start_timed_recording():
            try:
                hours = int(hours_var.get())
                mins = int(mins_var.get())
                total_minutes = hours * 60 + mins
                if total_minutes <= 0:
                    messagebox.showwarning("Invalid Duration", "Please enter a valid duration.")
                    return
                dialog.destroy()
                # Get split settings from player_ui
                auto_split, split_duration = self.player_ui.get_split_settings()
                self.start_recording(duration_minutes=total_minutes)
                self.log(f"Started timed recording for {total_minutes} minutes", "INFO")
            except ValueError:
                messagebox.showwarning("Invalid Input", "Please enter valid numbers.")

        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Start Recording", command=start_timed_recording).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side='left', padx=5)

    def minimize_to_tray(self):
        """Minimize application to system tray"""
        try:
            import pystray
            from PIL import Image
        except ImportError:
            from tkinter import messagebox
            messagebox.showwarning("Missing Package",
                                   "System tray requires 'pystray' package.\n"
                                   "Install with: pip install pystray")
            return

        self.root.withdraw()
        self._minimized_to_tray = True

        if not hasattr(self, '_tray_icon') or self._tray_icon is None:
            self._create_tray_icon()

    def _create_tray_icon(self):
        """Create system tray icon"""
        try:
            import pystray
            from PIL import Image, ImageDraw

            # Create a simple icon
            image = Image.new('RGB', (64, 64), color='blue')
            draw = ImageDraw.Draw(image)
            draw.ellipse([16, 16, 48, 48], fill='white')

            menu = pystray.Menu(
                pystray.MenuItem("Show", self._restore_from_tray),
                pystray.MenuItem("Play/Stop", self._tray_toggle_play),
                pystray.MenuItem("Exit", self._tray_exit)
            )

            self._tray_icon = pystray.Icon("radio_player", image, "Internet Radio Player", menu)
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
            self.log("Minimized to system tray", "INFO")
        except Exception as e:
            self.log(f"Error creating tray icon: {e}", "ERROR")
            self.root.deiconify()

    def _restore_from_tray(self):
        """Restore window from system tray"""
        self.root.deiconify()
        self.root.lift()
        self._minimized_to_tray = False
        if hasattr(self, '_tray_icon') and self._tray_icon:
            self._tray_icon.stop()
            self._tray_icon = None

    def _tray_toggle_play(self):
        """Toggle playback from tray"""
        if self.is_playing:
            self.stop_playback()
        elif self.current_station:
            self.play_station(self.current_station.name)

    def _tray_exit(self):
        """Exit application from tray"""
        if hasattr(self, '_tray_icon') and self._tray_icon:
            self._tray_icon.stop()
        self.root.deiconify()
        self.root.quit()

    # ═══════════════════════════════════════════════════════════
    # METADATA MONITORING
    # ═══════════════════════════════════════════════════════════
    
    def _start_metadata_monitor(self):
        """Start monitoring stream metadata"""
        if self._metadata_monitor_active:
            return
        
        self._metadata_monitor_active = True
        self._metadata_thread = threading.Thread(
            target=self._metadata_monitor_loop,
            daemon=True
        )
        self._metadata_thread.start()
        
        self.log("Metadata monitoring started", "DEBUG")
    
    def _stop_metadata_monitor(self):
        """Stop monitoring stream metadata"""
        self._metadata_monitor_active = False
        
        if self._metadata_thread:
            self._metadata_thread.join(timeout=5)
        
        self.log("Metadata monitoring stopped", "DEBUG")
    
    def _metadata_monitor_loop(self):
        """Metadata monitoring loop"""
        import time

        # Track data received
        if not hasattr(self, '_stream_data_received'):
            self._stream_data_received = 0
            self._stream_start_time = time.time()

        while self._metadata_monitor_active:
            try:
                # Get current media
                media = self.player.get_media()

                if media and self.current_station:
                    # Parse metadata (pass swap flag from station settings)
                    swap = getattr(self.current_station, 'swap_artist_track', False)
                    metadata = self.metadata_parser.parse(media, self.current_station.name, swap)

                    # Check if changed
                    if metadata != self.current_metadata:
                        self.current_metadata = metadata
                        self._on_metadata_changed(metadata)

                    # Update stream info (bitrate and data)
                    self._update_stream_info()

            except Exception as e:
                self.log(f"Error in metadata monitor: {e}", "ERROR")

            time.sleep(3)  # Check every 3 seconds

    def _update_stream_info(self):
        """Update stream network and data info"""
        import time

        try:
            if not hasattr(self, 'player_ui'):
                return

            # Get bitrate from VLC media
            media = self.player.get_media()
            bitrate_str = "N/A"

            if media:
                # Try to get stats using vlc.MediaStats structure
                try:
                    stats = vlc.MediaStats()
                    if media.get_stats(stats):
                        # demux_bitrate is in bytes/sec, convert to kbps
                        if stats.demux_bitrate > 0:
                            bitrate = int(stats.demux_bitrate * 8 / 1000)
                            bitrate_str = f"{bitrate} kbps"
                        # Track data received
                        if stats.demux_read_bytes > 0:
                            self._stream_data_received = stats.demux_read_bytes
                except:
                    pass

                # Fallback if no bitrate detected
                if bitrate_str == "N/A":
                    bitrate_str = "Streaming..."

            # Format data received - estimate based on time if stats not available
            elapsed = time.time() - getattr(self, '_stream_start_time', time.time())
            elapsed_min = int(elapsed // 60)
            elapsed_sec = int(elapsed % 60)

            # If we don't have real stats, estimate data based on typical bitrate (128kbps)
            if self._stream_data_received == 0:
                estimated_bytes = int(elapsed * 128 * 1000 / 8)  # 128 kbps estimate
                self._stream_data_received = estimated_bytes

            data_mb = self._stream_data_received / (1024 * 1024)
            if data_mb >= 1:
                data_str = f"{data_mb:.1f} MB ({elapsed_min}:{elapsed_sec:02d})"
            else:
                data_kb = self._stream_data_received / 1024
                data_str = f"{data_kb:.0f} KB ({elapsed_min}:{elapsed_sec:02d})"

            # Update UI
            self.root.after(0, lambda: self.player_ui.update_stream_info(bitrate_str, data_str))

        except Exception as e:
            self.log(f"Error updating stream info: {e}", "DEBUG")
    
    def _on_metadata_changed(self, metadata: Metadata):
        """
        Handle metadata change.

        Args:
            metadata: New metadata
        """
        # Log track info if recording
        if self.is_recording and self.track_logger.is_logging():
            self.track_logger.log_track(
                metadata=metadata.to_display_string(),
                artist=metadata.artist,
                track=metadata.track,
                album=metadata.album
            )

        # Update UI
        if hasattr(self, 'player_ui'):
            self.player_ui.update_metadata(
                station=metadata.station,
                artist=metadata.artist,
                track=metadata.track,
                album=metadata.album,
                genre=metadata.genre
            )

            # Fetch and display artwork in background thread
            if metadata.artist or metadata.track:
                threading.Thread(
                    target=self._fetch_and_display_artwork,
                    args=(metadata.artist, metadata.track),
                    daemon=True
                ).start()

        self.log(f"Now playing: {metadata.to_display_string()}", "INFO")

    def _fetch_and_display_artwork(self, artist: str, track: str):
        """Fetch artwork and update UI (runs in background thread)"""
        try:
            image_data = self.artwork_fetcher.fetch_artwork(artist, track)
            # Update UI from main thread
            if hasattr(self, 'player_ui'):
                self.root.after(0, lambda: self.player_ui.update_artwork(image_data))
        except Exception as e:
            self.log(f"Error fetching artwork: {e}", "DEBUG")
    
    # ═══════════════════════════════════════════════════════════
    # UI HELPER METHODS
    # ═══════════════════════════════════════════════════════════
    
    def _play_recording(self, recording: dict):
        """Play a recording from library"""
        filepath = recording.get('filepath')
        if not filepath or not os.path.exists(filepath):
            self.log("Recording file not found", "ERROR")
            return

        # Stop any current library playback
        if self._library_playing:
            self._stop_library_playback()

        # Store current file for trim function
        self._current_library_file = filepath

        # Get trim settings
        trim_start, trim_end = self.library_ui.get_trim_settings()

        # Create media and play
        media = self.vlc_instance.media_new(filepath)
        self._library_player.set_media(media)

        # Set volume
        volume = self.library_ui.get_volume()
        self._library_player.audio_set_volume(volume)

        # Start playback
        self._library_player.play()

        # Apply trim start after a short delay
        if trim_start > 0:
            self.root.after(500, lambda: self._library_player.set_time(trim_start * 1000))

        self._library_playing = True
        track_name = recording.get('track') or recording.get('filename', 'Unknown')
        self.library_ui.set_playing_state(True, track_name)

        # Start position update
        self._update_library_position()

        self.log(f"Playing recording: {recording.get('filename')}", "INFO")

    def _stop_library_playback(self):
        """Stop library playback"""
        if hasattr(self, '_library_player'):
            self._library_player.stop()
        self._library_playing = False
        if hasattr(self, 'library_ui'):
            self.library_ui.set_playing_state(False)
            self.library_ui.update_position("--:--", "--:--")
        self.log("Library playback stopped", "INFO")

    def _set_library_volume(self, volume: int):
        """Set library playback volume"""
        if hasattr(self, '_library_player'):
            self._library_player.audio_set_volume(volume)

    def _update_library_position(self):
        """Update library playback position display"""
        if not self._library_playing:
            return

        try:
            current_ms = self._library_player.get_time()
            total_ms = self._library_player.get_length()

            if current_ms >= 0 and total_ms > 0:
                current_str = f"{current_ms // 60000}:{(current_ms // 1000) % 60:02d}"
                total_str = f"{total_ms // 60000}:{(total_ms // 1000) % 60:02d}"

                # Remaining time (from end) - for reverse timer
                remaining_ms = total_ms - current_ms
                remaining_str = f"{remaining_ms // 60000}:{(remaining_ms // 1000) % 60:02d}"

                self.library_ui.update_position(current_str, total_str, remaining_str)

                # Check if playback ended
                if not self._library_player.is_playing() and current_ms > 0:
                    self._stop_library_playback()
                    return

            # Schedule next update
            self.root.after(500, self._update_library_position)
        except Exception as e:
            self.log(f"Error updating library position: {e}", "DEBUG")

    def _delete_recording(self, recording: dict):
        """Delete a recording"""
        filepath = recording.get('filepath')
        if filepath and os.path.exists(filepath):
            try:
                os.remove(filepath)
                # Also delete associated .txt file
                txt_path = filepath.replace('.mp3', '.txt')
                txt_path2 = filepath.replace('.mp3', '_tracks.txt')
                if os.path.exists(txt_path):
                    os.remove(txt_path)
                if os.path.exists(txt_path2):
                    os.remove(txt_path2)
                self.log(f"Deleted: {recording.get('filename')}", "INFO")
                self._refresh_library()
            except Exception as e:
                self.log(f"Error deleting recording: {e}", "ERROR")

    def _rename_recording(self, recording: dict):
        """Rename a recording"""
        from tkinter import simpledialog
        filepath = recording.get('filepath')
        if not filepath:
            return

        current_name = os.path.basename(filepath).replace('.mp3', '')
        new_name = simpledialog.askstring("Rename Recording",
                                          "Enter new name:",
                                          initialvalue=current_name)
        if new_name and new_name != current_name:
            try:
                new_path = os.path.join(os.path.dirname(filepath), f"{new_name}.mp3")
                os.rename(filepath, new_path)

                # Rename associated txt files
                for suffix in ['.txt', '_tracks.txt']:
                    old_txt = filepath.replace('.mp3', suffix)
                    new_txt = new_path.replace('.mp3', suffix)
                    if os.path.exists(old_txt):
                        os.rename(old_txt, new_txt)

                # Update Voyager mood map index
                self._mp3_edit_rename_file(filepath, new_path)

                self.log(f"Renamed to: {new_name}.mp3", "INFO")
                self._refresh_library()
            except Exception as e:
                self.log(f"Error renaming: {e}", "ERROR")
                from tkinter import messagebox
                messagebox.showerror("Rename Error", f"Could not rename file:\n{str(e)}")

    def _show_recording_in_folder(self, recording: dict):
        """Show recording in file manager"""
        import subprocess
        import platform

        filepath = recording.get('filepath')
        if not filepath or not os.path.exists(filepath):
            return

        try:
            if platform.system() == 'Windows':
                subprocess.run(['explorer', '/select,', filepath])
            elif platform.system() == 'Darwin':
                subprocess.run(['open', '-R', filepath])
            else:
                subprocess.run(['xdg-open', os.path.dirname(filepath)])
        except Exception as e:
            self.log(f"Error opening folder: {e}", "ERROR")

    def _clean_small_files(self):
        """Delete small recording files (< 2.0 MB or 0 duration)"""
        from tkinter import messagebox

        # Confirm action
        confirm = messagebox.askyesno(
            "Clean Small Files",
            "This will delete ALL recordings that are:\n"
            "• 0 seconds duration (empty/corrupt)\n"
            "• Less than 2.0 MB in size\n\n"
            "This cannot be undone!\n\n"
            "Continue?"
        )

        if not confirm:
            return

        # Scan all recordings (including subdirectories)
        deleted_files = []
        total_deleted_size = 0

        if os.path.exists(RECORDINGS_DIR):
            for root, dirs, files in os.walk(RECORDINGS_DIR):
                for filename in files:
                    if filename.endswith('.mp3'):
                        filepath = os.path.join(root, filename)
                        filesize = os.path.getsize(filepath)

                        # Check file size (< 2.0 MB)
                        size_mb = filesize / (1024 * 1024)
                        if size_mb < 2.0:
                            deleted_files.append(filepath)
                            total_deleted_size += filesize
                            continue

                        # Check duration (0 seconds)
                        try:
                            from mutagen.mp3 import MP3
                            audio = MP3(filepath)
                            duration_secs = audio.info.length

                            if duration_secs <= 0:
                                deleted_files.append(filepath)
                                total_deleted_size += filesize
                        except:
                            pass

        if not deleted_files:
            messagebox.showinfo(
                "Clean Small Files",
                "No small or empty files found.\n\n"
                "All recordings are > 2.0 MB and have valid duration."
            )
            return

        # Show summary and confirm again
        size_display = f"{total_deleted_size / (1024 * 1024):.2f} MB"
        confirm_delete = messagebox.askyesno(
            "Confirm Deletion",
            f"Found {len(deleted_files)} files to delete:\n\n"
            f"Total size: {size_display}\n\n"
            f"Delete these files?"
        )

        if not confirm_delete:
            return

        # Delete files
        deleted_count = 0
        for filepath in deleted_files:
            try:
                # Stop library playback if active
                if hasattr(self, 'library_player') and self.library_player:
                    self._stop_library_playback()

                os.remove(filepath)

                # Remove associated txt files
                for suffix in ['.txt', '_tracks.txt']:
                    txt_path = filepath.replace('.mp3', suffix)
                    if os.path.exists(txt_path):
                        os.remove(txt_path)

                deleted_count += 1
                self.log(f"Deleted small file: {os.path.basename(filepath)}", "INFO")
            except Exception as e:
                self.log(f"Error deleting {filepath}: {e}", "ERROR")

        # Refresh library
        self._refresh_library()

        # Show results
        messagebox.showinfo(
            "Clean Complete",
            f"Successfully deleted {deleted_count} small files.\n\n"
            f"Freed up {size_display} of space."
        )

    def _enrich_metadata(self, source='library'):
        """Enrich recordings with album/genre from iTunes API"""
        from tkinter import messagebox

        # Count recordings first to show estimated time
        recording_count = 0
        if os.path.exists(RECORDINGS_DIR):
            for root, dirs, files in os.walk(RECORDINGS_DIR):
                for file in files:
                    if file.endswith('.mp3'):
                        recording_count += 1

        if recording_count == 0:
            messagebox.showinfo("No Recordings", "No recordings found to enrich.")
            return

        # Calculate estimated time (1 sec per file, round up to minutes)
        est_minutes = (recording_count + 59) // 60

        # Context-aware progress location text
        if source == 'mp3_edit':
            progress_text = "Progress will be shown in the MP3 Edit tab."
        else:
            progress_text = "Progress will be shown in the library tab."

        # Confirm action with estimated time
        confirm = messagebox.askyesno(
            "Enrich Metadata",
            f"This will query iTunes API for {recording_count} recordings to add:\n"
            "• Album information\n"
            "• Genre information\n\n"
            f"Estimated time: ~{est_minutes} minute{'s' if est_minutes != 1 else ''}\n"
            "(Based on ~1 second per file)\n\n"
            f"{progress_text}\n\n"
            "Continue?"
        )

        if not confirm:
            return

        # Store source so thread knows where to show progress
        self._enrich_source = source

        # Start enrichment in background thread
        import threading
        thread = threading.Thread(target=self._enrich_metadata_thread, daemon=True)
        thread.start()

    def _enrich_metadata_thread(self):
        """Background thread for metadata enrichment"""
        import time
        from tkinter import messagebox

        try:
            # Collect all recordings
            recordings = []
            if os.path.exists(RECORDINGS_DIR):
                for root, dirs, files in os.walk(RECORDINGS_DIR):
                    for file in files:
                        if file.endswith('.mp3'):
                            filepath = os.path.join(root, file)
                            recordings.append(filepath)

            if not recordings:
                self.root.after(0, lambda: messagebox.showinfo(
                    "No Recordings",
                    "No recordings found to enrich."
                ))
                return

            total = len(recordings)
            enriched = 0
            skipped = 0
            failed = 0

            self.log(f"Starting metadata enrichment for {total} recordings", "INFO")

            for i, filepath in enumerate(recordings):
                # Update status
                remaining = total - i
                remaining_minutes = (remaining + 59) // 60
                progress = f"Enriching {i+1}/{total}... (~{remaining_minutes} min remaining)"
                self.root.after(0, lambda p=progress: self.library_ui.set_enrich_status(p, "blue"))
                # Also update MP3 Edit counter if called from that tab
                if getattr(self, '_enrich_source', '') == 'mp3_edit' and hasattr(self, 'mp3_edit_ui'):
                    self.root.after(0, lambda p=f"Updating albums: {i+1} of {total}": self.mp3_edit_ui.counter_var.set(p))

                try:
                    from mutagen.id3 import ID3, TALB, TCON

                    # Read existing tags
                    try:
                        tags = ID3(filepath)
                    except:
                        from mutagen.id3 import ID3
                        tags = ID3()

                    # Check if already has album and genre
                    has_album = 'TALB' in tags and str(tags['TALB']).strip()
                    has_genre = 'TCON' in tags and str(tags['TCON']).strip()

                    if has_album and has_genre:
                        skipped += 1
                        continue

                    # Get artist and track from tags
                    artist = str(tags.get('TPE1', '')) if 'TPE1' in tags else ''
                    track = str(tags.get('TIT2', '')) if 'TIT2' in tags else ''

                    if not artist or not track:
                        skipped += 1
                        continue

                    # Query iTunes API
                    album, genre = self._query_itunes_for_metadata(artist, track)

                    if album or genre:
                        if album and not has_album:
                            tags["TALB"] = TALB(encoding=3, text=album)
                            self.log(f"Added album '{album}' to {os.path.basename(filepath)}", "DEBUG")

                        if genre and not has_genre:
                            tags["TCON"] = TCON(encoding=3, text=genre)
                            self.log(f"Added genre '{genre}' to {os.path.basename(filepath)}", "DEBUG")

                        tags.save(filepath)
                        enriched += 1
                        self.log(f"Enriched: {os.path.basename(filepath)}", "INFO")
                    else:
                        skipped += 1

                    # Small delay to avoid hammering API
                    time.sleep(0.5)

                except Exception as e:
                    failed += 1
                    self.log(f"Error enriching {filepath}: {e}", "ERROR")

            # Clear status
            self.root.after(0, lambda: self.library_ui.set_enrich_status("", "gray"))

            # Refresh library
            self.root.after(0, self._refresh_library)

            # Refresh MP3 Edit tab if it was the source
            if getattr(self, '_enrich_source', '') == 'mp3_edit' and hasattr(self, 'mp3_edit_ui'):
                self.root.after(0, self.mp3_edit_ui.refresh)

            # Show results
            result_msg = (
                f"Metadata enrichment complete!\n\n"
                f"Total files: {total}\n"
                f"Enriched: {enriched}\n"
                f"Skipped: {skipped} (already had data or missing info)\n"
                f"Failed: {failed}"
            )

            self.root.after(0, lambda: messagebox.showinfo("Enrichment Complete", result_msg))
            self.log(f"Enrichment complete - {enriched} enriched, {skipped} skipped, {failed} failed", "INFO")

        except Exception as e:
            self.root.after(0, lambda: self.library_ui.set_enrich_status("", "gray"))
            # Restore MP3 Edit counter on error
            if getattr(self, '_enrich_source', '') == 'mp3_edit' and hasattr(self, 'mp3_edit_ui'):
                self.root.after(0, self.mp3_edit_ui.refresh)
            self.root.after(0, lambda: messagebox.showerror(
                "Enrichment Error",
                f"Error during metadata enrichment:\n{str(e)}"
            ))
            self.log(f"Error in metadata enrichment: {e}", "ERROR")

    def _query_itunes_for_metadata(self, artist, track):
        """Query iTunes API for album and genre"""
        try:
            import urllib.parse
            import urllib.request
            import json

            query = f"{artist} {track}"
            encoded_query = urllib.parse.quote(query)
            url = f"https://itunes.apple.com/search?term={encoded_query}&entity=song&limit=1"

            response = urllib.request.urlopen(url, timeout=10)
            data = json.load(response)

            if data.get('resultCount', 0) > 0:
                result = data['results'][0]
                album = result.get('collectionName', '')
                genre = result.get('primaryGenreName', '')
                return album, genre

            return None, None

        except Exception as e:
            self.log(f"Error querying iTunes for {artist} - {track}: {e}", "DEBUG")
            return None, None

    def _save_trimmed_track(self):
        """Save currently playing track with trimming applied"""
        from tkinter import messagebox
        import subprocess
        import re

        if not hasattr(self, '_library_player') or not self._library_playing:
            messagebox.showwarning("Not Playing", "Please play a track first, then set trim values and click save.")
            return

        if not hasattr(self, '_current_library_file') or not self._current_library_file:
            messagebox.showerror("Error", "No track currently loaded")
            return

        try:
            # Get trim values from UI
            trim_start, trim_end = self.library_ui.get_trim_settings()

            if trim_start == 0 and trim_end == 0:
                messagebox.showinfo("No Trim", "Both trim values are 0. No trimming needed.\n\n"
                                   "Set Start and/or End trim seconds before saving.")
                return

            input_file = self._current_library_file

            # Create output filename (smart trimmed suffix handling)
            base, ext = os.path.splitext(input_file)

            # Remove any existing _trimmed suffix (and numbered variants)
            base_clean = re.sub(r'_trimmed(_\d+)?$', '', base)

            # Start with base + _trimmed
            output_file = f"{base_clean}_trimmed{ext}"

            # If file exists, add number
            counter = 1
            while os.path.exists(output_file):
                output_file = f"{base_clean}_trimmed_{counter}{ext}"
                counter += 1

            # Get track length
            length_ms = self._library_player.get_length()
            if length_ms <= 0:
                messagebox.showerror("Error", "Could not determine track length")
                return

            length_sec = length_ms / 1000
            duration = length_sec - trim_start - trim_end

            if duration <= 0:
                messagebox.showerror("Error", f"Trim values too large.\n\n"
                                    f"Track length: {length_sec:.1f}s\n"
                                    f"Trim start + end: {trim_start + trim_end}s\n"
                                    f"Resulting duration: {duration:.1f}s")
                return

            # Confirm action
            msg = f"Save trimmed version of:\n{os.path.basename(input_file)}\n\n"
            msg += f"Trim start: {trim_start} seconds\n"
            msg += f"Trim end: {trim_end} seconds\n\n"
            msg += f"Output: {os.path.basename(output_file)}"

            if not messagebox.askyesno("Confirm Trim & Save", msg):
                return

            # Show progress
            self.library_ui.playing_label.config(text="Trimming and saving track...", foreground="blue")
            self.root.update()

            # Use FFmpeg to trim
            cmd = ['ffmpeg', '-i', input_file, '-ss', str(trim_start)]
            cmd.extend(['-t', str(duration)])
            cmd.extend(['-acodec', 'copy', '-y', output_file])

            # Run FFmpeg
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

            # Copy and modify ID3 tags if original has them
            try:
                from mutagen.mp3 import MP3
                from mutagen.id3 import TIT2
                original_tags = MP3(input_file)
                if original_tags.tags:
                    trimmed_tags = MP3(output_file)
                    trimmed_tags.tags = original_tags.tags.copy()
                    if 'TIT2' in trimmed_tags.tags:
                        original_title = str(trimmed_tags.tags['TIT2'])
                        if '(Trimmed)' not in original_title:
                            trimmed_tags.tags['TIT2'] = TIT2(encoding=3, text=f"{original_title} (Trimmed)")
                    trimmed_tags.save()
            except:
                pass

            # Success
            size_mb = os.path.getsize(output_file) / (1024 * 1024)
            msg = f"Trimmed track saved successfully!\n\n"
            msg += f"File: {os.path.basename(output_file)}\n"
            msg += f"Size: {size_mb:.1f} MB\n"
            msg += f"Duration: ~{duration:.1f} seconds"

            messagebox.showinfo("Trim Complete", msg)

            self.library_ui.playing_label.config(
                text=f"Playing: {os.path.basename(input_file)}",
                foreground="green"
            )

            # Refresh library to show new file
            self._refresh_library()

            self.log(f"Saved trimmed track: {os.path.basename(output_file)}", "INFO")

        except subprocess.CalledProcessError as e:
            messagebox.showerror("Trim Error", f"FFmpeg error during trimming:\n{str(e)}")
            if hasattr(self, '_current_library_file') and self._current_library_file:
                self.library_ui.playing_label.config(
                    text=f"Playing: {os.path.basename(self._current_library_file)}",
                    foreground="green"
                )
        except Exception as e:
            messagebox.showerror("Error", f"Could not trim track:\n{str(e)}")
            if hasattr(self, '_current_library_file') and self._current_library_file:
                self.library_ui.playing_label.config(
                    text=f"Playing: {os.path.basename(self._current_library_file)}",
                    foreground="green"
                )

    def _test_track_display(self, recording: dict):
        """Test and configure artist/track display for a station"""
        from tkinter import messagebox
        import re

        if not recording:
            messagebox.showwarning("No Selection", "Please select a recording first.")
            return

        filepath = recording.get('filepath', '')
        filename = recording.get('filename', '')
        station_name = None

        # Method 1: Try to get station from recording's station field (from ID3 tags)
        if recording.get('station') and recording.get('station') != '—':
            station_name = recording.get('station')

        # Method 2: Extract from filename (format: "Station Name_YYYYMMDD_HHMMSS.mp3")
        if not station_name:
            match = re.match(r'^(.+?)_\d{8}_\d{6}', filename)
            if match:
                station_name = match.group(1)

        # Method 3: Extract from path for split tracks (format: /Split/StationName/Date/)
        if not station_name and '/Split/' in filepath:
            # Path like: .../recordings/Split/Radio Paradise - Rock Mix/20260202/01_Track.mp3
            parts = filepath.split('/Split/')
            if len(parts) > 1:
                after_split = parts[1]
                station_name = after_split.split('/')[0]

        if not station_name:
            messagebox.showerror("Error", f"Could not determine station for:\n{filename}")
            return

        # Find the station in our list
        station = self.station_manager.get_station(station_name)
        if not station:
            messagebox.showerror("Error", f"Station '{station_name}' not found in stations list.")
            return

        # Try to read track info from the .txt file
        txt_file = os.path.splitext(filepath)[0] + '.txt'
        tracks = []

        if os.path.exists(txt_file):
            try:
                with open(txt_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Parse track entries (format: Artist - Track)
                    for line in content.split('\n'):
                        line = line.strip()
                        if line and ' - ' in line and not line.startswith('[') and not line.startswith('-'):
                            tracks.append(line)
            except Exception as e:
                self.log(f"Error reading track file: {e}", "ERROR")

        if not tracks:
            # Fall back to ID3 tags if no txt file
            try:
                from mutagen.mp3 import MP3
                audio = MP3(filepath)
                artist = str(audio.tags.get('TPE1', [''])[0]) if audio.tags else ''
                track = str(audio.tags.get('TIT2', [''])[0]) if audio.tags else ''
                if artist and track:
                    tracks.append(f"{artist} - {track}")
            except:
                pass

        if not tracks:
            messagebox.showinfo("No Track Info",
                              f"No track information found for this recording.\n\n"
                              f"Play and record from '{station_name}' to capture track metadata.")
            return

        # Show dialog with sample tracks
        self._show_track_test_dialog(station, tracks[:3])

    def _show_track_test_dialog(self, station, tracks):
        """Show dialog to test and configure artist/track swap"""
        from tkinter import messagebox

        dialog = tk.Toplevel(self.root)
        dialog.title(f"Test Track Display - {station.name}")
        dialog.geometry("500x300")
        dialog.transient(self.root)
        dialog.grab_set()

        # Center on parent
        dialog.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 500) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 300) // 2
        dialog.geometry(f"+{x}+{y}")

        # Current swap setting
        current_swap = getattr(station, 'swap_artist_track', False)

        # Header
        ttk.Label(dialog, text=f"Station: {station.name}",
                 font=('Arial', 12, 'bold')).pack(pady=(15, 5))

        ttk.Label(dialog, text=f"Current setting: {'Swapped' if current_swap else 'Normal'}",
                 foreground='blue').pack(pady=(0, 15))

        # Sample tracks frame
        tracks_frame = ttk.LabelFrame(dialog, text="Sample Tracks", padding=10)
        tracks_frame.pack(fill='both', expand=True, padx=20, pady=5)

        # Parse and display tracks
        for i, track_str in enumerate(tracks):
            if ' - ' in track_str:
                parts = track_str.split(' - ', 1)
                artist, track = parts[0].strip(), parts[1].strip()

                # Apply current swap setting for display
                if current_swap:
                    artist, track = track, artist

                row_frame = ttk.Frame(tracks_frame)
                row_frame.pack(fill='x', pady=3)

                ttk.Label(row_frame, text=f"{i+1}.", width=3).pack(side='left')
                ttk.Label(row_frame, text="Artist:", foreground='gray').pack(side='left')
                ttk.Label(row_frame, text=artist, font=('Arial', 10, 'bold')).pack(side='left', padx=(5, 15))
                ttk.Label(row_frame, text="Track:", foreground='gray').pack(side='left')
                ttk.Label(row_frame, text=track, font=('Arial', 10)).pack(side='left', padx=5)

        # Buttons
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=20)

        def toggle_swap():
            new_swap = not current_swap
            station.swap_artist_track = new_swap
            self.station_manager.save_stations()
            self.log(f"Set swap_artist_track={new_swap} for '{station.name}'", "INFO")
            dialog.destroy()
            messagebox.showinfo("Setting Updated",
                              f"Artist/Track swap for '{station.name}' is now: "
                              f"{'ENABLED' if new_swap else 'DISABLED'}\n\n"
                              f"Refreshing library to apply changes...")
            # Refresh library to show updated artist/track for all tracks from this station
            self._refresh_library()

        swap_text = "Disable Swap" if current_swap else "Swap Artist/Track"
        ttk.Button(btn_frame, text=swap_text, command=toggle_swap, width=18).pack(side='left', padx=10)
        ttk.Button(btn_frame, text="Close", command=dialog.destroy, width=10).pack(side='left', padx=10)

    def _refresh_library(self):
        """Rescan files from disk and update library display"""
        from datetime import datetime, timedelta

        recordings = []
        error_count = 0

        self.log(f"Library refresh: Scanning {RECORDINGS_DIR} and {LIBRARY_DIR}", "DEBUG")

        # Collect directories to scan
        scan_dirs = []
        if os.path.exists(RECORDINGS_DIR):
            scan_dirs.append(RECORDINGS_DIR)
        if os.path.exists(LIBRARY_DIR):
            scan_dirs.append(LIBRARY_DIR)

        # First, count total files for progress display
        total_files = 0
        for scan_dir in scan_dirs:
            for root, dirs, files in os.walk(scan_dir):
                total_files += sum(1 for f in files if f.endswith('.mp3'))

        # Show loading indicator
        if hasattr(self, 'library_ui'):
            self.library_ui.stats_label.config(text=f"Loading 0/{total_files}...", foreground="blue")
            self.root.update_idletasks()

        # Use os.walk to scan subdirectories (Recordings + Split + Library)
        processed = 0
        seen_files = set()
        for scan_dir in scan_dirs:
            for root, dirs, files in os.walk(scan_dir):
                for filename in files:
                    if filename.endswith('.mp3'):
                        filepath = os.path.join(root, filename)
                        # Skip duplicates (same file found via different paths)
                        real_path = os.path.realpath(filepath)
                        if real_path in seen_files:
                            continue
                        seen_files.add(real_path)
                        processed += 1

                        # Update progress every 10 files
                        if processed % 10 == 0 and hasattr(self, 'library_ui'):
                            self.library_ui.stats_label.config(text=f"Loading {processed}/{total_files}...")
                            self.root.update_idletasks()

                        try:
                            size = os.path.getsize(filepath)
                            mtime = os.path.getmtime(filepath)

                            # Try to read ID3 tags
                            tags = self.audio_processor.read_id3_tags(filepath)

                            # Try to get duration (skip if it fails)
                            duration_str = ""
                            try:
                                media = self.vlc_instance.media_new(filepath)
                                media.parse()
                                duration_ms = media.get_duration()
                                if duration_ms > 0:
                                    mins = duration_ms // 60000
                                    secs = (duration_ms // 1000) % 60
                                    duration_str = f"{mins}:{secs:02d}"
                            except:
                                pass

                            # Get track and artist from tags (standard: TPE1=artist, TIT2=title/track)
                            artist_from_tags = tags.get('artist', '')
                            track_from_tags = tags.get('title', '')
                            album_display = tags.get('album', '') if tags.get('album', '') else '—'
                            station_display = tags.get('station', '') if tags.get('station', '') else '—'

                            # For split tracks, extract station from path if not in tags
                            if station_display == '—' and '/Split/' in filepath:
                                parts = filepath.split('/Split/')
                                if len(parts) > 1:
                                    station_display = parts[1].split('/')[0]

                            # Check if station has swap_artist_track enabled
                            station_obj = None
                            if station_display and station_display != '—':
                                station_obj = self.station_manager.get_station(station_display)
                                if station_obj and getattr(station_obj, 'swap_artist_track', False):
                                    # Swap artist and track for display
                                    artist_from_tags, track_from_tags = track_from_tags, artist_from_tags

                            # Use filename as fallback for track if no tags
                            track_display = track_from_tags if track_from_tags else filename.replace('.mp3', '')
                            artist_display = artist_from_tags if artist_from_tags else '—'

                            recordings.append({
                                'filename': filename,
                                'filepath': filepath,
                                'track': track_display,
                                'artist': artist_display,
                                'album': album_display,
                                'station': station_display,
                                'size': f"{size / (1024*1024):.1f} MB",
                                'size_bytes': size,
                                'time': duration_str,
                                'mtime': mtime
                            })
                        except Exception as e:
                            error_count += 1
                            self.log(f"Error reading {filename}: {e}", "ERROR")

        # Reset stats label color
        if hasattr(self, 'library_ui'):
            self.library_ui.stats_label.config(foreground="gray")

        # Count February recordings
        feb_count = sum(1 for r in recordings if '20260201' in r['filename'] or '20260202' in r['filename'])
        self.log(f"Library refresh: Found {len(recordings)} recordings ({feb_count} from Feb), {error_count} errors", "INFO")

        # Cache the full scan results
        self._library_cache = recordings

        # Apply filter/sort and display
        self._apply_library_sort_filter()

    def _apply_library_sort_filter(self):
        """Apply filter and sort to cached library data (no rescan)"""
        from datetime import datetime, timedelta

        if not hasattr(self, '_library_cache') or not self._library_cache:
            return

        recordings = list(self._library_cache)

        if hasattr(self, 'library_ui'):
            filter_val = self.library_ui.get_filter()
            now = datetime.now()

            if filter_val == "today":
                today_start = datetime(now.year, now.month, now.day).timestamp()
                recordings = [r for r in recordings if r['mtime'] >= today_start]
            elif filter_val == "this week":
                week_start = (now - timedelta(days=now.weekday())).timestamp()
                recordings = [r for r in recordings if r['mtime'] >= week_start]
            elif filter_val == "this month":
                month_start = datetime(now.year, now.month, 1).timestamp()
                recordings = [r for r in recordings if r['mtime'] >= month_start]

            self.log(f"Library refresh: After filter '{filter_val}': {len(recordings)} recordings", "DEBUG")

            # Apply sort
            sort_val = self.library_ui.get_sort()
            if sort_val == "Newest First":
                recordings.sort(key=lambda x: x['mtime'], reverse=True)
            elif sort_val == "Oldest First":
                recordings.sort(key=lambda x: x['mtime'])
            elif sort_val == "Track":
                recordings.sort(key=lambda x: x['track'].lower())
            elif sort_val == "Artist":
                recordings.sort(key=lambda x: x['artist'].lower())
            elif sort_val == "Album":
                recordings.sort(key=lambda x: x['album'].lower())
            elif sort_val == "Size":
                recordings.sort(key=lambda x: x['size_bytes'], reverse=True)
            elif sort_val == "Station":
                recordings.sort(key=lambda x: x['station'].lower())
            elif sort_val == "Filename":
                recordings.sort(key=lambda x: x['filename'].lower())

            self.library_ui.update_recordings(recordings)
    
    def _add_schedule(self):
        """Add new schedule"""
        self._show_schedule_dialog()

    def _edit_schedule(self, schedule: dict):
        """Edit existing schedule"""
        self._show_schedule_dialog(schedule)

    def _show_schedule_dialog(self, schedule: dict = None):
        """Show add/edit schedule dialog"""
        is_edit = schedule is not None

        dialog = tk.Toplevel(self.root)
        dialog.title("Edit Schedule" if is_edit else "Add Schedule")
        dialog.transient(self.root)
        dialog.grab_set()

        # Size and position
        dialog_width = 400
        dialog_height = 400
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog_width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        dialog.resizable(False, False)

        frame = ttk.Frame(dialog, padding=15)
        frame.pack(fill='both', expand=True)

        # Time
        ttk.Label(frame, text="Time (HH:MM):").grid(row=0, column=0, sticky='w', pady=5)
        time_var = tk.StringVar(value=schedule.get('time', '08:00') if is_edit else '08:00')
        time_entry = ttk.Entry(frame, textvariable=time_var, width=10)
        time_entry.grid(row=0, column=1, sticky='w', pady=5)

        # Station
        ttk.Label(frame, text="Station:").grid(row=1, column=0, sticky='w', pady=5)
        station_var = tk.StringVar(value=schedule.get('station', '') if is_edit else '')
        station_combo = ttk.Combobox(frame, textvariable=station_var, width=25, state='readonly')
        station_combo['values'] = [s.name for s in self.station_manager.get_all_stations()]
        station_combo.grid(row=1, column=1, sticky='w', pady=5)
        if station_combo['values'] and not station_var.get():
            station_combo.current(0)

        # Action
        ttk.Label(frame, text="Action:").grid(row=2, column=0, sticky='w', pady=5)
        action_var = tk.StringVar(value=schedule.get('action', 'play') if is_edit else 'play')
        action_combo = ttk.Combobox(frame, textvariable=action_var, width=15, state='readonly')
        action_combo['values'] = ['play', 'record', 'both']
        action_combo.grid(row=2, column=1, sticky='w', pady=5)

        # Duration
        ttk.Label(frame, text="Duration (min):").grid(row=3, column=0, sticky='w', pady=5)
        duration_var = tk.StringVar(value=str(schedule.get('duration', 60)) if is_edit else '60')
        duration_entry = ttk.Entry(frame, textvariable=duration_var, width=10)
        duration_entry.grid(row=3, column=1, sticky='w', pady=5)

        # Days
        ttk.Label(frame, text="Days:").grid(row=4, column=0, sticky='nw', pady=5)
        days_frame = ttk.Frame(frame)
        days_frame.grid(row=4, column=1, sticky='w', pady=5)

        day_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
        day_vars = {}
        existing_days = schedule.get('days_display', '').split(', ') if is_edit else []

        for i, day in enumerate(day_names):
            var = tk.BooleanVar(value=day in existing_days or (is_edit and not existing_days))
            day_vars[day] = var
            ttk.Checkbutton(days_frame, text=day, variable=var).grid(row=i//4, column=i%4, sticky='w')

        # All days checkbox
        all_days_var = tk.BooleanVar(value=not existing_days if is_edit else True)
        ttk.Checkbutton(days_frame, text="Every day", variable=all_days_var).grid(row=2, column=0, columnspan=2, sticky='w')

        # Enabled
        enabled_var = tk.BooleanVar(value=schedule.get('enabled', True) if is_edit else True)
        ttk.Checkbutton(frame, text="Enabled", variable=enabled_var).grid(row=5, column=0, columnspan=2, sticky='w', pady=5)

        # Alarm clock
        alarm_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame, text="Alarm clock (gradual volume)", variable=alarm_var).grid(row=6, column=0, columnspan=2, sticky='w', pady=5)

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=20)

        def save():
            try:
                time_str = time_var.get().strip()
                # Validate time format
                if len(time_str) != 5 or time_str[2] != ':':
                    raise ValueError("Time must be HH:MM format")
                int(time_str[:2])
                int(time_str[3:])

                station = station_var.get()
                if not station:
                    raise ValueError("Please select a station")

                duration = int(duration_var.get())
                if duration <= 0:
                    raise ValueError("Duration must be positive")

                # Get selected days
                if all_days_var.get():
                    days = []
                else:
                    days = [day for day, var in day_vars.items() if var.get()]

                if is_edit:
                    # Update existing schedule
                    self.scheduler.update_schedule(
                        schedule['id'],
                        time=time_str,
                        station=station,
                        action=action_var.get(),
                        duration=duration,
                        days=days,
                        alarm_clock=alarm_var.get(),
                        enabled=enabled_var.get()
                    )
                    self.log(f"Updated schedule: {schedule['id']}", "INFO")
                else:
                    # Add new schedule
                    sched = self.scheduler.add_schedule(
                        time=time_str,
                        station=station,
                        action=action_var.get(),
                        duration=duration,
                        days=days,
                        alarm_clock=alarm_var.get()
                    )
                    self.log(f"Added schedule: {sched.id}", "INFO")

                dialog.destroy()
                self._refresh_schedules()

            except ValueError as e:
                from tkinter import messagebox
                messagebox.showerror("Error", str(e), parent=dialog)

        ttk.Button(btn_frame, text="Save", command=save, width=10).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy, width=10).pack(side='left', padx=5)

        dialog.bind('<Return>', lambda e: save())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        dialog.wait_window()
    
    def _delete_schedule(self, schedule: dict):
        """Delete a schedule"""
        schedule_id = schedule.get('id')
        if self.scheduler.remove_schedule(schedule_id):
            self.log(f"Deleted schedule: {schedule_id}", "INFO")
            self._refresh_schedules()
    
    def _refresh_schedules(self):
        """Refresh schedule display"""
        schedules = []
        for sched in self.scheduler.get_all_schedules():
            schedules.append({
                'id': sched.id,
                'time': sched.time,
                'duration': sched.duration,
                'station': sched.station,
                'days_display': sched.get_days_display(),
                'action': sched.action,
                'enabled': sched.enabled
            })
        
        current_id = self.scheduler.get_status().current_schedule_id
        
        if hasattr(self, 'schedule_ui'):
            self.schedule_ui.update_schedules(schedules, current_id)
    
    # ═══════════════════════════════════════════════════════════
    # SCHEDULE EXECUTION
    # ═══════════════════════════════════════════════════════════
    
    def execute_schedule(self, schedule):
        """
        Execute a scheduled action.
        
        Args:
            schedule: Schedule object to execute
        """
        from time import sleep
        
        self.log(f"Executing schedule: {schedule.id} ({schedule.station}, {schedule.action})", "INFO")
        
        # Start playing station
        silent_mode = (schedule.action == 'record' and not schedule.alarm_clock)
        self.root.after(0, lambda: self.play_station(schedule.station, silent_mode=silent_mode))
        
        # Wait for stream to start
        max_wait = 10
        waited = 0
        while not self.player.is_playing() and waited < max_wait:
            sleep(0.5)
            waited += 0.5
        
        if not self.player.is_playing():
            self.log("Schedule failed - stream didn't start", "ERROR")
            return
        
        # If alarm clock, start gradual volume
        if schedule.alarm_clock:
            self.alarm_clock.start(
                wakeup_minutes=schedule.alarm_wakeup_minutes,
                target_volume=schedule.alarm_target_volume,
                initial_volume=0
            )
        
        # If recording, start recorder
        if schedule.action in ['record', 'both']:
            self.root.after(0, lambda: self.start_recording(
                duration_minutes=schedule.duration,
                scheduled=True
            ))
            
            # Wait for recording duration
            sleep(schedule.duration * 60)
            
            # Stop recording
            self.root.after(0, self.stop_recording)
        
        # If play only (not alarm), stop after duration
        elif schedule.action == 'play' and not schedule.alarm_clock:
            sleep(schedule.duration * 60)
            self.root.after(0, self.stop_playback)
        
        self.log(f"Schedule completed: {schedule.id}", "INFO")
    
    # ═══════════════════════════════════════════════════════════
    # MENU HANDLERS
    # ═══════════════════════════════════════════════════════════
    
    def _open_recordings_folder(self):
        """Open recordings folder in file manager"""
        import os
        import subprocess
        import platform
        
        if not os.path.exists(RECORDINGS_DIR):
            os.makedirs(RECORDINGS_DIR, exist_ok=True)
        
        try:
            if platform.system() == 'Windows':
                os.startfile(RECORDINGS_DIR)
            elif platform.system() == 'Darwin':  # macOS
                subprocess.run(['open', RECORDINGS_DIR])
            else:  # Linux
                subprocess.run(['xdg-open', RECORDINGS_DIR])
        except Exception as e:
            self.error_handler.handle_error(e, "opening recordings folder")
    
    def _refresh_current_view(self):
        """Refresh current tab"""
        current_tab = self.notebook.index(self.notebook.select())
        
        if current_tab == 1:  # Library
            self._refresh_library()
        elif current_tab == 2:  # Schedule
            self._refresh_schedules()
    
    def _toggle_log_tab(self):
        """Toggle log tab visibility"""
        # TODO: Implement log tab toggle
        pass
    
    def _show_help(self):
        """Show help dialog"""
        try:
            from ui.dialogs import show_help
            show_help(self.root)
        except Exception as e:
            self.error_handler.handle_error(e, "showing help")

    # ═══════════════════════════════════════════════════════════
    # TAB WINDOW SIZES
    # ═══════════════════════════════════════════════════════════

    def _get_tab_sizes_file(self):
        """Get path to tab sizes file"""
        return os.path.join(os.path.dirname(__file__), 'data', 'tab_window_sizes.json')

    def _load_tab_window_sizes(self):
        """Load saved tab window sizes"""
        self._tab_sizes = {}
        try:
            sizes_file = self._get_tab_sizes_file()
            if os.path.exists(sizes_file):
                with open(sizes_file, 'r') as f:
                    self._tab_sizes = json.load(f)
                self.log(f"Loaded window sizes for {len(self._tab_sizes)} tabs", "DEBUG")
        except Exception as e:
            self.log(f"Error loading tab sizes: {e}", "WARNING")

    def _save_tab_window_size(self):
        """Save current window size and position for current tab (Shift+Ctrl+W)"""
        from tkinter import messagebox

        # Get current tab name
        current_tab = self.notebook.select()
        tab_name = self.notebook.tab(current_tab, 'text')

        # Get current window size and position
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = self.root.winfo_x()
        y = self.root.winfo_y()

        # Update sizes dict with position
        self._tab_sizes[tab_name] = {'width': width, 'height': height, 'x': x, 'y': y}

        # Save to file
        try:
            sizes_file = self._get_tab_sizes_file()
            os.makedirs(os.path.dirname(sizes_file), exist_ok=True)
            with open(sizes_file, 'w') as f:
                json.dump(self._tab_sizes, f, indent=2)

            self.log(f"Saved window size for '{tab_name}': {width}x{height} at ({x},{y})", "INFO")
            messagebox.showinfo("Window Size Saved",
                              f"Saved size for '{tab_name}' tab:\n{width} x {height} pixels\nPosition: ({x}, {y})",
                              parent=self.root)
        except Exception as e:
            self.log(f"Error saving tab size: {e}", "ERROR")
            messagebox.showerror("Error", f"Failed to save window size:\n{e}", parent=self.root)

    def _on_tab_changed(self, event):
        """Handle tab change - resize and reposition window if saved for tab"""
        # Small delay to ensure tab switch completes
        self.root.after(50, self._apply_tab_size)

    def _apply_tab_size(self):
        """Apply saved size for current tab"""
        current_tab = self.notebook.select()
        tab_name = self.notebook.tab(current_tab, 'text')

        if tab_name in self._tab_sizes:
            size = self._tab_sizes[tab_name]
            width = size.get('width', 800)
            height = size.get('height', 600)
            x = size.get('x', 0)
            y = size.get('y', 0)

            # Resize and reposition window
            self.root.geometry(f"{width}x{height}+{x}+{y}")
            self.root.update_idletasks()
            self.log(f"Resized window for '{tab_name}': {width}x{height} at ({x},{y})", "DEBUG")

    def _export_tab_layouts_for_figma(self):
        """Export all tab layouts to JSON files for Figma import (Shift+Ctrl+L)"""
        import json
        from datetime import datetime
        from tkinter import messagebox, filedialog

        # Ask for output directory
        output_dir = filedialog.askdirectory(
            title="Select Output Directory for Layout Files",
            initialdir=os.path.dirname(__file__)
        )

        if not output_dir:
            return

        self.root.update_idletasks()

        # Get timestamp for filenames
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Tab frames and their names
        tabs = [
            ('Player', self.player_frame),
            ('Library', self.library_frame),
            ('Schedule', self.schedule_frame),
            ('Stations', self.stations_frame),
            ('Station_Discovery', self.discovery_frame),
            ('Track_Splitter', self.splitter_frame),
            ('Analyse', self.analyse_frame),
            ('Mood_Map', self.mood_map_frame),
            ('Audio', self.audio_frame),
            ('Settings', self.settings_frame),
            ('Log', self.log_frame),
        ]

        exported_files = []

        for tab_name, tab_frame in tabs:
            try:
                # Get all widgets in this tab
                widgets_data = self._get_widgets_for_figma(tab_frame, tab_frame)

                # Create Figma-compatible JSON structure
                figma_data = {
                    "name": f"{tab_name}_Layout",
                    "type": "FRAME",
                    "x": 0,
                    "y": 0,
                    "width": tab_frame.winfo_width(),
                    "height": tab_frame.winfo_height(),
                    "backgroundColor": {"r": 0.95, "g": 0.95, "b": 0.95, "a": 1},
                    "children": widgets_data
                }

                # Save to file
                filename = f"{tab_name}_layout_{timestamp}.json"
                filepath = os.path.join(output_dir, filename)

                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(figma_data, f, indent=2)

                exported_files.append(filename)
                self.log(f"Exported layout: {filename}", "INFO")

            except Exception as e:
                self.log(f"Error exporting {tab_name} layout: {e}", "ERROR")

        # Show success message with custom dialog for proper width
        if exported_files:
            self._show_export_complete_dialog(output_dir, exported_files)
        else:
            messagebox.showwarning("Export Failed", "No layouts were exported.", parent=self.root)

    def _show_export_complete_dialog(self, output_dir, exported_files):
        """Show export complete dialog with proper width for filenames"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Layout Export Complete")
        dialog.transient(self.root)
        dialog.grab_set()

        # Calculate width based on longest filename
        max_filename_len = max(len(f) for f in exported_files)
        dialog_width = max(450, max_filename_len * 8 + 100)
        dialog_height = 180 + len(exported_files) * 20

        # Center on parent window
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog_width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        dialog.resizable(False, False)

        # Content frame
        frame = ttk.Frame(dialog, padding=15)
        frame.pack(fill='both', expand=True)

        # Header
        ttk.Label(frame, text=f"Exported {len(exported_files)} tab layouts to:",
                  font=('Arial', 10, 'bold')).pack(anchor='w')
        ttk.Label(frame, text=output_dir, font=('Arial', 9)).pack(anchor='w', pady=(0, 10))

        # Files list
        ttk.Label(frame, text="Files:", font=('Arial', 10, 'bold')).pack(anchor='w')
        for f in exported_files:
            ttk.Label(frame, text=f"  • {f}", font=('Arial', 9)).pack(anchor='w')

        # OK button
        ttk.Button(frame, text="OK", command=dialog.destroy, width=10).pack(pady=(15, 0))

        # Handle close button
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind('<Return>', lambda e: dialog.destroy())
        dialog.bind('<Escape>', lambda e: dialog.destroy())

        dialog.wait_window()

    def _get_widgets_for_figma(self, widget, root_widget, level=0):
        """Recursively get widget data in Figma-compatible format"""
        widgets = []

        try:
            widget.update_idletasks()

            for child in widget.winfo_children():
                child.update_idletasks()

                # Get widget class/type
                widget_class = child.winfo_class()

                # Map tkinter widget types to Figma types
                figma_type = self._map_widget_to_figma_type(widget_class)

                # Get position relative to root widget
                x = child.winfo_x()
                y = child.winfo_y()

                # For nested widgets, calculate absolute position within the tab
                parent = child.master
                while parent != root_widget and parent is not None:
                    x += parent.winfo_x()
                    y += parent.winfo_y()
                    parent = parent.master

                width = child.winfo_width()
                height = child.winfo_height()

                # Skip invisible or zero-size widgets
                if width <= 1 or height <= 1:
                    # Still process children
                    children_data = self._get_widgets_for_figma(child, root_widget, level + 1)
                    widgets.extend(children_data)
                    continue

                # Get widget name
                widget_name = self._get_widget_name(child, widget_class)

                # Get fill color based on widget type
                fills = self._get_widget_fills(child, widget_class)

                # Create widget data with all details
                widget_data = {
                    "name": widget_name,
                    "type": figma_type,
                    "widgetType": widget_class,  # Original tkinter type
                    "x": x,
                    "y": y,
                    "width": width,
                    "height": height,
                    "opacity": 1.0,
                    "fills": fills,
                    "level": level  # Nesting depth
                }

                # Extract text content based on widget type
                self._extract_widget_content(child, widget_class, widget_data)

                widgets.append(widget_data)

                # Recursively get children
                children_data = self._get_widgets_for_figma(child, root_widget, level + 1)
                widgets.extend(children_data)

        except Exception as e:
            self.log(f"Error processing widget: {e}", "DEBUG")

        return widgets

    def _extract_widget_content(self, widget, widget_class, widget_data):
        """Extract all relevant content from a widget"""
        # Text content for labels, buttons, checkbuttons, radiobuttons
        if widget_class in ('TLabel', 'Label', 'TButton', 'Button',
                            'TCheckbutton', 'Checkbutton', 'TRadiobutton', 'Radiobutton'):
            try:
                text = widget.cget('text')
                if text:
                    widget_data["characters"] = str(text)
            except:
                pass

        # Labelframe title (section headers)
        if widget_class in ('TLabelframe', 'Labelframe'):
            try:
                text = widget.cget('text')
                if text:
                    widget_data["sectionTitle"] = str(text)
                    widget_data["characters"] = str(text)
            except:
                pass

        # Checkbutton/Radiobutton state
        if widget_class in ('TCheckbutton', 'Checkbutton', 'TRadiobutton', 'Radiobutton'):
            try:
                # Try to get the variable and its value
                var = widget.cget('variable')
                if var:
                    try:
                        widget_data["checked"] = bool(widget.tk.getvar(var))
                    except:
                        widget_data["checked"] = False
            except:
                pass

        # Entry content
        if widget_class in ('TEntry', 'Entry'):
            try:
                value = widget.get()
                if value:
                    widget_data["value"] = str(value)
                widget_data["characters"] = str(value) if value else ""
            except:
                pass

        # Combobox content and values
        if widget_class in ('TCombobox', 'Combobox'):
            try:
                value = widget.get()
                if value:
                    widget_data["value"] = str(value)
                    widget_data["characters"] = str(value)
                # Get dropdown values
                values = widget.cget('values')
                if values:
                    widget_data["options"] = list(values)
            except:
                pass

        # Scale (slider) value
        if widget_class in ('TScale', 'Scale'):
            try:
                value = widget.get()
                widget_data["value"] = float(value)
                widget_data["min"] = float(widget.cget('from'))
                widget_data["max"] = float(widget.cget('to'))
            except:
                pass

        # Spinbox value
        if widget_class in ('TSpinbox', 'Spinbox'):
            try:
                value = widget.get()
                if value:
                    widget_data["value"] = str(value)
                    widget_data["characters"] = str(value)
            except:
                pass

        # Text widget content
        if widget_class == 'Text':
            try:
                content = widget.get('1.0', 'end-1c')
                if content:
                    widget_data["characters"] = content[:500]  # Limit for large text
            except:
                pass

        # Treeview columns
        if widget_class == 'Treeview':
            try:
                columns = widget.cget('columns')
                if columns:
                    widget_data["columns"] = list(columns)
                # Get column headings
                headings = []
                for col in columns:
                    try:
                        heading = widget.heading(col, 'text')
                        headings.append(heading)
                    except:
                        headings.append(col)
                widget_data["columnHeadings"] = headings
            except:
                pass

        # Progressbar value
        if widget_class in ('TProgressbar', 'Progressbar'):
            try:
                value = widget.cget('value')
                widget_data["value"] = float(value) if value else 0
                widget_data["max"] = float(widget.cget('maximum'))
            except:
                pass

        # Canvas size
        if widget_class == 'Canvas':
            try:
                widget_data["scrollRegion"] = widget.cget('scrollregion')
            except:
                pass

        # Get font info if available
        try:
            font = widget.cget('font')
            if font:
                widget_data["font"] = str(font)
        except:
            pass

        # Get foreground color (text color)
        try:
            fg = widget.cget('foreground')
            if fg:
                widget_data["foreground"] = str(fg)
        except:
            pass

        # Get state (normal, disabled, etc.)
        try:
            state = str(widget.cget('state'))
            if state and state != 'normal':
                widget_data["state"] = state
        except:
            pass

    def _map_widget_to_figma_type(self, widget_class):
        """Map tkinter widget class to Figma node type"""
        type_map = {
            'TFrame': 'FRAME',
            'Frame': 'FRAME',
            'TLabelframe': 'FRAME',
            'Labelframe': 'FRAME',
            'TLabel': 'TEXT',
            'Label': 'TEXT',
            'TButton': 'RECTANGLE',
            'Button': 'RECTANGLE',
            'TEntry': 'RECTANGLE',
            'Entry': 'RECTANGLE',
            'TCombobox': 'RECTANGLE',
            'Combobox': 'RECTANGLE',
            'TCheckbutton': 'RECTANGLE',
            'Checkbutton': 'RECTANGLE',
            'TRadiobutton': 'RECTANGLE',
            'TScale': 'RECTANGLE',
            'Scale': 'RECTANGLE',
            'TScrollbar': 'RECTANGLE',
            'Scrollbar': 'RECTANGLE',
            'TProgressbar': 'RECTANGLE',
            'Progressbar': 'RECTANGLE',
            'Text': 'RECTANGLE',
            'Listbox': 'RECTANGLE',
            'TNotebook': 'FRAME',
            'Canvas': 'RECTANGLE',
            'Treeview': 'RECTANGLE',
            'TSpinbox': 'RECTANGLE',
            'Spinbox': 'RECTANGLE',
        }
        return type_map.get(widget_class, 'RECTANGLE')

    def _get_widget_name(self, widget, widget_class):
        """Generate a descriptive name for the widget"""
        # Try to get text content
        try:
            text = widget.cget('text')
            if text:
                return f"{widget_class}_{text[:20].replace(' ', '_')}"
        except:
            pass

        # Use widget path
        widget_path = str(widget)
        parts = widget_path.split('!')
        if len(parts) > 1:
            return f"{widget_class}_{parts[-1]}"

        return f"{widget_class}_{id(widget)}"

    def _get_widget_fills(self, widget, widget_class):
        """Get fill colors for widget based on type"""
        # Default fills for different widget types
        fills_map = {
            'TFrame': [{"type": "SOLID", "color": {"r": 0.95, "g": 0.95, "b": 0.95, "a": 1}}],
            'Frame': [{"type": "SOLID", "color": {"r": 0.95, "g": 0.95, "b": 0.95, "a": 1}}],
            'TLabelframe': [{"type": "SOLID", "color": {"r": 0.93, "g": 0.93, "b": 0.93, "a": 1}}],
            'TLabel': [{"type": "SOLID", "color": {"r": 0, "g": 0, "b": 0, "a": 1}}],
            'Label': [{"type": "SOLID", "color": {"r": 0, "g": 0, "b": 0, "a": 1}}],
            'TButton': [{"type": "SOLID", "color": {"r": 0.9, "g": 0.9, "b": 0.9, "a": 1}}],
            'Button': [{"type": "SOLID", "color": {"r": 0.9, "g": 0.9, "b": 0.9, "a": 1}}],
            'TEntry': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
            'Entry': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
            'TCombobox': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
            'TCheckbutton': [{"type": "SOLID", "color": {"r": 0.95, "g": 0.95, "b": 0.95, "a": 1}}],
            'TScale': [{"type": "SOLID", "color": {"r": 0.7, "g": 0.7, "b": 0.7, "a": 1}}],
            'TScrollbar': [{"type": "SOLID", "color": {"r": 0.85, "g": 0.85, "b": 0.85, "a": 1}}],
            'TProgressbar': [{"type": "SOLID", "color": {"r": 0.2, "g": 0.6, "b": 0.2, "a": 1}}],
            'Text': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
            'Listbox': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
            'Canvas': [{"type": "SOLID", "color": {"r": 0.1, "g": 0.1, "b": 0.1, "a": 1}}],
            'Treeview': [{"type": "SOLID", "color": {"r": 1, "g": 1, "b": 1, "a": 1}}],
        }

        return fills_map.get(widget_class, [{"type": "SOLID", "color": {"r": 0.8, "g": 0.8, "b": 0.8, "a": 1}}])

    def _show_shortcuts(self):
        """Show keyboard shortcuts in a wider dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Keyboard Shortcuts")
        dialog.transient(self.root)
        dialog.grab_set()

        # Size and position
        dialog_width = 450
        dialog_height = 450
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog_width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        dialog.resizable(False, False)

        # Content
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill='both', expand=True)

        ttk.Label(frame, text="Keyboard Shortcuts", font=('Arial', 14, 'bold')).pack(pady=(0, 15))

        shortcuts = [
            ("Space", "Play/Pause (mute toggle)"),
            ("Ctrl+P", "Toggle playback"),
            ("Ctrl+R", "Toggle recording"),
            ("Ctrl+O", "Open recordings folder"),
            ("Ctrl+Q", "Quit application"),
            ("Up/Down", "Volume up/down"),
            ("Ctrl+Up/Down", "Volume up/down"),
            ("+/-", "Volume up/down"),
            ("F5", "Refresh current view"),
            ("F1", "Show help"),
            ("Ctrl+Shift+L", "Export layouts for Figma"),
            ("Ctrl+Shift+W", "Save window size for tab"),
            ("", ""),
            ("WHEN MINIMIZED TO TRAY:", ""),
            ("Space", "Play/Pause"),
            ("Up/Down", "Volume up/down"),
            ("Media Keys", "Play/Pause, Volume (always)"),
        ]

        for shortcut, description in shortcuts:
            row = ttk.Frame(frame)
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=shortcut, font=('Consolas', 10, 'bold'), width=18, anchor='w').pack(side='left')
            ttk.Label(row, text=description, font=('Arial', 10)).pack(side='left')

        ttk.Button(frame, text="OK", command=dialog.destroy, width=10).pack(pady=(20, 0))

        dialog.bind('<Return>', lambda e: dialog.destroy())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        dialog.wait_window()
    
    def _show_about(self):
        """Show about dialog"""
        dialog = tk.Toplevel(self.root)
        dialog.title("About")
        dialog.transient(self.root)
        dialog.grab_set()

        # Size and position
        dialog_width = 350
        dialog_height = 250
        x = self.root.winfo_x() + (self.root.winfo_width() - dialog_width) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dialog_height) // 2
        dialog.geometry(f"{dialog_width}x{dialog_height}+{x}+{y}")
        dialog.resizable(False, False)

        # Content
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill='both', expand=True)

        # Get current window size
        win_width = self.root.winfo_width()
        win_height = self.root.winfo_height()

        ttk.Label(frame, text="Symon's Internet Radio Player",
                  font=('Arial', 14, 'bold')).pack(pady=(0, 10))
        ttk.Label(frame, text="Created 2026 - Version 4.0.0",
                  font=('Arial', 11)).pack(pady=2)
        ttk.Label(frame, text="Simon Ward",
                  font=('Arial', 11)).pack(pady=2)
        ttk.Label(frame, text="").pack(pady=5)
        ttk.Label(frame, text=f"Window size: {win_width} x {win_height}",
                  font=('Arial', 10), foreground='gray').pack(pady=2)

        ttk.Button(frame, text="OK", command=dialog.destroy, width=10).pack(pady=(15, 0))

        dialog.bind('<Return>', lambda e: dialog.destroy())
        dialog.bind('<Escape>', lambda e: dialog.destroy())
        dialog.wait_window()
    
    # ═══════════════════════════════════════════════════════════
    # LOGGING
    # ═══════════════════════════════════════════════════════════
    
    def log(self, message: str, level: str = "INFO"):
        """
        Log a message to console, file, and UI widget.

        Args:
            message: Log message
            level: Log level (DEBUG, INFO, WARNING, ERROR)
        """
        from datetime import datetime

        timestamp = datetime.now().strftime(LOG_DATE_FORMAT)
        log_entry = f"[{timestamp}] [{level}] {message}\n"

        # Print to console
        print(log_entry.strip())

        # Write to daily log file
        try:
            # Check if we need a new daily log file
            today = datetime.now().strftime('%Y-%m-%d')
            expected_log = os.path.join(self.log_dir, f"radio_player_{today}.log")
            if hasattr(self, 'log_file') and self.log_file != expected_log:
                self.log_file = expected_log

            if hasattr(self, 'log_file'):
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    f.write(log_entry)
        except Exception as e:
            print(f"Error writing to log file: {e}")

        # Add to log widget if available
        if hasattr(self, 'log_text'):
            try:
                self.log_text.config(state='normal')
                self.log_text.insert('end', log_entry)
                self.log_text.see('end')
                self.log_text.config(state='disabled')
            except:
                pass  # Widget may not be ready yet
    
    # ═══════════════════════════════════════════════════════════
    # APPLICATION LIFECYCLE
    # ═══════════════════════════════════════════════════════════
    
    def run(self):
        """Start the application"""
        self.log("Application starting...", "INFO")
        self.root.mainloop()
    
    def shutdown(self):
        """Shutdown the application"""
        self.log("Application shutting down...", "INFO")
        
        # Stop recording if active
        if self.is_recording:
            self.stop_recording()
        
        # Stop playback if active
        if self.is_playing:
            self.stop_playback()
        
        # Stop scheduler
        self.scheduler.stop()
        
        # Stop alarm clock
        self.alarm_clock.stop()

        # Stop spectrum analyzer
        if hasattr(self, 'player_ui'):
            self.player_ui.stop_spectrum_analyzer()

        # Stop mood map animation
        if hasattr(self, 'mood_map_ui'):
            self.mood_map_ui.stop()

        # Stop and release VLC player
        try:
            if hasattr(self, 'player') and self.player:
                self.player.stop()
                self.player.release()
        except:
            pass

        self._stop_audio_keepalive()

        self.log("Application shutdown complete", "INFO")
