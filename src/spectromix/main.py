import ctypes
import sys
import tkinter as tk

from spectromix.ui import SpectrumApp


def main() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "spectromix.ftir.viewer"
            )
        except Exception:
            pass

    root = tk.Tk()
    SpectrumApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()