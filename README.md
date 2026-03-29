# Batch Image ICC Profile Fixer
A Python-based GUI application designed to scan, analyze, and automatically fix images that are missing their **ICC Color Profiles**. The application uses **ExifTool** to read image metadata and embeds the correct `.icc` profile based on the EXIF `InteropIndex` tag.

![preview](preview.png)

## Features
- **Drag-and-Drop Support**: Easily drag and drop folders, multiple images, or saved `.json` reports directly into the app.
- **Batch Processing**: Multithreaded scanning and fixing process for fast performance on large directories.
- **Smart Detection**: Identifies images missing an `ICC_Profile` but containing an `InteropIndex` (e.g., `R03` for Adobe RGB, `R98` for sRGB).
- **Auto-Fix**: Embeds the correct ICC profile and updates the EXIF metadata.
- **Safe Mode**: Choose between overwriting the original files or saving the fixed images as `_fixed` copies.
- **Windows Integration**: Double-click any file in the results table to instantly open and highlight it in Windows Explorer.

## Prerequisites
1. **Python 3.8+** must be installed.
2. **ExifTool** by Phil Harvey must be installed on your system.
   - Download it from [the official website](https://exiftool.org/).
   - Add `exiftool` to your system's `PATH`, OR place the `exiftool.exe` executable in the same directory as this script.
3. **ICC Profiles**: You need to provide the actual `.icc` color profile files.

## Installation & Setup
1. **Clone the repository**:
   ```bash
   git clone https://github.com/shrek-gabe-itch/Batch-Image-ICC-Profile-Fixer.git
   ```
   ```
   cd Batch-Image-ICC-Profile-Fixer
   ```
2. **Install dependencies**:
   Run the following command to install the required Python libraries:
   ```bash
   pip install -r requirements.txt
   ```
## Usage
1. **Run the application**:
   ```bash
   python icc_fixer.py
   ```
2. **Scan Images**:
   - Click **Scan Folder** to select a directory, OR drag and drop multiple folders/images into the window.
   - The app will scan the files and display the problematic ones in the table.
   - A `result_problematic.json` file will be automatically saved in the first scanned directory.
3. **Select Files**:
   - Use `Ctrl+A` to select all files in the table.
   - Or manually `Shift+Click` / `Ctrl+Click` to select specific files.
4. **Fix Images**:
   - Click the **Fix** button.
   - Choose **Yes** to overwrite the original files, or **No** to create new files with a `_fixed` suffix.

## Keyboard Shortcuts & Controls
- `Ctrl + A` — Select all rows in the table.
- `Double-Click` — Opens the selected image's location in Windows Explorer.

## Adding Custom Color Profiles
By default, the application maps `R03` to Adobe RGB and `R98` to sRGB. If you work with other color spaces (e.g., Display P3, ProPhoto RGB) and have their corresponding `InteropIndex` values, you can easily add them to the script.
**Step 1:** Place your new `.icc` profile file into the `profiles/` directory (e.g., `DisplayP3-v4.icc`).
**Step 2:** Open the main application script (`app.py` or whatever you named it) in a text editor.
**Step 3:** Find the `apply_icc_profile` method. By default, the routing logic looks like this:
```python
if "R03" in interop_idx_upper:
    profile_name = "AdobeCompat-v4.icc"
    interop_val = "R03"
elif "R98" in interop_idx_upper:
    profile_name = "sRGB-v4.icc"
    interop_val = "R98"
else:
    profile_name = "sRGB-v4.icc"
    interop_val = "R98"
```
**Step 4:** Add a standard `elif` block to include your custom profiles:
```python
if "R03" in interop_idx_upper:
    profile_name = "AdobeCompat-v4.icc"
    interop_val = "R03"
elif "R98" in interop_idx_upper:
    profile_name = "sRGB-v4.icc"
    interop_val = "R98"
# Add your custom profile here:
elif "YOUR_CUSTOM_INDEX" in interop_idx_upper:
    profile_name = "DisplayP3-v4.icc"
    interop_val = "YOUR_CUSTOM_INDEX"
else:
    profile_name = "sRGB-v4.icc"
    interop_val = "R98"
```
**Step 5:** Save the file and restart the application. The program will now automatically apply your custom profile whenever it encounters the specified `InteropIndex`.

## Acknowledgments / Credits
The highly optimized `.icc` color profiles bundled/recommended with this application are sourced from the excellent [Compact-ICC-Profiles](https://github.com/saucecontrol/Compact-ICC-Profiles) repository created by [saucecontrol](https://github.com/saucecontrol).

## License
- The Python source code of this application is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.
- The bundled ICC profiles located in the `profiles/` directory are licensed under the **CC0 1.0 Universal (Public Domain Dedication)** by their original author.
```