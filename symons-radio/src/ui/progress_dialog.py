"""
Symon's Internet Radio Player v4.0.0 - Progress Dialog
Progress dialog for long-running operations
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional


class ProgressDialog:
    """
    Progress dialog for long-running operations.
    Shows a modal dialog with progress bar and status message.
    """
    
    def __init__(self, parent: tk.Widget, title: str = "Processing", message: str = "Please wait..."):
        """
        Initialize progress dialog.
        
        Args:
            parent: Parent widget
            title: Dialog title
            message: Initial status message
        """
        self.parent = parent
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(title)
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Center dialog
        self.dialog.geometry("400x150")
        self._center_dialog()
        
        # Prevent closing
        self.dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        
        # Message label
        self.message_label = ttk.Label(
            self.dialog,
            text=message,
            font=('Arial', 10),
            wraplength=350
        )
        self.message_label.pack(pady=(20, 10))
        
        # Progress bar
        self.progress = ttk.Progressbar(
            self.dialog,
            mode='indeterminate',
            length=350
        )
        self.progress.pack(pady=10)
        self.progress.start(10)
        
        # Detail label (optional)
        self.detail_label = ttk.Label(
            self.dialog,
            text="",
            font=('Arial', 8),
            foreground='gray'
        )
        self.detail_label.pack(pady=(0, 10))
        
        # Update display
        self.dialog.update()
    
    def _center_dialog(self):
        """Center dialog on parent"""
        self.dialog.update_idletasks()
        
        # Get dialog size
        width = self.dialog.winfo_width()
        height = self.dialog.winfo_height()
        
        # Get parent position
        parent_x = self.parent.winfo_rootx()
        parent_y = self.parent.winfo_rooty()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()
        
        # Calculate center position
        x = parent_x + (parent_width - width) // 2
        y = parent_y + (parent_height - height) // 2
        
        self.dialog.geometry(f"+{x}+{y}")
    
    def update_message(self, message: str):
        """
        Update status message.
        
        Args:
            message: New status message
        """
        self.message_label.config(text=message)
        self.dialog.update()
    
    def update_detail(self, detail: str):
        """
        Update detail text.
        
        Args:
            detail: Detail text
        """
        self.detail_label.config(text=detail)
        self.dialog.update()
    
    def set_determinate(self, maximum: int = 100):
        """
        Switch to determinate progress mode.
        
        Args:
            maximum: Maximum progress value
        """
        self.progress.stop()
        self.progress.config(mode='determinate', maximum=maximum)
        self.progress['value'] = 0
    
    def set_progress(self, value: int):
        """
        Set progress value (determinate mode only).
        
        Args:
            value: Progress value
        """
        self.progress['value'] = value
        self.dialog.update()
    
    def close(self):
        """Close the dialog"""
        self.progress.stop()
        self.dialog.grab_release()
        self.dialog.destroy()


class SimpleProgressDialog:
    """
    Simplified progress dialog without progress bar.
    Just shows a message.
    """
    
    def __init__(self, parent: tk.Widget, message: str = "Processing..."):
        """
        Initialize simple progress dialog.
        
        Args:
            parent: Parent widget
            message: Message to display
        """
        self.dialog = tk.Toplevel(parent)
        self.dialog.title("Please Wait")
        self.dialog.transient(parent)
        self.dialog.grab_set()
        
        # Small dialog
        self.dialog.geometry("300x100")
        
        # Center
        self._center_dialog(parent)
        
        # Prevent closing
        self.dialog.protocol("WM_DELETE_WINDOW", lambda: None)
        
        # Message
        label = ttk.Label(
            self.dialog,
            text=message,
            font=('Arial', 10),
            wraplength=250
        )
        label.pack(expand=True, pady=20)
        
        self.dialog.update()
    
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
    
    def close(self):
        """Close the dialog"""
        self.dialog.grab_release()
        self.dialog.destroy()
