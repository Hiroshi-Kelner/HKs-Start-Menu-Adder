import os
import sys
import ctypes
import winreg
import tkinter as tk
from tkinter import messagebox
import pathlib

# ==============================================================================
# CONFIGURATION & DESIGN TOKENS
# ==============================================================================
BG_COLOR = "#282828"
ACCENT_COLOR = "#FFFFFF"
INPUT_BG = "#1E1E1E"
BUTTON_HOVER = "#E0E0E0"
REG_PATH_FILES = r"Software\Classes\*\shell\AddToStartMenu"
REG_PATH_FOLDERS = r"Software\Classes\Directory\shell\AddToStartMenu"
REG_PATH_FOLDER_BG = r"Software\Classes\Directory\Background\shell\AddToStartMenu"

# Windows DWM API constant for dark title bar (Windows 10 1809+ / Windows 11)
DWMWA_USE_IMMERSIVE_DARK_MODE = 20

# ==============================================================================
# WINDOWS API & REGISTRY HELPERS
# ==============================================================================

def set_dark_title_bar(window):
    """Forces the Windows window title bar to render in dark mode."""
    window.update()
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(value),
            ctypes.sizeof(value)
        )
    except Exception:
        # Silently fallback if running on an older Windows version
        pass

def get_start_menu_programs_dir():
    """Returns the current user's Start Menu Programs folder path."""
    appdata = os.environ.get("APPDATA")
    return os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs")

def create_windows_shortcut(target_path, shortcut_name):
    """
    Creates a .lnk shortcut in the Start Menu Programs folder.
    Uses pywin32 if available, otherwise falls back cleanly to PowerShell COM.
    """
    programs_dir = get_start_menu_programs_dir()
    os.makedirs(programs_dir, exist_ok=True)

    # Sanitize filename to avoid illegal Windows characters
    safe_name = "".join(c for c in shortcut_name if c not in r'\/:*?"<>|').strip()
    if not safe_name:
        raise ValueError("Shortcut name cannot be empty.")

    shortcut_path = os.path.join(programs_dir, f"{safe_name}.lnk")
    working_dir = os.path.dirname(target_path) if os.path.isfile(target_path) else target_path

    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = target_path
        shortcut.WorkingDirectory = working_dir
        shortcut.IconLocation = target_path
        shortcut.save()
        return shortcut_path
    except Exception:
        # Zero-dependency fallback using PowerShell WScript.Shell
        import subprocess
        escaped_shortcut = shortcut_path.replace("'", "''")
        escaped_target = target_path.replace("'", "''")
        escaped_working = working_dir.replace("'", "''")
        ps_script = (
            f"$WshShell = New-Object -comObject WScript.Shell; "
            f"$Shortcut = $WshShell.CreateShortcut('{escaped_shortcut}'); "
            f"$Shortcut.TargetPath = '{escaped_target}'; "
            f"$Shortcut.WorkingDirectory = '{escaped_working}'; "
            f"$Shortcut.IconLocation = '{escaped_target}'; "
            f"$Shortcut.Save()"
        )
        creation_flags = 0x08000000  # CREATE_NO_WINDOW
        result = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            capture_output=True,
            text=True,
            creationflags=creation_flags
        )
        if result.returncode != 0:
            raise RuntimeError(f"PowerShell failed: {result.stderr}")
        return shortcut_path

def build_context_menu_commands():
    """Returns (file_folder_cmd, folder_bg_cmd) for either frozen EXE or Python."""
    if getattr(sys, "frozen", False):
        exe_path = os.path.abspath(sys.executable)
        return f'"{exe_path}" "%1"', f'"{exe_path}" "%V"'

    python_exe = sys.executable
    pythonw_exe = python_exe.replace("python.exe", "pythonw.exe")
    if not os.path.exists(pythonw_exe):
        pythonw_exe = python_exe

    script_path = os.path.abspath(__file__)
    return (
        f'"{pythonw_exe}" "{script_path}" "%1"',
        f'"{pythonw_exe}" "{script_path}" "%V"'
    )

def register_context_menu():
    """Registers 'Add to Start Menu' in the right-click menu for files and folders."""
    command, bg_command = build_context_menu_commands()

    # Register for files and folders directly
    for reg_path in (REG_PATH_FILES, REG_PATH_FOLDERS):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_path) as key:
            winreg.SetValue(key, "", winreg.REG_SZ, "Add to Start Menu")
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, "shell32.dll,24")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_path + r"\command") as cmd_key:
            winreg.SetValue(cmd_key, "", winreg.REG_SZ, command)

    # Register for right-clicking empty space inside an open folder (%V passes the folder path)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_PATH_FOLDER_BG) as key:
        winreg.SetValue(key, "", winreg.REG_SZ, "Add to Start Menu")
        winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, "shell32.dll,24")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_PATH_FOLDER_BG + r"\command") as cmd_key:
        winreg.SetValue(cmd_key, "", winreg.REG_SZ, bg_command)

def unregister_context_menu():
    """Removes 'Add to Start Menu' from the right-click menu."""
    for reg_path in (REG_PATH_FILES, REG_PATH_FOLDERS, REG_PATH_FOLDER_BG):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, reg_path + r"\command")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, reg_path)
        except FileNotFoundError:
            pass

def is_registered():
    """Checks if the context menu entry is currently installed."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH_FILES):
            return True
    except FileNotFoundError:
        return False

# ==============================================================================
# UI: SHORTCUT NAMING POPUP
# ==============================================================================

class AddShortcutDialog:
    def __init__(self, target_path):
        self.target_path = os.path.abspath(target_path)
        self.root = tk.Tk()
        self.root.title("Add to Start Menu")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(False, False)

        # Window sizing and centering
        width, height = 420, 195
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        # Apply dark title bar
        set_dark_title_bar(self.root)

        # Default name: full name for folders, stem (without extension) for files
        path_obj = pathlib.Path(self.target_path)
        default_name = path_obj.name if os.path.isdir(self.target_path) else path_obj.stem

        # UI Elements
        self.build_ui(default_name)

        # Bind keyboard shortcuts
        self.root.bind("<Return>", lambda e: self.on_submit())
        self.root.bind("<Escape>", lambda e: self.root.destroy())

        self.root.mainloop()

    def build_ui(self, default_name):
        container = tk.Frame(self.root, bg=BG_COLOR, padx=24, pady=20)
        container.pack(fill=tk.BOTH, expand=True)

        # Title Label
        lbl_title = tk.Label(
            container,
            text="Choose a name for the shortcut:",
            bg=BG_COLOR,
            fg=ACCENT_COLOR,
            font=("Segoe UI", 11, "bold"),
            anchor="w"
        )
        lbl_title.pack(fill=tk.X, pady=(0, 6))

        # Target Path Preview
        short_path = self.target_path
        if len(short_path) > 52:
            short_path = "..." + short_path[-49:]
        lbl_path = tk.Label(
            container,
            text=short_path,
            bg=BG_COLOR,
            fg="#A0A0A0",
            font=("Segoe UI", 8),
            anchor="w"
        )
        lbl_path.pack(fill=tk.X, pady=(0, 12))

        # Name Entry Box
        self.name_var = tk.StringVar(value=default_name)
        self.entry = tk.Entry(
            container,
            textvariable=self.name_var,
            bg=INPUT_BG,
            fg=ACCENT_COLOR,
            insertbackground=ACCENT_COLOR,
            relief=tk.FLAT,
            font=("Segoe UI", 11),
            highlightthickness=1,
            highlightbackground="#444444",
            highlightcolor=ACCENT_COLOR
        )
        self.entry.pack(fill=tk.X, ipady=6, pady=(0, 18))
        self.entry.focus_set()
        self.entry.select_range(0, tk.END)

        # Buttons Frame
        btn_frame = tk.Frame(container, bg=BG_COLOR)
        btn_frame.pack(fill=tk.X)

        btn_cancel = tk.Button(
            btn_frame,
            text="Cancel",
            command=self.root.destroy,
            bg=BG_COLOR,
            fg="#CCCCCC",
            activebackground="#3A3A3A",
            activeforeground=ACCENT_COLOR,
            relief=tk.FLAT,
            font=("Segoe UI", 9),
            padx=14,
            pady=6,
            cursor="hand2"
        )
        btn_cancel.pack(side=tk.RIGHT, padx=(8, 0))

        self.btn_add = tk.Button(
            btn_frame,
            text="Add to Start Menu",
            command=self.on_submit,
            bg=ACCENT_COLOR,
            fg=BG_COLOR,
            activebackground=BUTTON_HOVER,
            activeforeground=BG_COLOR,
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            padx=18,
            pady=6,
            cursor="hand2"
        )
        self.btn_add.pack(side=tk.RIGHT)

    def on_submit(self):
        name = self.name_var.get().strip()
        if not name:
            return
        try:
            create_windows_shortcut(self.target_path, name)
            self.root.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to create shortcut:\n{e}", parent=self.root)

# ==============================================================================
# UI: SETUP / MANAGEMENT WINDOW (When run directly)
# ==============================================================================

class SetupApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("HK's Start Menu Adder Setup")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(False, False)

        width, height = 380, 185
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        set_dark_title_bar(self.root)

        self.status_var = tk.StringVar()
        self.btn_var = tk.StringVar()
        self.build_ui()
        self.refresh_state()

        self.root.mainloop()

    def build_ui(self):
        container = tk.Frame(self.root, bg=BG_COLOR, padx=24, pady=20)
        container.pack(fill=tk.BOTH, expand=True)

        lbl_title = tk.Label(
            container,
            text="Start Menu Context Menu",
            bg=BG_COLOR,
            fg=ACCENT_COLOR,
            font=("Segoe UI", 12, "bold"),
            anchor="w"
        )
        lbl_title.pack(fill=tk.X, pady=(0, 6))

        lbl_desc = tk.Label(
            container,
            text="Adds 'Add to Start Menu' to File Explorer right-click menu.\nUses zero background RAM/CPU when idle.",
            bg=BG_COLOR,
            fg="#B0B0B0",
            font=("Segoe UI", 9),
            justify=tk.LEFT,
            anchor="w"
        )
        lbl_desc.pack(fill=tk.X, pady=(0, 12))

        self.lbl_status = tk.Label(
            container,
            textvariable=self.status_var,
            bg=BG_COLOR,
            fg=ACCENT_COLOR,
            font=("Segoe UI", 9, "bold"),
            anchor="w"
        )
        self.lbl_status.pack(fill=tk.X, pady=(0, 14))

        self.btn_toggle = tk.Button(
            container,
            textvariable=self.btn_var,
            command=self.toggle_install,
            bg=ACCENT_COLOR,
            fg=BG_COLOR,
            activebackground=BUTTON_HOVER,
            activeforeground=BG_COLOR,
            relief=tk.FLAT,
            font=("Segoe UI", 9, "bold"),
            padx=20,
            pady=7,
            cursor="hand2"
        )
        self.btn_toggle.pack(side=tk.RIGHT)

    def refresh_state(self):
        if is_registered():
            self.status_var.set("Status: Active in right-click menu")
            self.btn_var.set("Remove")
        else:
            self.status_var.set("Status: Not installed")
            self.btn_var.set("Install")

    def toggle_install(self):
        try:
            if is_registered():
                unregister_context_menu()
            else:
                register_context_menu()
            self.refresh_state()
        except Exception as e:
            messagebox.showerror("Error", f"Registry operation failed:\n{e}", parent=self.root)

# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Triggered from File Explorer right-click menu
        target = sys.argv[1]
        if os.path.exists(target):
            AddShortcutDialog(target)
    else:
        # Triggered directly by the user to install/remove the integration
        SetupApp()
