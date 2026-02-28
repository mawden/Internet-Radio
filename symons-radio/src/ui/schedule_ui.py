"""
Symon's Internet Radio Player v4.0.0 - Schedule UI
Schedule management interface component
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable, List, Dict
from .ui_base import BaseUIComponent


class ScheduleUI(BaseUIComponent):
    """Schedule management interface"""
    
    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)
        self.on_add = None
        self.on_edit = None
        self.on_delete = None
        self.on_refresh = None
    
    def set_callbacks(self, **callbacks):
        for name, callback in callbacks.items():
            setattr(self, name, callback)
    
    def build(self):
        # Controls
        controls = ttk.Frame(self.parent)
        controls.pack(fill='x', padx=10, pady=10)
        
        for text, cmd in [("Add Schedule", self._on_add), ("Edit", self._on_edit), 
                         ("Delete", self._on_delete), ("Refresh", self._on_refresh)]:
            self.create_button(controls, text, cmd, width=12).pack(side='left', padx=2)
        
        # Treeview
        tree_frame = ttk.Frame(self.parent)
        tree_frame.pack(fill='both', expand=True, padx=10, pady=(0, 10))
        
        columns = ('time', 'duration', 'station', 'days', 'action', 'status')
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='tree headings', height=15)
        
        self.tree.heading('#0', text='ID')
        self.tree.column('#0', width=60)
        
        for col, width in [('time', 80), ('duration', 80), ('station', 150), 
                          ('days', 120), ('action', 100), ('status', 100)]:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=width)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        self.register_widget('tree', self.tree)
        
        # Status
        self.status_label = ttk.Label(self.parent, text="0 schedules", font=('Arial', 9))
        self.status_label.pack(padx=10, pady=(0, 10))
    
    def _on_add(self):
        if self.on_add:
            self.on_add()
    
    def _on_edit(self):
        sel = self.get_selected()
        if sel and self.on_edit:
            self.on_edit(sel)
    
    def _on_delete(self):
        sel = self.get_selected()
        if sel and self.on_delete and self.ask_yes_no("Delete", f"Delete schedule {sel['id']}?"):
            self.on_delete(sel)
    
    def _on_refresh(self):
        if self.on_refresh:
            self.on_refresh()
    
    def update_schedules(self, schedules: List[Dict], current_id: str = None):
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        for sched in schedules:
            schedule_id = str(sched.get('id', ''))
            is_active = (schedule_id == current_id)
            
            item = self.tree.insert('', 'end',
                                  text=schedule_id,
                                  values=(
                                      sched.get('time', ''),
                                      f"{sched.get('duration', 0)} min",
                                      sched.get('station', ''),
                                      sched.get('days_display', 'Every Day'),
                                      sched.get('action', '').capitalize(),
                                      "Recording" if is_active else "Waiting"
                                  ),
                                  tags=(schedule_id,))
            
            # Red background for active recording
            if is_active:
                self.tree.item(item, tags=('active',))
                self.tree.tag_configure('active', background='#ffcccc')
        
        self.status_label.config(text=f"{len(schedules)} schedules")
    
    def get_selected(self) -> Optional[Dict]:
        sel = self.tree.selection()
        if not sel:
            return None
        
        item = sel[0]
        schedule_id = self.tree.item(item, 'text')
        
        return {'id': schedule_id}
