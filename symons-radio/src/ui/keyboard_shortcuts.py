"""
Symon's Internet Radio Player v4.0.0 - Keyboard Shortcuts
Global keyboard shortcuts for the application
"""

import tkinter as tk
from typing import Callable, Dict, Optional


class KeyboardShortcuts:
    """
    Manages keyboard shortcuts for the application.
    Provides consistent keyboard navigation and controls.
    """
    
    def __init__(self, root: tk.Tk, logger: Optional[Callable] = None):
        """
        Initialize keyboard shortcuts.
        
        Args:
            root: Root window
            logger: Optional logging function
        """
        self.root = root
        self.logger = logger
        self.shortcuts: Dict[str, Callable] = {}
        self.enabled = True
    
    def _log(self, message: str):
        """Internal logging"""
        if self.logger:
            self.logger(message, "DEBUG")
    
    def register_shortcut(self, key: str, callback: Callable, description: str = ""):
        """
        Register a keyboard shortcut.
        
        Args:
            key: Key combination (e.g., '<Control-p>', '<F5>')
            callback: Function to call when shortcut is pressed
            description: Human-readable description
        """
        self.shortcuts[key] = callback
        self.root.bind(key, lambda e: self._handle_shortcut(key, callback))
        self._log(f"Registered shortcut: {key} - {description}")
    
    def _handle_shortcut(self, key: str, callback: Callable):
        """Handle shortcut press"""
        if not self.enabled:
            return
        
        try:
            callback()
            self._log(f"Executed shortcut: {key}")
        except Exception as e:
            self._log(f"Error executing shortcut {key}: {e}")
    
    def enable(self):
        """Enable shortcuts"""
        self.enabled = True
    
    def disable(self):
        """Disable shortcuts"""
        self.enabled = False
    
    def get_shortcuts_help(self) -> str:
        """
        Get help text for all shortcuts.
        
        Returns:
            Formatted help text
        """
        help_text = "Keyboard Shortcuts:\n\n"
        
        shortcuts_info = [
            ("<Space>", "Play/Pause"),
            ("<Control-s>", "Stop playback"),
            ("<Control-r>", "Toggle recording"),
            ("<Control-o>", "Open recordings folder"),
            ("<Control-q>", "Quit application"),
            ("<F5>", "Refresh current view"),
            ("<Delete>", "Delete selected item"),
            ("<Control-comma>", "Open settings"),
            ("<F1>", "Show help"),
        ]
        
        for key, description in shortcuts_info:
            help_text += f"{key:20s} - {description}\n"
        
        return help_text


def setup_shortcuts(root: tk.Tk, app) -> KeyboardShortcuts:
    """
    Setup standard keyboard shortcuts for the application.
    
    Args:
        root: Root window
        app: Application instance with callback methods
        
    Returns:
        KeyboardShortcuts instance
    """
    shortcuts = KeyboardShortcuts(root, logger=app.log if hasattr(app, 'log') else None)
    
    # Playback controls
    if hasattr(app, 'toggle_play_pause'):
        shortcuts.register_shortcut('<space>', app.toggle_play_pause, "Play/Pause")
    
    if hasattr(app, 'stop_playback'):
        shortcuts.register_shortcut('<Control-s>', app.stop_playback, "Stop")
    
    # Recording
    if hasattr(app, 'toggle_recording'):
        shortcuts.register_shortcut('<Control-r>', app.toggle_recording, "Toggle recording")
    
    # Window management
    if hasattr(app, 'minimize_to_tray'):
        shortcuts.register_shortcut('<Control-m>', app.minimize_to_tray, "Minimize to tray")
    
    # Application
    if hasattr(app, 'quit_application'):
        shortcuts.register_shortcut('<Control-q>', app.quit_application, "Quit")
    
    # Refresh
    if hasattr(app, 'refresh_current_view'):
        shortcuts.register_shortcut('<F5>', app.refresh_current_view, "Refresh")
    
    # Help
    if hasattr(app, 'show_help'):
        shortcuts.register_shortcut('<F1>', app.show_help, "Help")
    
    # Settings
    if hasattr(app, 'show_settings'):
        shortcuts.register_shortcut('<Control-comma>', app.show_settings, "Settings")
    
    return shortcuts


# Platform-specific modifiers
import platform

if platform.system() == 'Darwin':  # macOS
    CTRL_KEY = 'Command'
    CTRL_SYMBOL = '⌘'
else:  # Windows/Linux
    CTRL_KEY = 'Control'
    CTRL_SYMBOL = 'Ctrl'
