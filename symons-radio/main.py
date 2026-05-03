"""
Symon's Internet Radio Player v4.0.0 - Entry Point
"""

import tkinter as tk
import sys
import os


def main():
    """Main entry point"""
    
    # Add src directory to Python path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    src_dir = os.path.join(script_dir, 'src')
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    # Add Apps/Common to path for shared modules (nas_path_manager etc.)
    # symons-radio/ -> Internet Radio/ -> Apps/
    _apps_dir = os.path.dirname(os.path.dirname(script_dir))
    _common_dir = os.path.join(_apps_dir, 'Common')
    if os.path.isdir(_common_dir) and _common_dir not in sys.path:
        sys.path.insert(0, _common_dir)
    
    # Change to script directory
    os.chdir(script_dir)
    print(f"Working directory: {script_dir}")
    
    # Check Python version
    if sys.version_info < (3, 7):
        print("ERROR: Python 3.7 or higher required")
        sys.exit(1)
    
    # Check for required modules
    try:
        import vlc
    except ImportError:
        print("ERROR: python-vlc not installed")
        print("Install with: pip install python-vlc")
        sys.exit(1)
    
    # Import application
    try:
        from radio_app import RadioPlayerApp
    except ImportError as e:
        print(f"ERROR: Failed to import application: {e}")
        sys.exit(1)
    
    # Create root window
    root = tk.Tk()
    
    # Create application
    try:
        app = RadioPlayerApp(root)
    except Exception as e:
        print(f"ERROR: Failed to initialize application: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # Setup shutdown handler
    def on_closing():
        """Handle window close"""
        app.shutdown()
        root.destroy()
        os._exit(0)  # Force immediate exit

    root.protocol("WM_DELETE_WINDOW", on_closing)

    # Run application
    try:
        app.run()
    except KeyboardInterrupt:
        print("\nShutting down...")
        app.shutdown()
    except Exception as e:
        print(f"ERROR: Application crashed: {e}")
        import traceback
        traceback.print_exc()
        app.shutdown()
        sys.exit(1)

    # Force exit (handles any lingering threads)
    os._exit(0)


if __name__ == "__main__":
    main()
