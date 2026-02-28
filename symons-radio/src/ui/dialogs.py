"""
Symon's Internet Radio Player v4.0.0 - About & Help
About dialog and help system
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
from ..core.constants import APP_NAME, APP_VERSION, APP_TITLE


class AboutDialog:
    """About dialog showing application information"""
    
    def __init__(self, parent: tk.Widget):
        """
        Initialize about dialog.
        
        Args:
            parent: Parent widget
        """
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(f"About {APP_NAME}")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        self.dialog.resizable(False, False)
        
        # Size and position
        self.dialog.geometry("500x400")
        self._center_dialog(parent)
        
        # Content frame
        content = ttk.Frame(self.dialog, padding=20)
        content.pack(fill='both', expand=True)
        
        # App name
        ttk.Label(
            content,
            text=APP_NAME,
            font=('Arial', 16, 'bold')
        ).pack(pady=(0, 5))
        
        # Version
        ttk.Label(
            content,
            text=f"Version {APP_VERSION}",
            font=('Arial', 10)
        ).pack(pady=(0, 10))
        
        # Description
        desc_text = """
A modern, feature-rich internet radio player with
recording, scheduling, and library management.

Features:
• Stream internet radio stations
• Record streams with FFmpeg
• Schedule recordings and playback
• Alarm clock with gradual wake-up
• Automatic track splitting
• Library management with ID3 tags
• Station favorites
• Metadata display
        """
        
        ttk.Label(
            content,
            text=desc_text.strip(),
            font=('Arial', 9),
            justify='center'
        ).pack(pady=(0, 10))
        
        # Technical info
        tech_frame = ttk.LabelFrame(content, text="Technical Information", padding=10)
        tech_frame.pack(fill='x', pady=(10, 10))
        
        tech_info = [
            ("Python Version:", self._get_python_version()),
            ("Tkinter Version:", self._get_tkinter_version()),
            ("VLC Available:", self._check_vlc()),
            ("FFmpeg Available:", self._check_ffmpeg()),
        ]
        
        for label, value in tech_info:
            row = ttk.Frame(tech_frame)
            row.pack(fill='x', pady=2)
            ttk.Label(row, text=label, font=('Arial', 9, 'bold')).pack(side='left')
            ttk.Label(row, text=value, font=('Arial', 9)).pack(side='left', padx=(5, 0))
        
        # Credits
        ttk.Label(
            content,
            text="Created by Simon • 2024-2026",
            font=('Arial', 8),
            foreground='gray'
        ).pack(pady=(10, 0))
        
        # Close button
        ttk.Button(
            content,
            text="Close",
            command=self.dialog.destroy,
            width=15
        ).pack(pady=(15, 0))
    
    def _center_dialog(self, parent):
        """Center dialog on parent"""
        self.dialog.update_idletasks()
        width = self.dialog.winfo_width()
        height = self.dialog.winfo_height()
        parent_x = parent.winfo_rootx()
        parent_y = parent.winfo_rooty()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        x = parent_x + (parent_width - width) // 2
        y = parent_y + (parent_height - height) // 2
        self.dialog.geometry(f"+{x}+{y}")
    
    def _get_python_version(self) -> str:
        """Get Python version"""
        import sys
        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    
    def _get_tkinter_version(self) -> str:
        """Get Tkinter version"""
        return tk.TkVersion
    
    def _check_vlc(self) -> str:
        """Check VLC availability"""
        try:
            import vlc
            return "✓ Installed"
        except ImportError:
            return "✗ Not found"
    
    def _check_ffmpeg(self) -> str:
        """Check FFmpeg availability"""
        import subprocess
        try:
            result = subprocess.run(['ffmpeg', '-version'], 
                                  capture_output=True, 
                                  timeout=2)
            return "✓ Installed" if result.returncode == 0 else "✗ Not found"
        except:
            return "✗ Not found"


class HelpDialog:
    """Help dialog with user guide"""
    
    def __init__(self, parent: tk.Widget):
        """
        Initialize help dialog.
        
        Args:
            parent: Parent widget
        """
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(f"{APP_NAME} - Help")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Size and position
        self.dialog.geometry("700x600")
        self._center_dialog(parent)
        
        # Notebook for different help sections
        notebook = ttk.Notebook(self.dialog)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Quick Start tab
        self._create_quick_start_tab(notebook)
        
        # Features tab
        self._create_features_tab(notebook)
        
        # Keyboard Shortcuts tab
        self._create_shortcuts_tab(notebook)
        
        # Troubleshooting tab
        self._create_troubleshooting_tab(notebook)
        
        # Close button
        btn_frame = ttk.Frame(self.dialog)
        btn_frame.pack(fill='x', padx=10, pady=(0, 10))
        ttk.Button(btn_frame, text="Close", command=self.dialog.destroy, width=15).pack(side='right')
    
    def _center_dialog(self, parent):
        """Center dialog on parent"""
        self.dialog.update_idletasks()
        width = self.dialog.winfo_width()
        height = self.dialog.winfo_height()
        parent_x = parent.winfo_rootx()
        parent_y = parent.winfo_rooty()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        x = parent_x + (parent_width - width) // 2
        y = parent_y + (parent_height - height) // 2
        self.dialog.geometry(f"+{x}+{y}")
    
    def _create_quick_start_tab(self, notebook):
        """Create quick start guide tab"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Quick Start")
        
        text = scrolledtext.ScrolledText(frame, wrap='word', font=('Arial', 10))
        text.pack(fill='both', expand=True, padx=10, pady=10)
        
        content = """
QUICK START GUIDE

1. Playing a Station:
   • Select a station from the dropdown
   • Click the Play button
   • Adjust volume as needed
   • Click Stop when finished

2. Recording:
   • Start playing a station
   • Click the Record button
   • Recording will save to the Recordings folder
   • Click Stop Recording when done

3. Scheduling:
   • Go to the Schedule tab
   • Click Add Schedule
   • Set time, station, and duration
   • Schedule will execute automatically

4. Library:
   • Go to the Library tab
   • View all your recordings
   • Click Play to listen
   • Click Delete to remove

5. Favorites:
   • Go to the Stations tab
   • Select a station
   • Click Toggle Favorite
   • Access favorites from the Player tab

That's it! You're ready to enjoy internet radio.
        """
        
        text.insert('1.0', content.strip())
        text.config(state='disabled')
    
    def _create_features_tab(self, notebook):
        """Create features tab"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Features")
        
        text = scrolledtext.ScrolledText(frame, wrap='word', font=('Arial', 10))
        text.pack(fill='both', expand=True, padx=10, pady=10)
        
        content = """
FEATURES OVERVIEW

PLAYBACK:
• Stream high-quality internet radio
• Support for multiple audio formats
• Volume control
• Metadata display (artist, track, album)
• Album artwork (when available)

RECORDING:
• Record streams with FFmpeg
• High-quality MP3 encoding (128kbps)
• Automatic track logging
• ID3 tag writing
• Automatic reconnection on dropout

SCHEDULING:
• Schedule playback or recording
• Daily or specific days
• Duration control
• Play-only, Record-only, or Both
• Alarm clock mode with gradual wake-up

LIBRARY:
• Automatic recording organization
• ID3 tag display
• Sort by various criteria
• Play recordings
• Delete recordings

STATION MANAGEMENT:
• Built-in station presets
• Add custom stations
• Favorite stations
• Genre organization
• Station status checking

ADVANCED:
• Background metadata monitoring
• Automatic stream reconnection
• Track splitting
• Comprehensive logging
• Error handling
        """
        
        text.insert('1.0', content.strip())
        text.config(state='disabled')
    
    def _create_shortcuts_tab(self, notebook):
        """Create keyboard shortcuts tab"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Shortcuts")
        
        text = scrolledtext.ScrolledText(frame, wrap='word', font=('Courier', 10))
        text.pack(fill='both', expand=True, padx=10, pady=10)
        
        content = """
KEYBOARD SHORTCUTS

Space                Play/Pause
Ctrl+S               Stop playback
Ctrl+R               Toggle recording
Ctrl+O               Open recordings folder
Ctrl+Q               Quit application
F5                   Refresh current view
Delete               Delete selected item
Ctrl+, (comma)       Open settings
F1                   Show this help

NAVIGATION:
Tab                  Move to next control
Shift+Tab            Move to previous control
Ctrl+Tab             Switch to next tab
Ctrl+Shift+Tab       Switch to previous tab
        """
        
        text.insert('1.0', content.strip())
        text.config(state='disabled')
    
    def _create_troubleshooting_tab(self, notebook):
        """Create troubleshooting tab"""
        frame = ttk.Frame(notebook)
        notebook.add(frame, text="Troubleshooting")
        
        text = scrolledtext.ScrolledText(frame, wrap='word', font=('Arial', 10))
        text.pack(fill='both', expand=True, padx=10, pady=10)
        
        content = """
TROUBLESHOOTING

STATION WON'T PLAY:
• Check internet connection
• Verify station URL is correct
• Try a different station
• Check VLC is installed

NO SOUND:
• Check volume settings in app
• Check system volume
• Verify correct audio device selected
• Try restarting the application

RECORDING FAILS:
• Ensure FFmpeg is installed
• Check disk space
• Verify write permissions
• Make sure station is playing

METADATA NOT SHOWING:
• Some stations don't provide metadata
• Wait a few seconds for metadata to update
• Try changing stations

SCHEDULE NOT EXECUTING:
• Verify schedule is enabled
• Check time is correct
• Ensure station exists
• Check log for errors

For more help, check the log tab for detailed error messages.
        """
        
        text.insert('1.0', content.strip())
        text.config(state='disabled')


def show_about(parent: tk.Widget):
    """Show about dialog"""
    AboutDialog(parent)


def show_help(parent: tk.Widget):
    """Show help dialog"""
    HelpDialog(parent)
