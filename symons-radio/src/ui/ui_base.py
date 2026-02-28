"""
Symon's Internet Radio Player v4.0.0 - Base UI Component
Base class for all UI components with common functionality
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional, Callable, Dict, Any


class BaseUIComponent:
    """
    Base class for UI components.
    Provides common functionality for all tab interfaces.
    """
    
    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        """
        Initialize base UI component.
        
        Args:
            parent: Parent widget (usually a ttk.Frame)
            logger: Optional logging function
        """
        self.parent = parent
        self.logger = logger
        self.widgets: Dict[str, tk.Widget] = {}
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def create_labeled_frame(self, 
                            parent: tk.Widget,
                            text: str,
                            padding: int = 10) -> ttk.LabelFrame:
        """
        Create a labeled frame.
        
        Args:
            parent: Parent widget
            text: Frame label
            padding: Internal padding
            
        Returns:
            Created LabelFrame
        """
        frame = ttk.LabelFrame(parent, text=text, padding=padding)
        return frame
    
    def create_button(self,
                     parent: tk.Widget,
                     text: str,
                     command: Callable,
                     width: int = 15,
                     **kwargs) -> ttk.Button:
        """
        Create a button with consistent styling.
        
        Args:
            parent: Parent widget
            text: Button text
            command: Button command
            width: Button width
            **kwargs: Additional button options
            
        Returns:
            Created Button
        """
        # Disable keyboard focus to prevent space bar activation
        button = ttk.Button(parent, text=text, command=command, width=width, takefocus=False, **kwargs)
        return button
    
    def create_label(self,
                    parent: tk.Widget,
                    text: str,
                    **kwargs) -> ttk.Label:
        """
        Create a label.
        
        Args:
            parent: Parent widget
            text: Label text
            **kwargs: Additional label options
            
        Returns:
            Created Label
        """
        label = ttk.Label(parent, text=text, **kwargs)
        return label
    
    def create_entry(self,
                    parent: tk.Widget,
                    width: int = 20,
                    **kwargs) -> ttk.Entry:
        """
        Create an entry field.
        
        Args:
            parent: Parent widget
            width: Entry width
            **kwargs: Additional entry options
            
        Returns:
            Created Entry
        """
        entry = ttk.Entry(parent, width=width, **kwargs)
        return entry
    
    def create_combobox(self,
                       parent: tk.Widget,
                       values: list = None,
                       width: int = 25,
                       state: str = 'readonly',
                       **kwargs) -> ttk.Combobox:
        """
        Create a combobox.
        
        Args:
            parent: Parent widget
            values: List of values
            width: Combobox width
            state: State ('readonly', 'normal')
            **kwargs: Additional combobox options
            
        Returns:
            Created Combobox
        """
        combo = ttk.Combobox(parent, width=width, state=state, **kwargs)
        if values:
            combo['values'] = values
        return combo
    
    def show_info(self, title: str, message: str):
        """Show info message dialog"""
        messagebox.showinfo(title, message, parent=self.parent)
    
    def show_error(self, title: str, message: str):
        """Show error message dialog"""
        messagebox.showerror(title, message, parent=self.parent)
    
    def show_warning(self, title: str, message: str):
        """Show warning message dialog"""
        messagebox.showwarning(title, message, parent=self.parent)
    
    def ask_yes_no(self, title: str, message: str) -> bool:
        """
        Show yes/no question dialog.
        
        Args:
            title: Dialog title
            message: Question message
            
        Returns:
            True if yes, False if no
        """
        return messagebox.askyesno(title, message, parent=self.parent)
    
    def register_widget(self, name: str, widget: tk.Widget):
        """
        Register a widget for later access.
        
        Args:
            name: Widget name/identifier
            widget: Widget instance
        """
        self.widgets[name] = widget
    
    def get_widget(self, name: str) -> Optional[tk.Widget]:
        """
        Get registered widget by name.
        
        Args:
            name: Widget name/identifier
            
        Returns:
            Widget or None if not found
        """
        return self.widgets.get(name)
    
    def enable_widget(self, name: str):
        """Enable a registered widget"""
        widget = self.get_widget(name)
        if widget:
            widget.config(state='normal')
    
    def disable_widget(self, name: str):
        """Disable a registered widget"""
        widget = self.get_widget(name)
        if widget:
            widget.config(state='disabled')
    
    def update_widget_text(self, name: str, text: str):
        """Update text of a registered widget"""
        widget = self.get_widget(name)
        if widget and hasattr(widget, 'config'):
            widget.config(text=text)
    
    def clear(self):
        """Clear/reset the component (to be implemented by subclasses)"""
        pass
    
    def refresh(self):
        """Refresh the component (to be implemented by subclasses)"""
        pass
