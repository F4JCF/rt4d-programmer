# RT4D Programmer

This program programs the **Radtel RT-4D** handheld radio on **Windows, Linux and macOS**. It automatically recognises two firmwares:

- the **official Radtel firmware**, from V3.18 onwards (tested with V3.22; V3.25 uses the same memory layout). Data is read and written exactly as the official Radtel software (CPS V2.07) does;
- the **old official Radtel firmware** (V3.17 and earlier, tested with V3.14): read and write, using the same sequence as the Radtel CPS V1.19 software. After a firmware update, *File > Import a codeplug from an old firmware* also converts an old codeplug to the new format;
- the community firmware **REFW** by Dual Tachyon, from beta 41 onwards.

## Features

- **Read and write the codeplug** over the USB cable:
  - analog channels (FM/AM/SSB) and DMR digital channels;
  - DMR contacts;
  - RX groups;
  - zones, with the choice of scanned channels;
  - radio ID and name.
- **Automatic backup**: before each write, the program reads the radio back and saves its content to a `.4rdmf` file.
- **Key settings** (official firmware): action of the side keys, the alarm key and the long presses of keys 0 to 9, among the 41 functions offered by Radtel.
- **Startup menu** (official firmware): welcome message and its position, logo, beep, working mode and zone of channels A/B at power-on, display (name, frequency or channel), brightness, backlight, contrast, sounds and indicators.
- **Radio settings** (official firmware and F4JCF firmware): the settings of the radio's Settings, Analog and Digital menus (dual watch, step, no repeater, power saving, scan, alarm type, squelch, beeps, microphone and speaker gains, DTMF, VOX, DMR noise reduction…), with the same choices as in the radio and the menu entry number.
- **DTMF codes** (official firmware and F4JCF firmware): list DTMF-01 to DTMF-16 (codes sent at the start or end of transmission, chosen by “DTMF choice”) and the 4 remote-control codes (lock, kill, wake-up, 4th command), 15 characters 0-9, A-D, *, # at most. Stored in the radio settings (byte 522, 20 records of 16 bytes: 15 characters then the length).
- **F4JCF mode settings** (Radio → F4JCF mode settings, firmware F4JCF15 or newer): channels of keys 1 to 4 of SATER mode, start values of the exercise beacon (callsign, interval, long tone, pitch, number) and callsign reminder period (or off). They are stored next to the boot logo (2nd KB of sector 0x100000, region 0x9A); the logo is read back and rewritten unchanged, the original sector is saved before writing, then read back and compared. The radio reads them at power-on; if they are missing or damaged, it keeps the original values.
- **Boot logo** (Radio → Boot logo): 128 × 64 dot image shown at power-on. Open an image (PNG, JPG, BMP…) converted to black and white (placement, contrast, dithering, inversion), optional text, preview at screen scale, save as PNG or .bin. The original logo is saved before writing and the F4JCF mode settings stored next to it are kept.
- **Radio calibration** (Radio → Radio calibration): view the factory tables (transmit amplifier bias at high and low power, wide and narrow squelch, every 5 MHz). Modification is locked: the operator must give their callsign, copy a confirmation phrase and tick the warning, then copy it again before writing. Only the VHF 136-174 and UHF 400-480 MHz bands and these 6 tables can be modified, with a limited deviation from the original. The radio's calibration and backup copy are saved on the computer before each write, the written calibration is read back and compared, each operation is recorded in `journal-calibration.txt`, and “Restore a saved calibration” puts the original back.
- **Frequency limits** (official firmware): the radio's 4 ranges, to forbid transmission on certain frequencies. One button limits transmission to the amateur bands 144-146 and 430-440 MHz. The tab flags the channels that will no longer be able to transmit. By default, the radio can transmit from 18 to 1000 MHz (except 108-136 MHz, always refused).
- **“DMR address book” tab**: button to update the RadioID.net list (kept on the PC), search, country selection, then send to the radio, which shows the callsign and name of correspondents.
- **Nextcloud backup** (File → Nextcloud backup), as in CAT Pilot: the backup folder, the open codeplug and the settings (without the password) are sent to your Nextcloud, or another WebDAV server, once a day and after each new backup. Only new files are sent, and nothing is deleted on the server.
- **Full flash backup** (4 MB) and **restore**. By default, the calibration is preserved. Restore uses the memory map of the firmware in the radio (REFW or official Radtel), and it refuses a backup that comes from another firmware.
- **Font with accents** (official firmware): 7 unused characters of the radio's font become é è ê à ç î É, for the firmware translated into French with accents. The old font is saved before writing, and the written font is read back. The **Accents in names** option then allows writing é è ê à ç î É in channel, zone, contact and group names.
- **Firmware flash** to update the radio or go back to an earlier version. It directly accepts the official Radtel package (the “RT-4D Upgrade Vx_xx_xxxxxx.zip” or the .exe it contains): the firmware is extracted without running the Radtel tool, then flashed with the same procedure. A `.bin` file (REFW, F4JCF firmware…) is also accepted. The **firmware library** (`firmwares` folder of the backups) stores the available versions; each is identified by its SHA-256 fingerprint (known F4JCF versions) and checked before flashing (size of an F4JCF image, boot vectors). The window shows the date of the last full backup and the last firmware flashed, and each flash is recorded in `journal-firmware.txt`.
- **SATER triangulation** (Tools → SATER triangulation): enter the readings from the SATER mode log of the F4JCF firmware (position in decimal degrees or locator, azimuth), computation of the point where the bearings cross (least squares, with the distance to each station and the mean error), map with optional OpenStreetMap background, magnetic declination, KML (Google Earth) and CSV export.
- **Frequency plan import** (File → Import a frequency plan): CHIRP export, repeater list or spreadsheet as CSV (columns recognised in French or English: Frequency, Name, TX, Offset, Subtone, Mode, Power…), or plain text (“145.500 S20”). Preview before adding, channels placed in free slots from a chosen number, optional zone creation, duplicates skipped, channels outside the amateur bands set to “RX only”.
- **CSV import and export** of channels and contacts. The “;” separator opens directly in Excel or LibreOffice.
- Files: `.rt4d` for the official firmware, `.4rdmf` (compatible with RT4D Editor) for REFW. A full `.bin` backup can also be opened to view its content.

## Installation

From the repository's **Releases** page:

- Windows: `RT4D-Programmer-Setup-x.y.z.exe` installs the program in your profile (no administrator rights), with a shortcut. You can also run `RT4D-Programmer.exe` directly. If SmartScreen shows a warning, click “More info” then “Run anyway”.
- Linux: unzip `RT4D-Programmer-Linux.zip` then run `sh install.sh`. The program is copied to `~/.local/bin`, with its icon in the applications menu and on the desktop. You can also run `RT4D-Programmer-Linux` directly (make it executable): the icon and menu entry are then added on first launch. You may need to run once:
  ```
  sudo usermod -aG dialout $USER      # serial port access (log out and back in)
  sudo apt install libxcb-cursor0     # needed by the Qt interface on some distributions
  ```

- macOS: unzip `RT4D-Programmer-macOS.zip` and move `RT4D-Programmer.app` to Applications. The app is not signed by Apple (only ad-hoc signed), so the first time use right-click → **Open** → Open, or run `xattr -cr RT4D-Programmer.app` once. Updates are not installed automatically on macOS: the Update menu opens the download page.

The RT-4D's USB cable creates a COM port (Windows) or `/dev/ttyUSB0` / `/dev/ttyACM0` (Linux), or `/dev/cu.usbserial-*` / `/dev/cu.usbmodem*` (macOS).

Updates then work as in CAT Pilot: at startup, a window offers “Update now”, “Later” or “Ignore this version”. The **Update** menu turns orange while a version is waiting (discreet check every 6 hours). The new executable is downloaded, checked against its SHA-256 fingerprint, then replaces the old one when the program is closed, and it restarts by itself.

## Usage

1. Switch the radio on **normally**, cable plugged in, then choose the port.
2. **Radio → Test the connection**: the program shows the detected firmware.
3. **Radio → Read the radio**, then edit channels, contacts, RX groups and zones.
4. **File → Save** to keep a copy, then **Radio → Write to the radio**.

### Changing firmware

1. **Radio → Full flash backup** (about 6 minutes): keep this file safe.
   For a copy of the **whole** memory (16 MB, about 25 minutes, read-only): **Radio → Backup of the whole memory**. The 16 MB file can also be used for Restore and for the font (its first 4 MB).
2. **Firmware → Flash a firmware**, then choose the `.bin`.
3. Switch the radio off. **Hold the PTT** and switch it on again: the screen stays off (bootloader mode).
4. Click “Flash” and do not unplug anything until the end, then restart the radio normally.

Limits:

- only the main firmware (MCU) is flashed, not that of the DMR chip;
- the DMR chip and the Unicode table (SMS) are updated with the separate tools of the Radtel package;
- after changing REFW version, read the radio again before writing, as the memory layout may change from one beta to the next.

## Safety

- Writing the codeplug is **blocked** if the radio's format is not recognised, or if it does not match the open codeplug.
- With the official firmware, the write sequence is that of the Radtel software: password and end of settings read back from the radio, then all regions written in the same order.
- Unknown bytes in records are kept as they were read.
- The calibration is never written without the operator's validation (callsign and phrase copied twice). Only modify it with a power meter and a dummy load.
- This program is provided **without any warranty**. Make backups.

## Development

```
pip install -r requirements.txt pytest
python -m pytest tests        # tests with a simulated radio
python main.py
```

### Languages

The interface is available in French, English, Spanish, Italian and German (menu **Help → Langue / Language**, applied on restart; the system language by default). Each language is a JSON file in `rt4dprog/lang/` (`{"_name": "Español", "strings": {"texte français": "traducción"}}`): French is the key, and a missing text stays in French.

To add a language: copy `rt4dprog/lang/en.json` to `xx.json`, translate the values and change `_name`; it appears in the menu by itself. In the code, every displayed text is written `tr("texte français")` (`N_("…")` for data translated at display time). `python tools/i18n_keys.py` lists the missing texts (`--update` adds them to each file, to be translated). The CSV files (channels, contacts) keep French keys so that they stay interchangeable between languages; in the Radio settings tab the radio's own French label is shown in the tooltip.

The executables are built by GitHub Actions (`.github/workflows/build.yml`) on every push to `main`. Publishing is automatic: when the version number in `rt4dprog/__init__.py` changes, the `vX.Y.Z` tag and the release are created with the Windows and Linux zips.

## License

GPL v3. The serial protocol is adapted from the Dual Tachyon tools (Apache 2.0): see `NOTICE`.
