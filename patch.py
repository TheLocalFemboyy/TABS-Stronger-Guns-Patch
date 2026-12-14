import sys
import subprocess
import threading
import queue
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

HERE = Path(__file__).resolve().parent
LINK = 'https://steamcommunity.com/sharedfiles/filedetails/?id=3855904927'
IDS = ('3851845883', '3148138736', '3148143301', '3735646417')


def valid_root(path):
    return bool(path) and all((Path(path) / i).is_dir() for i in IDS)


def command(action, root=''):
    args = [sys.executable, '-u', str(HERE / 'install.py')]
    if root and action != '--detect':
        args += ['--root', root]
    if action:
        args.append(action)
    return args


class PatchManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('[TABS] Stronger Guns Patch')
        self.geometry('850x620')
        self.minsize(680, 520)
        self.configure(bg='#15131d')
        self.root_path = ''
        self.busy = False
        self.events = queue.Queue()
        self.buttons = []
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TButton', background='#30283c', foreground='#ffffff', padding=10, font=('Segoe UI', 10), borderwidth=0)
        style.map('TButton', background=[('disabled', '#25222c'), ('active', '#50344d')], foreground=[('disabled', '#77717e')])
        style.configure('Accent.TButton', background='#ad1665', foreground='white')
        style.map('Accent.TButton', background=[('disabled', '#25222c'), ('active', '#cf247e')])
        panel = tk.Frame(self, bg='#15131d', padx=24, pady=20)
        panel.pack(fill='both', expand=True)
        tk.Label(panel, text='[TABS] Stronger Guns Patch', font=('Segoe UI', 24, 'bold'), fg='#fe1392', bg='#15131d').pack(anchor='w')
        tk.Label(panel, text='PATCH MANAGER  /  TheLocalFemboy', font=('Segoe UI', 10), fg='#bfb5cd', bg='#15131d').pack(anchor='w', pady=(0, 18))
        self.path_text = tk.StringVar(value='Steam library: Automatic detection')
        tk.Label(panel, textvariable=self.path_text, fg='#e9e3ef', bg='#252030', anchor='w', padx=12, pady=10, wraplength=760, justify='left').pack(fill='x')
        controls = tk.Frame(panel, bg='#15131d')
        controls.pack(fill='x', pady=12)
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=1)
        actions = [('Check compatibility', lambda: self.run('--check')), ('Install / update patch', lambda: self.confirm('')), ('Restore original files', lambda: self.confirm('--restore')), ('Set Workshop folder manually', self.manual), ('Detect Steam automatically', lambda: self.run('--detect')), ('Open Steam Workshop page', lambda: webbrowser.open(LINK))]
        for i, (label, callback) in enumerate(actions):
            b = ttk.Button(controls, text=label, command=callback, style='Accent.TButton' if i == 1 else 'TButton')
            b.grid(row=i//2, column=i%2, sticky='ew', padx=3, pady=3)
            self.buttons.append(b)
        log_frame = tk.Frame(panel, bg='#15131d')
        log_frame.pack(fill='both', expand=True)
        self.log = tk.Text(log_frame, bg='#0d0c13', fg='#e4dbe9', insertbackground='white', font=('Consolas', 10), relief='flat', padx=12, pady=10, wrap='word', state='disabled')
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.log.pack(side='left', fill='both', expand=True)
        bottom = tk.Frame(panel, bg='#15131d')
        bottom.pack(fill='x', pady=(12, 0))
        self.status = tk.StringVar(value='Ready')
        tk.Label(bottom, textvariable=self.status, fg='#bfb5cd', bg='#15131d').pack(side='left')
        ttk.Button(bottom, text='Exit', command=self.close).pack(side='right')
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.write('Ready. Close Teardown before installing or restoring the patch.\n')
        self.after(80, self.poll)

    def write(self, text):
        self.log.configure(state='normal')
        self.log.insert('end', text)
        self.log.see('end')
        self.log.configure(state='disabled')

    def set_root(self, path):
        self.root_path = path
        self.path_text.set('Steam library: ' + (path or 'Automatic detection'))

    def manual(self):
        messagebox.showinfo('Workshop folder', 'Select workshop\\content\\1167630.\nExample: D:\\SteamLibrary\\steamapps\\workshop\\content\\1167630', parent=self)
        path = filedialog.askdirectory(parent=self, title='Select Teardown Workshop folder', initialdir=self.root_path or str(HERE))
        if not path:
            return
        if not valid_root(path):
            messagebox.showerror('Invalid folder', 'One or more required mod folders are missing.', parent=self)
            return
        self.set_root(str(Path(path)))
        self.write('Success! Selected Workshop folder:\n' + self.root_path + '\n')

    def confirm(self, action):
        question = 'Restore original TABS files?' if action == '--restore' else 'Install or update the patch?'
        if messagebox.askyesno('Confirm', 'Close Teardown before continuing.\n\n' + question, parent=self):
            self.run(action)

    def run(self, action):
        if self.busy:
            return
        if not (HERE / 'install.py').is_file():
            messagebox.showerror('Missing installer', 'install.py must be next to patch.py.', parent=self)
            return
        self.busy = True
        for b in self.buttons:
            b.configure(state='disabled')
        self.status.set('Working...')
        self.write('\n' + {'--check':'Checking compatibility...', '--restore':'Restoring original files...', '--detect':'Detecting Steam Workshop folder...', '':'Installing / updating patch...'}[action] + '\n')
        threading.Thread(target=self.worker, args=(action, self.root_path), daemon=True).start()

    def worker(self, action, root):
        lines = []
        try:
            with subprocess.Popen(command(action, root), cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
                for line in proc.stdout:
                    lines.append(line)
                    self.events.put(('log', line))
                code = proc.wait()
            self.events.put(('done', (action, code, lines)))
        except Exception as exc:
            self.events.put(('log', str(exc) + '\n'))
            self.events.put(('done', (action, 1, lines)))

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'log':
                    self.write(value)
                else:
                    action, code, lines = value
                    if action == '--detect':
                        detected = next((line.strip() for line in lines if valid_root(line.strip())), '') if code == 0 else ''
                        if detected:
                            self.set_root(detected)
                            self.write('Success! Steam Workshop folder detected:\n' + detected + '\n')
                        else:
                            code = 1
                            self.write('Detection failed. Select the folder manually.\n')
                    elif code == 0:
                        self.write('Removed the patch and reverted to original state.\n' if action == '--restore' else 'Operation completed successfully.\n')
                    if code != 0:
                        self.write('Operation failed. Review the output above.\n')
                    self.status.set('Success' if code == 0 else 'Failed')
                    self.busy = False
                    for b in self.buttons:
                        b.configure(state='normal')
        except queue.Empty:
            pass
        self.after(80, self.poll)

    def close(self):
        if self.busy:
            messagebox.showinfo('Operation running', 'Wait until the current operation finishes before closing.', parent=self)
        else:
            self.destroy()


if __name__ == '__main__':
    PatchManager().mainloop()
