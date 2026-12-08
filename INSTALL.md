# Installing Kruti Finder

Download the installer for your computer from the project's GitHub **Releases** page, or from the latest successful **Actions** run (Artifacts section).

| Computer | File | Requirements |
|---|---|---|
| Windows 10 / 11, Windows 8.1, Windows Server 2012 R2 or newer (64-bit) | `KrutiFinder-Setup-x.y.z.exe` | No admin rights needed |
| Mac with Apple chip (M1–M4) | `KrutiFinder-x.y.z-mac-apple-silicon.dmg` | macOS 11 Big Sur or newer |
| Ubuntu 20.04+ / Linux Mint 20+ / LMDE 6+ / Debian 11+ | `kruti-finder_x.y.z_amd64.deb` | Internet during install (for OCR package) |

OCR for Hindi, Gujarati and Sanskrit is included. Nothing else needs to be installed.

The app is **not code-signed** (internal use), so each system shows a one-time warning. This is expected.

## Windows

1. Double-click `KrutiFinder-Setup-x.y.z.exe`.
2. If Windows shows **"Windows protected your PC"**, click **More info** → **Run anyway**.
3. Follow the installer. It installs for your user only; no administrator password is needed.
4. Start **Kruti Finder** from the Start menu or the desktop shortcut.

### Windows Server (Remote Desktop / thin clients, many users)

1. Log in to the server as an **administrator** and run the installer.
2. When asked, choose **Install for all users**. It installs to `C:\Program Files\Kruti Finder` and adds the Start menu shortcut for every user.
3. Each user gets their own settings, saved OCR results and output folder (`Documents\Kruti Finder`), so users don't see each other's runs.
4. OCR uses the server's processor cores. When several users run large books at the same time, each run is slower; lower **Parallel OCR jobs** in the app if the server gets busy.

## Mac (Apple chip)

1. Open the `.dmg` and drag **Kruti Finder** onto **Applications**.
2. The first time only, open **Applications**, **right-click** Kruti Finder → **Open** → **Open**.

   If macOS says the app "is damaged" or "can't be opened", run this once in Terminal:

   ```bash
   xattr -dr com.apple.quarantine "/Applications/Kruti Finder.app"
   ```

   Then open it normally.

## Ubuntu / Linux Mint / Debian

In a terminal, run:

```bash
sudo apt install ./kruti-finder_x.y.z_amd64.deb
```

This also installs the OCR engine automatically. Start **Kruti Finder** from the applications menu, or run `kruti-finder`.

Double-clicking the `.deb` in *Software Manager* (Mint) or *App Center* (Ubuntu) also works.

To uninstall: `sudo apt remove kruti-finder`

## Using the app

1. **Kruti Excel:** choose the team's `.xlsx` file.
2. **PDF books:**
   - **Add PDF files…** picks one or many PDFs.
   - **Add folder…** takes every PDF inside the folder and its sub-folders.
   - You can also drag files or folders onto the list.
3. **Save results to:** choose a folder. Each run creates its own sub-folder, named with the date and time.
4. Click **Start**.
   - Two progress bars show all books and the current book.
   - The panel also shows elapsed time, time left, pages OCR'd, and Kruti found.
   - **Pause** / **Resume** at any time.
   - **Cancel** stops after the current page. Everything read so far is saved, so the next Start continues quickly instead of starting over. The same applies if the computer restarts or the app is closed.
5. When done, click **Open results (Excel)**. `Kruti_Results.xlsx` lists every Kruti found in the books, flagged *Matched - same script*, *Matched - other script* or *New*; the same Kruti in several books or scripts shares one Group ID.

## Gatha Lines tab

1. Open the **Gatha Lines** tab. No Excel is needed.
2. Add PDF files or folders, choose **Save results to**, click **Start**.
   Progress, Pause, Resume and Cancel work as in the first tab. The Gatha tab keeps its own saved pages:
   the first Gatha run reads a scanned book again even if the first tab already did; later runs reuse its pages.
3. Click **Open results (Excel)**. `Gatha_Results.xlsx` has one row per gatha with its first and
   last line, PDF and book page, and a **Confidence** (High/Medium/Low) with the reason in *Check*.
   Review Medium and Low rows before using them.

Only one tab can run at a time.

**Tips**

- Scanned books are slow to read, about 2–6 seconds per page. A 200-book run can take many hours; leave it running overnight.
- **Advanced settings** → *Parallel OCR jobs*: use 2 on 8 GB RAM laptops, 4–6 on 16 GB+ desktops.
- Saved page text lives in the app's data folder. *Advanced settings → Clear saved OCR results* frees that space.
