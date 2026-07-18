"""
TintForge — GTA V / FiveM tint palette builder
Builds uncompressed A8R8G8B8 DDS palettes (no mipmaps) for *_tnt shaders.

Run directly:   python TintForge.py
Build an exe:   pyinstaller --onefile --windowed --name TintForge TintForge.py
"""

import struct
import tkinter as tk
from tkinter import ttk, colorchooser, filedialog, messagebox

# ---------------------------------------------------------------- DDS writer

def write_dds(path, colours, width=256):
    """colours: list of (r, g, b). One solid row per colour, top = index 0.
    Uncompressed A8R8G8B8, single mip — safe for tint palettes."""
    h = len(colours)
    pixels = bytearray()
    for (r, g, b) in colours:
        pixels += struct.pack('<BBBB', b, g, r, 255) * width  # BGRA on disk

    DDSD = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000  # CAPS|HEIGHT|WIDTH|PITCH|PIXELFORMAT
    pf = struct.pack('<8I', 32, 0x40 | 0x1, 0, 32,
                     0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    header = struct.pack('<4s7I44x', b'DDS ', 124, DDSD, h, width, width * 4, 0, 1)
    header += pf + struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    with open(path, 'wb') as f:
        f.write(header + pixels)


def write_lua(path, entries):
    with open(path, 'w') as f:
        f.write('local Colours = {\n')
        for i, (name, (r, g, b)) in enumerate(entries):
            safe = name.strip().lower().replace(' ', '_') or f'colour{i}'
            f.write(f'    {safe:<12} = {i:>3},  -- RGB({r},{g},{b})\n')
        f.write('}\n')

# ---------------------------------------------------------------- defaults

DEFAULTS = [
    ("white", (245, 245, 245)), ("cream", (240, 228, 200)),
    ("beige", (214, 197, 171)), ("ivory", (250, 246, 230)),
    ("grey", (150, 150, 150)), ("charcoal", (60, 60, 65)),
    ("black", (25, 25, 25)), ("slate", (100, 110, 120)),
    ("red", (190, 45, 45)), ("maroon", (115, 25, 35)),
    ("salmon", (235, 140, 120)), ("coral", (240, 110, 90)),
    ("orange", (230, 130, 40)), ("gold", (205, 160, 60)),
    ("yellow", (235, 200, 70)), ("sand", (220, 200, 150)),
    ("green", (70, 150, 75)), ("forest", (40, 90, 50)),
    ("olive", (120, 125, 60)), ("lime", (160, 200, 80)),
    ("mint", (150, 215, 180)), ("teal", (40, 130, 130)),
    ("cyan", (80, 190, 210)), ("sky", (135, 190, 230)),
    ("blue", (55, 105, 190)), ("navy", (30, 45, 90)),
    ("purple", (125, 70, 160)), ("lavender", (190, 165, 220)),
    ("pink", (235, 150, 190)), ("wine", (100, 35, 60)),
    ("brown", (115, 80, 55)), ("silver", (200, 205, 210)),
]

MAX_ROWS = 256  # runtime tint index is effectively an 8-bit value

BG, PANEL, FG, ACCENT = '#1e1e24', '#2a2a32', '#e8e8ec', '#4a9eff'

# ---------------------------------------------------------------- app

class TintForge(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('TintForge — tint palette builder')
        self.geometry('760x640')
        self.configure(bg=BG)
        self.minsize(640, 480)
        self.entries = [(n, c) for n, c in DEFAULTS]

        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('.', background=BG, foreground=FG, fieldbackground=PANEL)
        style.configure('TButton', background=PANEL, foreground=FG, padding=6)
        style.map('TButton', background=[('active', ACCENT)])

        # top bar
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=10, pady=(10, 4))
        for text, cmd in (('+ Add row', self.add_row),
                          ('Save .DDS', self.save_dds),
                          ('Export Lua table', self.save_lua)):
            ttk.Button(bar, text=text, command=cmd).pack(side='left', padx=(0, 6))
        self.counter = tk.Label(bar, bg=BG, fg='#9a9aa4')
        self.counter.pack(side='right')

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=10, pady=(0, 10))

        # scrollable row list (left)
        left = tk.Frame(body, bg=BG)
        left.pack(side='left', fill='both', expand=True)
        self.canvas = tk.Canvas(left, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(left, orient='vertical', command=self.canvas.yview)
        self.rows_frame = tk.Frame(self.canvas, bg=BG)
        self.rows_frame.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        self.canvas.create_window((0, 0), window=self.rows_frame, anchor='nw')
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.canvas.bind_all('<MouseWheel>', lambda e: self.canvas.yview_scroll(
            -1 if e.delta > 0 else 1, 'units'))

        # live palette preview (right)
        right = tk.Frame(body, bg=BG)
        right.pack(side='right', fill='y', padx=(10, 0))
        tk.Label(right, text='Palette preview', bg=BG, fg='#9a9aa4').pack()
        self.preview = tk.Canvas(right, width=140, height=520, bg=PANEL,
                                 highlightthickness=1, highlightbackground='#3a3a44')
        self.preview.pack(pady=4)

        self.rebuild()

    # ---------------- row management ----------------
    def rebuild(self):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        self._name_vars = []
        for i, (name, rgb) in enumerate(self.entries):
            row = tk.Frame(self.rows_frame, bg=BG)
            row.pack(fill='x', pady=1)
            tk.Label(row, text=f'{i:>3}', width=4, bg=BG, fg='#7a7a84',
                     font=('Consolas', 10)).pack(side='left')
            sw = tk.Button(row, width=8, bg=self.hex(rgb),
                           activebackground=self.hex(rgb), relief='flat',
                           command=lambda i=i: self.pick(i))
            sw.pack(side='left', padx=4)
            var = tk.StringVar(value=name)
            var.trace_add('write', lambda *_ , i=i, v=var:
                          self.rename(i, v.get()))
            tk.Entry(row, textvariable=var, bg=PANEL, fg=FG, relief='flat',
                     insertbackground=FG, width=16).pack(side='left', padx=4)
            self._name_vars.append(var)
            tk.Label(row, text='RGB(%d,%d,%d)' % rgb, bg=BG, fg='#7a7a84',
                     font=('Consolas', 9)).pack(side='left', padx=4)
            ttk.Button(row, text='✕', width=3,
                       command=lambda i=i: self.remove(i)).pack(side='right')
        self.counter.config(text=f'{len(self.entries)} / {MAX_ROWS} tints')
        self.draw_preview()

    def draw_preview(self):
        self.preview.delete('all')
        n = max(len(self.entries), 1)
        h = 520 / n
        for i, (_, rgb) in enumerate(self.entries):
            self.preview.create_rectangle(0, i * h, 140, (i + 1) * h,
                                          fill=self.hex(rgb), outline='')

    @staticmethod
    def hex(rgb):
        return '#%02x%02x%02x' % rgb

    def pick(self, i):
        name, rgb = self.entries[i]
        res = colorchooser.askcolor(color=self.hex(rgb),
                                    title=f'Tint {i} — {name}')
        if res and res[0]:
            self.entries[i] = (name, tuple(int(v) for v in res[0]))
            self.rebuild()

    def rename(self, i, name):
        _, rgb = self.entries[i]
        self.entries[i] = (name, rgb)

    def add_row(self):
        if len(self.entries) >= MAX_ROWS:
            messagebox.showwarning('Limit', f'Max {MAX_ROWS} tints — the game '
                                   'stores the tint index as an 8-bit value.')
            return
        self.entries.append((f'colour{len(self.entries)}', (200, 200, 200)))
        self.rebuild()

    def remove(self, i):
        if len(self.entries) <= 1:
            return
        del self.entries[i]
        self.rebuild()

    # ---------------- export ----------------
    def save_dds(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.dds', initialfile='tint_pal.dds',
            filetypes=[('DDS texture', '*.dds')])
        if not path:
            return
        write_dds(path, [rgb for _, rgb in self.entries])
        messagebox.showinfo('Saved', f'Palette written:\n{path}\n\n'
                            f'{len(self.entries)} rows, 256 px wide, '
                            'A8R8G8B8 uncompressed, no mipmaps.')

    def save_lua(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.lua', initialfile='colours_table.lua',
            filetypes=[('Lua', '*.lua')])
        if not path:
            return
        write_lua(path, self.entries)
        messagebox.showinfo('Saved', f'Lua table written:\n{path}')


if __name__ == '__main__':
    TintForge().mainloop()
