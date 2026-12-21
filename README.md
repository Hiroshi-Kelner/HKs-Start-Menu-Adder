# HK's Start Menu Adder

A lightweight Windows utility that adds files and folders to the Start Menu using a right-click context menu entry.

## Features

- Add files, applications, and folders to the current user's Start Menu
- Choose a custom shortcut name through a small Windows dialog
- Right-click an item or empty folder background to use the integration
- Add or remove the context menu entry with the setup window
- Uses per-user registry settings under `HKEY_CURRENT_USER`
- Does not run a background process or use RAM/CPU while idle

## Requirements

- Windows 10 or Windows 11
- No administrator privileges are required

To run from source:

- Python 3.12
- `pywin32` (optional; the app falls back to PowerShell/COM)

## Download and Use

1. Download the latest packaged application from the GitHub Releases page.
2. Run `HK's Start Menu Adder.exe`.
3. Click **Install** to add **Add to Start Menu** to File Explorer's right-click menu.
4. Right-click a file or folder and select **Add to Start Menu**.
5. Enter a name for the shortcut and confirm.

The shortcut is created in:

```text
%APPDATA%\Microsoft\Windows\Start Menu\Programs
```

To remove the integration, run the application again and click **Remove**.

## Run from Source

Clone the repository and install the optional Windows COM package:

```powershell
py -3.12 -m pip install pywin32
py -3.12 main.py
```

The setup window will open. Select **Install** to register the context menu.

## Build the Windows Executable

The repository includes `export.bat`, which builds a PyInstaller `onedir` distribution.

Before running it, update the `PY` variable in `export.bat` if Python 3.12 is installed somewhere other than:

```text
C:\Users\Hiros\AppData\Local\Programs\Python\Python312\python.exe
```

Then run:

```powershell
.\export.bat
```

The generated application is placed in:

```text
dist\HK's Start Menu Adder\
```

## How It Works

The app registers three Windows context menu entries in `HKEY_CURRENT_USER`:

- `Software\Classes\*\shell\AddToStartMenu` for files
- `Software\Classes\Directory\shell\AddToStartMenu` for folders
- `Software\Classes\Directory\Background\shell\AddToStartMenu` for folder background clicks

Selecting an entry opens the shortcut naming dialog. The app then creates a `.lnk` shortcut in the current user's Start Menu Programs folder using `pywin32` or a PowerShell COM fallback.

## Troubleshooting

**The context menu entry does not appear**

- Run the app and use the **Install** button.
- Restart File Explorer or sign out and back in.
- Confirm that the app executable has not been moved or deleted after installation.

**The executable is packaged and moved to a new location**

Open it once and use **Remove**, then **Install**, so the registry command points to the current executable location.

**The shortcut is not created**

Ensure Python and `pywin32` are available when running from source. The application normally uses a PowerShell fallback, but PowerShell must remain enabled for that fallback.

## Project Files

- `main.py` - application, context menu registration, and shortcut creation
- `export.bat` - automated PyInstaller build script
- `HK Start Menu Easy.spec` - example PyInstaller specification
- `HK's Start Menu Adder.spec` - PyInstaller specification for the app
