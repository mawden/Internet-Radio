"""
Symon's Internet Radio Player v4.0.0 - Error Handler
Centralized error handling and user-friendly error messages
"""

import tkinter as tk
from tkinter import messagebox
from typing import Optional, Callable
import traceback
from datetime import datetime


class ErrorHandler:
    """
    Centralized error handling for the application.
    Provides user-friendly error messages and logging.
    """
    
    def __init__(self, logger: Optional[Callable] = None, parent: Optional[tk.Widget] = None):
        """
        Initialize error handler.
        
        Args:
            logger: Optional logging function
            parent: Optional parent widget for dialogs
        """
        self.logger = logger
        self.parent = parent
        self.error_count = 0
    
    def handle_error(self, 
                    error: Exception,
                    context: str = "",
                    show_dialog: bool = True,
                    critical: bool = False) -> bool:
        """
        Handle an error with logging and optional user notification.
        
        Args:
            error: The exception that occurred
            context: Context description (e.g., "playing station")
            show_dialog: If True, show error dialog to user
            critical: If True, this is a critical error
            
        Returns:
            True if error was handled successfully
        """
        self.error_count += 1
        
        # Create error message
        error_msg = str(error)
        if context:
            error_msg = f"{context}: {error_msg}"
        
        # Log the error
        if self.logger:
            self.logger(f"ERROR: {error_msg}", "ERROR")
            self.logger(f"Traceback: {traceback.format_exc()}", "DEBUG")
        else:
            print(f"ERROR: {error_msg}")
            traceback.print_exc()
        
        # Show dialog if requested
        if show_dialog and self.parent:
            title = "Critical Error" if critical else "Error"
            user_msg = self._get_user_friendly_message(error, context)
            messagebox.showerror(title, user_msg, parent=self.parent)
        
        return True
    
    def _get_user_friendly_message(self, error: Exception, context: str) -> str:
        """
        Convert technical error to user-friendly message.
        
        Args:
            error: The exception
            context: Error context
            
        Returns:
            User-friendly error message
        """
        error_type = type(error).__name__
        error_msg = str(error)
        
        # Network errors
        if "connection" in error_msg.lower() or "network" in error_msg.lower():
            return f"Network connection error while {context}.\n\nPlease check your internet connection and try again."
        
        # File errors
        if "permission" in error_msg.lower() or "access" in error_msg.lower():
            return f"Permission denied while {context}.\n\nPlease check file permissions and try again."
        
        if "not found" in error_msg.lower() or "no such file" in error_msg.lower():
            return f"File not found while {context}.\n\nThe file may have been moved or deleted."
        
        # VLC errors
        if "vlc" in error_msg.lower():
            return f"Media player error while {context}.\n\nPlease ensure VLC is properly installed."
        
        # FFmpeg errors
        if "ffmpeg" in error_msg.lower():
            return f"Recording error while {context}.\n\nPlease ensure FFmpeg is properly installed."
        
        # Generic error
        if context:
            return f"An error occurred while {context}:\n\n{error_msg}\n\nPlease try again or check the log for details."
        else:
            return f"An error occurred:\n\n{error_msg}\n\nPlease try again or check the log for details."
    
    def handle_warning(self, message: str, show_dialog: bool = False):
        """
        Handle a warning message.
        
        Args:
            message: Warning message
            show_dialog: If True, show warning dialog
        """
        if self.logger:
            self.logger(f"WARNING: {message}", "WARNING")
        
        if show_dialog and self.parent:
            messagebox.showwarning("Warning", message, parent=self.parent)
    
    def handle_info(self, message: str, show_dialog: bool = False):
        """
        Handle an info message.
        
        Args:
            message: Info message
            show_dialog: If True, show info dialog
        """
        if self.logger:
            self.logger(f"INFO: {message}", "INFO")
        
        if show_dialog and self.parent:
            messagebox.showinfo("Information", message, parent=self.parent)
    
    def confirm_action(self, message: str, title: str = "Confirm") -> bool:
        """
        Ask user to confirm an action.
        
        Args:
            message: Confirmation message
            title: Dialog title
            
        Returns:
            True if user confirmed
        """
        if self.parent:
            return messagebox.askyesno(title, message, parent=self.parent)
        return False
    
    def get_error_count(self) -> int:
        """Get total error count"""
        return self.error_count
    
    def reset_error_count(self):
        """Reset error counter"""
        self.error_count = 0


# Common error messages
ERROR_MESSAGES = {
    'vlc_not_installed': "VLC media player is not installed or not found in system PATH.\n\nPlease install VLC to use this application:\n- Windows: Download from videolan.org\n- Linux: sudo apt-get install vlc\n- Mac: brew install vlc",
    
    'ffmpeg_not_installed': "FFmpeg is not installed or not found in system PATH.\n\nPlease install FFmpeg to record streams:\n- Windows: Download from ffmpeg.org\n- Linux: sudo apt-get install ffmpeg\n- Mac: brew install ffmpeg",
    
    'no_station_selected': "No station selected.\n\nPlease select a station from the dropdown before playing.",
    
    'no_internet': "No internet connection detected.\n\nPlease check your network connection and try again.",
    
    'recording_failed': "Recording failed to start.\n\nPlease ensure:\n- A station is playing\n- FFmpeg is installed\n- Sufficient disk space available",
    
    'file_access_denied': "Cannot access file.\n\nThe file may be in use by another application or you don't have permission to access it.",
    
    'invalid_url': "Invalid station URL.\n\nPlease check the URL format and try again.",
    
    'disk_space_low': "Low disk space warning.\n\nYou may not have enough space to continue recording.",
}
