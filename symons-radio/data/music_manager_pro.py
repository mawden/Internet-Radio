import os
import glob
import re

def rename_music_files():
    # 1. Preview the first 5 files
    files = sorted(glob.glob("*.mp3"))
    if not files:
        print("No .mp3 files found.")
        return

    print("\n--- DIRECTORY PREVIEW (First 5 files) ---")
    for f in files[:5]:
        print(f"  > {f}")
    
    # 2. Selection Menu
    print("\nSelect the current filename format:")
    print("1. Artist - Track.mp3")
    print("2. Artist_-_Track.mp3")
    print("3. Artist - Artist   Track.mp3 (3 spaces)")
    print("4. Artist - .nn.Track.mp3 (where nn is 01-99)")
    print("U. UNDO last operation using rename_log.txt")
    
    choice = input("\nEnter choice (1, 2, 3, 4, or U): ").upper()

    # --- UNDO LOGIC ---
    if choice == 'U':
        if not os.path.exists("rename_log.txt"):
            print("No log file found to undo.")
            return
        with open("rename_log.txt", "r") as f:
            lines = f.readlines()
        
        for line in lines:
            old_name, new_name = line.strip().split(" -> ")
            if os.path.exists(new_name):
                os.rename(new_name, old_name)
                print(f"Reverted: {new_name} -> {old_name}")
        os.remove("rename_log.txt")
        print("Undo complete. Log deleted.")
        return

    # --- RENAMING LOGIC ---
    count = 0
    first_run = True
    rename_history = []

    for filename in files:
        new_name = None
        if choice == '1':
            if " - " in filename: new_name = filename.split(" - ", 1)[1]
        elif choice == '2':
            if "_-_" in filename: new_name = filename.split("_-_", 1)[1]
        elif choice == '3':
            if "   " in filename: new_name = filename.split("   ", 1)[1]
        elif choice == '4':
            match = re.search(r'\.\d{2}\.(.*)', filename)
            if match: new_name = match.group(1)

        if new_name:
            if first_run:
                print(f"\n--- TEST RUN ---")
                print(f"Original: {filename}")
                print(f"Proposed: {new_name}")
                confirm = input("\nDoes this look correct? (y/n): ").lower()
                if confirm != 'y':
                    print("Aborting.")
                    return
                first_run = False

            try:
                os.rename(filename, new_name)
                rename_history.append(f"{filename} -> {new_name}")
                print(f"Renamed: {filename} -> {new_name}")
                count += 1
            except FileExistsError:
                print(f"Skipping: {new_name} already exists.")

    # Save log for Undo
    if rename_history:
        with open("rename_log.txt", "w") as f:
            f.write("\n".join(rename_history))
        print(f"\nDone! Renamed {count} files. Log saved to 'rename_log.txt'.")

if __name__ == "__main__":
    rename_music_files()