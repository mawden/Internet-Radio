"""
Symon's Internet Radio Player v4.0.0 - Analyse UI
Gap analysis interface for track splitting optimization
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
from typing import Optional, Callable
from .ui_base import BaseUIComponent


class AnalyseUI(BaseUIComponent):
    """Gap analysis interface for optimizing track splitting"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_browse = None
        self.on_run_analysis = None
        self.on_station_select = None
        self.on_view_plots = None
        self.on_apply_threshold = None
        self.on_export = None

        # State
        self.analysis_results = None

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the analyse UI"""
        # Title
        title_label = ttk.Label(self.parent, text="Gap Analysis - Track Splitting Optimization",
                               font=('Arial', 12, 'bold'))
        title_label.pack(pady=10)

        # Analysis controls frame
        controls_frame = ttk.LabelFrame(self.parent, text="Analysis Controls", padding=10)
        controls_frame.pack(fill='x', padx=10, pady=5)

        # Directory selection
        dir_frame = ttk.Frame(controls_frame)
        dir_frame.pack(fill='x', pady=5)

        ttk.Label(dir_frame, text="Recordings Directory:").pack(side='left', padx=5)
        self.dir_var = tk.StringVar(value="Recordings")
        self.dir_entry = ttk.Entry(dir_frame, textvariable=self.dir_var, width=50, state='readonly')
        self.dir_entry.pack(side='left', padx=5, fill='x', expand=True)
        ttk.Button(dir_frame, text="Browse", command=self._on_browse, width=10).pack(side='left', padx=5)

        # Analysis button and options
        action_frame = ttk.Frame(controls_frame)
        action_frame.pack(fill='x', pady=5)

        ttk.Button(action_frame, text="Run Gap Analysis", command=self._on_run_analysis,
                  width=20).pack(side='left', padx=5)

        self.conservative_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(action_frame, text="Use conservative recommendations (higher thresholds)",
                       variable=self.conservative_var).pack(side='left', padx=20)

        # Progress
        progress_frame = ttk.Frame(controls_frame)
        progress_frame.pack(fill='x', pady=5)

        self.progress = ttk.Progressbar(progress_frame, mode='indeterminate')
        self.progress.pack(fill='x', pady=2)

        self.status_label = ttk.Label(progress_frame, text="Ready to analyze", foreground="gray")
        self.status_label.pack()

        # Results frame
        results_frame = ttk.LabelFrame(self.parent, text="Analysis Results", padding=10)
        results_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # Create paned window for results
        paned = ttk.PanedWindow(results_frame, orient='horizontal')
        paned.pack(fill='both', expand=True)

        # Left side: Station list
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=1)

        ttk.Label(left_frame, text="Stations Found:", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Station listbox
        station_list_frame = ttk.Frame(left_frame)
        station_list_frame.pack(fill='both', expand=True)

        station_scrollbar = ttk.Scrollbar(station_list_frame)
        station_scrollbar.pack(side='right', fill='y')

        self.stations_listbox = tk.Listbox(station_list_frame, yscrollcommand=station_scrollbar.set, height=8)
        self.stations_listbox.pack(side='left', fill='both', expand=True)
        station_scrollbar.config(command=self.stations_listbox.yview)
        self.stations_listbox.bind('<<ListboxSelect>>', self._on_station_select)

        # Right side: Detailed results
        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=2)

        ttk.Label(right_frame, text="Station Details:", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Results text area
        results_text_frame = ttk.Frame(right_frame)
        results_text_frame.pack(fill='both', expand=True, pady=(0, 5))

        self.results_text = scrolledtext.ScrolledText(results_text_frame,
                                                      wrap='word',
                                                      font=('Courier', 9),
                                                      height=20)
        self.results_text.pack(fill='both', expand=True)

        # Action buttons
        actions_frame = ttk.Frame(right_frame)
        actions_frame.pack(fill='x', pady=10, side='bottom')

        ttk.Button(actions_frame, text="View Plots",
                  command=self._on_view_plots, width=18).pack(side='left', padx=5)
        ttk.Button(actions_frame, text="Apply to Track Splitter",
                  command=self._on_apply_threshold, width=22).pack(side='left', padx=5)
        ttk.Button(actions_frame, text="Export Results",
                  command=self._on_export, width=18).pack(side='left', padx=5)

    # Event handlers
    def _on_browse(self):
        if self.on_browse:
            self.on_browse()

    def _on_run_analysis(self):
        if self.on_run_analysis:
            self.on_run_analysis()

    def _on_station_select(self, event=None):
        if self.on_station_select:
            selection = self.stations_listbox.curselection()
            if selection:
                display_text = self.stations_listbox.get(selection[0])
                station_name = display_text.split(' (')[0]
                self.on_station_select(station_name)

    def _on_view_plots(self):
        if self.on_view_plots:
            self.on_view_plots()

    def _on_apply_threshold(self):
        if self.on_apply_threshold:
            self.on_apply_threshold()

    def _on_export(self):
        if self.on_export:
            self.on_export()

    # Public methods
    def get_directory(self) -> str:
        """Get selected directory"""
        return self.dir_var.get()

    def set_directory(self, path: str):
        """Set directory path"""
        self.dir_var.set(path)

    def get_conservative(self) -> bool:
        """Get conservative checkbox state"""
        return self.conservative_var.get()

    def set_status(self, text: str, color: str = "gray"):
        """Update status label"""
        self.status_label.config(text=text, foreground=color)

    def start_progress(self):
        """Start progress bar animation"""
        self.progress.start()

    def stop_progress(self):
        """Stop progress bar animation"""
        self.progress.stop()

    def populate_stations(self, stations: list):
        """Populate station listbox"""
        self.stations_listbox.delete(0, tk.END)
        for station in stations:
            self.stations_listbox.insert(tk.END, station)

    def set_results_text(self, text: str):
        """Set results text content"""
        self.results_text.delete('1.0', tk.END)
        self.results_text.insert('1.0', text)

    def get_selected_station(self) -> Optional[str]:
        """Get currently selected station name"""
        selection = self.stations_listbox.curselection()
        if selection:
            display_text = self.stations_listbox.get(selection[0])
            return display_text.split(' (')[0]
        return None
