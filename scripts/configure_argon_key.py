"""Configure the Argon proxy credential outside the repository, without echoing it."""
import argparse
import getpass
import os
from pathlib import Path
import tempfile


def default_key_path():
    directory = Path(os.environ['LOCALAPPDATA']) if os.environ.get('LOCALAPPDATA') else Path.home() / '.config'
    return directory / 'data8014' / 'argon-api-key.txt'


def save_key(value, path):
    key = value.strip()
    if not key or any(char.isspace() for char in key) or key in ('xxx', 'your_api_key_here'):
        raise ValueError('Enter a nonempty API key with no whitespace.')
    path = Path(path).expanduser().resolve()
    repo = Path(__file__).resolve().parents[1]
    if path.is_relative_to(repo):
        raise ValueError('The credential file must be outside the repository.')
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.argon-key-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(key + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def window(path):
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.title('DATA8014 — Argon API key')
    root.geometry('540x230')
    root.resizable(False, False)
    root.attributes('-topmost', True)
    tk.Label(root, text='Configure the key for the Argon research reviewer', font=('Segoe UI', 12, 'bold')).pack(pady=(18, 9))
    tk.Label(root, text='Endpoint: https://a.loping151.net/v1\nModel: [j]gemini-4-argon-high\nSaved only in your local user profile, outside the repo.', justify='left').pack()
    entry = tk.Entry(root, show='*', width=65)
    entry.pack(padx=20, pady=12)
    entry.focus_set()
    def submit(_event=None):
        try:
            save_key(entry.get(), path)
        except (ValueError, OSError):
            messagebox.showerror('Could not save', 'Enter a nonempty key with no whitespace; check the local credential directory.', parent=root)
            return
        entry.delete(0, tk.END)
        messagebox.showinfo('Saved', 'Argon credential saved outside the repo. No API request was made by this setup window.', parent=root)
        root.destroy()
    tk.Button(root, text='Save key', command=submit, width=16).pack()
    root.bind('<Return>', submit)
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--window', action='store_true', help='Open a masked local input window')
    parser.add_argument('--output', type=Path, default=default_key_path())
    args = parser.parse_args()
    if args.window:
        window(args.output)
    else:
        save_key(getpass.getpass('Argon API key (hidden input): '), args.output)
        print('Argon credential saved outside the repository.')


if __name__ == '__main__':
    main()
