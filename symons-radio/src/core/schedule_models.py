"""
Symon's Internet Radio Player v4.0.0 - Schedule Models
Data models for scheduled recording/playback actions
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid


@dataclass
class Schedule:
    """Represents a scheduled action (play/record/both)"""
    
    id: str
    time: str  # HH:MM format
    station: str
    action: str  # 'play', 'record', or 'both'
    duration: int  # minutes
    days: List[str] = field(default_factory=list)  # ['Mon', 'Tue', etc.] or empty for every day
    alarm_clock: bool = False
    enabled: bool = True
    
    # Alarm clock settings
    alarm_wakeup_minutes: int = 10  # Gradual volume increase time
    alarm_target_volume: int = 50  # Target volume for alarm
    
    # Metadata
    created_at: Optional[datetime] = None
    last_run: Optional[datetime] = None
    
    def __post_init__(self):
        """Validate schedule data"""
        if self.action not in ['play', 'record', 'both']:
            raise ValueError(f"Invalid action: {self.action}")
        
        if not self._is_valid_time_format(self.time):
            raise ValueError(f"Invalid time format: {self.time}")
        
        if self.duration <= 0:
            raise ValueError(f"Duration must be positive: {self.duration}")
        
        valid_days = {'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'}
        for day in self.days:
            if day not in valid_days:
                raise ValueError(f"Invalid day: {day}")
    
    @staticmethod
    def _is_valid_time_format(time_str: str) -> bool:
        """Check if time string is valid HH:MM format"""
        try:
            parts = time_str.split(':')
            if len(parts) != 2:
                return False
            hour, minute = int(parts[0]), int(parts[1])
            return 0 <= hour <= 23 and 0 <= minute <= 59
        except:
            return False
    
    def should_run_today(self, current_day: str) -> bool:
        """
        Check if schedule should run on given day.
        
        Args:
            current_day: Day name ('Mon', 'Tue', etc.)
            
        Returns:
            True if schedule should run
        """
        if not self.enabled:
            return False
        
        # Empty days list means run every day
        if not self.days:
            return True
        
        return current_day in self.days
    
    def matches_current_time(self, current_time: str) -> bool:
        """
        Check if schedule matches current time.
        
        Args:
            current_time: Current time in HH:MM format
            
        Returns:
            True if times match
        """
        return self.time == current_time
    
    def get_days_display(self) -> str:
        """
        Get human-readable days string.
        
        Returns:
            Days string (e.g., "Mon, Wed, Fri" or "Every Day")
        """
        if not self.days:
            return "Every Day"
        return ", ".join(self.days)
    
    def get_action_display(self) -> str:
        """Get human-readable action string"""
        actions = {
            'play': 'Play',
            'record': 'Record',
            'both': 'Play & Record'
        }
        return actions.get(self.action, self.action.capitalize())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        data = {
            'id': self.id,
            'time': self.time,
            'station': self.station,
            'action': self.action,
            'duration': self.duration,
            'days': self.days,
            'alarm_clock': self.alarm_clock,
            'enabled': self.enabled,
            'alarm_wakeup_minutes': self.alarm_wakeup_minutes,
            'alarm_target_volume': self.alarm_target_volume
        }
        
        if self.created_at:
            data['created_at'] = self.created_at.isoformat()
        if self.last_run:
            data['last_run'] = self.last_run.isoformat()
        
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Schedule':
        """Create schedule from dictionary"""
        # Parse dates if present
        created_at = None
        if 'created_at' in data:
            try:
                created_at = datetime.fromisoformat(data['created_at'])
            except:
                pass
        
        last_run = None
        if 'last_run' in data:
            try:
                last_run = datetime.fromisoformat(data['last_run'])
            except:
                pass
        
        # Generate ID if missing
        schedule_id = data.get('id', str(uuid.uuid4())[:6])
        
        return cls(
            id=schedule_id,
            time=data['time'],
            station=data['station'],
            action=data['action'],
            duration=data['duration'],
            days=data.get('days', []),
            alarm_clock=data.get('alarm_clock', False),
            enabled=data.get('enabled', True),
            alarm_wakeup_minutes=data.get('alarm_wakeup_minutes', 10),
            alarm_target_volume=data.get('alarm_target_volume', 50),
            created_at=created_at,
            last_run=last_run
        )
    
    @staticmethod
    def generate_id() -> str:
        """Generate a unique 6-character ID"""
        return str(uuid.uuid4())[:6]
    
    def __str__(self) -> str:
        """String representation"""
        return f"Schedule({self.time}, {self.station}, {self.action}, {self.duration}min)"
    
    def __repr__(self) -> str:
        """Detailed representation"""
        return f"Schedule(id='{self.id}', time='{self.time}', station='{self.station}', " \
               f"action='{self.action}', duration={self.duration}, days={self.days})"


@dataclass
class ScheduleStatus:
    """Current status of schedule system"""
    is_running: bool = False
    current_schedule_id: Optional[str] = None
    last_check_time: Optional[datetime] = None
    next_schedule_time: Optional[str] = None
    next_schedule_station: Optional[str] = None
    
    def get_status_text(self) -> str:
        """Get human-readable status"""
        if not self.is_running:
            return "Schedule system stopped"
        
        if self.current_schedule_id:
            return f"Executing schedule: {self.current_schedule_id}"
        
        if self.next_schedule_time:
            return f"Next: {self.next_schedule_time} - {self.next_schedule_station}"
        
        return "Monitoring schedules"
