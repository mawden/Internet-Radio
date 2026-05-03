"""
Symon's Internet Radio Player v4.0.0 - Settings UI
Application settings and configuration interface
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from typing import Optional, Callable
from .ui_base import BaseUIComponent


class SettingsUI(BaseUIComponent):
    """Settings tab interface for application configuration"""

    def __init__(self, parent: tk.Widget, logger: Optional[Callable] = None):
        super().__init__(parent, logger)

        # Callbacks
        self.on_save_settings: Optional[Callable] = None
        self.on_delete_log: Optional[Callable] = None
        self.on_test_backup: Optional[Callable] = None
        self.on_manual_backup: Optional[Callable] = None
        self.on_audio_device_change: Optional[Callable] = None

        # Settings variables (will be initialized in build)
        self.settings_vars = {}

        # Audio selector widget reference
        self.audio_selector_frame = None

    def set_callbacks(self, **callbacks):
        """Set callback functions"""
        for name, callback in callbacks.items():
            setattr(self, name, callback)

    def build(self):
        """Build the settings UI"""
        # Title
        title_label = ttk.Label(self.parent, text="Application Settings",
                                font=('Arial', 14, 'bold'))
        title_label.pack(pady=10)

        # Two-column container
        columns_frame = ttk.Frame(self.parent)
        columns_frame.pack(fill='both', expand=True, padx=20, pady=10)

        # LEFT COLUMN
        left_column = ttk.Frame(columns_frame)
        left_column.pack(side='left', fill='both', expand=True, padx=(0, 10))

        self._build_theme_section(left_column)
        self._build_alarm_section(left_column)
        self._build_sleep_timer_section(left_column)
        self._build_recording_section(left_column)

        # RIGHT COLUMN
        right_column = ttk.Frame(columns_frame)
        right_column.pack(side='left', fill='both', expand=True, padx=(10, 0))

        self._build_audio_output_section(right_column)
        self._build_log_management_section(right_column)
        self._build_connection_section(right_column)
        self._build_backup_section(right_column)

        # Bottom buttons
        self._build_bottom_buttons()

    def _build_theme_section(self, parent):
        """Build theme settings section"""
        ttk.Label(parent, text="Theme", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        theme_line = ttk.Frame(parent)
        theme_line.pack(anchor='w', pady=(0, 5))

        self.settings_vars['dark_mode'] = tk.BooleanVar(value=False)
        ttk.Checkbutton(theme_line, text="Dark Mode",
                        variable=self.settings_vars['dark_mode'],
                        command=self._on_theme_changed).pack(side='left')

        ttk.Label(parent, text="").pack(pady=5)  # Spacer

    def _build_alarm_section(self, parent):
        """Build alarm clock settings section"""
        ttk.Label(parent, text="Alarm Clock", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Wake-up Duration
        wakeup_line = ttk.Frame(parent)
        wakeup_line.pack(anchor='w', pady=2)

        ttk.Label(wakeup_line, text="Wake-up Duration:", width=18).pack(side='left')
        self.settings_vars['alarm_wakeup'] = tk.StringVar(value="10")
        ttk.Entry(wakeup_line, textvariable=self.settings_vars['alarm_wakeup'], width=8).pack(side='left', padx=5)
        ttk.Label(wakeup_line, text="minutes").pack(side='left')

        # Target Volume
        volume_line = ttk.Frame(parent)
        volume_line.pack(anchor='w', pady=2)

        ttk.Label(volume_line, text="Target Volume:", width=18).pack(side='left')
        self.settings_vars['alarm_volume'] = tk.StringVar(value="50")
        ttk.Entry(volume_line, textvariable=self.settings_vars['alarm_volume'], width=8).pack(side='left', padx=5)
        ttk.Label(volume_line, text="%").pack(side='left')

        ttk.Label(parent, text="Starts at 0%, gradually increases to target volume",
                  foreground='gray', font=('Arial', 8)).pack(anchor='w', pady=(5, 0))

        ttk.Label(parent, text="").pack(pady=10)  # Spacer

    def _build_sleep_timer_section(self, parent):
        """Build sleep timer settings section"""
        ttk.Label(parent, text="Sleep Timer", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Duration selection
        duration_line = ttk.Frame(parent)
        duration_line.pack(anchor='w', pady=2)

        ttk.Label(duration_line, text="Duration:", width=18).pack(side='left')
        self.settings_vars['sleep_duration'] = tk.StringVar(value="30")
        sleep_durations = ["15", "30", "45", "60", "90", "120"]
        ttk.Combobox(duration_line, textvariable=self.settings_vars['sleep_duration'],
                     values=sleep_durations, width=8, state='readonly').pack(side='left', padx=5)
        ttk.Label(duration_line, text="minutes").pack(side='left')

        # Fade option
        fade_line = ttk.Frame(parent)
        fade_line.pack(anchor='w', pady=2)

        self.settings_vars['sleep_fade'] = tk.BooleanVar(value=True)
        ttk.Checkbutton(fade_line, text="Gradual fade-out (last 2 minutes)",
                        variable=self.settings_vars['sleep_fade']).pack(side='left')

        # Control buttons
        control_line = ttk.Frame(parent)
        control_line.pack(anchor='w', pady=5)

        self.sleep_start_btn = ttk.Button(control_line, text="Start Timer",
                                          command=self._start_sleep_timer, width=12)
        self.sleep_start_btn.pack(side='left', padx=(0, 5))

        self.sleep_cancel_btn = ttk.Button(control_line, text="Cancel",
                                           command=self._cancel_sleep_timer, width=12)
        self.sleep_cancel_btn.pack(side='left')
        self.sleep_cancel_btn.config(state='disabled')

        # Status label
        self.sleep_status_label = ttk.Label(parent, text="Timer not active",
                                            foreground='gray', font=('Arial', 8))
        self.sleep_status_label.pack(anchor='w', pady=(5, 0))

        ttk.Label(parent, text="").pack(pady=10)  # Spacer

    def _build_recording_section(self, parent):
        """Build recording settings section"""
        ttk.Label(parent, text="Recording Settings", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Default bitrate
        bitrate_line = ttk.Frame(parent)
        bitrate_line.pack(anchor='w', pady=2)

        ttk.Label(bitrate_line, text="Default Bitrate:", width=18).pack(side='left')
        self.settings_vars['default_bitrate'] = tk.StringVar(value="128")
        bitrates = ["64", "96", "128", "192", "256", "320"]
        ttk.Combobox(bitrate_line, textvariable=self.settings_vars['default_bitrate'],
                     values=bitrates, width=8, state='readonly').pack(side='left', padx=5)
        ttk.Label(bitrate_line, text="kbps").pack(side='left')

        # Recordings directory
        dir_line = ttk.Frame(parent)
        dir_line.pack(anchor='w', pady=5, fill='x')

        ttk.Label(dir_line, text="Recordings Folder:", width=18).pack(side='left')
        self.settings_vars['recordings_dir'] = tk.StringVar(value="Recordings")
        self.recordings_entry = ttk.Entry(dir_line, textvariable=self.settings_vars['recordings_dir'], width=20)
        self.recordings_entry.pack(side='left', padx=5, fill='x', expand=True)
        ttk.Button(dir_line, text="Browse", command=self._browse_recordings_dir, width=8).pack(side='left')

    def _build_audio_output_section(self, parent):
        """Build audio output device selection section"""
        from audio_selector import AudioSelectorFrame

        self.audio_selector_frame = AudioSelectorFrame(
            parent,
            on_change=self._on_audio_device_selected,
            text='Audio Output',
            padx=8,
            pady=6,
        )
        self.audio_selector_frame.pack(fill='x', pady=(0, 5), anchor='w')

        ttk.Button(
            parent, text="Refresh Devices",
            command=self._refresh_audio_devices, width=16
        ).pack(anchor='w', pady=(0, 4))

        # Mirror selection in settings_vars for persistence
        devices = self.audio_selector_frame._devices
        first_label = devices[0]['label'] if devices else ''
        self.settings_vars['audio_device'] = tk.StringVar(value=first_label)

        ttk.Label(parent, text="").pack(pady=3)  # Spacer

    def _on_audio_device_selected(self, device):
        """Handle audio device radio-button selection"""
        self.settings_vars['audio_device'].set(device['label'])
        if self.on_audio_device_change:
            self.on_audio_device_change(device)

    def _refresh_audio_devices(self):
        """Re-enumerate audio devices (e.g. after Bluetooth connects)."""
        if self.audio_selector_frame:
            self.audio_selector_frame.refresh()
            devices = self.audio_selector_frame._devices
            first_label = devices[0]['label'] if devices else ''
            if 'audio_device' not in self.settings_vars:
                self.settings_vars['audio_device'] = tk.StringVar(value=first_label)

    def _build_log_management_section(self, parent):
        """Build log file management section"""
        ttk.Label(parent, text="Log File Management", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Enable auto-delete
        log_enable_line = ttk.Frame(parent)
        log_enable_line.pack(anchor='w', pady=2)

        self.settings_vars['log_auto_delete'] = tk.BooleanVar(value=False)
        ttk.Checkbutton(log_enable_line, text="Auto-delete log when it reaches:",
                        variable=self.settings_vars['log_auto_delete']).pack(side='left')

        # Size threshold
        log_size_line = ttk.Frame(parent)
        log_size_line.pack(anchor='w', pady=2)

        ttk.Label(log_size_line, text="Max size:", width=10).pack(side='left')
        self.settings_vars['log_max_size'] = tk.StringVar(value="10")
        ttk.Entry(log_size_line, textvariable=self.settings_vars['log_max_size'], width=8).pack(side='left', padx=5)
        ttk.Label(log_size_line, text="MB").pack(side='left')

        # Current log size and delete button
        log_info_line = ttk.Frame(parent)
        log_info_line.pack(anchor='w', pady=2)

        self.log_size_label = ttk.Label(log_info_line, text="Current log: 0 MB",
                                        foreground='gray', font=('Arial', 8))
        self.log_size_label.pack(side='left')

        ttk.Button(log_info_line, text="Delete Log Now",
                   command=self._delete_log, width=15).pack(side='left', padx=(10, 0))

        ttk.Label(parent, text="Creates a new log file when limit is reached",
                  foreground='gray', font=('Arial', 8)).pack(anchor='w', pady=(5, 0))

        ttk.Label(parent, text="").pack(pady=10)  # Spacer

    def _build_connection_section(self, parent):
        """Build connection settings section"""
        ttk.Label(parent, text="Connection Settings", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Auto-reconnect
        reconnect_line = ttk.Frame(parent)
        reconnect_line.pack(anchor='w', pady=2)

        self.settings_vars['auto_reconnect'] = tk.BooleanVar(value=True)
        ttk.Checkbutton(reconnect_line, text="Auto-reconnect on connection loss",
                        variable=self.settings_vars['auto_reconnect']).pack(side='left')

        # Max attempts
        attempts_line = ttk.Frame(parent)
        attempts_line.pack(anchor='w', pady=2)

        ttk.Label(attempts_line, text="Max attempts:", width=12).pack(side='left')
        self.settings_vars['max_reconnect_attempts'] = tk.StringVar(value="5")
        ttk.Spinbox(attempts_line, from_=1, to=20, textvariable=self.settings_vars['max_reconnect_attempts'],
                    width=6).pack(side='left', padx=5)

        # Retry delay
        delay_line = ttk.Frame(parent)
        delay_line.pack(anchor='w', pady=2)

        ttk.Label(delay_line, text="Retry delay:", width=12).pack(side='left')
        self.settings_vars['reconnect_delay'] = tk.StringVar(value="3")
        ttk.Spinbox(delay_line, from_=1, to=30, textvariable=self.settings_vars['reconnect_delay'],
                    width=6).pack(side='left', padx=5)
        ttk.Label(delay_line, text="seconds").pack(side='left')

        ttk.Label(parent, text="Restores connection if stream drops",
                  foreground='gray', font=('Arial', 8)).pack(anchor='w', pady=(5, 0))

        ttk.Label(parent, text="").pack(pady=10)  # Spacer

    def _build_backup_section(self, parent):
        """Build backup configuration section"""
        ttk.Label(parent, text="Backup Configuration", font=('Arial', 10, 'bold')).pack(anchor='w', pady=(0, 5))

        # Enable backup
        backup_enable_line = ttk.Frame(parent)
        backup_enable_line.pack(anchor='w', pady=2)

        self.settings_vars['backup_enabled'] = tk.BooleanVar(value=False)
        ttk.Checkbutton(backup_enable_line, text="Enable Automatic Backup",
                        variable=self.settings_vars['backup_enabled'],
                        command=self._toggle_backup_settings).pack(side='left')

        # Backup location
        backup_location_line = ttk.Frame(parent)
        backup_location_line.pack(anchor='w', pady=5, fill='x')

        ttk.Label(backup_location_line, text="Backup Location:", width=15).pack(side='left')
        self.settings_vars['backup_location'] = tk.StringVar(value="")
        self.backup_location_entry = ttk.Entry(backup_location_line,
                                               textvariable=self.settings_vars['backup_location'], width=20)
        self.backup_location_entry.pack(side='left', padx=5, fill='x', expand=True)
        self.backup_location_entry.config(state='disabled')

        self.backup_browse_btn = ttk.Button(backup_location_line, text="Browse",
                                            command=self._browse_backup_location, width=8)
        self.backup_browse_btn.pack(side='left', padx=(5, 0))
        self.backup_browse_btn.config(state='disabled')

        # Backup options
        options_frame = ttk.Frame(parent)
        options_frame.pack(anchor='w', pady=2)

        self.settings_vars['backup_after_recording'] = tk.BooleanVar(value=True)
        self.backup_after_check = ttk.Checkbutton(options_frame, text="After each recording",
                                                  variable=self.settings_vars['backup_after_recording'])
        self.backup_after_check.pack(side='left')
        self.backup_after_check.config(state='disabled')

        keep_local_line = ttk.Frame(parent)
        keep_local_line.pack(anchor='w', pady=2)

        self.settings_vars['backup_keep_local'] = tk.BooleanVar(value=True)
        self.backup_keep_local_check = ttk.Checkbutton(keep_local_line, text="Keep local copy after backup",
                                                       variable=self.settings_vars['backup_keep_local'])
        self.backup_keep_local_check.pack(side='left')
        self.backup_keep_local_check.config(state='disabled')

        # Test and backup buttons
        test_backup_line = ttk.Frame(parent)
        test_backup_line.pack(anchor='w', pady=5)

        self.test_backup_btn = ttk.Button(test_backup_line, text="Test Connection",
                                          command=self._test_backup, width=15)
        self.test_backup_btn.pack(side='left', padx=(0, 5))
        self.test_backup_btn.config(state='disabled')

        ttk.Button(test_backup_line, text="Backup Now",
                   command=self._manual_backup, width=12).pack(side='left')

        # Backup status
        self.backup_status_label = ttk.Label(parent, text="Backup not configured",
                                             foreground='gray', font=('Arial', 8))
        self.backup_status_label.pack(anchor='w', pady=(5, 0))

    def _build_bottom_buttons(self):
        """Build bottom action buttons"""
        button_frame = ttk.Frame(self.parent)
        button_frame.pack(pady=20)

        ttk.Button(button_frame, text="Save Settings",
                   command=self._save_settings, width=15).pack(side='left', padx=5)
        ttk.Button(button_frame, text="Reset to Defaults",
                   command=self._reset_defaults, width=15).pack(side='left', padx=5)

    # Event handlers
    def _on_theme_changed(self):
        """Handle theme toggle"""
        dark_mode = self.settings_vars['dark_mode'].get()
        if self.logger:
            self.logger(f"Dark mode: {'enabled' if dark_mode else 'disabled'}", "INFO")
        # TODO: Implement actual theme switching

    def _start_sleep_timer(self):
        """Start sleep timer"""
        duration = int(self.settings_vars['sleep_duration'].get())
        self.sleep_status_label.config(text=f"Timer active: {duration} minutes remaining", foreground='green')
        self.sleep_start_btn.config(state='disabled')
        self.sleep_cancel_btn.config(state='normal')
        if self.logger:
            self.logger(f"Sleep timer started: {duration} minutes", "INFO")
        # TODO: Implement actual timer logic

    def _cancel_sleep_timer(self):
        """Cancel sleep timer"""
        self.sleep_status_label.config(text="Timer cancelled", foreground='gray')
        self.sleep_start_btn.config(state='normal')
        self.sleep_cancel_btn.config(state='disabled')
        if self.logger:
            self.logger("Sleep timer cancelled", "INFO")

    def _browse_recordings_dir(self):
        """Browse for recordings directory"""
        directory = filedialog.askdirectory(title="Select Recordings Folder")
        if directory:
            self.settings_vars['recordings_dir'].set(directory)

    def _delete_log(self):
        """Delete log file"""
        if self.on_delete_log:
            self.on_delete_log()
        if self.logger:
            self.logger("Log file deleted", "INFO")

    def _toggle_backup_settings(self):
        """Enable/disable backup configuration controls"""
        enabled = self.settings_vars['backup_enabled'].get()
        state = 'normal' if enabled else 'disabled'

        self.backup_location_entry.config(state=state if enabled else 'disabled')
        self.backup_browse_btn.config(state=state)
        self.backup_after_check.config(state=state)
        self.backup_keep_local_check.config(state=state)
        self.test_backup_btn.config(state=state)

        if enabled:
            self.backup_status_label.config(text="Backup enabled - configure location", foreground="blue")
        else:
            self.backup_status_label.config(text="Backup disabled", foreground="gray")

    def _browse_backup_location(self):
        """Browse for backup directory"""
        directory = filedialog.askdirectory(title="Select Backup Location")
        if directory:
            self.settings_vars['backup_location'].set(directory)
            self.backup_status_label.config(text="Backup location set", foreground="green")

    def _test_backup(self):
        """Test backup connection"""
        if self.on_test_backup:
            self.on_test_backup()

    def _manual_backup(self):
        """Run manual backup"""
        if self.on_manual_backup:
            self.on_manual_backup()

    def _save_settings(self):
        """Save all settings"""
        if self.on_save_settings:
            settings = self.get_all_settings()
            self.on_save_settings(settings)
        if self.logger:
            self.logger("Settings saved", "INFO")
        messagebox.showinfo("Settings", "Settings saved successfully!")

    def _reset_defaults(self):
        """Reset all settings to defaults"""
        if messagebox.askyesno("Reset Settings", "Reset all settings to defaults?"):
            self.settings_vars['dark_mode'].set(False)
            self.settings_vars['alarm_wakeup'].set("10")
            self.settings_vars['alarm_volume'].set("50")
            self.settings_vars['sleep_duration'].set("30")
            self.settings_vars['sleep_fade'].set(True)
            self.settings_vars['default_bitrate'].set("128")
            self.settings_vars['recordings_dir'].set("Recordings")
            self.settings_vars['log_auto_delete'].set(False)
            self.settings_vars['log_max_size'].set("10")
            self.settings_vars['auto_reconnect'].set(True)
            self.settings_vars['max_reconnect_attempts'].set("5")
            self.settings_vars['reconnect_delay'].set("3")
            self.settings_vars['backup_enabled'].set(False)
            self.settings_vars['backup_location'].set("")
            self.settings_vars['backup_after_recording'].set(True)
            self.settings_vars['backup_keep_local'].set(True)
            self._toggle_backup_settings()
            if self.audio_selector_frame and self.audio_selector_frame._devices:
                first = self.audio_selector_frame._devices[0]['label']
                if 'audio_device' in self.settings_vars:
                    self.settings_vars['audio_device'].set(first)
                self.audio_selector_frame._var.set(first)
            if self.logger:
                self.logger("Settings reset to defaults", "INFO")

    # Public methods
    def get_all_settings(self) -> dict:
        """Get all current settings as a dictionary"""
        return {key: var.get() for key, var in self.settings_vars.items()}

    def load_settings(self, settings: dict):
        """Load settings from a dictionary"""
        for key, value in settings.items():
            if key in self.settings_vars:
                self.settings_vars[key].set(value)
        self._toggle_backup_settings()

        # Restore audio device selection in the widget (without firing the callback)
        if 'audio_device' in settings and self.audio_selector_frame:
            label = settings['audio_device']
            device_labels = [d['label'] for d in self.audio_selector_frame._devices]
            if label in device_labels:
                self.audio_selector_frame._var.set(label)

    def update_log_size(self, size_mb: float):
        """Update log size display"""
        self.log_size_label.config(text=f"Current log: {size_mb:.1f} MB")
