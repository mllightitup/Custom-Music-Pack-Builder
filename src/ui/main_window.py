import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import threading
import logging

from ..core.utils import sanitize_id
from ..core.events import EventBus
from ..domain.models import Project, Cassette, Vinyl, Track
from ..domain.builder import ModBuilder
from ..services import ProjectService
from .components import create_tooltip, PlaceholderEntry


class PlaceholderEntry(ttk.Entry):
    def __init__(self, container, placeholder, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.placeholder = placeholder
        self.placeholder_color = "gray"
        self.default_fg_color = 'black'
        self._is_placeholder = False

        self.bind("<FocusIn>", self._clear_placeholder)
        self.bind("<FocusOut>", self._add_placeholder)
        
        self._add_placeholder()

    def _clear_placeholder(self, e=None):
        if self._is_placeholder:
            self.delete(0, "end")
            self.configure(foreground=self.default_fg_color)
            self._is_placeholder = False

    def _add_placeholder(self, e=None):
        if self._is_placeholder: return
        if not self.get():
            self.insert(0, self.placeholder)
            self.configure(foreground=self.placeholder_color)
            self._is_placeholder = True

    def get(self):
        if self._is_placeholder:
            return ""
        return super().get()

    def put_text(self, text):
        self.delete(0, "end")
        self.insert(0, text)
        self.configure(foreground=self.default_fg_color)
        self._is_placeholder = False
        if not text: self._add_placeholder()

def create_tooltip(widget, text):
    # Simple tooltip implementation
    def enter(event):
        x, y, _, _ = widget.bbox("insert")
        x += widget.winfo_rootx() + 25
        y += widget.winfo_rooty() + 25
        
        # Create a toplevel window
        tw = tk.Toplevel(widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        
        label = tk.Label(tw, text=text, justify='left',
                       background="#ffffe0", relief='solid', borderwidth=1,
                       font=("tahoma", "8", "normal"))
        label.pack(ipadx=1)
        widget.tooltip_window = tw

    def leave(event):
        tw = getattr(widget, 'tooltip_window', None)
        if tw: tw.destroy()

    widget.bind("<Enter>", enter)
    widget.bind("<Leave>", leave)


class MainWindow(tk.Tk):
    def __init__(self, service: ProjectService):
        super().__init__()
        self.service = service
        self.project = service.new_project()
        
        self.title("Custom Music Pack Builder")
        self.geometry("900x700")
        
        # Icon
        try:
            icon_path = self.service.config.app_dir / "src" / "app_icon.png"
            if not icon_path.exists():
                icon_path = self.service.config.app_dir / "app_icon.png"
                
            if icon_path.exists():
                from PIL import Image, ImageTk
                self.icon_img = ImageTk.PhotoImage(Image.open(icon_path))
                self.iconphoto(True, self.icon_img)
        except Exception as e:
            print(f"Icon load error: {e}")
        
        EventBus.subscribe(self._on_log_event)
        
        self.sort_state = {'col': 'ID', 'rev': False}
        
        self._setup_ui()
        self._bind_hotkeys()
        
        last_path = self.service.config.get("last_project_path")
        if last_path and Path(last_path).exists():
             pass

    def _setup_ui(self):
        style = ttk.Style(self)
        try:
             style.theme_use('clam')
        except:
             pass
        
        # Container
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        self.tabs = {
            'project': ttk.Frame(self.notebook),
            'content': ttk.Frame(self.notebook),
            'build': ttk.Frame(self.notebook)
        }
        for k, v in self.tabs.items():
            self.notebook.add(v, text=k.capitalize())

        self._build_project_tab()
        self._build_content_tab()
        self._build_build_tab()
        
        # Status Bar
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status_var, relief='sunken', anchor='w').pack(side='bottom', fill='x')

    def _bind_hotkeys(self):
        self.bind('<Control-s>', lambda e: self.save_project())
        self.bind('<Control-S>', lambda e: self.save_project())
        self.bind("<Control-KeyPress>", self._handle_ctrl_keys)

    # --- Content Tab ---
    def _build_content_tab(self):
        paned = ttk.PanedWindow(self.tabs['content'], orient=tk.HORIZONTAL)
        paned.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Left Panel (List)
        left = ttk.Frame(paned, width=300)
        paned.add(left, weight=1)
        
        # Tools
        tools = ttk.Frame(left)
        tools.pack(fill='x', pady=5)
        self.ent_search = PlaceholderEntry(tools, "Filter items...")
        self.ent_search.pack(side='left', fill='x', expand=True)
        self.ent_search.bind("<KeyRelease>", lambda e: self._refresh_list())
        
        # Stats
        self.lbl_stats = ttk.Label(left, text="Items: 0 | Size: 0 MB", font=("Segoe UI", 9))
        self.lbl_stats.pack(fill='x', pady=(0, 5))

        # Tree with Scrollbar
        tree_frame = ttk.Frame(left)
        tree_frame.pack(fill='both', expand=True)
        
        cols = ('Type', 'ID')
        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings', selectmode='extended')
        
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        vsb.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=vsb.set)
        
        self.tree.heading('Type', text='Type', command=lambda: self._sort('Type'))
        self.tree.heading('ID', text='ID', command=lambda: self._sort('ID'))
        self.tree.column('Type', width=60, anchor='center')
        self.tree.pack(side='left', fill='both', expand=True)
        
        self.tree.bind('<<TreeviewSelect>>', self._on_select)
        self.tree.bind("<Button-3>", self._show_context_menu)
        self.tree.bind("<Delete>", lambda e: self._del_item())
        
        # Ctrl+A
        def select_all(event):
            if event.keysym.lower() == 'a' and (event.state & 0x4 or event.state & 0x20000):
                self.tree.selection_set(self.tree.get_children())
                return "break"
            if event.keycode == 65 and (event.state & 0x4 or event.state & 0x20000):
                 self.tree.selection_set(self.tree.get_children())
                 return "break"
        self.tree.bind("<Control-Key>", select_all)
        
        # Buttons
        btns = ttk.Frame(left)
        btns.pack(fill='x', pady=5)
        ttk.Button(btns, text="+ Cassette", command=self._add_tape).pack(side='left', padx=2)
        ttk.Button(btns, text="+ Vinyl (Alpha)", command=self._add_vinyl).pack(side='left', padx=2)
        ttk.Button(btns, text="- Remove", command=self._del_item).pack(side='right', padx=2)

        # Details
        self.detail_frame = ttk.LabelFrame(paned, text="Details", padding=10)
        paned.add(self.detail_frame, weight=2)
        
        self._on_select(None)

    def _refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        query = self.ent_search.get().lower()
        if query == "filter items...": query = ""
        try:
             if self.ent_search._is_placeholder: query = ""
        except: pass
        
        items = [i for i in self.project.items if query in i.id.lower() or query in i.title.lower()]
        
        col, rev = self.sort_state['col'], self.sort_state['rev']
        key = (lambda x: x.type) if col == 'Type' else (lambda x: x.id)
        items.sort(key=key, reverse=rev)

        total_size = 0
        for i, item in enumerate(items):
            icon = "📼" if item.type == 'cassette' else "💿"
            tag = 'odd' if i % 2 else 'even'
            self.tree.insert('', 'end', iid=item.id, values=(icon, item.id), tags=(tag,))
            
            try:
                if isinstance(item, Cassette) and item.track and item.track.file_path:
                    total_size += Path(item.track.file_path).stat().st_size
                elif isinstance(item, Vinyl):
                     if item.side_a and item.side_a.file_path: total_size += Path(item.side_a.file_path).stat().st_size
                     if item.side_b and item.side_b.file_path: total_size += Path(item.side_b.file_path).stat().st_size
            except: pass
        
        self.tree.tag_configure('odd', background='#f0f0f0')
        
        sel_count = len(self.tree.selection())
        mb = total_size / (1024*1024)
        self.lbl_stats.config(text=f"Items Total: {len(items)} ({mb:.2f} MB) | Sel: {sel_count}")

    def _sort(self, col):
        if self.sort_state['col'] == col:
            self.sort_state['rev'] = not self.sort_state['rev']
        else:
            self.sort_state = {'col': col, 'rev': False}
        self._refresh_list()

    def _on_select(self, e):
        sel = self.tree.selection()
        self._refresh_stats_label()
        for w in self.detail_frame.winfo_children(): w.destroy()
        
        tips_text = "💡 Tip: Right-click items for more options.\n💡 Tip: Search bar supports ID and Titles.\n💡 Tip: Ctrl+S to save your project."
        lbl_tips = ttk.Label(self.detail_frame, text=tips_text, foreground="gray", justify='left')
        lbl_tips.pack(side='bottom', anchor='sw', padx=10, pady=10)
        
        if not sel:
            lbl = ttk.Label(self.detail_frame, text="No Item Selected", font=("Segoe UI", 14, "bold"), foreground="gray")
            lbl.pack(expand=True)
            return

        if len(sel) > 1:
            ttk.Label(self.detail_frame, text=f"{len(sel)} Items Selected", font=("Segoe UI", 12, "bold")).pack(pady=20)
            
            cassettes = 0
            vinyls = 0
            size = 0
            
            for s in sel:
                item = next((i for i in self.project.items if i.id == s), None)
                if item:
                    try:
                        if isinstance(item, Cassette): 
                            cassettes += 1
                            if item.track and item.track.file_path: 
                                size += Path(item.track.file_path).stat().st_size
                        elif isinstance(item, Vinyl): 
                            vinyls += 1
                            if item.side_a and item.side_a.file_path: 
                                size += Path(item.side_a.file_path).stat().st_size
                            if item.side_b and item.side_b.file_path: 
                                size += Path(item.side_b.file_path).stat().st_size
                    except: pass

            ttk.Label(self.detail_frame, text=f"📼 Cassettes: {cassettes}").pack(anchor='center')
            ttk.Label(self.detail_frame, text=f"💿 Vinyls: {vinyls}").pack(anchor='center', pady=(0, 10))
            
            msg_size = f"{size / (1024*1024):.2f} MB"
            ttk.Label(self.detail_frame, text=f"Selected Size: {msg_size}", font=("Segoe UI", 10, "bold")).pack(anchor='center')
            return

        item = next((i for i in self.project.items if i.id == sel[0]), None)
        if not item: return
        
        content = ttk.Frame(self.detail_frame)
        content.pack(fill='both', expand=True, padx=10, pady=10)
        
        ttk.Label(content, text=f"ID: {item.id}", font="bold").pack(anchor='w', pady=(0, 5))
        
        size_bytes = 0
        try:
             if isinstance(item, Cassette) and item.track and item.track.file_path: 
                 size_bytes = Path(item.track.file_path).stat().st_size
             elif isinstance(item, Vinyl):
                 if item.side_a and item.side_a.file_path: size_bytes += Path(item.side_a.file_path).stat().st_size
                 if item.side_b and item.side_b.file_path: size_bytes += Path(item.side_b.file_path).stat().st_size
        except: pass
        
        msg_size = f"{size_bytes / (1024*1024):.2f} MB" if size_bytes > 0 else "0.00 MB"
        ttk.Label(content, text=f"Size: {msg_size}", foreground="gray").pack(anchor='w', pady=(0, 10))
        
        row = ttk.Frame(content); row.pack(fill='x', pady=5)
        ttk.Label(row, text="Title:").pack(side='left')
        var_t = tk.StringVar(value=item.title)
        var_t.trace_add("write", lambda *a: setattr(item, 'title', var_t.get()))
        ttk.Entry(row, textvariable=var_t).pack(side='left', fill='x', expand=True)

        self._render_file_pickers(content, item)

    def _render_file_pickers(self, content, item):
        def file_picker(label, obj, attr, filetype):
            if not obj: return
            f = ttk.Frame(content); f.pack(fill='x', pady=2)
            ttk.Label(f, text=label).pack(side='left')
            curr_val = getattr(obj, attr, "")
            name = Path(curr_val).name if curr_val else "None"
            lbl_path = ttk.Label(f, text=name, foreground="blue" if curr_val else "black")
            lbl_path.pack(side='left', padx=5)
            if "OGG" in filetype[0] and curr_val:
                 ttk.Button(f, text="▶", width=3, command=lambda: self._play_audio(curr_val)).pack(side='left', padx=2)
            def pick():
                path = filedialog.askopenfilename(filetypes=[filetype])
                if path:
                    setattr(obj, attr, path)
                    if isinstance(obj, Track) and not obj.title: obj.title = Path(path).stem
                    lbl_path.config(text=Path(path).name, foreground="blue")
                    self._on_select(None)
            ttk.Button(f, text="📂", width=3, command=pick).pack(side='right')

        if isinstance(item, Cassette):
            if not item.track: item.track = Track()
            file_picker("Track:", item.track, "file_path", ("OGG", "*.ogg"))
        elif isinstance(item, Vinyl):
            file_picker("Cover:", item, "cover_image", ("Image", "*.png;*.jpg"))
            if not item.side_a: item.side_a = Track()
            file_picker("Side A:", item.side_a, "file_path", ("OGG", "*.ogg"))
            
            f_b = ttk.Frame(content); f_b.pack(fill='x', pady=5)
            check_b = tk.BooleanVar(value=bool(item.side_b))
            def toggle_b():
                if check_b.get(): 
                    if not item.side_b: item.side_b = Track()
                else: item.side_b = None
                self._on_select(None)
            ttk.Checkbutton(f_b, text="Has Side B", variable=check_b, command=toggle_b).pack(anchor='w')
            if item.side_b: file_picker("Side B:", item.side_b, "file_path", ("OGG", "*.ogg"))

    def _refresh_stats_label(self):
        items = self.project.items
        total_size = 0
        for item in items:
            try:
                if isinstance(item, Cassette) and item.track and item.track.file_path:
                    total_size += Path(item.track.file_path).stat().st_size
                elif isinstance(item, Vinyl):
                     if item.side_a and item.side_a.file_path: total_size += Path(item.side_a.file_path).stat().st_size
                     if item.side_b and item.side_b.file_path: total_size += Path(item.side_b.file_path).stat().st_size
            except: pass
        sel_count = len(self.tree.selection())
        mb = total_size / (1024*1024)
        self.lbl_stats.config(text=f"Items Total: {len(items)} ({mb:.2f} MB) | Sel: {sel_count}")

    def _show_context_menu(self, event):
        item_id = self.tree.identify_row(event.y)
        if item_id:
            if item_id not in self.tree.selection(): self.tree.selection_set(item_id)
            menu = tk.Menu(self, tearoff=0)
            menu.add_command(label="📂 Open File Location", command=self._open_file_location)
            menu.add_command(label="❌ Remove Item", command=self._del_item)
            menu.post(event.x_root, event.y_root)

    def _open_file_location(self):
        import subprocess, os
        sel = self.tree.selection()
        if not sel: return
        item = next((i for i in self.project.items if i.id == sel[0]), None)
        if not item: return
        path = None
        if isinstance(item, Cassette) and item.track.file_path: path = item.track.file_path
        elif isinstance(item, Vinyl) and item.side_a and item.side_a.file_path: path = item.side_a.file_path
        if path and Path(path).exists():
            try:
                if os.name == 'nt': subprocess.Popen(['explorer', '/select,', str(Path(path).resolve())])
            except: pass

    def _play_audio(self, path):
         import os
         if path and Path(path).exists():
             try: os.startfile(path)
             except: pass

    def _add_tape(self):
        paths = filedialog.askopenfilenames(filetypes=[("OGG", "*.ogg")])
        for p in paths:
            name = Path(p).stem
            safe_id = sanitize_id(name)
            while any(i.id == safe_id for i in self.project.items): safe_id += "_new"
            self.project.add_item(Cassette(title=name, id=safe_id, track=Track(name, "", p)))
        self._refresh_list()

    def _add_vinyl(self):
        name = simpledialog.askstring("New Vinyl", "Title:")
        if name:
            safe_id = sanitize_id(name)
            self.project.add_item(Vinyl(title=name, id=safe_id))
            self._refresh_list()

    def _del_item(self):
        for s in self.tree.selection(): self.project.remove_item(s)
        self._refresh_list()

    def _handle_ctrl_keys(self, e):
        code = e.keycode
        widget = self.focus_get()
        if code == 83: self.save_project()
        if not isinstance(widget, (tk.Entry, ttk.Entry, tk.Text)): return
        if code == 65:
            if isinstance(widget, tk.Text): widget.tag_add('sel', '1.0', 'end')
            elif isinstance(widget, tk.Entry): widget.select_range(0, 'end')
        elif code == 67: widget.event_generate("<<Copy>>")
        elif code == 86: widget.event_generate("<<Paste>>")
        elif code == 88: widget.event_generate("<<Cut>>")
        elif code == 90: widget.event_generate("<<Undo>>")

    def _validate_id(self, event=None):
        import re
        val = self.ent_id.get()
        if not re.match(r'^[a-zA-Z0-9_]*$', val):
            self.ent_id.configure(foreground='red')
            self.status_var.set("Invalid ID: Alphanumeric only.")
        else:
            self.ent_id.configure(foreground='black')
            self.status_var.set("Ready")

    def _auto_id(self):
        name = self.ent_name.get()
        if name:
            safe = sanitize_id(name)
            self.ent_id.put_text(safe)
            self._validate_id()


    # --- Project Tab ---
    def _build_project_tab(self):
        parent = self.tabs['project']
        
        # 1. Metadata Group
        frame_meta = ttk.LabelFrame(parent, text="Mod Metadata", padding=20)
        frame_meta.pack(fill='x', padx=20, pady=(20, 10))
        
        # Helper
        def add_field(container, row, label, var_name, tooltip, placeholder=""):
            ttk.Label(container, text=label).grid(row=row, column=0, sticky='w', pady=5)

            if placeholder:
                 entry = PlaceholderEntry(container, placeholder, width=40)
            else:
                 entry = ttk.Entry(container, width=40)
            
            entry.grid(row=row, column=1, sticky='w', pady=5, padx=5)
            setattr(self, var_name, entry)
            create_tooltip(entry, tooltip)
            return entry

        self.ent_id = add_field(frame_meta, 0, "Mod ID:", "ent_id", "Unique ID. No spaces.", "NewMod")
        self.ent_id.bind("<KeyRelease>", self._validate_id)
        
        self.ent_name = add_field(frame_meta, 1, "Mod Name:", "ent_name", "Visible name in game.", "e.g. Super Music Pack")
        ttk.Button(frame_meta, text="🪄 Gen ID", command=self._auto_id, width=10).grid(row=1, column=2, padx=5)

        self.ent_author = add_field(frame_meta, 2, "Author:", "ent_author", "Your nickname.", "e.g. DJ Zombo")
        
        ttk.Label(frame_meta, text="Description:").grid(row=3, column=0, sticky='nw', pady=5)
        self.txt_desc = tk.Text(frame_meta, height=5, width=40, undo=True)
        self.txt_desc.grid(row=3, column=1, sticky='w', pady=5, padx=5)

        # 2. Project Management Group
        frame_mgmt = ttk.LabelFrame(parent, text="Project Management", padding=20)
        frame_mgmt.pack(fill='x', padx=20, pady=10)
        
        ttk.Button(frame_mgmt, text="Save Project", command=self.save_project).grid(row=0, column=0, padx=5)
        ttk.Button(frame_mgmt, text="Load Project...", command=self.load_project).grid(row=0, column=1, padx=5)
        
        ttk.Label(frame_mgmt, text="Recent:").grid(row=0, column=2, padx=(20, 5))
        
        recents = self.service.config.get("recent_projects", [])
        self.combo_recent = ttk.Combobox(frame_mgmt, values=recents, width=50, state="readonly")
        if recents:
            self.combo_recent.set("Select a recent project...")
        self.combo_recent.grid(row=0, column=3, padx=5, sticky='ew')
        self.combo_recent.bind("<<ComboboxSelected>>", self._on_recent_select)
        
        frame_mgmt.columnconfigure(3, weight=1)

    def _on_recent_select(self, event):
        path = self.combo_recent.get()
        if path and path != "Select a recent project...":
             if Path(path).exists():
                 self.project = self.service.load_project(path)
                 self._load_ui_from_project()
                 self.status_var.set(f"Loaded {Path(path).name}")
                 self.combo_recent['values'] = self.service.config.get("recent_projects", [])
             else:
                 messagebox.showwarning("Not Found", f"Project file not found:\n{path}")

    # --- Build ---
    def _build_build_tab(self):
        f = self.tabs['build']
        
        # 1. Output Folder
        frame_out = ttk.LabelFrame(f, text="Output Settings", padding=10)
        frame_out.pack(fill='x', padx=10, pady=10)
        
        ttk.Label(frame_out, text="Output Folder:").pack(side='left')
        self.var_out_path = tk.StringVar(value=str(self.service.config.output_path))
        entry_out = ttk.Entry(frame_out, textvariable=self.var_out_path, state='readonly')
        entry_out.pack(side='left', fill='x', expand=True, padx=5)
        ttk.Button(frame_out, text="📂", width=3, command=self._browse_output).pack(side='left')

        # 2. Build Options
        frame_opts = ttk.LabelFrame(f, text="Build Options", padding=10)
        frame_opts.pack(fill='x', padx=10, pady=5)
        
        self.var_ws = tk.BooleanVar(value=self.service.config.get("build_workshop_copy", False))
        self.var_local = tk.BooleanVar(value=self.service.config.get("build_local_mods_copy", False))
        
        ttk.Checkbutton(frame_opts, text="Copy to Steam Workshop Folder (For Steam workshop upload)", variable=self.var_ws).pack(anchor='w', pady=2)
        ttk.Checkbutton(frame_opts, text="Copy to Zomboid/mods Folder (For in-game testing)", variable=self.var_local).pack(anchor='w', pady=2)
        
        # Build Button & Progress
        ttk.Button(f, text="BUILD MOD", command=self._run_build, width=30).pack(pady=10)
        self.progress = ttk.Progressbar(f, mode='indeterminate')
        self.progress.pack(fill='x', padx=10, pady=5)
        
        # 3. Log
        frame_log = ttk.LabelFrame(f, text="Build Log", padding=5)
        frame_log.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Toolbar
        toolbar = ttk.Frame(frame_log)
        toolbar.pack(fill='x', pady=(0, 5))
        ttk.Button(toolbar, text="❌ Clear", command=lambda: self.log_txt.delete('1.0', 'end')).pack(side='right', padx=2)
        ttk.Button(toolbar, text="📋 Copy", command=self._copy_log).pack(side='right', padx=2)
        
        self.log_txt = tk.Text(frame_log, height=10, state='normal')
        self.log_txt.pack(fill='both', expand=True)

    def _browse_output(self):
        path = filedialog.askdirectory()
        if path:
            self.service.config.set("output_path", path)
            self.var_out_path.set(path)

    def _copy_log(self):
        self.clipboard_clear()
        self.clipboard_append(self.log_txt.get('1.0', 'end'))
        self.status_var.set("Log copied to clipboard")

    def _on_log_event(self, msg: str, level: str):
        if not hasattr(self, 'log_txt'): return
        def append():
            try:
                self.log_txt.insert('end', f"[{level}] {msg}\n")
                self.log_txt.see('end')
                if "Build Complete" in msg or "Error" in msg or "Failed" in msg:
                     self.progress.stop()
            except: pass
        self.after(0, append)

    def _run_build(self):
        self._sync_project_info()
        
        # Validation
        if not self.project.info.id.strip() or self.project.info.id == "NewMod":
            messagebox.showerror("Error", "Please enter a valid Mod ID in the Project tab.")
            return
        
        if not self.project.items:
            messagebox.showerror("Error", "The project has no items. Please add at least one Cassette or Vinyl.")
            return

        self.project.workshop_copy = self.var_ws.get()
        self.project.local_mods_copy = self.var_local.get()
        
        self.service.config.set("build_workshop_copy", self.var_ws.get())
        self.service.config.set("build_local_mods_copy", self.var_local.get())
        
        self.log_txt.delete('1.0', 'end')
        self.progress.start(10)
        
        def task():
            try:
                ModBuilder(self.service.config).build(self.project)
            except Exception as e:
                EventBus.publish("build_log", f"Critical Build Error: {e}", "ERROR")

        threading.Thread(target=task, daemon=True).start()

    def _sync_project_info(self):
        self.project.info.id = self.ent_id.get()
        self.project.info.name = self.ent_name.get()
        self.project.info.author = self.ent_author.get()
        self.project.info.description = self.txt_desc.get("1.0", "end-1c").strip()

    def save_project(self):
        self._sync_project_info()
        initial = self.project.info.id + ".json"
        path = filedialog.asksaveasfilename(
            filetypes=[("JSON", "*.json")], 
            defaultextension=".json",
            initialfile=initial
        )
        if path:
            self.service.save_project(path)
            self.status_var.set(f"Saved to {Path(path).name}")

    def load_project(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if path:
            self.project = self.service.load_project(path)
            self._load_ui_from_project()
            self.status_var.set(f"Loaded {Path(path).name}")

    def _load_ui_from_project(self):
        self.ent_id.put_text(self.project.info.id)
        self.ent_name.put_text((self.project.info.name))
        self.ent_author.put_text(self.project.info.author)
        self.txt_desc.delete('1.0', 'end'); self.txt_desc.insert('1.0', self.project.info.description)
        self._refresh_list()
