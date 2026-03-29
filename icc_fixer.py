import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import tkinter.font as tkfont
import pandas as pd
import json
import os
import subprocess
import sys
import re
import threading
import queue
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkinterdnd2 import TkinterDnD, DND_FILES

# Check for pywin32 
try:
    import win32com.client
    import win32gui
    import win32con
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

# Check for ExifTool 
def check_exiftool():
    """Checks if ExifTool is installed in the system."""
    try:
        subprocess.run(["exiftool", "-ver"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except FileNotFoundError:
        return False

# Check image for issues
def check_image(image_path):
    """Checks the image for ICC_Profile and InteropIndex issues."""
    try:
        result = subprocess.run(["exiftool", "-json", "-icc_profile", "-InteropIndex", image_path],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        data = json.loads(result.stdout)
        if not data:
            return None

        tags = data[0]
        has_no_icc = "ICC_Profile" not in tags
        interop_index = str(tags.get("InteropIndex", "")).strip()

        if has_no_icc and interop_index:
            return (image_path, interop_index, str(tags.get("ICC_Profile", "None")))
        return None
    except Exception:
        return None

# Natural sort key function 
def natural_sort_key(item):
    """Sorts items considering numeric and text parts (e.g., 2 before 10)."""
    path = item[0] if isinstance(item, (tuple, list)) else item
    return[int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', path)]

# Get base application path 
def get_base_dir():
    """Returns the directory where the application is running (handles PyInstaller)."""
    return os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))

# Auto-hiding scrollbar 
class AutoScrollbar(ttk.Scrollbar):
    """Scrollbar that hides itself when not needed."""
    def set(self, lo, hi):
        if float(lo) <= 0.0 and float(hi) >= 1.0:
            self.grid_remove()
        else:
            self.grid()
        super().set(lo, hi)

    def pack(self, **kw):
        raise tk.TclError("Only grid() should be used with AutoScrollbar.")

    def place(self, **kw):
        raise tk.TclError("Only grid() should be used with AutoScrollbar.")

# Main Application Class 
class TableApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Batch Image ICC Profile Fixer")
        self.root.geometry("600x650")

        # Grid weights configuration for the main window
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

        # Top Panel 
        self.top_frame = ttk.Frame(root)
        self.top_frame.pack(fill="x", padx=10, pady=10)

        self.btn_open_folder = ttk.Button(self.top_frame, text="Scan Folder", command=self.open_folder_dialog)
        self.btn_open_folder.pack(side="left", padx=5)

        self.btn_open_file = ttk.Button(self.top_frame, text="Open File (.json)", command=self.open_file_dialog)
        self.btn_open_file.pack(side="left", padx=5)

        self.btn_fix = ttk.Button(self.top_frame, text="Fix", command=self.start_fix)
        self.btn_fix.pack(side="right", padx=5)

        # Bottom Panel 
        self.bottom_frame = ttk.Frame(root)
        self.bottom_frame.pack(side="bottom", fill="x", padx=10, pady=10)

        self.btn_deselect = ttk.Button(self.bottom_frame, text="Deselect All", command=self.deselect_all)
        self.btn_deselect.pack(side="left", padx=5)

        self.btn_clear = ttk.Button(self.bottom_frame, text="Clear List", command=self.clear_list)
        self.btn_clear.pack(side="right", padx=5)

        # Progress Bar 
        self.progress_frame = ttk.Frame(root)
        self.lbl_status = ttk.Label(self.progress_frame, text="Waiting...")
        self.lbl_status.pack(side="top", pady=2)
        self.progress_bar = ttk.Progressbar(self.progress_frame, orient="horizontal", mode="determinate")
        self.progress_bar.pack(fill="x", padx=10, pady=5)

        # Table with smart scrollbars 
        self.tree_frame = ttk.Frame(root)
        self.tree_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.tree_frame.grid_rowconfigure(0, weight=1)
        self.tree_frame.grid_columnconfigure(0, weight=1)

        self.tree_scroll_y = AutoScrollbar(self.tree_frame, orient="vertical")
        self.tree_scroll_x = AutoScrollbar(self.tree_frame, orient="horizontal")

        self.tree = ttk.Treeview(
            self.tree_frame,
            yscrollcommand=self.tree_scroll_y.set,
            xscrollcommand=self.tree_scroll_x.set,
            selectmode="extended",
        )

        # Place Treeview and scrollbars 
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.tree_scroll_y.grid(row=0, column=1, sticky="ns")
        self.tree_scroll_x.grid(row=1, column=0, sticky="ew")

        self.tree_scroll_y.config(command=self.tree.yview)
        self.tree_scroll_x.config(command=self.tree.xview)

        # Bindings 
        self.tree.bind("<Double-1>", self.on_row_click)
        self.root.bind("<Key>", self.check_ctrl_a)
        self.root.drop_target_register(DND_FILES)
        self.root.dnd_bind("<<Drop>>", self.on_file_drop)

        # Progress Queue 
        self.progress_queue = queue.Queue()
        self.processed_count = 0
        self.total_count = 0
        self.root.after(100, self.process_queue)

    # UI Methods 
    def toggle_ui(self, state):
        """Enables or disables UI buttons."""
        self.btn_open_file.config(state=state)
        self.btn_open_folder.config(state=state)
        self.btn_fix.config(state=state)
        self.btn_deselect.config(state=state)
        self.btn_clear.config(state=state)

    def clear_list(self):
        """Clears the table list after confirmation."""
        if messagebox.askyesno("Confirmation", "Are you sure you want to clear the list?"):
            for row in self.tree.get_children():
                self.tree.delete(row)

    def deselect_all(self):
        """Deselects all items in the table."""
        self.tree.selection_remove(self.tree.selection())

    def check_ctrl_a(self, event):
        """Selects all items when Ctrl+A is pressed (keycode 65 handles any keyboard layout)."""
        if (event.state & 4) and getattr(event, "keycode", 0) == 65:
            self.tree.selection_set(self.tree.get_children())
            return "break"

    # Process Progress Queue 
    def process_queue(self):
        """Processes messages from the background threads to update the UI."""
        try:
            while True:
                msg, payload = self.progress_queue.get_nowait()
                if msg == "START":
                    self.total_count = payload
                    self.processed_count = 0
                    self.progress_bar["maximum"] = self.total_count
                    self.progress_bar["value"] = 0
                    self.lbl_status.config(text=f"Scanned 0 of {self.total_count} files...")
                elif msg == "PROGRESS":
                    self.processed_count += 1
                    self.progress_bar["value"] = self.processed_count
                    self.lbl_status.config(text=f"Scanned {self.processed_count} of {self.total_count} files...")
                elif msg == "DONE":
                    self.progress_frame.pack_forget()
                    output_data, output_json = payload
                    self.toggle_ui(tk.NORMAL)
                    df = pd.DataFrame(output_data) if output_data else pd.DataFrame(columns=["FilePath", "InteropIndex", "ICC_Profile"])
                    if not output_data:
                        messagebox.showinfo("Result", "No problematic images found.")
                    else:
                        messagebox.showinfo("Done", f"Found {len(output_data)} problematic files.\nSaved to {os.path.basename(output_json)}")
                    self.display_table(df)
                elif msg == "START_FIX":
                    self.total_count = payload
                    self.processed_count = 0
                    self.progress_bar["maximum"] = self.total_count
                    self.progress_bar["value"] = 0
                    self.lbl_status.config(text=f"Fixed 0 of {self.total_count} files...")
                elif msg == "FIX_PROGRESS":
                    self.processed_count += 1
                    self.progress_bar["value"] = self.processed_count
                    self.lbl_status.config(text=f"Fixed {self.processed_count} of {self.total_count} files...")
                elif msg == "DONE_FIX":
                    self.progress_frame.pack_forget()
                    successful_fixes = payload
                    self.toggle_ui(tk.NORMAL)
                    for item in successful_fixes:
                        if self.tree.exists(item):
                            self.tree.delete(item)
                    messagebox.showinfo("Done", f"Successfully fixed {len(successful_fixes)} files.")
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self.process_queue)

    # Fix Files 
    def start_fix(self):
        """Starts the fixing process for selected files."""
        if not check_exiftool():
            messagebox.showerror("Error", "ExifTool not found!")
            return

        profiles_dir = os.path.join(get_base_dir(), "profiles")
        if not os.path.isdir(profiles_dir):
            messagebox.showerror("Error", f"Profiles folder not found: {profiles_dir}")
            return

        selected_items = self.tree.selection() or self.tree.get_children()
        if not selected_items:
            messagebox.showinfo("Info", "Table is empty. No files to fix.")
            return

        choice = messagebox.askyesnocancel("Confirmation", f"Files to fix: {len(selected_items)}\n\nOverwrite original files?\nYes - overwrite originals\nNo - create _fixed copies\nCancel - abort")
        if choice is None:
            return

        replace = choice
        items_to_fix =[(item, *self.tree.item(item, "values")[:2]) for item in selected_items]

        self.toggle_ui(tk.DISABLED)
        self.progress_frame.pack(fill="x", padx=10, pady=5, after=self.top_frame)
        self.progress_bar["value"] = 0

        thread = threading.Thread(target=self.fix_thread, args=(items_to_fix, profiles_dir, replace), daemon=True)
        thread.start()

    def fix_thread(self, items_to_fix, profiles_dir, replace):
        """Executes the fixing process in a separate background thread."""
        self.progress_queue.put(("START_FIX", len(items_to_fix)))
        successful_fixes =[]

        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as executor:
            futures = {
                executor.submit(self.apply_icc_profile, file_path, interop_index, profiles_dir, replace): item
                for item, file_path, interop_index in items_to_fix
            }
            for future in as_completed(futures):
                item = futures[future]
                if future.result():
                    successful_fixes.append(item)
                self.progress_queue.put(("FIX_PROGRESS", None))

        self.progress_queue.put(("DONE_FIX", successful_fixes))

    def apply_icc_profile(self, file_path, interop_index, profiles_dir, replace):
        """Embeds the correct ICC Profile into the image."""
        interop_idx_upper = str(interop_index).strip().upper()
        if "R03" in interop_idx_upper:
            profile_name = "AdobeCompat-v4.icc"
            interop_val = "R03"
        elif "R98" in interop_idx_upper:
            profile_name = "sRGB-v4.icc"
            interop_val = "R98"
        else:
            profile_name = "sRGB-v4.icc"
            interop_val = "R98"

        profile_path = os.path.join(profiles_dir, profile_name)
        if not os.path.isfile(profile_path):
            return False

        cmd =["exiftool", "-m", f"-icc_profile<={profile_path}", f"-InteropIndex={interop_val}"]
        if not replace:
            out_path = f"{os.path.splitext(file_path)[0]}_fixed{os.path.splitext(file_path)[1]}"
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            cmd.extend(["-o", out_path])
        else:
            cmd.append("-overwrite_original")

        cmd.append(file_path)

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            return result.returncode == 0
        except Exception:
            return False

    # Drag-and-Drop 
    def on_file_drop(self, event):
        """Handles file or folder drag-and-drop actions."""
        paths = self.root.tk.splitlist(event.data)
        if not paths:
            return

        if len(paths) == 1 and paths[0].lower().endswith(".json"):
            self.load_json(paths[0])
            return

        valid_extensions = {".png", ".jpg", ".jpeg", ".tiff", ".webp"}
        images_to_scan =[
            os.path.join(root_dir, file)
            for path in paths
            for root_dir, _, files in ([(path, [], os.listdir(path))] if os.path.isdir(path) else[])
            for file in files
            if file.lower().endswith(tuple(valid_extensions))
        ] +[
            path for path in paths
            if os.path.isfile(path) and path.lower().endswith(tuple(valid_extensions))
        ]

        if images_to_scan:
            self.prepare_and_start_scan(images_to_scan, os.path.dirname(images_to_scan[0]))
        else:
            messagebox.showerror("Error", "Drag and drop a .json file or images/folders to scan.")

    # Dialogs 
    def open_file_dialog(self):
        """Opens dialog to select a JSON file."""
        file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        if file_path:
            self.load_json(file_path)

    def open_folder_dialog(self):
        """Opens dialog to select a folder for scanning."""
        folder_path = filedialog.askdirectory(title="Select folder to scan")
        if folder_path:
            valid_extensions = {".png", ".jpg", ".jpeg", ".tiff", ".webp"}
            image_paths =[
                os.path.join(root_dir, file)
                for root_dir, _, files in os.walk(folder_path)
                for file in files
                if file.lower().endswith(tuple(valid_extensions))
            ]
            self.prepare_and_start_scan(image_paths, folder_path)

    # Scanning 
    def prepare_and_start_scan(self, image_paths, save_dir):
        """Prepares the UI and starts the scanning thread."""
        if not check_exiftool() or not image_paths:
            messagebox.showerror("Error", "ExifTool not found or no images to scan.")
            return

        self.progress_frame.pack(fill="x", padx=10, pady=5, after=self.top_frame)
        self.toggle_ui(tk.DISABLED)
        self.lbl_status.config(text="Gathering file list...")
        self.progress_bar["value"] = 0

        thread = threading.Thread(target=self.scan_thread, args=(image_paths, save_dir), daemon=True)
        thread.start()

    def scan_thread(self, image_paths, save_dir):
        """Scans images for issues in a background thread."""
        self.progress_queue.put(("START", len(image_paths)))
        problematic_images =[]

        with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as executor:
            futures = {executor.submit(check_image, path): path for path in image_paths}
            for future in as_completed(futures):
                result = future.result()
                if result:
                    problematic_images.append(result)
                self.progress_queue.put(("PROGRESS", None))

        problematic_images.sort(key=natural_sort_key)
        output_data =[{"FilePath": path, "InteropIndex": idx, "ICC_Profile": profile} for path, idx, profile in problematic_images]

        output_json_path = os.path.join(save_dir, "result_problematic.json")
        try:
            with open(output_json_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

        self.progress_queue.put(("DONE", (output_data, output_json_path)))

    # Load JSON 
    def load_json(self, file_path):
        """Loads data from a JSON file."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            df = pd.DataFrame(data)
            self.display_table(df)
            self.progress_frame.pack_forget()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load JSON: {e}")

    # Display Table 
    def display_table(self, df):
        """Displays data in the Treeview table."""
        for row in self.tree.get_children():
            self.tree.delete(row)

        self.tree["columns"] = list(df.columns)
        self.tree["show"] = "headings"
        font = tkfont.nametofont("TkDefaultFont")

        for col in df.columns:
            longest_str = max(df[col].astype(str).tolist() + [str(col)], key=len) if not df.empty else str(col)
            col_width = font.measure(longest_str) + 30
            self.tree.heading(col, text=col, command=lambda c=col: self.treeview_sort_column(c, False))
            self.tree.column(col, width=col_width, minwidth=col_width, stretch=False)

        for _, row in df.iterrows():
            self.tree.insert("", "end", values=list(row))

    def treeview_sort_column(self, col, reverse):
        """Sorts the table by the selected column."""
        data =[(self.tree.set(child, col), child) for child in self.tree.get_children("")]
        data.sort(key=lambda x: natural_sort_key(x[0]), reverse=reverse)
        for index, (_, child) in enumerate(data):
            self.tree.move(child, "", index)
        self.tree.heading(col, command=lambda: self.treeview_sort_column(col, not reverse))

    # Row Click Handling 
    def on_row_click(self, event):
        """Handles double-click on a row to open the file in Explorer."""
        if not self.tree.selection():
            return
        item = self.tree.selection()[0]
        file_path = self.tree.item(item, "values")[0]
        if os.path.exists(file_path):
            self.open_or_focus_explorer(file_path)
        else:
            messagebox.showerror("Error", f"File not found: {file_path}")

    def open_or_focus_explorer(self, file_path):
        """Opens the file in Windows Explorer, focusing if already open."""
        try:
            if HAS_WIN32:
                file_path = os.path.abspath(file_path)
                folder_path = os.path.dirname(file_path)
                file_name = os.path.basename(file_path)

                shell = win32com.client.Dispatch("Shell.Application")
                for window in shell.Windows():
                    if os.path.basename(window.FullName).lower() == 'explorer.exe':
                        try:
                            win_path = window.Document.Folder.Self.Path
                            if os.path.normcase(win_path) == os.path.normcase(folder_path):
                                item = window.Document.Folder.ParseName(file_name)
                                if item:
                                    window.Document.SelectItem(item, 29)  # 29 is flag to select, deselect others, make visible
                                    hwnd = window.HWND
                                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                                    win32gui.SetForegroundWindow(hwnd)
                                    return
                        except Exception:
                            pass

                # Fallback if window not found
                subprocess.Popen(f'explorer /select,"{file_path}"')
            else:
                subprocess.Popen(f'explorer /select,"{file_path}"')
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open file: {e}")
            subprocess.Popen(f'explorer /select,"{file_path}"')

# Run Application 
def main():
    root = TkinterDnD.Tk()
    app = TableApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()