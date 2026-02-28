"""
Symon's Internet Radio Player v4.0.0 - Scheduler
Manages scheduled playback and recording with automatic execution
"""

import json
import os
import time
import threading
from typing import List, Optional, Callable, Dict
from datetime import datetime
from .schedule_models import Schedule, ScheduleStatus


class Scheduler:
    """
    Manages scheduled actions with automatic execution.
    Handles schedule CRUD, checking, and triggering.
    """
    
    def __init__(self,
                 schedule_file: str = "radio_schedule.json",
                 check_interval: int = 30,
                 cooldown_seconds: int = 90,
                 logger: Optional[Callable] = None):
        """
        Initialize scheduler.
        
        Args:
            schedule_file: Path to JSON file for storing schedules
            check_interval: Seconds between schedule checks
            cooldown_seconds: Seconds to prevent re-trigger
            logger: Optional logging function
        """
        self.schedule_file = schedule_file
        self.check_interval = check_interval
        self.cooldown_seconds = cooldown_seconds
        self.logger = logger
        
        self._schedules: List[Schedule] = []
        self._status = ScheduleStatus()
        self._thread: Optional[threading.Thread] = None
        self._execute_callback: Optional[Callable] = None
        self._last_run_times: Dict[str, datetime] = {}
        
        self._load_schedules()
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def _load_schedules(self):
        """Load schedules from file"""
        if os.path.exists(self.schedule_file):
            try:
                with open(self.schedule_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                self._schedules = []
                for schedule_dict in data:
                    try:
                        schedule = Schedule.from_dict(schedule_dict)
                        self._schedules.append(schedule)
                    except Exception as e:
                        self._log(f"Error loading schedule: {e}", "ERROR")
                
                self._log(f"Loaded {len(self._schedules)} schedules", "INFO")
                
            except Exception as e:
                self._log(f"Error reading schedule file: {e}", "ERROR")
                self._schedules = []
        else:
            self._log("No schedule file found", "INFO")
            self._schedules = []
    
    def _save_schedules(self) -> bool:
        """
        Save schedules to file.
        
        Returns:
            True if saved successfully
        """
        try:
            data = [schedule.to_dict() for schedule in self._schedules]
            
            with open(self.schedule_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            self._log(f"Saved {len(self._schedules)} schedules", "INFO")
            return True
            
        except Exception as e:
            self._log(f"Error saving schedules: {e}", "ERROR")
            return False
    
    def add_schedule(self,
                    time: str,
                    station: str,
                    action: str,
                    duration: int,
                    days: Optional[List[str]] = None,
                    alarm_clock: bool = False,
                    **kwargs) -> Schedule:
        """
        Add a new schedule.
        
        Args:
            time: Time in HH:MM format
            station: Station name
            action: 'play', 'record', or 'both'
            duration: Duration in minutes
            days: List of days ['Mon', 'Tue', etc.] or None for every day
            alarm_clock: If True, gradual volume increase
            **kwargs: Additional schedule properties
            
        Returns:
            Created Schedule object
        """
        # Generate sequential ID (find next available number)
        existing_ids = set()
        for s in self._schedules:
            try:
                existing_ids.add(int(s.id))
            except ValueError:
                pass  # Skip non-numeric IDs
        next_id = 1
        while next_id in existing_ids:
            next_id += 1

        schedule = Schedule(
            id=str(next_id),
            time=time,
            station=station,
            action=action,
            duration=duration,
            days=days or [],
            alarm_clock=alarm_clock,
            created_at=datetime.now(),
            **kwargs
        )
        
        self._schedules.append(schedule)
        self._save_schedules()
        self._log(f"Added schedule: {schedule.id} at {time}", "INFO")
        
        return schedule
    
    def remove_schedule(self, schedule_id: str) -> bool:
        """
        Remove a schedule by ID.
        
        Args:
            schedule_id: Schedule ID
            
        Returns:
            True if removed
        """
        original_count = len(self._schedules)
        self._schedules = [s for s in self._schedules if s.id != schedule_id]
        
        if len(self._schedules) < original_count:
            self._save_schedules()
            self._log(f"Removed schedule: {schedule_id}", "INFO")
            return True
        
        return False
    
    def update_schedule(self, schedule_id: str, **kwargs) -> bool:
        """
        Update schedule properties.
        
        Args:
            schedule_id: Schedule ID
            **kwargs: Properties to update
            
        Returns:
            True if updated
        """
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                for key, value in kwargs.items():
                    if hasattr(schedule, key):
                        setattr(schedule, key, value)
                
                self._save_schedules()
                self._log(f"Updated schedule: {schedule_id}", "INFO")
                return True
        
        return False
    
    def get_schedule(self, schedule_id: str) -> Optional[Schedule]:
        """
        Get schedule by ID.
        
        Args:
            schedule_id: Schedule ID
            
        Returns:
            Schedule object or None
        """
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                return schedule
        return None
    
    def get_all_schedules(self, enabled_only: bool = False) -> List[Schedule]:
        """
        Get all schedules.
        
        Args:
            enabled_only: If True, return only enabled schedules
            
        Returns:
            List of schedules sorted by time
        """
        schedules = self._schedules if not enabled_only else [s for s in self._schedules if s.enabled]
        return sorted(schedules, key=lambda s: s.time)
    
    def clear_all_schedules(self):
        """Remove all schedules"""
        self._schedules = []
        self._save_schedules()
        self._log("Cleared all schedules", "INFO")
    
    def start(self, execute_callback: Callable[[Schedule], None]):
        """
        Start schedule monitoring.
        
        Args:
            execute_callback: Function to call when schedule triggers
                             Should accept Schedule object as argument
        """
        if self._status.is_running:
            self._log("Scheduler already running", "WARNING")
            return
        
        self._execute_callback = execute_callback
        self._status.is_running = True
        
        self._thread = threading.Thread(target=self._check_loop, daemon=True)
        self._thread.start()
        
        self._log("Scheduler started", "INFO")
    
    def stop(self):
        """Stop schedule monitoring"""
        self._status.is_running = False
        
        if self._thread:
            self._thread.join(timeout=5)
        
        self._log("Scheduler stopped", "INFO")
    
    def _check_loop(self):
        """Main schedule checking loop"""
        while self._status.is_running:
            try:
                self._check_schedules()
                self._status.last_check_time = datetime.now()
            except Exception as e:
                self._log(f"Error in schedule check: {e}", "ERROR")
            
            time.sleep(self.check_interval)
    
    def _check_schedules(self):
        """Check all schedules and trigger if needed"""
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        current_day = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][now.weekday()]
        
        for schedule in self._schedules:
            # Skip if not enabled
            if not schedule.enabled:
                continue
            
            # Skip if wrong time
            if not schedule.matches_current_time(current_time):
                continue
            
            # Skip if wrong day
            if not schedule.should_run_today(current_day):
                continue
            
            # Skip if currently running
            if schedule.id == self._status.current_schedule_id:
                continue
            
            # Skip if ran recently (cooldown)
            last_run = self._last_run_times.get(schedule.id)
            if last_run:
                seconds_since = (now - last_run).total_seconds()
                if seconds_since < self.cooldown_seconds:
                    continue
            
            # All checks passed - execute schedule
            self._trigger_schedule(schedule, now)
    
    def _trigger_schedule(self, schedule: Schedule, trigger_time: datetime):
        """
        Trigger schedule execution.
        
        Args:
            schedule: Schedule to execute
            trigger_time: Time of trigger
        """
        self._log(f"Triggering schedule: {schedule.id} ({schedule.station}, {schedule.action})", "INFO")
        
        # Record execution time
        self._last_run_times[schedule.id] = trigger_time
        schedule.last_run = trigger_time
        self._save_schedules()
        
        # Set as current
        self._status.current_schedule_id = schedule.id
        
        # Execute via callback
        if self._execute_callback:
            # Run in separate thread to avoid blocking checker
            threading.Thread(
                target=self._execute_wrapper,
                args=(schedule,),
                daemon=True
            ).start()
    
    def _execute_wrapper(self, schedule: Schedule):
        """
        Wrapper for schedule execution.
        Clears current schedule ID when done.
        
        Args:
            schedule: Schedule to execute
        """
        try:
            self._execute_callback(schedule)
        except Exception as e:
            self._log(f"Error executing schedule {schedule.id}: {e}", "ERROR")
        finally:
            # Clear current schedule after execution
            if self._status.current_schedule_id == schedule.id:
                self._status.current_schedule_id = None
    
    def get_status(self) -> ScheduleStatus:
        """Get current scheduler status"""
        return self._status
    
    def get_next_schedule(self) -> Optional[Schedule]:
        """
        Get the next schedule that will run.
        
        Returns:
            Next Schedule or None
        """
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        current_day = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][now.weekday()]
        
        # Find schedules after current time today
        today_schedules = [
            s for s in self._schedules
            if s.enabled and s.time > current_time and s.should_run_today(current_day)
        ]
        
        if today_schedules:
            return min(today_schedules, key=lambda s: s.time)
        
        # Otherwise, return earliest schedule for any future day
        future_schedules = [s for s in self._schedules if s.enabled]
        if future_schedules:
            return min(future_schedules, key=lambda s: s.time)
        
        return None
    
    def is_running(self) -> bool:
        """Check if scheduler is running"""
        return self._status.is_running
    
    def __len__(self) -> int:
        """Get number of schedules"""
        return len(self._schedules)
