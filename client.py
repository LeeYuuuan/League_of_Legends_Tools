"""Local roster desktop prototype."""
import os
from io import BytesIO
from icons import profile_icon
try:
    from PIL import Image, ImageDraw, ImageOps, ImageTk
except ImportError:
    Image = None
import tkinter as tk
from tkinter import messagebox, ttk
from concurrent.futures import ThreadPoolExecutor

from lcu import LcuClient
from roster import RosterStore
from sqlite_store import SQLiteRoster

NAVY, PAPER, INK = "#15243b", "#f1f5fa", "#172941"
MUTED, TEAL, WHITE = "#65758d", "#087f75", "#ffffff"
FONT = "Segoe UI"
LOCK = "D:/RIOT/Riot Games/League of Legends/lockfile"


def label(parent, text, size=10, color=INK, bold=False, **kwargs):
    return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                    fg=color, bg=parent["bg"], anchor="w", **kwargs)


def button(parent, text, action, primary=False):
    return tk.Button(parent, text=text, command=action, relief="flat", bd=0,
                     cursor="hand2", font=(FONT, 10, "bold"), padx=14, pady=7,
                     bg=TEAL if primary else "#e2ebf3", fg=WHITE if primary else INK,
                     activebackground="#bfe8e2")


def frame(parent, bg=None, **kwargs):
    return tk.Frame(parent, bg=bg or parent["bg"], **kwargs)


def title(a):
    return (a.username or f"Account {a.local_id}") + (f" #{a.tag_line}" if a.tag_line else "")


def name(p):
    return p.name or f"Player {p.local_id}"


class Desktop:
    def __init__(self, root, store: RosterStore, source):
        self.root, self.store, self.source = root, store, source
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pid = None
        root.title("Peekly")
        root.geometry("1050x705")
        root.minsize(900, 620)
        root.configure(bg=PAPER)
        left = frame(root, NAVY, width=255)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        label(left, "◆   Peekly", 16, "#78dfce", True).pack(anchor="w", padx=19, pady=26)
        top = frame(left)
        top.pack(fill="x", padx=18)
        self.count = label(top, "Players", 15, WHITE, True)
        self.count.pack(side="left")
        button(top, "+", lambda: self.edit(None)).pack(side="right")
        label(left, "Search player or account", 9, "#afbed1").pack(anchor="w", padx=19, pady=(20, 5))
        self.query = tk.StringVar()
        tk.Entry(left, textvariable=self.query, bg="#273c57", fg=WHITE,
                 insertbackground=WHITE, relief="flat", font=(FONT, 11)).pack(fill="x", padx=19, ipady=7)
        self.query.trace_add("write", lambda *_: self.refresh(False))
        label(left, "LOCAL DATABASE\nSaved on this device", 9, "#afbed1").pack(side="bottom", padx=18, pady=20, anchor="w")
        self.list = tk.Listbox(left, font=(FONT, 12), bg=NAVY, fg=WHITE, bd=0,
                               selectbackground=TEAL, highlightthickness=0, activestyle="none",
                               exportselection=False)
        self.list.pack(fill="both", expand=True, padx=14, pady=18)
        self.list.bind("<<ListboxSelect>>", self.select)
        right = frame(root, padx=28, pady=22)
        right.pack(fill="both", expand=True)
        bar = frame(right)
        bar.pack(fill="x", pady=(0, 20))
        label(bar, "Roster", 21, INK, True).pack(side="left")
        self.sync_btn = button(bar, "Sync current account", self.sync, True)
        self.sync_btn.pack(side="right")
        self.status = label(right, "Ready", 9, MUTED)
        self.status.pack(side="bottom", fill="x", pady=(10, 0))
        self.body = frame(right)
        self.body.pack(fill="both", expand=True)
        self.refresh()
        self.root.after(1500, self.check_updates)

    def check_updates(self):
        if self.root.grab_current() is None and self.revision != getattr(self.store, "revision", None):
            self.refresh()
        self.root.after(1500, self.check_updates)

    def sync(self):
        self.sync_btn.configure(state="disabled")
        self.status.configure(text="Reading League Client...")
        future = self.pool.submit(self.source.current_account)

        def finish():
            if not future.done():
                self.root.after(80, finish)
                return
            self.sync_btn.configure(state="normal")
            try:
                account = self.store.save(future.result())
            except Exception:
                self.status.configure(text="Sync failed. Sign in to League Client and check the lockfile path.")
                return
            self.pid = account.player_ids[0]
            self.accounts[account.local_id] = account
            self.query.set("")
            self.refresh()
            self.status.configure(text="Synced  /  " + title(account))

        finish()

    def show_icon(self, canvas, icon_id, size, rounded=False):
        if Image is None or icon_id is None:
            return
        future = self.pool.submit(profile_icon, self.source, icon_id)

        def finish():
            if not canvas.winfo_exists():
                return
            if not future.done():
                self.root.after(70, finish)
                return
            data = future.result()
            if not data:
                return
            try:
                with Image.open(BytesIO(data)) as source:
                    image = ImageOps.fit(source.convert("RGB"), (size, size), Image.Resampling.LANCZOS)
            except OSError:
                return
            mask = Image.new("L", image.size)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, size-1, size-1),
                                                  radius=11 if rounded else size//2, fill=255)
            image.putalpha(mask)
            canvas.photo = ImageTk.PhotoImage(image)
            canvas.delete("all")
            canvas.create_image(0, 0, image=canvas.photo, anchor="nw")

        finish()

    def select(self, _):
        if self.list.curselection():
            self.pid = self.visible[self.list.curselection()[0]].local_id
            self.draw()

    def refresh(self, reload=True):
        if reload:
            self.revision = getattr(self.store, "revision", None)
            self.profiles, accounts = self.store.snapshot()
            self.accounts = {a.local_id: a for a in accounts}
        q = self.query.get().strip().casefold()
        self.visible = [p for p in self.profiles if q in name(p).casefold()
                        or any(q in title(self.accounts[i]).casefold() for i in p.account_ids)]
        self.count.configure(text=f"Players   {len(self.visible)}")
        self.list.delete(0, "end")
        ids = [p.local_id for p in self.visible]
        if self.pid not in ids:
            self.pid = ids[0] if ids else None
        for p in self.visible:
            self.list.insert("end", f"  {p.local_id:02}    {name(p)}")
        if ids:
            index = ids.index(self.pid)
            self.list.selection_set(index)
            self.list.see(index)
        self.draw()

    def draw(self):
        for child in self.body.winfo_children():
            child.destroy()
        p = next((item for item in self.visible if item.local_id == self.pid), None)
        if not p:
            box = frame(self.body, WHITE, padx=32, pady=35)
            box.pack(fill="x")
            label(box, "No results" if self.query.get() else "Your player directory", 19, INK, True).pack(anchor="w")
            label(box, "Search by nickname or Riot ID, sync an account, or add a player.", 11, MUTED).pack(anchor="w", pady=15)
            button(box, "Add player", lambda: self.edit(None), True).pack(anchor="w")
            return
        card = frame(self.body, WHITE, padx=22, pady=20)
        card.pack(fill="x")
        button(card, "Edit profile", lambda: self.edit(p)).pack(side="right")
        avatar = tk.Canvas(card, width=76, height=76, bg=WHITE, highlightthickness=0)
        avatar.pack(side="left", padx=(0, 18))
        avatar.create_oval(1, 1, 75, 75, fill="#d9f5ee", outline="")
        avatar.create_text(38, 38, text=name(p)[0].upper(), font=(FONT, 23, "bold"), fill=TEAL)
        for aid in p.account_ids:
            icon_id = self.accounts[aid].profile_icon_id
            if icon_id is not None:
                self.show_icon(avatar, icon_id, 76)
                break
        label(card, f"PLAYER   /   {p.local_id:04}", 9, TEAL, True).pack(anchor="w")
        label(card, name(p), 19, INK, True).pack(anchor="w")
        label(card, f"Gender   {p.gender or '—'}       Discord ID   {p.discord_id or '—'}", 10, MUTED).pack(anchor="w")
        bar = frame(self.body)
        bar.pack(fill="x", pady=(22, 12))
        label(bar, f"Linked accounts   ·   {len(p.account_ids)}", 13, INK, True).pack(side="left")
        button(bar, "Manage links", lambda: self.links(p)).pack(side="right")
        footer = frame(self.body, "#e2ebf3", padx=15, pady=10)
        footer.pack(fill="x", side="bottom", pady=(10, 0))
        label(footer, "Career   /   No match data imported", 10, MUTED, True).pack(anchor="w")
        canvas = tk.Canvas(self.body, bg=PAPER, highlightthickness=0)
        scroll = ttk.Scrollbar(self.body, command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(fill="both", expand=True)
        content = frame(canvas)
        window = canvas.create_window(0, 0, anchor="nw", window=content)
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        if not p.account_ids:
            label(content, "No linked accounts yet.", 11, MUTED).pack(anchor="w")
        for aid in p.account_ids:
            a = self.accounts[aid]
            row = frame(content, WHITE, padx=20, pady=14)
            row.pack(fill="x", pady=(0, 10))
            icon = tk.Canvas(row, width=56, height=56, bg=WHITE, highlightthickness=0)
            icon.pack(side="left", padx=(0, 16))
            icon.create_text(28, 28, text=title(a)[0].upper(), font=(FONT, 20, "bold"), fill=TEAL)
            self.show_icon(icon, a.profile_icon_id, 56, rounded=True)
            badge = "SHARED" if len(a.player_ids) > 1 else "SOLO"
            label(row, f"{badge}    /    A{aid:04}", 9, TEAL, True).pack(anchor="w")
            label(row, title(a), 15, INK, True).pack(anchor="w")
            xp = a.level_progress_percent
            label(row, f"Level {a.level or '—'}     ·     {str(xp)+'%' if xp is not None else '—'} level progress", 10, MUTED).pack(anchor="w")
            track = frame(row, "#e3ebf2", height=6)
            track.pack(fill="x", pady=(9, 2))
            frame(track, TEAL).place(relwidth=max(0, min(1, (xp or 0)/100)), relheight=1)

    def dialog(self, caption):
        win = tk.Toplevel(self.root, bg=WHITE, padx=24, pady=20)
        win.title(caption)
        win.transient(self.root)
        win.grab_set()
        label(win, caption, 16, INK, True).pack(anchor="w")
        return win

    def edit(self, p):
        win = self.dialog("Edit player" if p else "Add player")
        entries = {}
        for key, caption in [("name", "Nickname"), ("gender", "Gender (optional)"),
                             ("discord_id", "Discord ID (optional)")]:
            label(win, caption, 10, MUTED).pack(anchor="w", pady=(12, 4))
            field = tk.Entry(win, font=(FONT, 12), bg=PAPER, relief="flat", width=32)
            field.pack(ipady=6)
            field.insert(0, getattr(p, key, None) or "")
            entries[key] = field

        def save():
            values = {k: field.get() for k, field in entries.items()}
            try:
                saved = self.store.edit_player(p.local_id, **values) if p else self.store.create_player(**values)
            except ValueError as exc:
                messagebox.showerror("Profile", str(exc), parent=win)
                return
            self.pid = saved.local_id
            win.destroy()
            self.query.set("")
            self.refresh()
        button(win, "Save profile", save, True).pack(fill="x", pady=(20, 0))
        entries["name"].focus_set()

    def links(self, p):
        win = self.dialog("Manage links")
        label(win, "Select an account to change its association.", 10, MUTED).pack(pady=12)
        items = tk.Listbox(win, width=46, font=(FONT, 11), exportselection=False)
        items.pack()
        accounts = self.store.accounts()
        for a in accounts:
            state = "Linked" if p.local_id in a.player_ids else "Available"
            items.insert("end", f"{state}    A{a.local_id}    {title(a)}")

        def change(move=False):
            if not items.curselection():
                return
            a = accounts[items.curselection()[0]]
            if move:
                if not messagebox.askyesno("Transfer", "Make this the only player linked to this account?", parent=win):
                    return
                self.store.transfer(p.local_id, a.local_id)
            elif p.local_id in a.player_ids:
                try:
                    self.store.unlink(p.local_id, a.local_id)
                except ValueError as exc:
                    messagebox.showinfo("Link", str(exc), parent=win)
                    return
            else:
                self.store.link(p.local_id, a.local_id)
            win.destroy()
            self.refresh()
        bar = frame(win)
        bar.pack(fill="x", pady=14)
        button(bar, "Link / unlink", change).pack(side="left")
        button(bar, "Transfer here", lambda: change(True), True).pack(side="right")


if __name__ == "__main__":
    root = tk.Tk()
    store = SQLiteRoster()
    desktop = Desktop(root, store, LcuClient(os.getenv("LCU_LOCKFILE") or LOCK))
    desktop.sync()
    try:
        root.mainloop()
    finally:
        store.close()
