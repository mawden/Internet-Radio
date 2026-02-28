"""
Widget Position Inspector
Runs the app and captures all widget positions using winfo_x() and winfo_y()
"""

import tkinter as tk
import sys
import os

# Add src directory to Python path
script_dir = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(script_dir, 'src')
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

os.chdir(script_dir)


def get_all_widgets(widget, level=0):
    """Recursively get all widgets and their children"""
    widgets = []

    try:
        # Get widget info
        widget.update_idletasks()  # Ensure geometry is calculated

        widget_info = {
            'widget': widget,
            'class': widget.winfo_class(),
            'name': str(widget),
            'level': level,
            'x': widget.winfo_x(),
            'y': widget.winfo_y(),
            'rootx': widget.winfo_rootx(),
            'rooty': widget.winfo_rooty(),
            'width': widget.winfo_width(),
            'height': widget.winfo_height(),
            'manager': '',
        }

        # Try to get geometry manager info
        try:
            grid_info = widget.grid_info()
            if grid_info:
                widget_info['manager'] = f"grid(row={grid_info.get('row')}, col={grid_info.get('column')})"
        except:
            pass

        try:
            pack_info = widget.pack_info()
            if pack_info:
                widget_info['manager'] = f"pack(side={pack_info.get('side')})"
        except:
            pass

        try:
            place_info = widget.place_info()
            if place_info:
                widget_info['manager'] = f"place(x={place_info.get('x')}, y={place_info.get('y')})"
        except:
            pass

        widgets.append(widget_info)

        # Get children
        for child in widget.winfo_children():
            widgets.extend(get_all_widgets(child, level + 1))

    except Exception as e:
        print(f"Error processing widget: {e}")

    return widgets


def save_widget_positions(widgets, filename):
    """Save widget positions to file"""
    with open(filename, 'w') as f:
        f.write("=" * 100 + "\n")
        f.write("WIDGET POSITIONS REPORT\n")
        f.write("=" * 100 + "\n\n")

        f.write(f"{'Level':<6} {'Class':<20} {'X':<6} {'Y':<6} {'RootX':<7} {'RootY':<7} {'Width':<7} {'Height':<7} {'Manager':<30}\n")
        f.write("-" * 100 + "\n")

        for w in widgets:
            indent = "  " * w['level']
            f.write(f"{w['level']:<6} {indent}{w['class']:<{20-len(indent)}} "
                   f"{w['x']:<6} {w['y']:<6} {w['rootx']:<7} {w['rooty']:<7} "
                   f"{w['width']:<7} {w['height']:<7} {w['manager']:<30}\n")

        f.write("\n" + "=" * 100 + "\n")
        f.write("DETAILED WIDGET LIST\n")
        f.write("=" * 100 + "\n\n")

        for w in widgets:
            indent = "  " * w['level']
            f.write(f"{indent}[{w['class']}] {w['name']}\n")
            f.write(f"{indent}  Position: x={w['x']}, y={w['y']} | Root: x={w['rootx']}, y={w['rooty']}\n")
            f.write(f"{indent}  Size: {w['width']}x{w['height']}\n")
            if w['manager']:
                f.write(f"{indent}  Manager: {w['manager']}\n")
            f.write("\n")

        f.write(f"\nTotal widgets: {len(widgets)}\n")

    print(f"Widget positions saved to: {filename}")


def main():
    # Import and create app
    from radio_app import RadioPlayerApp

    root = tk.Tk()
    app = RadioPlayerApp(root)

    # Schedule widget inspection after UI is fully built
    def inspect_widgets():
        print("Inspecting widget positions...")
        root.update_idletasks()

        widgets = get_all_widgets(root)

        output_file = os.path.join(script_dir, 'widget_positions.txt')
        save_widget_positions(widgets, output_file)

        print(f"Found {len(widgets)} widgets")
        print(f"Positions saved to: {output_file}")

    # Run inspection after 2 seconds to ensure UI is fully rendered
    root.after(2000, inspect_widgets)

    # Run the app
    app.run()


if __name__ == "__main__":
    main()
