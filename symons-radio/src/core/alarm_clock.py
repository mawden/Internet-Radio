"""
Symon's Internet Radio Player v4.0.0 - Alarm Clock
Gradual volume increase for gentle wake-up
"""

import time
import threading
from typing import Optional, Callable


class AlarmClock:
    """
    Manages gradual volume increase for alarm clock schedules.
    Provides gentle wake-up by slowly increasing volume over time.
    """
    
    def __init__(self, 
                 set_volume_callback: Callable[[int], None],
                 logger: Optional[Callable] = None):
        """
        Initialize alarm clock.
        
        Args:
            set_volume_callback: Function to set volume (0-100)
            logger: Optional logging function
        """
        self.set_volume_callback = set_volume_callback
        self.logger = logger
        
        self._thread: Optional[threading.Thread] = None
        self._is_active = False
        self._should_stop = False
    
    def _log(self, message: str, level: str = "INFO"):
        """Internal logging helper"""
        if self.logger:
            self.logger(message, level)
    
    def start(self, 
             wakeup_minutes: int = 10,
             target_volume: int = 50,
             initial_volume: int = 0):
        """
        Start gradual volume increase.
        
        Args:
            wakeup_minutes: Time to reach target volume (minutes)
            target_volume: Final volume level (0-100)
            initial_volume: Starting volume level (0-100)
        """
        if self._is_active:
            self._log("Alarm clock already active", "WARNING")
            return
        
        # Validate parameters
        wakeup_minutes = max(1, min(60, wakeup_minutes))
        target_volume = max(0, min(100, target_volume))
        initial_volume = max(0, min(100, initial_volume))
        
        if initial_volume >= target_volume:
            self._log("Initial volume >= target, setting to target immediately", "WARNING")
            self.set_volume_callback(target_volume)
            return
        
        self._is_active = True
        self._should_stop = False
        
        self._thread = threading.Thread(
            target=self._gradual_increase,
            args=(wakeup_minutes, initial_volume, target_volume),
            daemon=True
        )
        self._thread.start()
        
        self._log(f"Alarm clock started: {wakeup_minutes}min to {target_volume}% (from {initial_volume}%)", "INFO")
    
    def stop(self):
        """Stop gradual volume increase"""
        if not self._is_active:
            return
        
        self._should_stop = True
        
        if self._thread:
            self._thread.join(timeout=5)
        
        self._is_active = False
        self._log("Alarm clock stopped", "INFO")
    
    def _gradual_increase(self, 
                         wakeup_minutes: int,
                         initial_volume: int,
                         target_volume: int):
        """
        Gradually increase volume over time.
        
        Args:
            wakeup_minutes: Time to reach target (minutes)
            initial_volume: Starting volume
            target_volume: Target volume
        """
        try:
            # Set initial volume
            self.set_volume_callback(initial_volume)
            
            # Calculate step parameters
            total_seconds = wakeup_minutes * 60
            volume_range = target_volume - initial_volume
            
            # Update every 5 seconds for smooth increase
            update_interval = 5
            num_steps = total_seconds / update_interval
            volume_per_step = volume_range / num_steps
            
            current_volume = initial_volume
            elapsed = 0
            
            while elapsed < total_seconds and not self._should_stop:
                time.sleep(update_interval)
                elapsed += update_interval
                
                # Calculate new volume
                current_volume += volume_per_step
                volume = int(min(current_volume, target_volume))
                
                # Set volume
                self.set_volume_callback(volume)
                
                self._log(f"Alarm volume: {volume}% ({elapsed}s / {total_seconds}s)", "DEBUG")
            
            # Ensure we reach target volume
            if not self._should_stop:
                self.set_volume_callback(target_volume)
                self._log(f"Alarm clock complete: reached {target_volume}%", "INFO")
        
        except Exception as e:
            self._log(f"Error in alarm clock: {e}", "ERROR")
        
        finally:
            self._is_active = False
    
    def is_active(self) -> bool:
        """Check if alarm clock is currently running"""
        return self._is_active


class AlarmClockPresets:
    """Predefined alarm clock configurations"""
    
    GENTLE = {
        'wakeup_minutes': 15,
        'target_volume': 40,
        'name': 'Gentle Wake-up'
    }
    
    STANDARD = {
        'wakeup_minutes': 10,
        'target_volume': 50,
        'name': 'Standard Wake-up'
    }
    
    QUICK = {
        'wakeup_minutes': 5,
        'target_volume': 60,
        'name': 'Quick Wake-up'
    }
    
    GRADUAL = {
        'wakeup_minutes': 20,
        'target_volume': 35,
        'name': 'Very Gradual'
    }
    
    @classmethod
    def get_all_presets(cls):
        """Get all preset configurations"""
        return [
            cls.GENTLE,
            cls.STANDARD,
            cls.QUICK,
            cls.GRADUAL
        ]
    
    @classmethod
    def get_preset_names(cls):
        """Get list of preset names"""
        return [preset['name'] for preset in cls.get_all_presets()]
