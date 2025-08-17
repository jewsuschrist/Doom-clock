import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, font, filedialog
import datetime as dt
import json, os, hashlib, random, sys

# Optional sound (Windows only)
try:
    import winsound
    HAVE_SOUND = True
except Exception:
    HAVE_SOUND = False

DATA_FILE = "wednesday_doom.json"

DEFAULT_QUOTES = [
    "Only {days} days until your inevitable humiliation.",
    "Time flies… like a raven fleeing a corpse.",
    "You’re running out of time. Delicious.",
    "Hope is the prettiest lie. You have {hours} hours left.",
    "Another step toward the abyss.",
    "Dread makes an excellent breakfast. {minutes} minutes to savor it.",
    "Your deadline approaches like a hearse without brakes.",
    "Tick. Tock. Misery o’clock.",
    "If fear built muscle, you’d be unstoppable by now.",
]

DEFAULT_DATA = {
    "password": None,  # sha256 hex or None
    "settings": {
        "theme": "void",  # void|slate|bone
        "font": {"family": "Segoe UI", "size": 11},
        "sounds": True,
        "quote_interval_sec": 20,
        "window": {"w": 820, "h": 560}
    },
    "quotes": DEFAULT_QUOTES,
    "events": [
        # {"name":"Exam", "when":"2025-10-31 08:00", "color":"#b91c1c", "pinned": True}
    ],
    "pinned_event": None
}

THEMES = {
    "void": {
        "bg": "#0b0b0b", "fg": "#e5e5e5", "accent": "#a855f7", "muted": "#1f1f1f"
    },
    "slate": {
        "bg": "#111827", "fg": "#e5e7eb", "accent": "#14b8a6", "muted": "#1f2937"
    },
    "bone": {
        "bg": "#1a1a18", "fg": "#f0ead2", "accent": "#eab308", "muted": "#2a2a26"
    }
}

DATE_FORMATS = [
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y"
]

# ---------------- Persistence ----------------

def load_data():
    if not os.path.exists(DATA_FILE):
        return json.loads(json.dumps(DEFAULT_DATA))
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        messagebox.showwarning("Data Error", "Save file is corrupted. Loading defaults.")
        return json.loads(json.dumps(DEFAULT_DATA))
    # Ensure keys
    def merge(d, template):
        for k, v in template.items():
            if k not in d:
                d[k] = v
            elif isinstance(v, dict):
                merge(d[k], v)
        return d
    return merge(data, DEFAULT_DATA)


def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ---------------- Utilities ----------------

def parse_datetime(text: str) -> dt.datetime | None:
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, fmt)
        except Exception:
            pass
    return None


def fmt_delta(tdelta: dt.timedelta):
    total = int(tdelta.total_seconds())
    neg = total < 0
    total = abs(total)
    days = total // 86400
    rem = total % 86400
    hours = rem // 3600
    rem %= 3600
    minutes = rem // 60
    seconds = rem % 60
    return neg, days, hours, minutes, seconds


def human_delta(tdelta: dt.timedelta):
    neg, d, h, m, s = fmt_delta(tdelta)
    sign = "-" if neg else ""
    return f"{sign}{d}d {h:02}h:{m:02}m:{s:02}s", {
        "negative": neg, "days": d, "hours": h, "minutes": m, "seconds": s
    }


# ---------------- Main App ----------------

class WednesdayApp:
    def __init__(self):
        self.data = load_data()
        self.root = tk.Tk()
        self.root.title("Wednesday’s Countdown to Doom")
        self.apply_theme()
        w = self.data["settings"]["window"]["w"]
        h = self.data["settings"]["window"]["h"]
        self.root.geometry(f"{w}x{h}")

        # Font
        fcfg = self.data["settings"]["font"]
        self.app_font = font.Font(family=fcfg["family"], size=fcfg["size"])

        # Password gate if set
        if self.data.get("password"):
            pw = simpledialog.askstring("Enter the darkness", "Password:", show="*")
            if not pw or sha256(pw) != self.data["password"]:
                messagebox.showerror("Denied", "Wrong password. Begone.")
                self.root.destroy()
                return

        self.make_ui()
        self.update_loop()
        self.quote_loop()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.mainloop()

    # ---------- Theming ----------
    def apply_theme(self):
        theme = THEMES.get(self.data["settings"]["theme"], THEMES["void"])
        self.theme = theme
        self.root.configure(bg=theme["bg"]) 
        try:
            style = ttk.Style()
            style.theme_use('clam')
            style.configure('TFrame', background=theme['bg'])
            style.configure('TLabel', background=theme['bg'], foreground=theme['fg'])
            style.configure('TButton', background=theme['muted'], foreground=theme['fg'])
            style.configure('TLabelframe', background=theme['bg'], foreground=theme['fg'])
            style.configure('TLabelframe.Label', background=theme['bg'], foreground=theme['fg'])
            style.configure('TEntry', fieldbackground=theme['muted'], foreground=theme['fg'])
            style.configure('Treeview', background=theme['muted'], fieldbackground=theme['muted'], foreground=theme['fg'])
            style.map('TButton', background=[('active', theme['accent'])])
        except Exception:
            pass

    # ---------- UI ----------
    def make_ui(self):
        bg, fg, accent, muted = self.theme['bg'], self.theme['fg'], self.theme['accent'], self.theme['muted']

        # Top Header
        header = ttk.Frame(self.root, padding=10)
        header.pack(side=tk.TOP, fill=tk.X)
        self.title_lbl = ttk.Label(header, text="Countdown to Doom", font=(self.app_font.actual('family'), self.app_font.actual('size')+6, 'bold'))
        self.title_lbl.pack(side=tk.LEFT)

        ttk.Button(header, text="Settings ⚙", command=self.open_settings).pack(side=tk.RIGHT, padx=4)
        ttk.Button(header, text="Export", command=self.export_data).pack(side=tk.RIGHT, padx=4)
        ttk.Button(header, text="Import", command=self.import_data).pack(side=tk.RIGHT, padx=4)

        # Main split
        body = ttk.Frame(self.root, padding=10)
        body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        left = ttk.Frame(body)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right = ttk.Frame(body)
        right.pack(side=tk.LEFT, fill=tk.Y)

        # Event list
        columns = ("when")
        self.tree = ttk.Treeview(left, columns=("when",), show="headings", height=15)
        self.tree.heading("when", text="Event (date)")
        self.tree.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())

        # Buttons under list
        btns = ttk.Frame(left)
        btns.pack(side=tk.TOP, fill=tk.X, pady=6)
        ttk.Button(btns, text="Add", command=self.add_event).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, text="Edit", command=self.edit_event).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, text="Delete", command=self.delete_event).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, text="Pin", command=self.pin_event).pack(side=tk.LEFT, padx=2)
        ttk.Button(btns, text="Copy Countdown", command=self.copy_countdown).pack(side=tk.LEFT, padx=2)

        # Detail / countdown
        detail = ttk.LabelFrame(right, text="Doom Approaches", padding=10)
        detail.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.event_name = ttk.Label(detail, text="No event selected", font=(self.app_font.actual('family'), self.app_font.actual('size')+2, 'bold'))
        self.event_name.pack(anchor='w', pady=(0,6))

        self.when_lbl = ttk.Label(detail, text="—")
        self.when_lbl.pack(anchor='w')

        self.countdown_lbl = ttk.Label(detail, text="d 00:00:00", font=(self.app_font.actual('family'), self.app_font.actual('size')+10, 'bold'))
        self.countdown_lbl.pack(anchor='w', pady=10)

        self.quote_lbl = ttk.Label(detail, text="", wraplength=280, font=(self.app_font.actual('family'), self.app_font.actual('size'))) 
        self.quote_lbl.pack(anchor='w', pady=6)

        # Raven mode
        raven = ttk.Frame(right)
        raven.pack(side=tk.TOP, fill=tk.X, pady=8)
        ttk.Button(raven, text="Raven Mode", command=self.raven_mode).pack(side=tk.LEFT)

        self.refresh_tree()
        self.select_pinned_or_first()

    # ---------- Event CRUD ----------
    def refresh_tree(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        # Sort by time
        def parse_when(e):
            d = parse_datetime(e.get('when','') )
            return d or dt.datetime.max
        events = sorted(self.data['events'], key=parse_when)
        for idx, e in enumerate(events):
            label = f"{e['name']}  ({e['when']})"
            self.tree.insert('', 'end', iid=str(idx), values=(label,))
        self.sorted_events = events

    def get_selected_event(self):
        sel = self.tree.selection()
        if not sel:
            return None, None
        i = int(sel[0])
        event = self.sorted_events[i]
        return i, event

    def on_select(self):
        _, e = self.get_selected_event()
        self.show_event(e)

    def show_event(self, e):
        if not e:
            self.event_name.config(text="No event selected")
            self.when_lbl.config(text="—")
            self.countdown_lbl.config(text="—")
            return
        self.event_name.config(text=e['name'])
        self.when_lbl.config(text=e['when'])

    def add_event(self):
        self.event_dialog()

    def edit_event(self):
        i, e = self.get_selected_event()
        if e is None:
            return
        self.event_dialog(e)

    def delete_event(self):
        i, e = self.get_selected_event()
        if e is None:
            return
        if messagebox.askyesno("Erase", f"Delete '{e['name']}'? It deserves it."):
            self.data['events'].remove(e)
            if self.data.get('pinned_event') == e.get('name'):
                self.data['pinned_event'] = None
            save_data(self.data)
            self.refresh_tree()
            self.select_pinned_or_first()

    def pin_event(self):
        i, e = self.get_selected_event()
        if e is None:
            return
        self.data['pinned_event'] = e['name']
        save_data(self.data)
        messagebox.showinfo("Pinned", f"'{e['name']}' is now your Doom.")

    def select_pinned_or_first(self):
        name = self.data.get('pinned_event')
        target_idx = 0
        for idx, e in enumerate(self.sorted_events):
            if e['name'] == name:
                target_idx = idx
                break
        if self.sorted_events:
            iid = str(target_idx)
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.show_event(self.sorted_events[target_idx])

    def event_dialog(self, event=None):
        bg, fg = self.theme['bg'], self.theme['fg']
        win = tk.Toplevel(self.root)
        win.title("Event")
        win.configure(bg=bg)
        ttk.Label(win, text="Name").grid(row=0, column=0, sticky='w', padx=6, pady=4)
        name_var = tk.StringVar(value=(event['name'] if event else ""))
        ttk.Entry(win, textvariable=name_var, width=28).grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(win, text="Date/Time").grid(row=1, column=0, sticky='w', padx=6, pady=4)
        when_var = tk.StringVar(value=(event['when'] if event else dt.datetime.now().strftime("%Y-%m-%d %H:%M")))
        ent_when = ttk.Entry(win, textvariable=when_var, width=28)
        ent_when.grid(row=1, column=1, padx=6, pady=4)
        ttk.Label(win, text="Formats: YYYY-MM-DD HH:MM or YYYY-MM-DD").grid(row=2, column=0, columnspan=2, padx=6, sticky='w')

        ttk.Label(win, text="Color (#hex)").grid(row=3, column=0, sticky='w', padx=6, pady=4)
        color_var = tk.StringVar(value=(event.get('color','#b91c1c') if event else '#b91c1c'))
        ttk.Entry(win, textvariable=color_var, width=28).grid(row=3, column=1, padx=6, pady=4)

        pin_var = tk.BooleanVar(value=(event.get('pinned', False) if event else False))
        ttk.Checkbutton(win, text="Pin as Doom", variable=pin_var).grid(row=4, column=0, columnspan=2, padx=6, pady=6, sticky='w')

        def ok():
            name = name_var.get().strip()
            when = when_var.get().strip()
            d = parse_datetime(when)
            if not name or not d:
                messagebox.showerror("No", "Give it a name and a valid date.")
                return
            item = {"name": name, "when": d.strftime("%Y-%m-%d %H:%M"), "color": color_var.get().strip() or "#b91c1c", "pinned": pin_var.get()}
            if event:
                # replace
                idx = self.data['events'].index(event)
                self.data['events'][idx] = item
            else:
                self.data['events'].append(item)
            if pin_var.get():
                self.data['pinned_event'] = name
            save_data(self.data)
            self.refresh_tree()
            self.select_pinned_or_first()
            win.destroy()

        ttk.Button(win, text="OK", command=ok).grid(row=5, column=0, padx=6, pady=10)
        ttk.Button(win, text="Cancel", command=win.destroy).grid(row=5, column=1, padx=6, pady=10, sticky='e')

    # ---------- Settings ----------
    def open_settings(self):
        bg, fg, accent, muted = self.theme['bg'], self.theme['fg'], self.theme['accent'], self.theme['muted']
        s = tk.Toplevel(self.root)
        s.title("Settings")
        s.configure(bg=bg)
        box = ttk.Notebook(s)
        box.pack(fill=tk.BOTH, expand=True)

        # General Tab
        gen = ttk.Frame(box, padding=10)
        box.add(gen, text="General")

        ttk.Label(gen, text="Theme").grid(row=0, column=0, sticky='w')
        theme_var = tk.StringVar(value=self.data['settings']['theme'])
        ttk.Combobox(gen, textvariable=theme_var, values=list(THEMES.keys()), width=12).grid(row=0, column=1, sticky='w', padx=6)

        ttk.Label(gen, text="Font Family").grid(row=1, column=0, sticky='w', pady=4)
        fam_var = tk.StringVar(value=self.data['settings']['font']['family'])
        ttk.Entry(gen, textvariable=fam_var, width=18).grid(row=1, column=1, sticky='w', padx=6)
        ttk.Label(gen, text="Font Size").grid(row=2, column=0, sticky='w', pady=4)
        size_var = tk.IntVar(value=self.data['settings']['font']['size'])
        ttk.Spinbox(gen, from_=8, to=28, textvariable=size_var, width=6).grid(row=2, column=1, sticky='w', padx=6)

        sound_var = tk.BooleanVar(value=self.data['settings'].get('sounds', True))
        ttk.Checkbutton(gen, text="Enable grim beeps (milestones)", variable=sound_var).grid(row=3, column=0, columnspan=2, sticky='w', pady=4)

        ttk.Label(gen, text="Quote Interval (sec)").grid(row=4, column=0, sticky='w', pady=4)
        qi_var = tk.IntVar(value=self.data['settings'].get('quote_interval_sec', 20))
        ttk.Spinbox(gen, from_=5, to=120, textvariable=qi_var, width=6).grid(row=4, column=1, sticky='w', padx=6)

        def save_gen():
            self.data['settings']['theme'] = theme_var.get()
            self.data['settings']['font']['family'] = fam_var.get().strip() or 'Segoe UI'
            self.data['settings']['font']['size'] = int(size_var.get())
            self.data['settings']['sounds'] = bool(sound_var.get())
            self.data['settings']['quote_interval_sec'] = int(qi_var.get())
            save_data(self.data)
            messagebox.showinfo("Saved", "Settings saved. Restart to fully apply fonts/theme.")
        ttk.Button(gen, text="Save", command=save_gen).grid(row=5, column=0, pady=8)

        # Password Tab
        sec = ttk.Frame(box, padding=10)
        box.add(sec, text="Security")
        ttk.Label(sec, text="Password is optional. Set or remove it here.").grid(row=0, column=0, columnspan=2, sticky='w')

        def change_pw():
            if self.data.get('password'):
                old = simpledialog.askstring("Authentication", "Current password:", show='*', parent=sec)
                if not old or sha256(old) != self.data['password']:
                    messagebox.showerror("No", "Wrong current password.")
                    return
            new = simpledialog.askstring("New Password", "Enter new password (blank = remove):", show='*', parent=sec)
            if new:
                self.data['password'] = sha256(new)
                messagebox.showinfo("Locked", "Password updated.")
            else:
                self.data['password'] = None
                messagebox.showinfo("Freed", "Password removed.")
            save_data(self.data)
        ttk.Button(sec, text="Set / Change Password", command=change_pw).grid(row=1, column=0, pady=8)

        # Quotes Tab
        qt = ttk.Frame(box, padding=10)
        box.add(qt, text="Quotes")
        ttk.Label(qt, text="Wednesday-ish quotes (use {days},{hours},{minutes} in text)").pack(anchor='w')
        self.quote_list = tk.Listbox(qt, height=10)
        self.quote_list.pack(fill=tk.BOTH, expand=True, pady=6)
        for q in self.data['quotes']:
            self.quote_list.insert(tk.END, q)

        qbtns = ttk.Frame(qt); qbtns.pack(fill=tk.X)
        ttk.Button(qbtns, text="Add", command=lambda:self.quote_add()).pack(side=tk.LEFT, padx=2)
        ttk.Button(qbtns, text="Edit", command=lambda:self.quote_edit()).pack(side=tk.LEFT, padx=2)
        ttk.Button(qbtns, text="Delete", command=lambda:self.quote_del()).pack(side=tk.LEFT, padx=2)

    def quote_add(self):
        q = simpledialog.askstring("Add Quote", "Enter your gloomy wisdom:")
        if q:
            self.data['quotes'].append(q)
            save_data(self.data)
            self.quote_list.insert(tk.END, q)

    def quote_edit(self):
        sel = self.quote_list.curselection()
        if not sel:
            return
        idx = sel[0]
        current = self.data['quotes'][idx]
        q = simpledialog.askstring("Edit Quote", "Rewrite your curse:", initialvalue=current)
        if q is not None:
            self.data['quotes'][idx] = q
            save_data(self.data)
            self.quote_list.delete(idx)
            self.quote_list.insert(idx, q)

    def quote_del(self):
        sel = self.quote_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if messagebox.askyesno("Delete", "Erase this morbid thought?"):
            del self.data['quotes'][idx]
            save_data(self.data)
            self.quote_list.delete(idx)

    # ---------- Export / Import ----------
    def export_data(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON","*.json")], title="Export Data")
        if not path:
            return
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2)
        messagebox.showinfo("Exported", "Your despair is portable now.")

    def import_data(self):
        path = filedialog.askopenfilename(filetypes=[("JSON","*.json")], title="Import Data")
        if not path:
            return
        try:
            with open(path, 'r', encoding='utf-8') as f:
                incoming = json.load(f)
            # naive replace; keep current password unless incoming has one
            keep_pw = self.data.get('password')
            self.data = load_data()  # ensure structure
            self.data.update(incoming)
            if incoming.get('password') is None:
                self.data['password'] = keep_pw
            save_data(self.data)
            self.apply_theme()
            self.refresh_tree()
            self.select_pinned_or_first()
            messagebox.showinfo("Imported", "New horrors installed.")
        except Exception as e:
            messagebox.showerror("No", f"Failed to import: {e}")

    # ---------- Update & Quotes ----------
    def current_event(self):
        # Prefer selection; fallback to pinned; else first upcoming
        i, e = self.get_selected_event()
        if e:
            return e
        # fallback logic
        name = self.data.get('pinned_event')
        for ev in self.sorted_events:
            if ev['name'] == name:
                return ev
        now = dt.datetime.now()
        upcoming = []
        for ev in self.sorted_events:
            d = parse_datetime(ev['when'])
            if d and d >= now:
                upcoming.append((d, ev))
        if upcoming:
            return sorted(upcoming, key=lambda x: x[0])[0][1]
        return self.sorted_events[0] if self.sorted_events else None

    def update_loop(self):
        e = self.current_event()
        if e:
            when = parse_datetime(e['when'])
            if when:
                now = dt.datetime.now()
                delta = when - now
                text, parts = human_delta(delta)
                self.countdown_lbl.config(text=text)
                # milestone beeps
                if self.data['settings'].get('sounds', True) and HAVE_SOUND:
                    if parts['negative'] is False and parts['days'] == 0 and parts['hours'] == 0 and parts['minutes'] == 0 and parts['seconds'] == 10:
                        winsound.Beep(600, 120)
                    if parts['negative'] is False and parts['days'] == 0 and parts['hours'] == 0 and parts['minutes'] == 0 and parts['seconds'] == 0:
                        winsound.Beep(800, 400)
        else:
            self.countdown_lbl.config(text="—")
        self.root.after(1000, self.update_loop)

    def quote_loop(self):
        e = self.current_event()
        quotes = self.data.get('quotes', DEFAULT_QUOTES)
        if quotes:
            q = random.choice(quotes)
            parts = {"days": 0, "hours": 0, "minutes": 0, "seconds": 0}
            if e:
                when = parse_datetime(e['when'])
                if when:
                    _, d, h, m, s = fmt_delta(when - dt.datetime.now())
                    parts = {"days": d, "hours": h, "minutes": m, "seconds": s}
            try:
                q = q.format(**parts)
            except Exception:
                pass
            self.quote_lbl.config(text=q)
        self.root.after(max(3000, int(self.data['settings'].get('quote_interval_sec',20))*1000), self.quote_loop)

    # ---------- Fun ----------
    def raven_mode(self):
        # invert background/foreground for 5 seconds
        old_theme = self.data['settings']['theme']
        self.data['settings']['theme'] = 'bone' if old_theme != 'bone' else 'void'
        self.apply_theme()
        self.root.after(5000, lambda: (self.data['settings'].__setitem__('theme', old_theme), self.apply_theme()))

    def copy_countdown(self):
        e = self.current_event()
        if not e:
            return
        when = parse_datetime(e['when'])
        if not when:
            return
        text, _ = human_delta(when - dt.datetime.now())
        s = f"{e['name']}: {text} (until {e['when']})"
        self.root.clipboard_clear(); self.root.clipboard_append(s); self.root.update()
        messagebox.showinfo("Copied", "A grim reminder now haunts your clipboard.")

    # ---------- Window mgmt ----------
    def on_close(self):
        try:
            w = self.root.winfo_width(); h = self.root.winfo_height()
            self.data['settings']['window'] = {"w": w, "h": h}
            save_data(self.data)
        except Exception:
            pass
        self.root.destroy()


if __name__ == '__main__':
    WednesdayApp()
