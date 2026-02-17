import tkinter as tk
from tkinter import ttk

class ToolTip:
    """
    It creates a tooltip for a given widget as the mouse goes on it.
    """
    def __init__(self, widget, text='widget info'):
        self.widget = widget
        self.text = text
        self.tip_window = None
        self.id = None
        self.x = self.y = 0
        self._id1 = self.widget.bind("<Enter>", self.enter)
        self._id2 = self.widget.bind("<Leave>", self.leave)
        self._id3 = self.widget.bind("<ButtonPress>", self.leave)

    def enter(self, event=None):
        self.schedule()

    def leave(self, event=None):
        self.unschedule()
        self.hidetip()

    def schedule(self):
        self.unschedule()
        self.id = self.widget.after(500, self.showtip)

    def unschedule(self):
        id = self.id
        self.id = None
        if id:
            self.widget.after_cancel(id)

    def showtip(self, event=None):
        x = y = 0
        x, y, cx, cy = self.widget.bbox("insert")
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 20

        self.tip_window = tw = tk.Toplevel(self.widget)
        
        tw.wm_overrideredirect(True)
        tw.wm_geometry("+%d+%d" % (x, y))
        
        label = tk.Label(tw, text=self.text, justify='left',
                       background="#ffffe0", relief='solid', borderwidth=1,
                       font=("tahoma", "8", "normal"))
        label.pack(ipadx=1)

    def hidetip(self):
        tw = self.tip_window
        self.tip_window = None
        if tw:
            tw.destroy()

def create_tooltip(widget, text):
    return ToolTip(widget, text)

class PlaceholderEntry(ttk.Entry):
    def __init__(self, container, placeholder, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.placeholder = placeholder
        self.placeholder_color = 'grey'
        
        # Create overlay label
        self.lbl_placeholder = tk.Label(self, text=placeholder, fg=self.placeholder_color, bg="white", anchor="w", cursor="xterm")
        
        # Pack/Place adjustments
        self.bind("<Configure>", self._resize_label)
        self.bind("<FocusIn>", self._hide_label)
        self.bind("<FocusOut>", self._check_label)
        self.bind("<KeyRelease>", self._check_label)
        
        # Forward Label clicks to Entry
        self.lbl_placeholder.bind("<Button-1>", lambda e: self.focus_set())
        
        self._check_label()
        
        # Undo/Redo Stack
        self.history = [self.get()]
        self.history_index = 0
        self.processing_undo = False
        
        self.bind("<KeyRelease>", self._on_key_release)
        self.bind("<<Undo>>", self.undo)

    def _on_key_release(self, event):
        if self.processing_undo: return
        if event.keysym in ("Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R"): return
        
        current_text = self.get()
        if self.history and current_text == self.history[self.history_index]:
             return
             
        # Cut off future history if we diverge
        self.history = self.history[:self.history_index+1]
        self.history.append(current_text)
        self.history_index += 1
        
        # Limit stack
        if len(self.history) > 20:
             self.history.pop(0)
             self.history_index -= 1

    def undo(self, event=None):
        if self.history_index > 0:
            self.processing_undo = True
            self.history_index -= 1
            text = self.history[self.history_index]
            self.delete(0, 'end')
            self.insert(0, text)
            self.processing_undo = False
            self._check_label()
        return "break"

    def _resize_label(self, event=None):
        if not self.get():
             self.lbl_placeholder.place(relx=0, rely=0, relwidth=1, relheight=1)

    def _hide_label(self, event=None):
        self.lbl_placeholder.place_forget()

    def _check_label(self, event=None):
        if not self.get() and self.focus_get() != self:
            self.lbl_placeholder.place(relx=0, rely=0, relwidth=1, relheight=1)
        else:
            self.lbl_placeholder.place_forget()

    def insert(self, index, string):
        super().insert(index, string)
        self._check_label()

    def delete(self, first, last=None):
        super().delete(first, last)
        self._check_label()

    def get_valid(self):
        """Standard get for compatibility."""
        return self.get()
