import os
import traceback

VERSION = "1.0.2"
APP_TITLE = "COLDAutoCracker"

try:
    import json
    import re
    import shutil
    import subprocess
    import threading
    import tkinter as tk
    import urllib.parse
    from time import sleep

    import customtkinter as ctk
    import requests
    from tkinter import filedialog

    try:
        import win32api
        WIN32_AVAILABLE = True
    except Exception:
        win32api = None
        WIN32_AVAILABLE = False

    try:
        from tkinterdnd2 import DND_FILES, TkinterDnD
        DND_AVAILABLE = True
    except Exception:
        DND_AVAILABLE = False

    # ─── SETTINGS ──────────────────────────────────────────────────────────────
    USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    HEADERS = {"User-Agent": USER_AGENT}
    DOWNLOAD_RETRIES = 3
    RETRY_DELAY = 3
    GEN_TIMEOUT = 900
    NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    SEVENZIP_URL = "https://chocolatey.org/7za.exe"
    PROXY_X64_URL = "https://github.com/denuvosanctuary/coldloader-proxy/releases/latest/download/coldloader-proxy-x64.zip"
    PROXY_X86_URL = "https://github.com/denuvosanctuary/coldloader-proxy/releases/latest/download/coldloader-proxy-x86.zip"
    LOADER_X64_URL = "https://github.com/denuvosanctuary/coldloader/releases/latest/download/coldloader-release-x64.zip"
    LOADER_X86_URL = "https://github.com/denuvosanctuary/coldloader/releases/latest/download/coldloader-release-x86.zip"
    GBE_URL = "https://github.com/Detanup01/gbe_fork/releases/latest/download/emu-win-release-vs26.7z"
    GSE_URL = "https://github.com/alex47exe/gse_fork_tools/releases/latest/download/generate_emu_config-win-x64.zip"

    # ─── THEME ─────────────────────────────────────────────────────────────────
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    BG           = "#0a0e16"
    SURFACE      = "#10151f"
    CARD         = "#131a26"
    CARD2        = "#161d2b"
    BORDER       = "#22304a"
    ACCENT       = "#1f6aa5"
    ACCENT_HOVER = "#144870"
    ACCENT2      = "#79c0ff"
    SUCCESS      = "#10b981"
    WARN         = "#f59e0b"
    DANGER       = "#ef4444"
    TEXT         = "#f1f5f9"
    TEXT2        = "#94a3b8"
    DIM          = "#334155"
    ENTRY_BG     = "#0c1119"
    MUTED        = "#64748b"
    BTN_OFF_FG   = "#1f2937"
    BTN_OFF_HOVER= "#26314a"
    BTN_OFF_TEXT = "#7c8aa0"
    BTN_IDLE_FG  = "#243044"
    BTN_IDLE_TEXT= "#9fb0c8"

    # ─── HELPERS ───────────────────────────────────────────────────────────────
    def detect_pe_architecture(path):
        try:
            with open(path, "rb") as f:
                dos = f.read(2)
                if dos != b"MZ":
                    return None
                f.seek(0x3C)
                pe_off = int.from_bytes(f.read(4), "little")
                f.seek(pe_off)
                if f.read(4) != b"PE\x00\x00":
                    return None
                machine = int.from_bytes(f.read(2), "little")
            if machine == 0x8664:
                return "x64"
            if machine == 0x014C:
                return "x86"
        except Exception:
            pass
        return None

    def _clean_meta(value):
        if not isinstance(value, str):
            return ""
        return value.replace("\x00", " ").strip()

    def get_exe_metadata(path):
        """Return (ProductName, FileDescription) taken from the EXE version info."""
        prod, desc = "", ""
        if not WIN32_AVAILABLE:
            return prod, desc
        try:
            try:
                translations = win32api.GetFileVersionInfo(path, "\\VarFileInfo\\Translation")
            except Exception:
                translations = [(0x0409, 1200)]
            for lang, cp in translations:
                base = "\\StringFileInfo\\%04X%04X\\" % (lang, cp)
                try:
                    if not prod:
                        prod = _clean_meta(win32api.GetFileVersionInfo(path, base + "ProductName"))
                    if not desc:
                        desc = _clean_meta(win32api.GetFileVersionInfo(path, base + "FileDescription"))
                except Exception:
                    continue
                if prod and desc:
                    break
        except Exception:
            pass
        return prod, desc

    def find_file(root, name):
        for cur_root, _dirs, files in os.walk(root):
            if name.lower() in [x.lower() for x in files]:
                for f in files:
                    if f.lower() == name.lower():
                        return os.path.join(cur_root, f)
        return None

    def find_dir(root, name):
        for cur_root, dirs, _files in os.walk(root):
            for d in dirs:
                if d.lower() == name.lower():
                    return os.path.join(cur_root, d)
        return None

    def place_file(src, dst_dir, dst_name=None):
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, dst_name or os.path.basename(src))
        shutil.copyfile(src, dst)
        return dst

    # ─── STEAM STORE LOOKUP ────────────────────────────────────────────────────
    def search_steam(query):
        """Search Steam Store. Returns (appid|None, name|'')."""
        try:
            url = (f"https://store.steampowered.com/api/storesearch/"
                   f"?term={urllib.parse.quote(query)}&l=en&cc=US")
            r = requests.get(url, timeout=15, headers=HEADERS)
            if r.ok:
                items = r.json().get("items", [])
                if items:
                    return int(items[0]["id"]), items[0].get("name") or ""
        except Exception:
            pass
        try:
            url = (f"https://store.steampowered.com/search/suggest"
                   f"?term={urllib.parse.quote(query)}&f=games&cc=US&l=en")
            r = requests.get(url, timeout=10, headers=HEADERS)
            m = re.search(r"/app/(\d+)/", r.text)
            if m:
                return int(m.group(1)), ""
        except Exception:
            pass
        return None, ""

    def fetch_app_name(app_id):
        try:
            url = f"https://store.steampowered.com/api/appdetails?appids={app_id}&filters=basic"
            r = requests.get(url, timeout=15, headers=HEADERS)
            data = r.json()[str(app_id)]
            if data.get("success") and "data" in data and "name" in data["data"]:
                return data["data"]["name"]
        except Exception:
            pass
        return None

    # ─── MAIN APP ──────────────────────────────────────────────────────────────
    RootClass = TkinterDnD.Tk if DND_AVAILABLE else tk.Tk

    class CrackerApp(RootClass):
        def __init__(self):
            super().__init__()
            self.title(f"{APP_TITLE}  v{VERSION}")
            self.geometry("640x560")
            self.minsize(560, 480)
            self.configure(bg=BG)

            self.exe_path = ""
            self.game_name = ""
            self.app_id = 0
            self.arch = None
            self.mode = "version"          # "version" -> version.dll, "winmm" -> winmm.dll
            self._busy = False

            if DND_AVAILABLE:
                try:
                    self.drop_target_register(DND_FILES)
                    self.dnd_bind("<<Drop>>", self._on_drop)
                except Exception:
                    pass

            self._build_ui()
            self.after(250, self._intro)

        # ── UI build ───────────────────────────────────────────────────────────
        def _build_ui(self):
            self.grid_columnconfigure(0, weight=1)
            self.grid_rowconfigure(4, weight=1)

            title_label = ctk.CTkLabel(self, text=APP_TITLE,
                                       font=ctk.CTkFont(size=20, weight="bold"),
                                       text_color=TEXT)
            title_label.grid(row=0, column=0, pady=(18, 12))

            # Step 1 — EXE picker
            step1 = ctk.CTkFrame(self, fg_color="transparent")
            step1.grid(row=1, column=0, padx=20, pady=5, sticky="ew")
            step1.grid_columnconfigure(0, weight=1)
            self._exe_entry = ctk.CTkEntry(step1, placeholder_text="No EXE selected...",
                                           fg_color=ENTRY_BG, border_color=BORDER)
            self._exe_entry.grid(row=0, column=0, sticky="ew")
            self._exe_entry.configure(state="readonly")
            self._browse_btn = ctk.CTkButton(step1, text="Browse", width=100,
                                             command=self._select_exe)
            self._browse_btn.grid(row=0, column=1, padx=(10, 0))

            # Step 2 — game name / AppID
            step2 = ctk.CTkFrame(self, fg_color="transparent")
            step2.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
            step2.grid_columnconfigure(0, weight=1)
            self._game_entry = ctk.CTkEntry(step2, placeholder_text="Game name or AppID...",
                                            fg_color=ENTRY_BG, border_color=BORDER)
            self._game_entry.grid(row=0, column=0, sticky="ew")
            self._game_entry.bind("<Return>", lambda e: self._search_game())
            self._search_btn = ctk.CTkButton(step2, text="Search", width=100,
                                             command=self._search_game)
            self._search_btn.grid(row=0, column=1, padx=(10, 0))

            # Info block: game name | AppID | architecture
            info_frame = ctk.CTkFrame(self, corner_radius=10, fg_color=CARD,
                                      border_width=1, border_color=BORDER)
            info_frame.grid(row=3, column=0, padx=20, pady=(8, 2), sticky="ew")
            info_frame.grid_columnconfigure(0, weight=1)
            self._info_name = ctk.CTkLabel(info_frame, text="—", anchor="w",
                                           font=ctk.CTkFont(size=13, weight="bold"),
                                           text_color=TEXT)
            self._info_name.grid(row=0, column=0, sticky="w", padx=(12, 8), pady=9)
            self._info_appid = ctk.CTkLabel(info_frame, text="AppID: —",
                                            text_color="#79c0ff")
            self._info_appid.grid(row=0, column=1, padx=(4, 10), pady=9)
            self._info_arch = ctk.CTkLabel(info_frame, text="Arch: —",
                                           text_color=ACCENT2)
            self._info_arch.grid(row=0, column=2, padx=(0, 12), pady=9)

            # Log box
            log_frame = ctk.CTkFrame(self, corner_radius=12, fg_color=CARD,
                                     border_width=1, border_color=BORDER2 if False else BORDER)
            log_frame.grid(row=4, column=0, padx=20, pady=(10, 5), sticky="nsew")
            log_frame.grid_columnconfigure(0, weight=1)
            log_frame.grid_rowconfigure(0, weight=1)
            self._log_box = ctk.CTkTextbox(log_frame, font=("Consolas", 11), wrap="word",
                                           fg_color=ENTRY_BG, text_color=TEXT)
            self._log_box.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
            self._log_text = self._log_box._textbox
            self._log_text.config(state=tk.DISABLED)
            self._log_text.tag_config("ok",   foreground="#3fb950")
            self._log_text.tag_config("warn", foreground="#d29922")
            self._log_text.tag_config("err",  foreground="#f85149")
            self._log_text.tag_config("info", foreground="#79c0ff")
            self._log_text.tag_config("dim",  foreground="gray50")
            self._log_text.tag_config("head", foreground="#c084fc")

            # Bottom buttons: Download | version.dll | winmm.dll | Generate
            bottom = ctk.CTkFrame(self, fg_color="transparent")
            bottom.grid(row=5, column=0, padx=20, pady=(2, 15), sticky="ew")
            for i in range(4):
                bottom.grid_columnconfigure(i, weight=1, uniform="bottom")
            self._download_btn = ctk.CTkButton(bottom, text="Download", height=36,
                                               command=self._download)
            self._download_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
            self._version_btn = ctk.CTkButton(bottom, text="version.dll", height=36,
                                              command=lambda: self._set_mode("version"))
            self._version_btn.grid(row=0, column=1, sticky="ew", padx=4)
            self._winmm_btn = ctk.CTkButton(bottom, text="winmm.dll", height=36,
                                            command=lambda: self._set_mode("winmm"))
            self._winmm_btn.grid(row=0, column=2, sticky="ew", padx=4)
            self._generate_btn = ctk.CTkButton(bottom, text="Generate", height=36,
                                               command=self._generate)
            self._generate_btn.grid(row=0, column=3, sticky="ew", padx=(4, 0))
            self._refresh_buttons()

        # ── Button styling ─────────────────────────────────────────────────────
        def _style(self, btn, enabled, accent=ACCENT, hover=ACCENT_HOVER):
            if enabled:
                btn.configure(state="normal", fg_color=accent, hover_color=hover,
                              text_color="#f8fafc")
            else:
                btn.configure(state="disabled", fg_color=BTN_OFF_FG,
                              hover_color=BTN_OFF_HOVER, text_color=BTN_OFF_TEXT)

        def _style_idle(self, btn):
            btn.configure(state="normal", fg_color=BTN_IDLE_FG,
                          hover_color=BORDER, text_color=BTN_IDLE_TEXT)

        def _generate_ready(self):
            return bool(self.exe_path and self.game_name and self.app_id)

        def _refresh_buttons(self):
            busy = self._busy
            if busy:
                self._style(self._browse_btn, False)
                self._style(self._search_btn, False)
                self._style(self._download_btn, False)
                self._style(self._version_btn, False)
                self._style(self._winmm_btn, False)
                self._style(self._generate_btn, False)
                return
            self._style(self._browse_btn, True)
            self._style(self._search_btn, True)
            self._style(self._download_btn, True)
            if self.mode == "version":
                self._style(self._version_btn, True)
                self._style_idle(self._winmm_btn)
            else:
                self._style_idle(self._version_btn)
                self._style(self._winmm_btn, True)
            self._style(self._generate_btn, self._generate_ready())

        # ── Logging (keyword-highlighted, tree-style) ──────────────────────────
        _KEYWORD_TAGS = [
            (r"\[INIT\]", "head"),
            (r"\[DOWNLOAD\]", "head"),
            (r"\[SEARCH\]", "head"),
            (r"\[CRACK\]", "head"),
            (r"\[MODE\]", "head"),
            (r"\[DONE\]", "ok"),
            (r"\[FAIL\]", "err"),
            (r"\[SKIP\]", "warn"),
            (r"\bOK\b", "ok"),
            (r"\bFAILED\b", "err"),
            (r"Steam lookup:", "info"),
            (r"\bAppID=\d+", "info"),
            (r"\bx64\b", "info"),
            (r"\bx86\b", "info"),
            (r"Added\s*:", "ok"),
            (r"Renamed:", "info"),
            (r"Backup:", "info"),
        ]
        _KEYWORD_RE = re.compile("|".join(f"({p})" for p, _ in _KEYWORD_TAGS))

        def log(self, msg):
            self._log_text.config(state=tk.NORMAL)
            last_end = 0
            for m in self._KEYWORD_RE.finditer(msg):
                if m.start() > last_end:
                    self._log_text.insert(tk.END, msg[last_end:m.start()])
                tag = next(t for i, (_, t) in enumerate(self._KEYWORD_TAGS) if m.group(i + 1))
                self._log_text.insert(tk.END, m.group(0), tag)
                last_end = m.end()
            if last_end < len(msg):
                self._log_text.insert(tk.END, msg[last_end:])
            self._log_text.insert(tk.END, "\n")
            self._log_text.see(tk.END)
            self._log_text.config(state=tk.DISABLED)

        def tlog(self, msg):
            self.after(0, lambda m=msg: self.log(m))

        def log_section(self, title):
            self.log(f"\n[CRACK] {title}")

        def log_step(self, num, total, label, ok=True, last=False, width=42):
            connector = "└─" if last else "├─"
            dots = "." * max(3, width - len(label))
            status = "OK" if ok else "FAILED"
            self.log(f"  {connector} [{num}/{total}] {label} {dots} {status}")

        def log_sub(self, text, last=False):
            connector = "└─" if last else "├─"
            self.log(f"  │    {connector} {text}")

        def log_done(self, ok=True, msg=None):
            if ok:
                self.log(f"[DONE] {msg or 'Finished successfully.'}")
            else:
                self.log(f"[FAIL] {msg or 'Operation failed.'}")

        def log_lookup_start(self):
            self._log_text.config(state=tk.NORMAL)
            self._log_text.insert(tk.END, "  └─ ")
            self._log_text.insert(tk.END, "Steam lookup:", "info")
            self._log_text.insert(tk.END, " Searching...")
            self._log_text.see(tk.END)
            self._log_text.config(state=tk.DISABLED)

        def log_lookup(self, ok, detail=""):
            self._log_text.config(state=tk.NORMAL)
            if ok:
                self._log_text.insert(tk.END, "OK", "ok")
                self._log_text.insert(tk.END, f"  ({detail})\n")
            else:
                self._log_text.insert(tk.END, "Failed.", "err")
                self._log_text.insert(tk.END, f" {detail}\n")
            self._log_text.see(tk.END)
            self._log_text.config(state=tk.DISABLED)

        def tlog_lookup_start(self):
            self.after(0, self.log_lookup_start)

        def tlog_lookup(self, ok, detail=""):
            self.after(0, lambda: self.log_lookup(ok, detail))

        def _intro(self):
            self.log(f"[INIT] {APP_TITLE} v{VERSION}")
            self.log("  ├─ Select the game EXE (or drag && drop it here)")
            self.log("  ├─ Press Download to fetch the emulator files (first run)")
            self.log("  └─ Press Generate to crack the game")
            if not WIN32_AVAILABLE:
                self.log("[SKIP] pywin32 not found — automatic game name detection is disabled")

        # ── Info block ─────────────────────────────────────────────────────────
        def _update_info(self):
            self._info_name.configure(text=self.game_name or "—")
            self._info_appid.configure(text=f"AppID: {self.app_id if self.app_id else '—'}")
            self._info_arch.configure(text=f"Arch: {self.arch or '—'}")

        def _set_entry_text(self, entry, text):
            entry.configure(state="normal")
            entry.delete(0, tk.END)
            if text:
                entry.insert(0, text)
            entry.configure(state="readonly" if entry is self._exe_entry else "normal")

        # ── Drag & drop ────────────────────────────────────────────────────────
        def _on_drop(self, event):
            raw = event.data.strip().lstrip("{").rstrip("}")
            if raw.lower().endswith(".exe") and os.path.isfile(raw):
                self._select_exe(raw)

        # ── Step 1: EXE selection ──────────────────────────────────────────────
        def _select_exe(self, path=None):
            if self._busy:
                return
            if path is None:
                path = filedialog.askopenfilename(
                    title="Select the game executable",
                    filetypes=[("Executable files", "*.exe"), ("All files", "*.*")])
            if not path or not os.path.isfile(path):
                return
            path = os.path.abspath(path)
            self.exe_path = path
            # reset name / arch / AppID on every new selection
            self.game_name = ""
            self.app_id = 0
            self.arch = None
            self._update_info()
            self._game_entry.configure(placeholder_text="Game name or AppID...")
            self._set_entry_text(self._game_entry, "")
            self._set_entry_text(self._exe_entry, path)
            self._refresh_buttons()
            self.log("")
            self.log(f"[INIT] {os.path.basename(path)} @ {os.path.dirname(path)}")
            threading.Thread(target=self._analyze_exe, daemon=True).start()

        def _analyze_exe(self):
            path = self.exe_path
            arch = detect_pe_architecture(path)
            self.arch = arch
            self.after(0, lambda: self._info_arch.configure(
                text=f"Arch: {arch or 'unknown'}"))
            self.tlog(f"  ├─ Architecture: {arch or 'unknown'}")

            prod, desc = get_exe_metadata(path)
            name = prod or desc
            if not name:
                self.tlog("  └─ Product name: not found — type the game name manually")
                self.after(0, lambda: (
                    self._game_entry.delete(0, tk.END),
                    self._game_entry.configure(
                        placeholder_text="Game name not found — enter it manually...")))
                self.after(0, self._refresh_buttons)
                return

            self.tlog(f"  ├─ Product name: {name}")
            self.tlog_lookup_start()
            app_id, store_name = search_steam(name)
            official = fetch_app_name(app_id) if app_id else None
            if app_id:
                self.app_id = app_id
                self.game_name = official or store_name or name
                self.after(0, lambda: self._set_entry_text(self._game_entry, self.game_name))
                self.after(0, self._update_info)
                self.tlog_lookup(True, f"AppID={app_id}")
            else:
                self.after(0, lambda: self._set_entry_text(self._game_entry, name))
                self.tlog_lookup(False, "game not found on Steam Store")
            self.after(0, self._refresh_buttons)

        # ── Step 2: manual Steam search ────────────────────────────────────────
        def _search_game(self):
            if self._busy:
                return
            query = self._game_entry.get().strip()
            if not query:
                self.log("\n[!] Please enter a game name or AppID")
                return
            self._search_btn.configure(state="disabled")

            def _do():
                self.tlog("")
                self.tlog(f'[SEARCH] "{query}"')
                if query.isdigit():
                    app_id = int(query)
                    official = fetch_app_name(app_id)
                    if official:
                        store_name = official
                    else:
                        app_id = None
                        store_name = None
                else:
                    app_id, store_name = search_steam(query)
                    official = fetch_app_name(app_id) if app_id else None
                    if official:
                        store_name = official
                self.tlog_lookup_start()
                if app_id:
                    self.app_id = app_id
                    self.game_name = store_name or query
                    if self.game_name and self.game_name != query:
                        self.after(0, lambda: self._set_entry_text(self._game_entry, self.game_name))
                    self.after(0, self._update_info)
                    self.tlog_lookup(True, f"AppID={app_id} & {self.game_name}")
                else:
                    self.tlog_lookup(False, "Could not find game. Try entering the AppID directly.")
                self.after(0, self._refresh_buttons)
                self.after(0, lambda: self._search_btn.configure(state="normal"))

            threading.Thread(target=_do, daemon=True).start()

        # ── Mode switch: version.dll / winmm.dll ───────────────────────────────
        def _set_mode(self, mode):
            if self._busy:
                return
            self.mode = mode
            self._refresh_buttons()
            target_name = "version.dll" if mode == "version" else "winmm.dll"
            other_name = "winmm.dll" if mode == "version" else "version.dll"
            self.log(f"\n[MODE] Loader proxy: {target_name}")
            if not self.exe_path:
                self.log("  └─ No EXE selected — nothing to rename yet")
                return
            exe_dir = os.path.dirname(self.exe_path)
            other = os.path.join(exe_dir, other_name)
            target = os.path.join(exe_dir, target_name)
            if os.path.isfile(other):
                if os.path.isfile(target):
                    self.log(f"  └─ {other_name} found, but {target_name} already exists — skipped")
                else:
                    try:
                        os.rename(other, target)
                        self.log(f"  └─ Renamed: {other_name} → {target_name}")
                    except Exception as e:
                        self.log(f"  └─ Rename FAILED ({e})")
            else:
                self.log(f"  └─ {other_name} not found in the game folder")

        # ── Download pipeline ──────────────────────────────────────────────────
        def _download(self):
            if self._busy:
                return
            self._busy = True
            self._refresh_buttons()
            threading.Thread(target=self._run_download, daemon=True).start()

        def _download_file(self, url, dest, label):
            for attempt in range(1, DOWNLOAD_RETRIES + 1):
                try:
                    with requests.get(url, stream=True, timeout=30, headers=HEADERS) as r:
                        r.raise_for_status()
                        with open(dest, "wb") as f:
                            for chunk in r.iter_content(chunk_size=262144):
                                if chunk:
                                    f.write(chunk)
                    return True
                except Exception as e:
                    if attempt < DOWNLOAD_RETRIES:
                        self.tlog(f"  │    ⟳ {label}: retry {attempt}/{DOWNLOAD_RETRIES} ({e})")
                        sleep(RETRY_DELAY)
                    else:
                        self.tlog(f"  │    ✗ {label}: {e}")
            return False

        def _extract7z(self, sz, archive, outdir, extra=None):
            os.makedirs(outdir, exist_ok=True)
            cmd = [sz, "x", archive, f"-o{outdir}", "-y"]
            if extra:
                cmd.extend(extra)
            try:
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     creationflags=NO_WINDOW)
                return res.returncode in (0, 1)
            except Exception:
                return False

        def _run_download(self):
            cwd = os.getcwd()
            sz = os.path.join(cwd, "7za.exe")
            temp_dir = os.path.join(cwd, "temp")
            steam_dir = os.path.join(cwd, "steam")
            total_steps = 5

            self.tlog("\n[DOWNLOAD] Fetching emulator files...")

            def cleanup():
                try:
                    if os.path.isdir(temp_dir):
                        shutil.rmtree(temp_dir, ignore_errors=True)
                except Exception:
                    pass
                try:
                    if os.path.isfile(sz):
                        os.remove(sz)
                except Exception:
                    pass

            # ── [1/5] 7za.exe ──────────────────────────────────────────────────
            ok = self._download_file(SEVENZIP_URL, sz, "7za.exe")
            self.after(0, lambda: self.log_step(1, total_steps, "Downloading 7za.exe", ok))
            if not ok:
                self.after(0, lambda: self.log_done(False, "Could not download 7za.exe."))
                self.after(0, cleanup)
                self.after(0, self._end_task)
                return

            # ── [2/5] archives ─────────────────────────────────────────────────
            try:
                os.makedirs(temp_dir, exist_ok=True)
            except Exception:
                pass
            archives = [
                ("coldloader-proxy-x64.zip", PROXY_X64_URL),
                ("coldloader-proxy-x86.zip", PROXY_X86_URL),
                ("coldloader-release-x64.zip", LOADER_X64_URL),
                ("coldloader-release-x86.zip", LOADER_X86_URL),
                ("emu-win-release-vs26.7z", GBE_URL),
                ("generate_emu_config-win-x64.zip", GSE_URL),
            ]
            failed = []
            for fname, url in archives:
                dest = os.path.join(temp_dir, fname)
                if self._download_file(url, dest, fname):
                    size_mb = os.path.getsize(dest) / 1048576
                    self.tlog(f"  │    ├─ {fname} ({size_mb:.1f} MB)")
                else:
                    failed.append(fname)
            all_ok = not failed
            self.after(0, lambda: self.log_step(2, total_steps,
                                                f"Downloading archives ({len(archives)})", all_ok))
            for fname in failed:
                self.after(0, lambda f=fname: self.log_sub(f"{f} ... FAILED"))
            if not all_ok:
                self.after(0, lambda: self.log_done(False, "Archive download failed."))
                self.after(0, cleanup)
                self.after(0, self._end_task)
                return

            # ── [3/5] coldloader proxy + loader ────────────────────────────────
            jobs = [
                ("coldloader-proxy-x64.zip", "version.dll", os.path.join("steam", "coldloader", "x64"), "version.dll"),
                ("coldloader-proxy-x86.zip", "version.dll", os.path.join("steam", "coldloader", "x86"), "version.dll"),
                ("coldloader-release-x64.zip", "coldloader.dll", os.path.join("steam", "coldloader", "x64"), "coldloader.dll"),
                ("coldloader-release-x86.zip", "coldloader.dll", os.path.join("steam", "coldloader", "x86"), "coldloader.dll"),
            ]
            step_ok = True
            subs = []
            for archive, inner, rel_dst, dst_name in jobs:
                archive_path = os.path.join(temp_dir, archive)
                extract_dir = os.path.join(temp_dir, "ex_" + os.path.splitext(archive)[0])
                found = None
                if self._extract7z(sz, archive_path, extract_dir):
                    found = find_file(extract_dir, inner)
                if found:
                    place_file(found, os.path.join(cwd, rel_dst), dst_name)
                    subs.append((f"{dst_name} → {rel_dst}", True))
                else:
                    step_ok = False
                    subs.append((f"{dst_name} from {archive}", False))
            self.after(0, lambda: self.log_step(3, total_steps, "Extracting coldloader files", step_ok))
            for idx, (text, ok_flag) in enumerate(subs):
                self.after(0, lambda t=text, o=ok_flag, i=idx:
                           self.log_sub(t + ("" if o else " ... FAILED"), last=(i == len(subs) - 1)))

            # ── [4/5] gbe_fork (steamclient_experimental) + gse_fork ──────────
            gbe_extract = os.path.join(temp_dir, "gbe")
            gbe_ok = self._extract7z(sz, os.path.join(temp_dir, "emu-win-release-vs26.7z"),
                                     gbe_extract, ["-xr!*.exe"])
            gbe_targets = [
                (os.path.join("release", "steamclient_experimental", "GameOverlayRenderer.dll"),
                 os.path.join("steam", "steamclient_experimental", "x86"), "GameOverlayRenderer.dll"),
                (os.path.join("release", "steamclient_experimental", "GameOverlayRenderer64.dll"),
                 os.path.join("steam", "steamclient_experimental", "x64"), "GameOverlayRenderer64.dll"),
                (os.path.join("release", "steamclient_experimental", "steamclient.dll"),
                 os.path.join("steam", "steamclient_experimental", "x86"), "steamclient.dll"),
                (os.path.join("release", "steamclient_experimental", "steamclient64.dll"),
                 os.path.join("steam", "steamclient_experimental", "x64"), "steamclient64.dll"),
            ]
            subs4 = []
            if gbe_ok:
                for rel_inner, rel_dst, dst_name in gbe_targets:
                    src = os.path.join(gbe_extract, rel_inner)
                    if not os.path.isfile(src):
                        src = find_file(gbe_extract, dst_name)
                    if src and os.path.isfile(src):
                        place_file(src, os.path.join(cwd, rel_dst), dst_name)
                        subs4.append((f"{dst_name} → {rel_dst}", True))
                    else:
                        subs4.append((f"{dst_name} not found in emu-win-release-vs26.7z", False))
            else:
                subs4.append(("emu-win-release-vs26.7z extraction failed", False))

            gse_extract = os.path.join(temp_dir, "gse")
            gse_ok = self._extract7z(sz, os.path.join(temp_dir, "generate_emu_config-win-x64.zip"),
                                     gse_extract)
            gse_target = os.path.join(steam_dir, "generate_emu_config")
            if gse_ok:
                gen_src_dir = find_dir(gse_extract, "generate_emu_config")
                if gen_src_dir:
                    os.makedirs(gse_target, exist_ok=True)
                    for item in os.listdir(gen_src_dir):
                        s = os.path.join(gen_src_dir, item)
                        d = os.path.join(gse_target, item)
                        if os.path.isdir(s):
                            shutil.copytree(s, d, dirs_exist_ok=True)
                        else:
                            shutil.copyfile(s, d)
                    subs4.append(("generate_emu_config → steam\\generate_emu_config", True))
                else:
                    subs4.append(("generate_emu_config folder not found in archive", False))
            else:
                subs4.append(("generate_emu_config-win-x64.zip extraction failed", False))

            step4_ok = all(o for _, o in subs4)
            self.after(0, lambda: self.log_step(4, total_steps,
                                                "Extracting steamclient & gen_emu_cfg", step4_ok))
            for idx, (text, ok_flag) in enumerate(subs4):
                self.after(0, lambda t=text, o=ok_flag, i=idx:
                           self.log_sub(t + ("" if o else " ... FAILED"), last=(i == len(subs4) - 1)))

            # ── [5/5] my_login.txt + cleanup ───────────────────────────────────
            login_ok = False
            try:
                os.makedirs(gse_target, exist_ok=True)
                with open(os.path.join(gse_target, "my_login.txt"), "w", encoding="utf-8") as f:
                    f.write("goldie_0003\nBabaYaga0003")
                login_ok = True
            except Exception:
                pass
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception:
                pass
            try:
                os.remove(sz)
            except Exception:
                pass
            self.after(0, lambda: self.log_step(5, total_steps,
                                                "Finalizing (my_login.txt + cleanup)", login_ok))
            self.after(0, lambda: self.log_sub("my_login.txt created (2 lines)" if login_ok
                                               else "my_login.txt ... FAILED"))
            self.after(0, lambda: self.log_sub("Removed: archives, temp folder, 7za.exe", last=True))

            # ── final verification ─────────────────────────────────────────────
            final_targets = [
                os.path.join("steam", "coldloader", "x64", "version.dll"),
                os.path.join("steam", "coldloader", "x64", "coldloader.dll"),
                os.path.join("steam", "coldloader", "x86", "version.dll"),
                os.path.join("steam", "coldloader", "x86", "coldloader.dll"),
                os.path.join("steam", "steamclient_experimental", "x64", "GameOverlayRenderer64.dll"),
                os.path.join("steam", "steamclient_experimental", "x64", "steamclient64.dll"),
                os.path.join("steam", "steamclient_experimental", "x86", "GameOverlayRenderer.dll"),
                os.path.join("steam", "steamclient_experimental", "x86", "steamclient.dll"),
                os.path.join("steam", "generate_emu_config", "generate_emu_config.exe"),
                os.path.join("steam", "generate_emu_config", "my_login.txt"),
            ]
            missing = [p for p in final_targets if not os.path.isfile(os.path.join(cwd, p))]
            if missing:
                self.tlog(f"[SKIP] {len(missing)} file(s) missing after download:")
                for idx, p in enumerate(missing):
                    self.after(0, lambda pp=p, i=idx:
                               self.log_sub(pp, last=(i == len(missing) - 1)))
            self.after(0, lambda: self.log_done(not missing,
                                                "Emulator files ready." if not missing
                                                else "Download finished with warnings."))
            self.after(0, self._end_task)

        def _end_task(self):
            self._busy = False
            self._refresh_buttons()

        # ── Generate ───────────────────────────────────────────────────────────
        def _generate(self):
            if self._busy:
                return
            if not self._generate_ready():
                self.log("\n[!] Select an EXE and fill the game name / AppID first.")
                return
            self._busy = True
            self._refresh_buttons()
            threading.Thread(target=self._run_generate, daemon=True).start()

        def _core_paths(self, arch):
            overlay = "GameOverlayRenderer64.dll" if arch == "x64" else "GameOverlayRenderer.dll"
            client = "steamclient64.dll" if arch == "x64" else "steamclient.dll"
            return [
                os.path.join("steam", "generate_emu_config", "generate_emu_config.exe"),
                os.path.join("steam", "coldloader", arch, "version.dll"),
                os.path.join("steam", "coldloader", arch, "coldloader.dll"),
                os.path.join("steam", "steamclient_experimental", arch, overlay),
                os.path.join("steam", "steamclient_experimental", arch, client),
            ]

        def _run_generate(self):
            cwd = os.getcwd()
            arch = self.arch or detect_pe_architecture(self.exe_path)
            exe_dir = os.path.dirname(self.exe_path)
            total_steps = 4

            self.log_section(f"Generate Profile ({arch or 'unknown arch'})")

            # ── [1/4] core files check ─────────────────────────────────────────
            if not arch:
                self.after(0, lambda: self.log_step(1, total_steps, "Checking core files",
                                                    ok=False, last=True))
                self.after(0, lambda: self.log_sub("Could not detect EXE architecture", last=True))
                self.after(0, lambda: self.log_done(False, "Crack aborted."))
                self.after(0, self._end_task)
                return
            cores = self._core_paths(arch)
            missing = [p for p in cores if not os.path.isfile(os.path.join(cwd, p))]
            self.after(0, lambda: self.log_step(1, total_steps, "Checking core files",
                                                ok=not missing))
            if missing:
                for idx, p in enumerate(missing):
                    self.after(0, lambda pp=p, i=idx:
                               self.log_sub(f"missing: {pp}", last=(i == len(missing) - 1)))
                self.after(0, lambda: self.log_done(
                    False, 'Core files are missing — press the "Download" button first.'))
                self.after(0, self._end_task)
                return

            gen_dir = os.path.join(cwd, "steam", "generate_emu_config")
            gen_exe = os.path.join(gen_dir, "generate_emu_config.exe")
            out_dir = os.path.join(gen_dir, "_OUTPUT", str(self.app_id))
            settings_src = os.path.join(out_dir, "steam_settings")

            # ── [2/4] generate_emu_config.exe <AppID> ──────────────────────────
            run_ok, run_note = True, None
            try:
                res = subprocess.run([gen_exe, str(self.app_id)], cwd=gen_dir,
                                     creationflags=NO_WINDOW, timeout=GEN_TIMEOUT)
                if res.returncode != 0:
                    run_note = f"exit code {res.returncode}"
            except subprocess.TimeoutExpired:
                run_ok, run_note = False, "timed out"
            except Exception as e:
                run_ok, run_note = False, str(e)
            if run_ok and not os.path.isdir(settings_src):
                run_ok, run_note = False, "steam_settings folder was not generated"
            self.after(0, lambda: self.log_step(2, total_steps,
                                                f"Running generate_emu_config (AppID={self.app_id})",
                                                ok=run_ok))
            if not run_ok:
                self.after(0, lambda: self.log_sub(run_note or "unknown error", last=True))
                self.after(0, lambda: self.log_done(False, "Config generation failed."))
                self.after(0, self._end_task)
                return

            # ── [3/4] deploy files ─────────────────────────────────────────────
            deploy_ok = True
            added = ["steam_settings"]
            try:
                shutil.copytree(settings_src, os.path.join(exe_dir, "steam_settings"),
                                dirs_exist_ok=True)
            except Exception:
                deploy_ok = False
            loader_name = "version.dll" if self.mode == "version" else "winmm.dll"
            overlay = "GameOverlayRenderer64.dll" if arch == "x64" else "GameOverlayRenderer.dll"
            client = "steamclient64.dll" if arch == "x64" else "steamclient.dll"
            deploy_map = [
                (os.path.join("steam", "coldloader", arch, "version.dll"), loader_name),
                (os.path.join("steam", "coldloader", arch, "coldloader.dll"), "coldloader.dll"),
                (os.path.join("steam", "steamclient_experimental", arch, overlay), overlay),
                (os.path.join("steam", "steamclient_experimental", arch, client), client),
            ]
            if deploy_ok:
                for rel_src, dst_name in deploy_map:
                    src = os.path.join(cwd, rel_src)
                    try:
                        shutil.copyfile(src, os.path.join(exe_dir, dst_name))
                        added.append(dst_name)
                    except Exception:
                        deploy_ok = False
                        break
            self.after(0, lambda: self.log_step(3, total_steps, "Deploying files", ok=deploy_ok))
            if deploy_ok:
                self.after(0, lambda: self.log_sub("steam_settings\\ → game folder"))
                self.after(0, lambda: self.log_sub(f"Added : {', '.join(added[1:])}", last=True))
            else:
                self.after(0, lambda: self.log_sub("File copy FAILED", last=True))
                self.after(0, lambda: self.log_done(False, "Deploy failed."))
                self.after(0, self._end_task)
                return

            # ── [4/4] cleanup output ───────────────────────────────────────────
            try:
                shutil.rmtree(out_dir, ignore_errors=True)
                clean_ok = True
            except Exception:
                clean_ok = False
            self.after(0, lambda: self.log_step(4, total_steps, "Cleaning _OUTPUT",
                                                ok=clean_ok, last=True))
            self.after(0, lambda: self.log_sub(f"_OUTPUT{os.sep}{self.app_id} removed", last=True))
            self.after(0, lambda: self.log_done(True, f"{self.game_name} cracked successfully."))
            self.after(0, self._end_task)

    # ─── LAUNCH ────────────────────────────────────────────────────────────────
    app = CrackerApp()
    app.mainloop()

except Exception:
    print("\n[!!!] A Python error occurred! Writing to error.log\n---")
    try:
        with open("error.log", "w", encoding="utf-8") as f:
            f.write(f"{APP_TITLE} v{VERSION}\n---\nPython error.\n---\n\n")
            traceback.print_exc(file=f)
    except Exception:
        pass
    traceback.print_exc()
    print("---\nSee error.log")
