# Developer Documentation - v4.0.0

## Architecture Overview

### Design Philosophy

v4.0.0 follows clean architecture principles with strict separation of concerns:

```
┌─────────────────────────────────────┐
│         UI Layer (Tkinter)          │  Presentation
│  PlayerUI, LibraryUI, ScheduleUI    │
└──────────────┬──────────────────────┘
               │ Callbacks
┌──────────────▼──────────────────────┐
│     Application Layer (Logic)       │  Coordination
│         RadioPlayerApp              │
└──────────────┬──────────────────────┘
               │ Method Calls
┌──────────────▼──────────────────────┐
│      Core Layer (Business)          │  Domain Logic
│  StationManager, Recorder, etc.     │
└─────────────────────────────────────┘
```

**Key Principles:**
- UI knows nothing about VLC, FFmpeg, or business logic
- Core knows nothing about Tkinter or UI
- Application coordinates between layers
- Communication via callbacks and method calls

## Module Structure

### Core Logic (12 modules)

**constants.py**
- Configuration values
- Colors, fonts, sizes
- File paths
- Default settings

**utils.py**
- Pure helper functions
- No state, no side effects
- Reusable across modules

**models.py**
- Data structures (Station, StationFilter)
- Dataclasses with methods
- Type-safe representations

**default_stations.py**
- Built-in station definitions
- Genre categories
- Auto-detection logic

**station_manager.py**
- Station CRUD operations
- JSON persistence
- Favorites management
- Import/export

**metadata_parser.py**
- VLC metadata extraction
- Station-specific parsing
- Metadata caching

**recorder.py**
- FFmpeg integration
- Reconnection logic
- Duration limits
- Status callbacks

**track_info.py**
- Track logging during recording
- Timestamp tracking
- File I/O

**audio_processor.py**
- ID3 tag operations
- FFmpeg audio manipulation
- Duration detection

**schedule_models.py**
- Schedule data structures
- Validation logic
- Day matching

**scheduler.py**
- Background schedule checking
- Execution coordination
- Cooldown management

**alarm_clock.py**
- Gradual volume control
- Wake-up presets
- Thread-based timing

### UI Components (7 modules)

**ui_base.py**
- Base class for all UI components
- Widget factories
- Common dialogs
- Registry pattern

**player_ui.py**
- Main player interface
- Station selection
- Playback controls
- Metadata display

**library_ui.py**
- Recording list
- Treeview management
- Play/delete operations

**schedule_ui.py**
- Schedule list
- Add/edit/delete
- Active indicators

**error_handler.py**
- Centralized error management
- User-friendly messages
- Error counting

**progress_dialog.py**
- Modal progress display
- Indeterminate/determinate modes

**tooltips.py**
- Hover tooltip system
- Common tooltip texts

**keyboard_shortcuts.py**
- Global keyboard bindings
- Platform detection

**dialogs.py**
- About dialog
- Help dialog (multi-tab)

### Integration (2 modules)

**radio_app.py**
- Main application class
- Component initialization
- Event coordination
- State management

**main.py**
- Entry point
- Dependency validation
- Error handling

## Key Design Patterns

### 1. Callback Pattern

**Why:** Decouples UI from business logic

**Example:**
```python
# In recorder.py
def start_recording(self, 
                   check_playing_callback: Callable,
                   status_callback: Callable):
    # Recorder doesn't know about VLC or UI
    # It just calls these callbacks
    if check_playing_callback():
        status_callback("Recording...", "red")
```

**Usage:**
```python
# In radio_app.py
recorder.start_recording(
    check_playing_callback=self._is_stream_playing,
    status_callback=self._update_recording_status
)
```

### 2. Registry Pattern

**Why:** Centralized widget management

**Example:**
```python
# In ui_base.py
class BaseUIComponent:
    def register_widget(self, name: str, widget):
        self.widgets[name] = widget
    
    def get_widget(self, name: str):
        return self.widgets.get(name)
```

**Usage:**
```python
self.register_widget('play_btn', button)
# Later...
btn = self.get_widget('play_btn')
btn.config(state='disabled')
```

### 3. Dataclass Pattern

**Why:** Type-safe data structures

**Example:**
```python
@dataclass
class Station:
    name: str
    url: str
    genre: str = "Rock"
    is_favorite: bool = False
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @staticmethod
    def from_dict(data: Dict) -> 'Station':
        return Station(**data)
```

### 4. Singleton Pattern

**Why:** Single instance for managers

**Example:**
```python
class StationManager:
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super().__new__(cls)
        return cls._instance
```

## Adding New Features

### Adding a New UI Component

```python
# 1. Create module: my_feature_ui.py
from ui_base import BaseUIComponent

class MyFeatureUI(BaseUIComponent):
    def __init__(self, parent, logger=None):
        super().__init__(parent, logger)
        self.on_action = None  # Callback
    
    def build(self):
        # Create UI widgets
        btn = self.create_button(
            self.parent, 
            "Action", 
            self._on_action_clicked
        )
        btn.pack()
        self.register_widget('action_btn', btn)
    
    def _on_action_clicked(self):
        if self.on_action:
            self.on_action()

# 2. Integrate in radio_app.py
def _init_ui(self):
    # ... existing code ...
    
    # Add new tab
    self.my_feature_frame = ttk.Frame(self.notebook)
    self.notebook.add(self.my_feature_frame, text='My Feature')
    
    # Build UI
    from my_feature_ui import MyFeatureUI
    self.my_feature_ui = MyFeatureUI(
        self.my_feature_frame, 
        logger=self.log
    )
    self.my_feature_ui.set_callbacks(
        on_action=self._handle_my_action
    )
    self.my_feature_ui.build()

# 3. Add handler
def _handle_my_action(self):
    try:
        # Handle the action
        self.log("Action executed", "INFO")
    except Exception as e:
        self.error_handler.handle_error(e, "executing action")
```

### Adding a New Core Module

```python
# 1. Create module: my_feature.py
from typing import Optional, Callable

class MyFeature:
    """
    Description of what this module does.
    """
    
    def __init__(self, logger: Optional[Callable] = None):
        self.logger = logger
    
    def do_something(self, param: str) -> bool:
        """
        Do something useful.
        
        Args:
            param: Parameter description
            
        Returns:
            True if successful
        """
        try:
            # Implementation
            if self.logger:
                self.logger(f"Did something with {param}", "INFO")
            return True
        except Exception as e:
            if self.logger:
                self.logger(f"Error: {e}", "ERROR")
            return False

# 2. Initialize in radio_app.py
def _init_core_components(self):
    # ... existing code ...
    
    from my_feature import MyFeature
    self.my_feature = MyFeature(logger=self.log)

# 3. Use it
def some_method(self):
    if self.my_feature.do_something("test"):
        self.log("Success!", "INFO")
```

### Adding a Keyboard Shortcut

```python
# In radio_app.py
def _start_systems(self):
    # ... existing code ...
    
    # Setup shortcuts
    from keyboard_shortcuts import KeyboardShortcuts
    self.shortcuts = KeyboardShortcuts(self.root, logger=self.log)
    
    # Register new shortcut
    self.shortcuts.register_shortcut(
        '<Control-n>',  # Key combination
        self._my_new_action,  # Callback
        "My new action"  # Description
    )
```

## Threading Guidelines

### Background Operations

**Rule:** Never block the UI thread

**Good:**
```python
def long_operation(self):
    def worker():
        # Do long operation
        result = process_data()
        # Update UI via root.after
        self.root.after(0, lambda: self._update_ui(result))
    
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
```

**Bad:**
```python
def long_operation(self):
    # This blocks UI!
    result = process_data()  # Takes 5 seconds
    self._update_ui(result)
```

### UI Updates from Threads

**Rule:** Always use `root.after()` for UI updates from threads

**Good:**
```python
# In background thread
def _worker_thread(self):
    data = fetch_data()
    # Schedule UI update on main thread
    self.root.after(0, lambda: self._update_display(data))
```

**Bad:**
```python
# In background thread
def _worker_thread(self):
    data = fetch_data()
    # Direct UI update - CRASH!
    self.label.config(text=data)
```

### Thread Lifecycle

**Rule:** Always clean up threads

```python
class MyClass:
    def __init__(self):
        self._thread_active = False
        self._thread = None
    
    def start(self):
        self._thread_active = True
        self._thread = threading.Thread(
            target=self._worker,
            daemon=True
        )
        self._thread.start()
    
    def stop(self):
        self._thread_active = False
        if self._thread:
            self._thread.join(timeout=5)
    
    def _worker(self):
        while self._thread_active:
            # Do work
            time.sleep(1)
```

## Error Handling Guidelines

### Use ErrorHandler

**Good:**
```python
try:
    result = risky_operation()
except Exception as e:
    self.error_handler.handle_error(
        e,
        context="performing operation",
        show_dialog=True
    )
```

**Bad:**
```python
try:
    result = risky_operation()
except Exception as e:
    print(f"Error: {e}")  # User never sees this
```

### Provide Context

**Good:**
```python
self.error_handler.handle_error(
    e,
    context="loading stations from disk",
    show_dialog=True
)
# User sees: "Error loading stations from disk: [details]"
```

**Bad:**
```python
self.error_handler.handle_error(e)
# User sees: "Error: [technical details]"
```

## Testing Guidelines

### Unit Testing

```python
# test_station_manager.py
import unittest
from station_manager import StationManager
from models import Station

class TestStationManager(unittest.TestCase):
    def setUp(self):
        self.manager = StationManager(
            stations_file=":memory:",  # In-memory
            logger=None
        )
    
    def test_add_station(self):
        station = Station("Test", "http://test.com")
        result = self.manager.add_station(station)
        self.assertTrue(result)
        self.assertEqual(len(self.manager.get_all_stations()), 1)
    
    def test_get_station(self):
        station = Station("Test", "http://test.com")
        self.manager.add_station(station)
        retrieved = self.manager.get_station("Test")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "Test")
```

### Integration Testing

```python
# test_integration.py
import unittest
from radio_app import RadioPlayerApp
import tkinter as tk

class TestIntegration(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.app = RadioPlayerApp(self.root)
    
    def tearDown(self):
        self.app.shutdown()
        self.root.destroy()
    
    def test_play_station(self):
        # Test playing first station
        stations = self.app.station_manager.get_all_stations()
        if stations:
            self.app.play_station(stations[0].name)
            self.assertTrue(self.app.is_playing)
    
    def test_record_without_playing(self):
        # Should not allow recording without playback
        self.app.start_recording()
        self.assertFalse(self.app.is_recording)
```

## Performance Optimization

### Lazy Loading

```python
# Good: Load on demand
class MyComponent:
    def __init__(self):
        self._heavy_data = None
    
    def get_data(self):
        if self._heavy_data is None:
            self._heavy_data = load_heavy_data()
        return self._heavy_data
```

### Caching

```python
# Good: Cache expensive operations
from functools import lru_cache

@lru_cache(maxsize=128)
def expensive_operation(param: str) -> str:
    # Expensive computation
    return result
```

### Efficient Updates

```python
# Good: Batch UI updates
def update_many_items(self, items):
    # Disable updates
    self.tree.config(state='disabled')
    
    # Batch update
    for item in items:
        self.tree.insert('', 'end', text=item)
    
    # Re-enable
    self.tree.config(state='normal')
```

## Code Style

### Type Hints

```python
# Good: Full type hints
def process_data(
    input_data: List[str],
    options: Optional[Dict[str, Any]] = None
) -> Tuple[bool, str]:
    ...
```

### Docstrings

```python
# Good: Complete docstring
def complex_function(param1: str, param2: int) -> bool:
    """
    Brief description of what the function does.
    
    Longer explanation if needed, describing behavior,
    edge cases, and important notes.
    
    Args:
        param1: Description of param1
        param2: Description of param2
        
    Returns:
        True if successful, False otherwise
        
    Raises:
        ValueError: If param2 is negative
    """
```

### Naming

```python
# Good: Clear, descriptive names
def calculate_recording_duration(start_time: float, end_time: float) -> int:
    ...

# Bad: Cryptic abbreviations
def calc_rec_dur(st: float, et: float) -> int:
    ...
```

## Debugging Tips

### Enable Debug Logging

```python
# In constants.py
LOG_LEVEL = "DEBUG"  # Instead of "INFO"
```

### Use Log Tab

All logs appear in the Log tab in real-time. Check there first for errors.

### Breakpoints

```python
# Add breakpoints for debugging
def problematic_function(self):
    import pdb; pdb.set_trace()  # Debugger stops here
    # ... rest of function
```

### Check Thread States

```python
import threading
print(f"Active threads: {threading.active_count()}")
for thread in threading.enumerate():
    print(f"  {thread.name}: {thread.is_alive()}")
```

## Common Pitfalls

### 1. Direct UI Updates from Threads

**Problem:**
```python
# In thread - WRONG!
self.label.config(text="Updated")
```

**Solution:**
```python
# In thread - CORRECT
self.root.after(0, lambda: self.label.config(text="Updated"))
```

### 2. Circular Imports

**Problem:**
```python
# module_a.py
from module_b import ClassB

# module_b.py
from module_a import ClassA  # Circular!
```

**Solution:**
```python
# Use import inside function
def method(self):
    from module_b import ClassB  # Local import
    obj = ClassB()
```

### 3. Mutable Default Arguments

**Problem:**
```python
def function(items=[]):  # WRONG! Mutable default
    items.append("new")
    return items
```

**Solution:**
```python
def function(items=None):  # CORRECT
    if items is None:
        items = []
    items.append("new")
    return items
```

## Contributing

When adding features:

1. Follow existing patterns
2. Add type hints
3. Write docstrings
4. Handle errors properly
5. Log important events
6. Update documentation
7. Test thoroughly

---

**Questions?** Check the code - it's well-documented! 📚
