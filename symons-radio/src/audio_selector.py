"""
audio_selector.py
-----------------
Cross-platform audio device enumeration and VLC instance factory.
Supports Linux (ALSA), Windows (mmdevapi) and macOS (auhal).

Usage:
    from audio_selector import get_audio_devices, create_vlc_instance, AudioSelectorFrame

    # Get devices
    devices = get_audio_devices()

    # Create a VLC instance for a chosen device
    player = create_vlc_instance(devices[0])

    # Embed the Tkinter selector widget in your app
    selector = AudioSelectorFrame(parent, on_change_callback)
"""

import platform
import subprocess
import tkinter as tk
from tkinter import ttk

try:
    import vlc
except ImportError:
    vlc = None


# ---------------------------------------------------------------------------
# Platform detection
# ---------------------------------------------------------------------------

def get_platform():
    """Return 'linux', 'windows' or 'macos'."""
    s = platform.system().lower()
    if s == 'linux':
        return 'linux'
    elif s == 'windows':
        return 'windows'
    elif s == 'darwin':
        return 'macos'
    return 'linux'  # safe fallback


# ---------------------------------------------------------------------------
# Audio device enumeration
# ---------------------------------------------------------------------------

def _get_devices_pulse():
    """Enumerate PulseAudio/PipeWire sinks via pactl list sinks."""
    devices = []
    try:
        result = subprocess.run(
            ['pactl', 'list', 'sinks'],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode != 0:
            return []
        current_name = None
        current_desc = None
        for line in result.stdout.splitlines():
            stripped = line.strip()
            if stripped.startswith('Name:'):
                current_name = stripped.split(':', 1)[1].strip()
            elif stripped.startswith('Description:'):
                current_desc = stripped.split(':', 1)[1].strip()
                if current_name and current_desc:
                    devices.append({
                        'label': current_desc,
                        'sink_name': current_name,
                        'output_type': 'pulse',
                        'platform': 'linux',
                    })
                current_name = None
                current_desc = None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return []
    return devices


def _get_devices_alsa():
    """Enumerate raw ALSA playback devices via aplay -l (fallback when PulseAudio/PipeWire unavailable)."""
    devices = []
    try:
        result = subprocess.run(
            ['aplay', '-l'],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.splitlines():
            if line.startswith('card'):
                # Format: card N: ShortName [Card Long Name], device N: Dev Short [Dev Long Name]
                try:
                    card_part, rest = line.split(':', 1)
                    card_num = card_part.strip().split()[-1]

                    # Split on ', device N:' to separate card info from device info
                    import re
                    dev_match = re.search(r',\s*device\s+(\d+):\s*(.+)', rest)
                    if dev_match:
                        device_num = dev_match.group(1)
                        dev_rest = dev_match.group(2)
                        if '[' in dev_rest and ']' in dev_rest:
                            dev_friendly = dev_rest[dev_rest.index('[') + 1: dev_rest.index(']')]
                        else:
                            dev_friendly = dev_rest.strip()
                    else:
                        device_num = '0'
                        brackets = re.findall(r'\[([^\]]+)\]', rest)
                        dev_friendly = brackets[0] if brackets else rest.strip().split(',')[0].strip()

                    card_brackets = re.findall(r'\[([^\]]+)\]', rest.split(',')[0])
                    card_name = card_brackets[0] if card_brackets else f'Card {card_num}'

                    label = f'{dev_friendly} ({card_name})'
                    alsa_key = f'plughw:{card_num},{device_num}'

                    devices.append({
                        'label': label,
                        'card': card_num,
                        'device': device_num,
                        'alsa_key': alsa_key,
                        'output_type': 'alsa',
                        'platform': 'linux',
                    })
                except (ValueError, IndexError):
                    continue
    except (FileNotFoundError, subprocess.TimeoutExpired):
        devices.append({
            'label': 'System Default',
            'card': '0',
            'device': '0',
            'alsa_key': 'default',
            'output_type': 'alsa',
            'platform': 'linux',
        })
    return devices


def _get_devices_linux():
    """Return Linux audio output devices, preferring PulseAudio/PipeWire sinks over raw ALSA."""
    pulse = _get_devices_pulse()
    if pulse:
        return pulse
    return _get_devices_alsa()


def _get_devices_windows():
    """Enumerate Windows audio devices via PowerShell."""
    devices = []
    try:
        ps_cmd = (
            'Get-AudioDevice -List | '
            'Where-Object {$_.Type -eq "Playback"} | '
            'Select-Object -ExpandProperty Name'
        )
        result = subprocess.run(
            ['powershell', '-Command', ps_cmd],
            capture_output=True, text=True, timeout=10
        )
        names = [l.strip() for l in result.stdout.splitlines() if l.strip()]
        for name in names:
            devices.append({
                'label': name,
                'device_name': name,
                'platform': 'windows',
            })
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    if not devices:
        # Fallback: just offer the system default
        devices.append({
            'label': 'System Default',
            'device_name': '',
            'platform': 'windows',
        })
    return devices


def _get_devices_macos():
    """Enumerate macOS audio devices via system_profiler."""
    devices = []
    try:
        result = subprocess.run(
            ['system_profiler', 'SPAudioDataType', '-json'],
            capture_output=True, text=True, timeout=10
        )
        import json
        data = json.loads(result.stdout)
        items = data.get('SPAudioDataType', [])
        for item in items:
            name = item.get('_name', '')
            if name:
                devices.append({
                    'label': name,
                    'device_name': name,
                    'platform': 'macos',
                })
    except Exception:
        pass

    if not devices:
        devices.append({
            'label': 'System Default',
            'device_name': '',
            'platform': 'macos',
        })
    return devices


def get_audio_devices():
    """
    Return a list of audio output device dicts for the current platform.

    Each dict always contains:
        'label'    (str)  — human-readable name for display
        'platform' (str)  — 'linux' | 'windows' | 'macos'

    Linux dicts also contain:
        'card'     (str)  — ALSA card number
        'alsa_key' (str)  — e.g. 'sysdefault:CARD=0'

    Windows / macOS dicts also contain:
        'device_name' (str) — device name string
    """
    p = get_platform()
    if p == 'linux':
        return _get_devices_linux()
    elif p == 'windows':
        return _get_devices_windows()
    else:
        return _get_devices_macos()


# ---------------------------------------------------------------------------
# VLC instance factory
# ---------------------------------------------------------------------------

def create_vlc_instance(device: dict):
    """
    Create and return a configured vlc.Instance for the given device dict.

    Args:
        device: one of the dicts returned by get_audio_devices()

    Returns:
        vlc.Instance ready to create media players, or None if vlc is unavailable.
    """
    if vlc is None:
        print("python-vlc is not installed.")
        return None

    args = []
    p = device.get('platform', get_platform())
    if p == 'linux':
        output_type = device.get('output_type', 'pulse')
        if output_type == 'pulse':
            sink = device.get('sink_name', '')
            if sink:
                subprocess.run(
                    ['pactl', 'set-default-sink', sink],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            args.append('--aout=pulse')
        else:
            args.append('--aout=alsa')
            args.append(f'--alsa-audio-device={device.get("alsa_key", "default")}')
    elif p == 'windows':
        args.append('--aout=mmdevapi')
        name = device.get('device_name', '')
        if name:
            args.append(f'--mmdevapi-audio-device={name}')
    elif p == 'macos':
        args.append('--aout=auhal')
        name = device.get('device_name', '')
        if name:
            args.append(f'--auhal-audio-device={name}')

    return vlc.Instance(*args)


def create_player_for_device(url: str, device: dict):
    """
    Convenience: create a VLC instance, load a URL and return the player.

    Args:
        url:    stream URL (e.g. 'http://stream.example.com/radio')
        device: device dict from get_audio_devices()

    Returns:
        (instance, player) tuple, or (None, None) on failure.
    """
    instance = create_vlc_instance(device)
    if instance is None:
        return None, None
    media = instance.media_new(url)
    player = instance.media_player_new()
    player.set_media(media)
    return instance, player


# ---------------------------------------------------------------------------
# Tkinter widget
# ---------------------------------------------------------------------------

class AudioSelectorFrame(tk.LabelFrame):
    """
    A self-contained Tkinter LabelFrame containing radio buttons for each
    detected audio output device.

    Example
    -------
        def on_audio_change(device):
            print("Selected:", device['label'])

        frame = AudioSelectorFrame(root, on_change=on_audio_change)
        frame.pack(padx=10, pady=10, fill='x')

        # Get currently selected device dict
        current = frame.selected_device()
    """

    def __init__(self, parent, on_change=None, **kwargs):
        kwargs.setdefault('text', 'Audio Output')
        kwargs.setdefault('padx', 8)
        kwargs.setdefault('pady', 6)
        super().__init__(parent, **kwargs)

        self._on_change = on_change
        self._devices = get_audio_devices()
        self._var = tk.StringVar()

        if self._devices:
            self._var.set(self._devices[0]['label'])

        for device in self._devices:
            rb = tk.Radiobutton(
                self,
                text=device['label'],
                variable=self._var,
                value=device['label'],
                command=self._on_select,
                anchor='w',
            )
            rb.pack(fill='x', padx=4, pady=1)

        if not self._devices:
            tk.Label(self, text='No audio devices found.', fg='red').pack()

    def _on_select(self):
        if self._on_change:
            self._on_change(self.selected_device())

    def selected_device(self):
        """Return the currently selected device dict, or None."""
        label = self._var.get()
        for d in self._devices:
            if d['label'] == label:
                return d
        return None

    def refresh(self):
        """Re-enumerate audio devices and rebuild the radio buttons."""
        current_label = self._var.get()

        for widget in self.winfo_children():
            widget.destroy()

        self._devices = get_audio_devices()

        # Restore previous selection if device still exists, else pick first
        labels = [d['label'] for d in self._devices]
        if current_label in labels:
            self._var.set(current_label)
        elif self._devices:
            self._var.set(self._devices[0]['label'])

        for device in self._devices:
            rb = tk.Radiobutton(
                self,
                text=device['label'],
                variable=self._var,
                value=device['label'],
                command=self._on_select,
                anchor='w',
            )
            rb.pack(fill='x', padx=4, pady=1)

        if not self._devices:
            tk.Label(self, text='No audio devices found.', fg='red').pack()


# ---------------------------------------------------------------------------
# Quick self-test
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    print(f"Platform : {get_platform()}")
    print(f"VLC aout : {_vlc_aout_flag()}")
    print("\nDetected audio devices:")
    for i, d in enumerate(get_audio_devices()):
        print(f"  [{i}] {d}")

    # Show a simple Tkinter demo window
    root = tk.Tk()
    root.title('Audio Selector Demo')

    def on_change(device):
        status.config(text=f"Selected: {device['label']}")

    AudioSelectorFrame(root, on_change=on_change).pack(
        padx=12, pady=12, fill='x'
    )
    status = tk.Label(root, text='Choose an output device above.')
    status.pack(pady=(0, 12))
    root.mainloop()
