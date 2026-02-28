"""
Symon's Internet Radio Player v4.0.0 - Stations UI
Station management interface for viewing, adding, editing, and deleting stations
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
from typing import Optional, Callable, List
from .ui_base import BaseUIComponent


class StationsUI(BaseUIComponent):
    """Stations management tab interface"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_play_station: Optional[Callable] = None
        self.on_add_station: Optional[Callable] = None
        self.on_edit_station: Optional[Callable] = None
        self.on_delete_station: Optional[Callable] = None
        self.on_toggle_favorite: Optional[Callable] = None
        self.on_import_stations: Optional[Callable] = None
        self.on_export_stations: Optional[Callable] = None
        self.on_check_status: Optional[Callable] = None
        self.on_refresh: Optional[Callable] = None

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the stations management UI"""
        # Main container
        main_frame = ttk.Frame(self.parent)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)

        # Top: Search and filter bar
        self._build_filter_bar(main_frame)

        # Middle: Station list
        self._build_station_list(main_frame)

        # Bottom: Action buttons
        self._build_action_buttons(main_frame)

    def _build_filter_bar(self, parent):
        """Build search and filter controls"""
        filter_frame = ttk.Frame(parent)
        filter_frame.pack(fill='x', pady=(0, 10))

        # Search
        ttk.Label(filter_frame, text="Search:").pack(side='left', padx=(0, 5))
        self.search_var = tk.StringVar()
        self.search_var.trace('w', lambda *args: self._filter_stations())
        search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, width=25)
        search_entry.pack(side='left', padx=(0, 15))

        # Genre filter
        ttk.Label(filter_frame, text="Genre:").pack(side='left', padx=(0, 5))
        self.genre_var = tk.StringVar(value="All")
        self.genre_combo = ttk.Combobox(filter_frame, textvariable=self.genre_var,
                                        values=["All"], state='readonly', width=15)
        self.genre_combo.pack(side='left', padx=(0, 15))
        self.genre_combo.bind('<<ComboboxSelected>>', lambda e: self._filter_stations())

        # Favorites only
        self.favorites_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(filter_frame, text="Favorites only",
                        variable=self.favorites_var,
                        command=self._filter_stations).pack(side='left', padx=(0, 15))

        # Sort dropdown
        ttk.Label(filter_frame, text="Sort:").pack(side='left', padx=(0, 5))
        self.sort_var = tk.StringVar(value="Status")
        sort_combo = ttk.Combobox(filter_frame, textvariable=self.sort_var,
                                  values=["Status", "Name", "Genre", "Country", "Favorites", "Plays"],
                                  state='readonly', width=10)
        sort_combo.pack(side='left', padx=(0, 15))
        sort_combo.bind('<<ComboboxSelected>>', lambda e: self._on_sort_dropdown_changed())

        # Station count
        self.count_label = ttk.Label(filter_frame, text="0 stations")
        self.count_label.pack(side='right')

    def _build_station_list(self, parent):
        """Build station treeview"""
        list_frame = ttk.Frame(parent)
        list_frame.pack(fill='both', expand=True)

        # Scrollbars
        v_scroll = ttk.Scrollbar(list_frame, orient='vertical')
        v_scroll.pack(side='right', fill='y')

        h_scroll = ttk.Scrollbar(list_frame, orient='horizontal')
        h_scroll.pack(side='bottom', fill='x')

        # Treeview
        columns = ('name', 'genre', 'country', 'status', 'favorite', 'plays')
        self.station_tree = ttk.Treeview(list_frame, columns=columns,
                                         show='headings', height=18,
                                         yscrollcommand=v_scroll.set,
                                         xscrollcommand=h_scroll.set)

        v_scroll.config(command=self.station_tree.yview)
        h_scroll.config(command=self.station_tree.xview)

        # Column configuration
        self.station_tree.column('name', width=220, anchor='w')
        self.station_tree.column('genre', width=100, anchor='w')
        self.station_tree.column('country', width=100, anchor='w')
        self.station_tree.column('status', width=70, anchor='center')
        self.station_tree.column('favorite', width=50, anchor='center')
        self.station_tree.column('plays', width=50, anchor='center')

        # Headers
        self.station_tree.heading('name', text='Station Name', anchor='w',
                                  command=lambda: self._sort_by('name'))
        self.station_tree.heading('genre', text='Genre', anchor='w',
                                  command=lambda: self._sort_by('genre'))
        self.station_tree.heading('country', text='Country', anchor='w',
                                  command=lambda: self._sort_by('country'))
        self.station_tree.heading('status', text='Status', anchor='center',
                                  command=lambda: self._sort_by('status'))
        self.station_tree.heading('favorite', text='Fav', anchor='center',
                                  command=lambda: self._sort_by('favorite'))
        self.station_tree.heading('plays', text='Plays', anchor='center',
                                  command=lambda: self._sort_by('plays'))

        self.station_tree.pack(fill='both', expand=True)

        # Configure tags for status colors
        self.station_tree.tag_configure('online', foreground='green')
        self.station_tree.tag_configure('offline', foreground='red')
        self.station_tree.tag_configure('unknown', foreground='gray')

        # Double-click to play
        self.station_tree.bind('<Double-1>', lambda e: self._play_selected())
        # Right-click context menu
        self.station_tree.bind('<Button-3>', self._show_context_menu)

        # Store all stations for filtering
        self.all_stations = []
        self.sort_column = 'status'
        self.sort_reverse = True  # online first

    def _build_action_buttons(self, parent):
        """Build action buttons"""
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill='x', pady=(10, 0))

        # Left side buttons
        left_buttons = ttk.Frame(button_frame)
        left_buttons.pack(side='left')

        ttk.Button(left_buttons, text="Play",
                   command=self._play_selected, width=8).pack(side='left', padx=2)
        ttk.Button(left_buttons, text="Add",
                   command=self._add_station, width=8).pack(side='left', padx=2)
        ttk.Button(left_buttons, text="Edit",
                   command=self._edit_selected, width=8).pack(side='left', padx=2)
        ttk.Button(left_buttons, text="Delete",
                   command=self._delete_selected, width=8).pack(side='left', padx=2)
        ttk.Button(left_buttons, text="Fav",
                   command=self._toggle_favorite, width=6).pack(side='left', padx=2)
        self.check_status_btn = ttk.Button(left_buttons, text="Check Status",
                   command=self._check_status, width=10)
        self.check_status_btn.pack(side='left', padx=2)

        # Right side buttons
        right_buttons = ttk.Frame(button_frame)
        right_buttons.pack(side='right')

        ttk.Button(right_buttons, text="Import",
                   command=self._import_stations, width=10).pack(side='left', padx=3)
        ttk.Button(right_buttons, text="Export",
                   command=self._export_stations, width=10).pack(side='left', padx=3)
        ttk.Button(right_buttons, text="Refresh",
                   command=self._refresh, width=10).pack(side='left', padx=3)

        # Progress indicator (hidden by default)
        self.progress_frame = ttk.Frame(parent)
        self.progress_frame.pack(fill='x', pady=(5, 0))
        self.progress_frame.pack_forget()  # Hide initially

        self.progress_label = ttk.Label(self.progress_frame, text="Checking stations...")
        self.progress_label.pack(side='left', padx=(0, 10))

        self.progress_bar = ttk.Progressbar(self.progress_frame, mode='determinate', length=300)
        self.progress_bar.pack(side='left', fill='x', expand=True)

        self.progress_count = ttk.Label(self.progress_frame, text="0/0")
        self.progress_count.pack(side='left', padx=(10, 0))

    def _show_context_menu(self, event):
        """Show right-click context menu"""
        # Select item under cursor
        item = self.station_tree.identify_row(event.y)
        if item:
            self.station_tree.selection_set(item)

            menu = tk.Menu(self.parent, tearoff=0)
            menu.add_command(label="Play", command=self._play_selected)
            menu.add_command(label="Edit", command=self._edit_selected)
            menu.add_command(label="Toggle Favorite", command=self._toggle_favorite)
            menu.add_separator()
            menu.add_command(label="Delete", command=self._delete_selected)

            menu.tk_popup(event.x_root, event.y_root)

    def _sort_by(self, column):
        """Sort stations by column"""
        if self.sort_column == column:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_column = column
            self.sort_reverse = False

        self._filter_stations()

    def _on_sort_dropdown_changed(self):
        """Handle sort dropdown selection"""
        sort_map = {
            'Status': ('status', True),
            'Name': ('name', False),
            'Genre': ('genre', False),
            'Country': ('country', False),
            'Favorites': ('favorite', True),
            'Plays': ('plays', True),
        }
        choice = self.sort_var.get()
        if choice in sort_map:
            self.sort_column, self.sort_reverse = sort_map[choice]
            self._filter_stations()

    def sort_by_status(self):
        """Sort stations by status (online first)"""
        self.sort_column = 'status'
        self.sort_reverse = True
        self.sort_var.set("Status")
        self._filter_stations()

    def _filter_stations(self):
        """Filter and display stations based on current filters"""
        # Clear tree
        for item in self.station_tree.get_children():
            self.station_tree.delete(item)

        search_text = self.search_var.get().lower()
        genre_filter = self.genre_var.get()
        favorites_only = self.favorites_var.get()

        filtered = []
        for station in self.all_stations:
            # Search filter
            if search_text:
                if not (search_text in station['name'].lower() or
                        search_text in station.get('genre', '').lower() or
                        search_text in station.get('country', '').lower()):
                    continue

            # Genre filter
            if genre_filter != "All":
                if station.get('genre', '') != genre_filter:
                    continue

            # Favorites filter
            if favorites_only:
                if not station.get('favorite', False):
                    continue

            filtered.append(station)

        # Sort
        def sort_key(s):
            val = s.get(self.sort_column, '')
            if self.sort_column == 'status':
                status = s.get('status', '').lower()
                if status in ['online', 'ok']:
                    return 2
                elif status in ['offline', 'error', 'failed']:
                    return 1
                return 0  # unknown/unchecked
            elif self.sort_column == 'favorite':
                return (1 if s.get('favorite', False) else 0)
            elif self.sort_column == 'plays':
                return s.get('play_count', 0)
            return str(val).lower()

        filtered.sort(key=sort_key, reverse=self.sort_reverse)

        # Populate tree
        for station in filtered:
            fav_icon = "★" if station.get('favorite', False) else ""
            status = station.get('status', '')
            # Format status display and determine tag
            if status.lower() in ['online', 'ok']:
                status_display = "✓ Online"
                status_tag = 'online'
            elif status.lower() in ['offline', 'error', 'failed']:
                status_display = "✗ Offline"
                status_tag = 'offline'
            else:
                status_display = "—"
                status_tag = 'unknown'

            self.station_tree.insert('', 'end', iid=station['name'], values=(
                station['name'],
                station.get('genre', ''),
                station.get('country', ''),
                status_display,
                fav_icon,
                station.get('play_count', 0)
            ), tags=(status_tag,))

        self.count_label.config(text=f"{len(filtered)} stations")

    def update_stations(self, stations: List[dict]):
        """Update the station list"""
        self.all_stations = stations

        # Update genre filter options
        genres = set()
        for station in stations:
            if station.get('genre'):
                genres.add(station['genre'])
        genre_list = ["All"] + sorted(genres)
        self.genre_combo['values'] = genre_list

        self._filter_stations()

    def _get_selected_station(self) -> Optional[str]:
        """Get selected station name"""
        selection = self.station_tree.selection()
        if selection:
            return selection[0]
        return None

    def _play_selected(self):
        """Play selected station"""
        station_name = self._get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station to play.")
            return
        if self.on_play_station:
            self.on_play_station(station_name)

    def _add_station(self):
        """Show add station dialog"""
        dialog = StationDialog(self.parent, "Add Station")
        if dialog.result:
            if self.on_add_station:
                self.on_add_station(dialog.result)

    def _edit_selected(self):
        """Edit selected station"""
        station_name = self._get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station to edit.")
            return

        # Find station data
        station_data = None
        for s in self.all_stations:
            if s['name'] == station_name:
                station_data = s
                break

        if station_data:
            dialog = StationDialog(self.parent, "Edit Station", station_data)
            if dialog.result:
                if self.on_edit_station:
                    self.on_edit_station(station_name, dialog.result)

    def _delete_selected(self):
        """Delete selected station"""
        station_name = self._get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station to delete.")
            return

        if messagebox.askyesno("Delete Station", f"Delete '{station_name}'?"):
            if self.on_delete_station:
                self.on_delete_station(station_name)

    def _toggle_favorite(self):
        """Toggle favorite status of selected station"""
        station_name = self._get_selected_station()
        if not station_name:
            messagebox.showwarning("No Selection", "Please select a station.")
            return
        if self.on_toggle_favorite:
            self.on_toggle_favorite(station_name)

    def _check_status(self):
        """Check status of selected station or all stations"""
        station_name = self._get_selected_station()
        if self.on_check_status:
            self.on_check_status(station_name)  # None means check all

    def update_station_status(self, station_name: str, status: str):
        """Update the status display for a specific station"""
        try:
            if self.station_tree.exists(station_name):
                # Get current values
                values = list(self.station_tree.item(station_name, 'values'))
                # Format status display and determine tag
                if status.lower() in ['online', 'ok']:
                    status_display = "✓ Online"
                    status_tag = 'online'
                elif status.lower() in ['offline', 'error', 'failed']:
                    status_display = "✗ Offline"
                    status_tag = 'offline'
                else:
                    status_display = status
                    status_tag = 'unknown'
                # Update status column (index 3) and tag
                values[3] = status_display
                self.station_tree.item(station_name, values=values, tags=(status_tag,))
        except Exception:
            pass

    def _import_stations(self):
        """Import stations from file"""
        filepath = filedialog.askopenfilename(
            title="Import Stations",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filepath:
            if self.on_import_stations:
                self.on_import_stations(filepath)

    def _export_stations(self):
        """Export stations to file"""
        filepath = filedialog.asksaveasfilename(
            title="Export Stations",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if filepath:
            if self.on_export_stations:
                self.on_export_stations(filepath)

    def _refresh(self):
        """Refresh station list"""
        if self.on_refresh:
            self.on_refresh()

    def show_progress(self, total: int):
        """Show progress indicator for status checking"""
        self.progress_frame.pack(fill='x', pady=(5, 0))
        self.progress_bar['maximum'] = total
        self.progress_bar['value'] = 0
        self.progress_count.config(text=f"0/{total}")
        self.progress_label.config(text="Checking stations...")
        self.check_status_btn.config(state='disabled')
        self.parent.update_idletasks()

    def update_progress(self, current: int, total: int, station_name: str = ""):
        """Update progress indicator"""
        self.progress_bar['value'] = current
        self.progress_count.config(text=f"{current}/{total}")
        if station_name:
            self.progress_label.config(text=f"Checking: {station_name[:30]}...")
        self.parent.update_idletasks()

    def hide_progress(self):
        """Hide progress indicator"""
        self.progress_frame.pack_forget()
        self.check_status_btn.config(state='normal')
        self.parent.update_idletasks()


class StationDialog(tk.Toplevel):
    """Dialog for adding/editing a station"""

    def __init__(self, parent, title: str, station_data: dict = None):
        super().__init__(parent)
        self.title(title)
        self.result = None

        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.geometry("400x300")

        self._build_ui(station_data)

        self.wait_window(self)

    def _build_ui(self, station_data: dict = None):
        """Build dialog UI"""
        frame = ttk.Frame(self, padding=20)
        frame.pack(fill='both', expand=True)

        # Form container with fixed height for place() layout
        form_container = ttk.Frame(frame, height=200)
        form_container.pack(fill='x')
        form_container.pack_propagate(False)

        # Row positions (relative y)
        row_height = 0.16  # Each row takes ~16% of container height

        # Name (Row 0)
        ttk.Label(form_container, text="Station Name:").place(relx=0.02, rely=0.02, anchor='nw')
        self.name_var = tk.StringVar(value=station_data.get('name', '') if station_data else '')
        self.name_entry = ttk.Entry(form_container, textvariable=self.name_var, width=35)
        self.name_entry.place(relx=0.30, rely=0.02, relwidth=0.68, anchor='nw')

        # URL (Row 1)
        ttk.Label(form_container, text="Stream URL:").place(relx=0.02, rely=0.02 + row_height, anchor='nw')
        self.url_var = tk.StringVar(value=station_data.get('url', '') if station_data else '')
        self.url_entry = ttk.Entry(form_container, textvariable=self.url_var, width=35)
        self.url_entry.place(relx=0.30, rely=0.02 + row_height, relwidth=0.68, anchor='nw')

        # Genre (Row 2)
        ttk.Label(form_container, text="Genre:").place(relx=0.02, rely=0.02 + row_height*2, anchor='nw')
        self.genre_var = tk.StringVar(value=station_data.get('genre', '') if station_data else '')
        self.genre_entry = ttk.Entry(form_container, textvariable=self.genre_var, width=35)
        self.genre_entry.place(relx=0.30, rely=0.02 + row_height*2, relwidth=0.68, anchor='nw')

        # Country (Row 3)
        ttk.Label(form_container, text="Country:").place(relx=0.02, rely=0.02 + row_height*3, anchor='nw')
        self.country_var = tk.StringVar(value=station_data.get('country', '') if station_data else '')
        self.country_entry = ttk.Entry(form_container, textvariable=self.country_var, width=35)
        self.country_entry.place(relx=0.30, rely=0.02 + row_height*3, relwidth=0.68, anchor='nw')

        # Favorite (Row 4)
        self.favorite_var = tk.BooleanVar(value=station_data.get('favorite', False) if station_data else False)
        ttk.Checkbutton(form_container, text="Favorite", variable=self.favorite_var).place(
            relx=0.30, rely=0.02 + row_height*4, anchor='nw')

        # Buttons (Row 5)
        btn_frame = ttk.Frame(form_container)
        btn_frame.place(relx=0.5, rely=0.02 + row_height*5, anchor='n')

        ttk.Button(btn_frame, text="Save", command=self._save, width=12).pack(side='left', padx=5)
        ttk.Button(btn_frame, text="Cancel", command=self.destroy, width=12).pack(side='left', padx=5)

        # Focus on name entry
        self.name_entry.focus_set()

    def _save(self):
        """Save station data"""
        name = self.name_var.get().strip()
        url = self.url_var.get().strip()

        if not name:
            messagebox.showerror("Error", "Station name is required.")
            return
        if not url:
            messagebox.showerror("Error", "Stream URL is required.")
            return

        self.result = {
            'name': name,
            'url': url,
            'genre': self.genre_var.get().strip(),
            'country': self.country_var.get().strip(),
            'favorite': self.favorite_var.get()
        }

        self.destroy()
