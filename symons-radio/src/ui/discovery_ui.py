"""
Symon's Internet Radio Player v4.0.0 - Station Discovery UI
Search and browse internet radio stations using Radio-Browser API
"""

import tkinter as tk
from tkinter import ttk, messagebox
import urllib.request
import urllib.parse
import json
import threading
from typing import Optional, Callable, Dict
from .ui_base import BaseUIComponent


class DiscoveryUI(BaseUIComponent):
    """Station Discovery tab - search and browse internet radio stations"""

    # Radio-Browser API endpoint
    API_URL = "https://de1.api.radio-browser.info/json/stations/search"

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_preview_station: Optional[Callable] = None
        self.on_add_station: Optional[Callable] = None
        self.on_stop_preview: Optional[Callable] = None

        # Search variables
        self.search_vars = {}

        # Store discovered station data
        self.discovered_stations: Dict[str, dict] = {}

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the station discovery UI"""
        # Main container with left and right panels
        main_container = ttk.Frame(self.parent)
        main_container.pack(fill='both', expand=True, padx=10, pady=10)

        # LEFT PANEL: Search & Filters
        left_panel = ttk.Frame(main_container, width=180)
        left_panel.pack(side='left', fill='y', expand=False, padx=(0, 10))
        left_panel.pack_propagate(False)

        self._build_search_section(left_panel)
        self._build_quick_browse_section(left_panel)

        # RIGHT PANEL: Results
        right_panel = ttk.Frame(main_container)
        right_panel.pack(side='left', fill='both', expand=True)

        self._build_results_section(right_panel)

    def _build_search_section(self, parent):
        """Build search and filter controls"""
        search_frame = ttk.LabelFrame(parent, text="Search", padding=8)
        search_frame.pack(fill='x', pady=(0, 10))

        # Search by name
        ttk.Label(search_frame, text="Name:", font=('Arial', 9)).pack(anchor='w', pady=(0, 2))
        self.search_vars['name'] = tk.StringVar()
        search_entry = ttk.Entry(search_frame, textvariable=self.search_vars['name'], width=18)
        search_entry.pack(fill='x', pady=(0, 8))
        search_entry.bind('<Return>', lambda e: self._search_stations())

        # Country filter
        ttk.Label(search_frame, text="Country:", font=('Arial', 9)).pack(anchor='w', pady=(0, 2))
        self.search_vars['country'] = tk.StringVar(value="All Countries")
        countries = ["All Countries", "United Kingdom", "United States", "Germany", "France",
                     "Spain", "Italy", "Netherlands", "Canada", "Australia", "Ireland",
                     "Sweden", "Norway", "Denmark", "Finland", "Belgium", "Switzerland",
                     "Austria", "Poland", "Brazil", "Mexico", "Japan", "South Korea"]
        ttk.Combobox(search_frame, textvariable=self.search_vars['country'],
                     values=countries, state='readonly', width=16).pack(fill='x', pady=(0, 8))

        # Genre filter
        ttk.Label(search_frame, text="Genre:", font=('Arial', 9)).pack(anchor='w', pady=(0, 2))
        self.search_vars['genre'] = tk.StringVar(value="All Genres")
        genres = ["All Genres", "Rock", "Pop", "Classical", "Jazz", "Electronic", "Dance",
                  "Hip Hop", "Country", "Blues", "Metal", "Alternative", "Indie", "Folk",
                  "R&B", "Reggae", "Soul", "Punk", "Ambient", "Chillout", "Lounge",
                  "New Age", "World", "Latin", "80s", "90s", "News", "Talk", "Sports"]
        ttk.Combobox(search_frame, textvariable=self.search_vars['genre'],
                     values=genres, state='readonly', width=16).pack(fill='x', pady=(0, 8))

        # Bitrate filter
        ttk.Label(search_frame, text="Bitrate:", font=('Arial', 9)).pack(anchor='w', pady=(0, 2))
        self.search_vars['bitrate'] = tk.StringVar(value="Any")
        bitrates = ["Any", "64 kbps", "96 kbps", "128 kbps", "192 kbps", "256 kbps", "320 kbps"]
        ttk.Combobox(search_frame, textvariable=self.search_vars['bitrate'],
                     values=bitrates, state='readonly', width=16).pack(fill='x', pady=(0, 8))

        # Search button
        ttk.Button(search_frame, text="Search",
                   command=self._search_stations, width=18).pack(fill='x', pady=(5, 0))

    def _build_quick_browse_section(self, parent):
        """Build quick browse buttons"""
        browse_frame = ttk.LabelFrame(parent, text="Quick Browse", padding=8)
        browse_frame.pack(fill='x', pady=(0, 10))

        quick_buttons = [
            ("Rock", "rock"),
            ("Pop", "pop"),
            ("Classical", "classical"),
            ("Jazz", "jazz"),
            ("Electronic", "electronic"),
            ("Ambient", "ambient"),
            ("Chillout", "chillout"),
            ("News", "news"),
        ]

        for label, genre in quick_buttons:
            btn = ttk.Button(browse_frame, text=label, width=18,
                             command=lambda g=genre: self._quick_browse(g))
            btn.pack(fill='x', pady=2)

    def _build_results_section(self, parent):
        """Build results treeview and action buttons"""
        # Results header
        header_frame = ttk.Frame(parent)
        header_frame.pack(fill='x', pady=(0, 5))

        self.results_label = ttk.Label(header_frame, text="Search for stations to begin",
                                       font=('Arial', 10, 'bold'))
        self.results_label.pack(side='left')

        # Results tree with scrollbars
        results_frame = ttk.Frame(parent)
        results_frame.pack(fill='both', expand=True)

        v_scroll = ttk.Scrollbar(results_frame, orient='vertical')
        v_scroll.pack(side='right', fill='y')

        h_scroll = ttk.Scrollbar(results_frame, orient='horizontal')
        h_scroll.pack(side='bottom', fill='x')

        # Results treeview
        columns = ('name', 'country', 'genre', 'bitrate', 'codec')
        self.results_tree = ttk.Treeview(results_frame, columns=columns,
                                         show='headings', height=15,
                                         yscrollcommand=v_scroll.set,
                                         xscrollcommand=h_scroll.set)

        v_scroll.config(command=self.results_tree.yview)
        h_scroll.config(command=self.results_tree.xview)

        # Column configuration
        self.results_tree.column('name', width=300, anchor='w')
        self.results_tree.column('country', width=120, anchor='w')
        self.results_tree.column('genre', width=120, anchor='w')
        self.results_tree.column('bitrate', width=80, anchor='center')
        self.results_tree.column('codec', width=80, anchor='center')

        # Headers
        self.results_tree.heading('name', text='Station Name', anchor='w')
        self.results_tree.heading('country', text='Country', anchor='w')
        self.results_tree.heading('genre', text='Genre', anchor='w')
        self.results_tree.heading('bitrate', text='Bitrate', anchor='center')
        self.results_tree.heading('codec', text='Codec', anchor='center')

        self.results_tree.pack(fill='both', expand=True)

        # Double-click to preview
        self.results_tree.bind('<Double-1>', lambda e: self._preview_station())

        # Action buttons
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill='x', pady=(10, 0))

        ttk.Button(action_frame, text="Preview",
                   command=self._preview_station, width=10).pack(side='left', padx=3)
        ttk.Button(action_frame, text="Stop",
                   command=self._stop_preview, width=8).pack(side='left', padx=3)
        ttk.Button(action_frame, text="Add to Stations",
                   command=self._add_station, width=12).pack(side='left', padx=3)
        ttk.Button(action_frame, text="Clear",
                   command=self._clear_results, width=8).pack(side='left', padx=3)

        # Limit control
        ttk.Label(action_frame, text="Limit:").pack(side='left', padx=(20, 5))
        self.search_vars['limit'] = tk.StringVar(value="100")
        ttk.Entry(action_frame, textvariable=self.search_vars['limit'], width=6).pack(side='left', padx=5)

        # Status bar
        self.status_label = ttk.Label(parent, text="Ready to search",
                                      foreground="gray", font=('Arial', 9))
        self.status_label.pack(anchor='w', pady=(5, 0))

    def _search_stations(self):
        """Search for stations using Radio-Browser API"""
        # Build query parameters
        params = {
            'hidebroken': 'true',
            'order': 'votes',
            'reverse': 'true'
        }

        # Name search
        name = self.search_vars['name'].get().strip()
        if name:
            params['name'] = name

        # Country filter
        country = self.search_vars['country'].get()
        if country != "All Countries":
            params['country'] = country

        # Genre filter
        genre = self.search_vars['genre'].get()
        if genre != "All Genres":
            params['tag'] = genre.lower()

        # Bitrate filter
        bitrate = self.search_vars['bitrate'].get()
        if bitrate != "Any":
            min_bitrate = int(bitrate.split()[0])
            params['bitrateMin'] = str(min_bitrate)

        # Limit
        try:
            limit = int(self.search_vars['limit'].get())
            limit = max(1, min(500, limit))
            params['limit'] = str(limit)
        except ValueError:
            params['limit'] = '100'

        # Update status
        self._set_status("Searching...", "orange")
        self.results_label.config(text="Searching stations...")

        # Run search in background thread
        thread = threading.Thread(target=self._do_search, args=(params,), daemon=True)
        thread.start()

    def _do_search(self, params: dict):
        """Perform the actual API search (runs in background thread)"""
        try:
            # Build URL
            query_string = urllib.parse.urlencode(params)
            url = f"{self.API_URL}?{query_string}"

            # Make request
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'SymonsInternetRadio/4.0.0')

            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode())

            # Update UI from main thread
            self.parent.after(0, lambda: self._populate_results(data))

        except Exception as e:
            self.parent.after(0, lambda: self._search_error(str(e)))

    def _populate_results(self, data: list):
        """Populate results tree with search data"""
        # Clear previous results
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.discovered_stations.clear()

        # Populate results
        count = 0
        for station in data:
            name = station.get('name', 'Unknown')
            country_name = station.get('country', 'Unknown')
            tags = station.get('tags', '')
            bitrate_val = station.get('bitrate', 0)
            codec = station.get('codec', 'Unknown')
            url_resolved = station.get('url_resolved', station.get('url', ''))

            # Skip if no URL
            if not url_resolved:
                continue

            # Format values
            bitrate_str = f"{bitrate_val} kbps" if bitrate_val > 0 else "Unknown"
            genre_str = tags.split(',')[0].strip() if tags else "Unknown"

            # Add to tree
            item_id = self.results_tree.insert('', 'end', values=(
                name, country_name, genre_str, bitrate_str, codec.upper()
            ))

            # Store full station data
            self.discovered_stations[item_id] = {
                'name': name,
                'url': url_resolved,
                'country': country_name,
                'genre': genre_str,
                'bitrate': bitrate_val,
                'codec': codec
            }

            count += 1

        # Update status
        self.results_label.config(text=f"Found {count} stations")

        if count > 0:
            self._set_status(f"Found {count} stations", "green")
        else:
            self._set_status("No stations found. Try different search terms.", "red")

        if self.logger:
            self.logger(f"Station Discovery: Found {count} stations", "INFO")

    def _search_error(self, error_msg: str):
        """Handle search error"""
        self._set_status(f"Error: {error_msg}", "red")
        self.results_label.config(text="Search failed")
        if self.logger:
            self.logger(f"Station Discovery error: {error_msg}", "ERROR")
        messagebox.showerror("Search Error",
                             f"Failed to search stations:\n{error_msg}\n\n"
                             "Please check your internet connection.")

    def _quick_browse(self, genre: str):
        """Quick browse by genre"""
        self.search_vars['genre'].set(genre.title())
        self.search_vars['name'].set("")
        self.search_vars['country'].set("All Countries")
        self.search_vars['bitrate'].set("Any")
        self._search_stations()

    def _preview_station(self):
        """Preview selected station"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a station to preview.")
            return

        item_id = selection[0]
        station_data = self.discovered_stations.get(item_id)

        if not station_data:
            messagebox.showerror("Error", "Station data not found.")
            return

        if self.on_preview_station:
            self.on_preview_station(station_data)
            self._set_status(f"Previewing: {station_data['name']}", "blue")

    def _stop_preview(self):
        """Stop preview playback"""
        if self.on_stop_preview:
            self.on_stop_preview()
            self._set_status("Preview stopped", "gray")

    def _add_station(self):
        """Add selected station to user's station list"""
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("No Selection", "Please select a station to add.")
            return

        item_id = selection[0]
        station_data = self.discovered_stations.get(item_id)

        if not station_data:
            messagebox.showerror("Error", "Station data not found.")
            return

        if self.on_add_station:
            success = self.on_add_station(station_data)
            if success:
                self._set_status(f"Added: {station_data['name']}", "green")
                messagebox.showinfo("Station Added",
                                    f"Successfully added:\n{station_data['name']}\n\n"
                                    "You can now find it in your Stations list.")

    def _clear_results(self):
        """Clear search results"""
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.discovered_stations.clear()
        self.results_label.config(text="Search for stations to begin")
        self._set_status("Results cleared", "gray")

    def _set_status(self, text: str, color: str):
        """Update status label"""
        self.status_label.config(text=text, foreground=color)

    def get_selected_station(self) -> Optional[dict]:
        """Get currently selected station data"""
        selection = self.results_tree.selection()
        if selection:
            return self.discovered_stations.get(selection[0])
        return None
