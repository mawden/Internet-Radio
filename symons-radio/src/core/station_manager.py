"""
Symon's Internet Radio Player v4.0.0 - Station Manager
Manages radio station collection with CRUD operations
"""

import json
import os
from typing import Dict, List, Optional, Callable
from .models import Station, StationFilter
from .default_stations import DEFAULT_STATIONS, auto_detect_genre


class StationManager:
    """
    Manages the collection of radio stations.
    Handles loading, saving, adding, removing, and updating stations.
    """
    
    def __init__(self, stations_file: str = "radio_stations.json", logger: Optional[Callable] = None):
        """
        Initialize station manager.
        
        Args:
            stations_file: Path to JSON file for storing stations
            logger: Optional logging function
        """
        self.stations_file = stations_file
        self.logger = logger
        self._stations: Dict[str, Station] = {}
        self._load_stations()
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def _load_stations(self):
        """Load stations from file or use defaults"""
        if os.path.exists(self.stations_file):
            try:
                with open(self.stations_file, 'r', encoding='utf-8') as f:
                    loaded_data = json.load(f)
                    
                    if not loaded_data:
                        self._log("Stations file empty, using defaults", "INFO")
                        self._load_default_stations()
                        return
                    
                    # Load stations from file
                    for name, data in loaded_data.items():
                        try:
                            station = Station.from_dict(name, data)
                            self._stations[name] = station
                        except Exception as e:
                            self._log(f"Error loading station {name}: {e}", "ERROR")
                    
                    self._log(f"Loaded {len(self._stations)} stations from file", "INFO")
                    
            except json.JSONDecodeError as e:
                self._log(f"Error parsing stations file: {e}, using defaults", "ERROR")
                self._load_default_stations()
            except Exception as e:
                self._log(f"Error loading stations: {e}, using defaults", "ERROR")
                self._load_default_stations()
        else:
            self._log("No stations file found, using defaults", "INFO")
            self._load_default_stations()
    
    def _load_default_stations(self):
        """Load default stations"""
        self._stations.clear()
        for name, data in DEFAULT_STATIONS.items():
            station = Station.from_dict(name, data)
            station.custom = False  # Mark as built-in
            self._stations[name] = station
        
        self._log(f"Loaded {len(self._stations)} default stations", "INFO")
    
    def save_stations(self) -> bool:
        """
        Save stations to file.
        
        Returns:
            True if saved successfully
        """
        try:
            data = {}
            for name, station in self._stations.items():
                data[name] = station.to_dict()
            
            with open(self.stations_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            self._log(f"Saved {len(self._stations)} stations to file", "INFO")
            return True
            
        except Exception as e:
            self._log(f"Error saving stations: {e}", "ERROR")
            return False
    
    def add_station(self, name: str, url: str, genre: str = "", **kwargs) -> bool:
        """
        Add a new station.
        
        Args:
            name: Station name
            url: Stream URL
            genre: Genre (auto-detected if not provided)
            **kwargs: Additional station properties
            
        Returns:
            True if added successfully
        """
        if name in self._stations:
            self._log(f"Station '{name}' already exists", "WARNING")
            return False
        
        # Auto-detect genre if not provided
        if not genre:
            genre = auto_detect_genre(name)
        
        station = Station(
            name=name,
            url=url,
            genre=genre,
            custom=True,
            **kwargs
        )
        
        self._stations[name] = station
        self.save_stations()
        self._log(f"Added station: {name}", "INFO")
        return True
    
    def remove_station(self, name: str) -> bool:
        """
        Remove a station.
        
        Args:
            name: Station name
            
        Returns:
            True if removed successfully
        """
        if name not in self._stations:
            self._log(f"Station '{name}' not found", "WARNING")
            return False
        
        del self._stations[name]
        self.save_stations()
        self._log(f"Removed station: {name}", "INFO")
        return True
    
    def update_station(self, name: str, **kwargs) -> bool:
        """
        Update station properties.
        
        Args:
            name: Station name
            **kwargs: Properties to update
            
        Returns:
            True if updated successfully
        """
        if name not in self._stations:
            self._log(f"Station '{name}' not found", "WARNING")
            return False
        
        station = self._stations[name]
        
        # Update allowed properties
        for key, value in kwargs.items():
            if hasattr(station, key):
                setattr(station, key, value)
        
        self.save_stations()
        self._log(f"Updated station: {name}", "INFO")
        return True
    
    def get_station(self, name: str) -> Optional[Station]:
        """
        Get a station by name.
        
        Args:
            name: Station name
            
        Returns:
            Station object or None if not found
        """
        return self._stations.get(name)
    
    def get_all_stations(self, sorted_by: str = "name") -> List[Station]:
        """
        Get all stations.
        
        Args:
            sorted_by: Sort key ('name', 'genre', 'favorite', 'play_count')
            
        Returns:
            List of all stations
        """
        stations = list(self._stations.values())
        
        if sorted_by == "name":
            stations.sort(key=lambda s: s.name.lower())
        elif sorted_by == "genre":
            stations.sort(key=lambda s: (s.genre.lower(), s.name.lower()))
        elif sorted_by == "favorite":
            stations.sort(key=lambda s: (not s.favorite, s.name.lower()))
        elif sorted_by == "play_count":
            stations.sort(key=lambda s: s.play_count, reverse=True)
        
        return stations
    
    def get_filtered_stations(self, filter_criteria: StationFilter) -> List[Station]:
        """
        Get stations matching filter criteria.
        
        Args:
            filter_criteria: Filter to apply
            
        Returns:
            List of matching stations
        """
        return [s for s in self.get_all_stations() if filter_criteria.matches(s)]
    
    def get_station_names(self) -> List[str]:
        """
        Get list of all station names.
        
        Returns:
            Sorted list of station names
        """
        return sorted(self._stations.keys())
    
    def get_genres(self) -> List[str]:
        """
        Get list of all unique genres in use.
        
        Returns:
            Sorted list of genres
        """
        genres = set(s.genre for s in self._stations.values() if s.genre)
        return sorted(genres)
    
    def toggle_favorite(self, name: str) -> bool:
        """
        Toggle favorite status of a station.
        
        Args:
            name: Station name
            
        Returns:
            New favorite status
        """
        if name not in self._stations:
            return False
        
        station = self._stations[name]
        station.favorite = not station.favorite
        self.save_stations()
        return station.favorite
    
    def update_station_status(self, name: str, status: str):
        """
        Update station online/offline status.
        
        Args:
            name: Station name
            status: Status string
        """
        if name in self._stations:
            self._stations[name].status = status
            # Don't save to file for status updates (too frequent)
    
    def record_play(self, name: str):
        """
        Record that a station was played.
        
        Args:
            name: Station name
        """
        if name in self._stations:
            self._stations[name].increment_play_count()
            self.save_stations()
    
    def get_favorites(self) -> List[Station]:
        """
        Get all favorite stations.
        
        Returns:
            List of favorite stations
        """
        return [s for s in self.get_all_stations() if s.favorite]
    
    def import_stations(self, filepath: str) -> int:
        """
        Import stations from a JSON file.
        
        Args:
            filepath: Path to JSON file
            
        Returns:
            Number of stations imported
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            imported = 0
            for name, station_data in data.items():
                if name not in self._stations:
                    station = Station.from_dict(name, station_data)
                    station.custom = True
                    self._stations[name] = station
                    imported += 1
            
            if imported > 0:
                self.save_stations()
                self._log(f"Imported {imported} stations", "INFO")
            
            return imported
            
        except Exception as e:
            self._log(f"Error importing stations: {e}", "ERROR")
            return 0
    
    def export_stations(self, filepath: str, custom_only: bool = False) -> bool:
        """
        Export stations to a JSON file.
        
        Args:
            filepath: Path to save JSON file
            custom_only: If True, export only custom stations
            
        Returns:
            True if exported successfully
        """
        try:
            stations_to_export = {}
            
            for name, station in self._stations.items():
                if not custom_only or station.custom:
                    stations_to_export[name] = station.to_dict()
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(stations_to_export, f, indent=2)
            
            self._log(f"Exported {len(stations_to_export)} stations", "INFO")
            return True
            
        except Exception as e:
            self._log(f"Error exporting stations: {e}", "ERROR")
            return False
    
    def __len__(self) -> int:
        """Get number of stations"""
        return len(self._stations)
    
    def __contains__(self, name: str) -> bool:
        """Check if station exists"""
        return name in self._stations
