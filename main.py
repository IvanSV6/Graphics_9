import tkinter as tk
from tkinter import messagebox

CANVAS_W = 600
CANVAS_H = 600
MARGIN = 20
EPS = 1e-9
INSIDE = 0
LEFT = 1
RIGHT = 2
BOTTOM = 4
TOP = 8

def compute_outcode(x, y, x_min, y_min, x_max, y_max):
    code = INSIDE
    if x < x_min:
        code |= LEFT
    elif x > x_max:
        code |= RIGHT
    if y < y_min:
        code |= BOTTOM
    elif y > y_max:
        code |= TOP
    return code

def cohen_sutherland_clip(x1, y1, x2, y2, rect):
    x_min, y_min, x_max, y_max = rect
    out1 = compute_outcode(x1, y1, x_min, y_min, x_max, y_max)
    out2 = compute_outcode(x2, y2, x_min, y_min, x_max, y_max)

    accept = False
    while True:
        if out1 == 0 and out2 == 0:
            accept = True
            break
        if (out1 & out2) != 0:
            break
        outcode_out = out1 if out1 != 0 else out2

        if outcode_out & TOP:
            x = x1 + (x2 - x1) * (y_max - y1) / (y2 - y1) if abs(y2 - y1) > EPS else float('inf')
            y = y_max
        elif outcode_out & BOTTOM:
            x = x1 + (x2 - x1) * (y_min - y1) / (y2 - y1) if abs(y2 - y1) > EPS else float('inf')
            y = y_min
        elif outcode_out & RIGHT:
            y = y1 + (y2 - y1) * (x_max - x1) / (x2 - x1) if abs(x2 - x1) > EPS else float('inf')
            x = x_max
        elif outcode_out & LEFT:
            y = y1 + (y2 - y1) * (x_min - x1) / (x2 - x1) if abs(x2 - x1) > EPS else float('inf')
            x = x_min
        else:
            break

        if outcode_out == out1:
            x1, y1 = x, y
            out1 = compute_outcode(x1, y1, x_min, y_min, x_max, y_max)
        else:
            x2, y2 = x, y
            out2 = compute_outcode(x2, y2, x_min, y_min, x_max, y_max)

    if accept:
        return (x1, y1, x2, y2)
    else:
        return None

def midpoint_clip(x1, y1, x2, y2, rect, tol=1e-6, max_depth=60):
    x_min, y_min, x_max, y_max = rect

    def code(x, y):
        return compute_outcode(x, y, x_min, y_min, x_max, y_max)

    c1 = code(x1, y1)
    c2 = code(x2, y2)
    if c1 == 0 and c2 == 0:
        return (x1, y1, x2, y2)
    if (c1 & c2) != 0:
        return None

    def recurse(a, b, depth):
        ax, ay = a
        bx, by = b
        ca = code(ax, ay)
        cb = code(bx, by)
        if ca == 0 and cb == 0:
            return (ax, ay, bx, by)
        if (ca & cb) != 0:
            return None
        if depth >= max_depth or (abs(ax - bx) < tol and abs(ay - by) < tol):
            mx = 0.5 * (ax + bx)
            my = 0.5 * (ay + by)
            if code(mx, my) == 0:
                return (mx, my, mx, my)
            else:
                return None
        mx = 0.5 * (ax + bx)
        my = 0.5 * (ay + by)
        left = recurse((ax, ay), (mx, my), depth + 1)
        right = recurse((mx, my), (bx, by), depth + 1)
        if left is None and right is None:
            return None
        if left is None:
            return right
        if right is None:
            return left
        return (left[0], left[1], right[2], right[3])

    return recurse((x1, y1), (x2, y2), 0)


class ClippingApp:
    def __init__(self, root):
        self.root = root
        root.title('Отсечение отрезков')
        self.segments = []

        control_frame = tk.Frame(root)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=6, pady=6)

        tk.Label(control_frame, text='Отрезок вида x1,y1,x2,y2:').pack(anchor='w')
        self.seg_entry = tk.Entry(control_frame, width=30)
        self.seg_entry.pack(anchor='w')
        tk.Button(control_frame, text='Добавить', command=self.add_segment).pack(anchor='w', pady=4)

        self.seg_listbox = tk.Listbox(control_frame, width=35, height=10)
        self.seg_listbox.pack(anchor='w')
        tk.Button(control_frame, text='Удалить выделенный', command=self.delete_selected).pack(anchor='w', pady=4)

        tk.Label(control_frame, text='Окно отсечения (x_left, y_top, x_right, y_bottom):').pack(anchor='w', pady=(8,0))
        self.win_entry = tk.Entry(control_frame, width=30)
        self.win_entry.pack(anchor='w')
        self.win_entry.insert(0, '-50, -50, 50, 50')

        tk.Label(control_frame, text='Алгоритм:').pack(anchor='w', pady=(8,0))
        self.alg_var = tk.StringVar(value='cohen')
        tk.Radiobutton(control_frame, text='Коэн-Сазерленд', variable=self.alg_var, value='cohen').pack(anchor='w')
        tk.Radiobutton(control_frame, text='Разбиение средней точкой', variable=self.alg_var, value='midpoint').pack(anchor='w')

        tk.Button(control_frame, text='Отсечь и нарисовать', command=self.clip_and_draw).pack(anchor='w', pady=10)
        tk.Button(control_frame, text='Очистить всё', command=self.clear_all).pack(anchor='w')

        self.canvas = tk.Canvas(root, width=CANVAS_W, height=CANVAS_H, bg='white')
        self.canvas.pack(side=tk.RIGHT, padx=6, pady=6)

        self.world_bbox = None

    def add_segment(self):
        text = self.seg_entry.get().strip()
        if not text:
            return
        try:
            parts = [float(p) for p in text.split(',')]
            if len(parts) != 4:
                raise ValueError
            self.segments.append(tuple(parts))
            self.seg_listbox.insert(tk.END, f"{parts[0]}, {parts[1]}  —  {parts[2]}, {parts[3]}")
            self.seg_entry.delete(0, tk.END)
        except Exception:
            messagebox.showerror('Ошибка формата', 'Введите 4 числа через запятую: x1,y1,x2,y2')

    def delete_selected(self):
        sel = self.seg_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        del self.segments[idx]
        self.seg_listbox.delete(idx)

    def clear_all(self):
        self.segments = []
        self.seg_listbox.delete(0, tk.END)
        self.canvas.delete('all')

    def compute_transform(self, rect):
        xs = []
        ys = []
        for s in self.segments:
            xs += [s[0], s[2]]
            ys += [s[1], s[3]]

        if rect is not None:
            x_min, y_min, x_max, y_max = rect
            xs += [x_min, x_max]
            ys += [y_min, y_max]

        if not xs or not ys:
            wxmin, wymin, wxmax, wymax = -1, -1, 1, 1
        else:
            wxmin, wxmax = min(xs), max(xs)
            wymin, wymax = min(ys), max(ys)
            if abs(wxmax - wxmin) < 1e-6:
                wxmax += 1
                wxmin -= 1
            if abs(wymax - wymin) < 1e-6:
                wymax += 1
                wymin -= 1

        dx = wxmax - wxmin
        dy = wymax - wymin
        wxmin -= 0.05 * dx
        wxmax += 0.05 * dx
        wymin -= 0.05 * dy
        wymax += 0.05 * dy

        sx = (CANVAS_W - 2 * MARGIN) / (wxmax - wxmin)
        sy = (CANVAS_H - 2 * MARGIN) / (wymax - wymin)
        s = min(sx, sy)

        def world_to_canvas(x, y):
            cx = MARGIN + (x - wxmin) * s
            cy = CANVAS_H - (MARGIN + (y - wymin) * s)
            return cx, cy

        self.world_bbox = (wxmin, wymin, wxmax, wymax)
        return world_to_canvas

    def draw_scene(self, rect, clipped_segments=None):
        self.canvas.delete('all')
        to_canvas = self.compute_transform(rect)

        for s in self.segments:
            x1, y1, x2, y2 = s
            c1 = to_canvas(x1, y1)
            c2 = to_canvas(x2, y2)
            self.canvas.create_line(c1[0], c1[1], c2[0], c2[1], fill='#999999')

        if rect is not None:
            x_min, y_min, x_max, y_max = rect
            p1 = to_canvas(x_min, y_min)
            p2 = to_canvas(x_max, y_max)
            x_left = min(p1[0], p2[0])
            x_right = max(p1[0], p2[0])
            y_top = min(p1[1], p2[1])
            y_bottom = max(p1[1], p2[1])
            self.canvas.create_rectangle(x_left, y_top, x_right, y_bottom, outline='black', width=2)

        if clipped_segments:
            for s in clipped_segments:
                if s is None:
                    continue
                x1, y1, x2, y2 = s
                c1 = to_canvas(x1, y1)
                c2 = to_canvas(x2, y2)
                self.canvas.create_line(c1[0], c1[1], c2[0], c2[1], fill='red', width=2)

    def parse_window(self):
        text = self.win_entry.get().strip()
        try:
            parts = [float(p) for p in text.split(',')]
            if len(parts) != 4:
                raise ValueError
            x_left, y_top, x_right, y_bottom = parts
            x_min = min(x_left, x_right)
            x_max = max(x_left, x_right)
            y_min = min(y_bottom, y_top)
            y_max = max(y_bottom, y_top)
            return (x_min, y_min, x_max, y_max)
        except Exception:
            messagebox.showerror('Ошибка формата', 'Окно: введите 4 числа через запятую: x_left,y_top,x_right,y_bottom')
            return None

    def clip_and_draw(self):
        rect = self.parse_window()
        if rect is None:
            return
        alg = self.alg_var.get()

        clipped = []
        for seg in self.segments:
            x1, y1, x2, y2 = seg

            if alg == 'cohen':
                res = cohen_sutherland_clip(x1, y1, x2, y2, rect)
            elif alg == 'midpoint':
                res = midpoint_clip(x1, y1, x2, y2, rect)
            else:
                res = None

            if res:
                clipped.append(res)

        self.draw_scene(rect, clipped)


if __name__ == '__main__':
    root = tk.Tk()
    app = ClippingApp(root)
    root.mainloop()
