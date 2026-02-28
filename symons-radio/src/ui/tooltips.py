"""
Symon's Internet Radio Player v4.0.0 - Tooltips
Tooltip support for UI elements
"""

import tkinter as tk
from typing import Optional


class ToolTip:
    """
    Creates a tooltip for a given widget.
    Shows helpful text when user hovers over a widget.
    """
    
    def __init__(self, widget: tk.Widget, text: str, delay: int = 500):
        """
        Initialize tooltip.
        
        Args:
            widget: Widget to attach tooltip to
            text: Tooltip text
            delay: Delay in milliseconds before showing tooltip
        """
        self.widget = widget
        self.text = text
        self.delay = delay
        self.tooltip_window: Optional[tk.Toplevel] = None
        self.after_id: Optional[str] = None
        
        # Bind events
        self.widget.bind('<Enter>', self._on_enter)
        self.widget.bind('<Leave>', self._on_leave)
        self.widget.bind('<ButtonPress>', self._on_leave)
    
    def _on_enter(self, event=None):
        """Handle mouse enter"""
        self._schedule_show()
    
    def _on_leave(self, event=None):
        """Handle mouse leave"""
        self._cancel_show()
        self._hide()
    
    def _schedule_show(self):
        """Schedule tooltip to show after delay"""
        self._cancel_show()
        self.after_id = self.widget.after(self.delay, self._show)
    
    def _cancel_show(self):
        """Cancel scheduled tooltip"""
        if self.after_id:
            self.widget.after_cancel(self.after_id)
            self.after_id = None
    
    def _show(self):
        """Show the tooltip"""
        if self.tooltip_window or not self.text:
            return
        
        # Get widget position
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        
        # Create tooltip window
        self.tooltip_window = tk.Toplevel(self.widget)
        self.tooltip_window.wm_overrideredirect(True)
        self.tooltip_window.wm_geometry(f"+{x}+{y}")
        
        # Create label
        label = tk.Label(
            self.tooltip_window,
            text=self.text,
            justify='left',
            background='#ffffe0',
            relief='solid',
            borderwidth=1,
            font=('Arial', 9),
            padx=5,
            pady=3
        )
        label.pack()
    
    def _hide(self):
        """Hide the tooltip"""
        if self.tooltip_window:
            self.tooltip_window.destroy()
            self.tooltip_window = None


def add_tooltip(widget: tk.Widget, text: str, delay: int = 500) -> ToolTip:
    """
    Convenience function to add tooltip to a widget.
    
    Args:
        widget: Widget to add tooltip to
        text: Tooltip text
        delay: Delay before showing (milliseconds)
        
    Returns:
        ToolTip instance
    """
    return ToolTip(widget, text, delay)


# Common tooltip texts
TOOLTIP_TEXTS = {
    'play': "Play selected station (Space)",
    'stop': "Stop playback (Ctrl+S)",
    'record': "Start/Stop recording (Ctrl+R)",
    'volume': "Adjust playback volume",
    'station_select': "Select a radio station to play",
    'favorites': "Quick access to favorite stations",
    'refresh_library': "Refresh recording list",
    'delete_recording': "Delete selected recording (Del)",
    'play_recording': "Play selected recording",
    'add_schedule': "Add new scheduled recording",
    'edit_schedule': "Edit selected schedule",
    'delete_schedule': "Delete selected schedule (Del)",
    'minimize_tray': "Minimize application to system tray",
}
