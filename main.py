#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
桌面精灵助手 v1.0
常驻桌面，学习你的操作习惯，
帮你自动化重复操作。
"""
import json, os, sys, time, threading, math, traceback
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime, date
import ctypes
from ctypes import wintypes

# Windows API
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# ── 路径 ──
APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(APP_DIR, "habits.json")

# ── 热键 ──
HKID_RECORD = 1
MOD_CTRL = 0x0002
MOD_SHIFT = 0x0004
VK_R = 0x52

# ── 鼠标事件 ──
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_MOVE = 0x0001

# =====================================================
#  数据存储
# =====================================================
class Store:
    def __init__(self):
        self.data = self._load()
    def _load(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except: pass
        return {"habits": [], "daily_log": {}}
    def save(self):
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
    def add(self, name, steps):
        h = {"id": str(int(time.time()*1000)), "name": name,
             "steps": steps, "created": str(date.today()),
             "last_run": None, "run_count": 0}
        self.data["habits"].append(h)
        self._log(date.today(), h["id"], name, "学习了", len(steps))
        self.save(); return h
    def _log(self, d, hid, name, action, steps=0):
        ds = str(d)
        if ds not in self.data["daily_log"]:
            self.data["daily_log"][ds] = []
        self.data["daily_log"][ds].append({
            "habit_id": hid, "name": name, "action": action,
            "steps": steps, "time": datetime.now().strftime("%H:%M")})
    def all(self):
        return self.data["habits"]
    def get(self, hid):
        for h in self.data["habits"]:
            if h["id"] == hid: return h
        return None
    def delete(self, hid):
        self.data["habits"] = [h for h in self.data["habits"] if h["id"] != hid]
        self.save()
    def rename(self, hid, name):
        h = self.get(hid)
        if h: h["name"] = name; self.save(); return True
        return False
    def ran(self, hid):
        h = self.get(hid)
        if h: h["last_run"] = datetime.now().isoformat(); h["run_count"] += 1; self.save()
    def daily_log(self, days=14):
        logs = []
        for d in sorted(self.data["daily_log"].keys(), reverse=True)[:days]:
            logs.append({"date": d, "entries": self.data["daily_log"][d]})
        return logs

# =====================================================
#  宏录制
# =====================================================
class Recorder:
    def __init__(self):
        self.recording = False
        self.actions = []  # [(type, x, y, t), ...]
        self.start_time = 0
        self._thread = None
        self._stop = False
    def start(self):
        self.recording = True
        self.actions = []
        self.start_time = time.time()
        self._stop = False
        self._thread = threading.Thread(target=self._poll, daemon=True)
        self._thread.start()
    def stop(self):
        self.recording = False
        self._stop = True
        if self._thread:
            self._thread.join(timeout=2)
        return list(self.actions)
    def _poll(self):
        last_l = False; last_r = False; last_pos = None
        while not self._stop:
            now = time.time()
            p = self._get_pos()
            l = self._is_down(0x01)
            r = self._is_down(0x02)
            t = int((now - self.start_time) * 1000)
            # mouse move
            if last_pos and p != last_pos:
                self.actions.append(("move", p[0], p[1], t))
            last_pos = p
            # left click
            if l and not last_l:
                self.actions.append(("ldown", p[0], p[1], t))
            elif not l and last_l:
                self.actions.append(("lup", p[0], p[1], t))
            last_l = l
            # right click
            if r and not last_r:
                self.actions.append(("rdown", p[0], p[1], t))
            elif not r and last_r:
                self.actions.append(("rup", p[0], p[1], t))
            last_r = r
            time.sleep(0.01)  # ~100fps
    def _get_pos(self):
        p = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(p))
        return (p.x, p.y)
    def _is_down(self, vk):
        return bool(user32.GetAsyncKeyState(vk) & 0x8000)

# =====================================================
#  宏回放
# =====================================================
class Player:
    def __init__(self):
        self._playing = False
        self._stop = False
    def play(self, actions, callback=None):
        if self._playing: return
        self._playing = True
        self._stop = False
        threading.Thread(target=self._run, args=(actions, callback), daemon=True).start()
    def stop(self):
        self._stop = True
    @property
    def is_playing(self):
        return self._playing
    def _run(self, actions, callback):
        if not actions: return
        t0 = actions[0][3]
        for i, act in enumerate(actions):
            if self._stop: break
            delay = act[3] - t0
            if delay > 0: time.sleep(delay / 1000)
            t0 = act[3]
            tp, x, y = act[0], act[1], act[2]
            if tp == "move":
                user32.SetCursorPos(x, y)
            elif tp == "ldown":
                user32.SetCursorPos(x, y)
                user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            elif tp == "lup":
                user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            elif tp == "rdown":
                user32.SetCursorPos(x, y)
                user32.mouse_event(MOUSEEVENTF_RIGHTDOWN, 0, 0, 0, 0)
            elif tp == "rup":
                user32.mouse_event(MOUSEEVENTF_RIGHTUP, 0, 0, 0, 0)
        self._playing = False
        if not self._stop and callback:
            callback()

# =====================================================
#  桌面精灵
# =====================================================
class DesktopSprite:
    FACES = {
        "idle":      "✨",
        "recording": "🔴",
        "thinking":  "💭",
        "happy":     "😊",
        "working":   "⚡",
        "sleep":     "💤",
    }
    def __init__(self, root, app):
        self.app = app
        self.root = root
        self._face = "idle"
        self._blink = False
        self._drag_data = {"x": 0, "y": 0, "dragging": False}
        # 创建精灵窗口
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", "#000001")
        self.win.configure(bg="#000001")
        # 大小
        self.SIZE = 100
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+100+100")
        # 画布
        self.canvas = tk.Canvas(self.win, width=self.SIZE, height=self.SIZE,
                                bg="#000001", highlightthickness=0)
        self.canvas.pack()
        # 背景圆
        self._bg = self.canvas.create_oval(4, 4, self.SIZE-4, self.SIZE-4,
            fill="#7C3AED", outline="#5B21B6", width=2)
        # 表情文字
        self._emoji = self.canvas.create_text(self.SIZE//2, self.SIZE//2-8,
            text="✨", font=("Segoe UI Emoji", 36), fill="white")
        # 名称标签
        self._label = self.canvas.create_text(self.SIZE//2, self.SIZE//2+28,
            text="精灵", font=("Microsoft YaHei", 9), fill="white")
        # 拖拽
        self.canvas.tag_bind(self._bg, "<Button-1>", self._drag_start)
        self.canvas.tag_bind(self._emoji, "<Button-1>", self._drag_start)
        self.canvas.tag_bind(self._bg, "<B1-Motion>", self._drag_move)
        self.canvas.tag_bind(self._emoji, "<B1-Motion>", self._drag_move)
        # 右键菜单
        self._menu = tk.Menu(self.win, tearoff=0, bg="#1F2937", fg="white",
                             activebackground="#374151", activeforeground="white",
                             font=("Microsoft YaHei", 10))
        self._menu.add_command(label="📋 控制面板", command=self.app.show_panel)
        self._menu.add_command(label="📅 学习日志", command=self.app.show_log)
        self._menu.add_separator()
        self._menu.add_command(label="⏺ 开始录制", command=self.app.start_recording,
                               state="normal")
        self._menu.add_command(label="⏹ 停止录制", command=self.app.stop_recording,
                               state="disabled")
        self._menu.add_separator()
        self._menu.add_command(label="❌ 退出", command=self.app.quit)
        self.canvas.bind("<Button-3>", self._show_menu)
        # 动画
        self._pulse = 0
        self._anim()
    def set_face(self, face):
        self._face = face
        emoji = self.FACES.get(face, "✨")
        self.canvas.itemconfig(self._emoji, text=emoji)
    def set_recording_menu(self, recording):
        """Enable/disable recording menu items"""
        self._menu.entryconfig(3, state="disabled" if recording else "normal")
        self._menu.entryconfig(4, state="normal" if recording else "disabled")
    def _anim(self):
        # Pulse animation
        self._pulse += 0.05
        s = 1.0 + 0.03 * __import__('math').sin(self._pulse)
        cx, cy = self.SIZE//2, self.SIZE//2
        r = (self.SIZE//2 - 4) * s
        self.canvas.coords(self._bg, cx-r, cy-r, cx+r, cy+r)
        try:
            self.win.after(50, lambda: self._anim())
        except: pass
    def _drag_start(self, e):
        self._drag_data["x"] = e.x_root
        self._drag_data["y"] = e.y_root
        self._drag_data["dragging"] = True
    def _drag_move(self, e):
        dx = e.x_root - self._drag_data["x"]
        dy = e.y_root - self._drag_data["y"]
        x = self.win.winfo_x() + dx
        y = self.win.winfo_y() + dy
        self.win.geometry(f"+{int(x)}+{int(y)}")
        self._drag_data["x"] = e.x_root
        self._drag_data["y"] = e.y_root
    def _show_menu(self, e):
        self._menu.tk_popup(e.x_root, e.y_root)

# =====================================================
#  控制面板
# =====================================================
class ControlPanel:
    def __init__(self, app):
        self.app = app
        self.store = app.store
        self.win = None
    def show(self):
        try:
            if self.win and self.win.winfo_exists():
                self.win.lift(); return
            self.win = tk.Toplevel(self.app.root)
            self.win.title("控制面板")
            self.win.geometry("700x520")
            self.win.minsize(500, 400)
            self.win.configure(bg="#111827")
            self._build()
        except Exception:
            self.win = None
            err = traceback.format_exc()
            try:
                with open(os.path.expanduser("~/Desktop/精灵错误.txt"), "w", encoding="utf-8") as f:
                    f.write(err)
            except: pass
            try:
                messagebox.showerror("面板加载失败", err, parent=self.app.root)
            except:
                pass
    def _build(self):
        w = self.win
        # Header
        h = tk.Frame(w, bg="#1F2937", height=50)
        h.pack(fill="x")
        h.pack_propagate(False)
        tk.Label(h, text="✨ 精灵助手 · 我的习惯", font=("Microsoft YaHei", 14, "bold"),
                 bg="#1F2937", fg="white").pack(side="left", padx=16, pady=12)
        # Hotkey hint
        kh = tk.Frame(w, bg="#1A1A2E", height=28)
        kh.pack(fill="x")
        kh.pack_propagate(False)
        tk.Label(kh, text="⌨ 按 Ctrl+Shift+R 开始/停止录制", font=("Microsoft YaHei", 9),
                 bg="#1A1A2E", fg="#9CA3AF").pack(pady=4)
        # Main content frame
        main = tk.Frame(w, bg="#111827")
        main.pack(fill="both", expand=True)
        # Left: habits list
        left = tk.Frame(main, bg="#111827", width=350)
        left.pack(side="left", fill="both", expand=True, padx=(8,4), pady=8)
        tk.Label(left, text="📋 已学会的习惯", font=("Microsoft YaHei", 11, "bold"),
                 bg="#111827", fg="#E5E7EB").pack(anchor="w", pady=(0,6))
        # Listbox + scroll
        lf = tk.Frame(left, bg="#1F2937")
        lf.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(lf, bg="#1F2937", fg="#E5E7EB",
            selectbackground="#374151", selectforeground="white",
            font=("Microsoft YaHei", 10), border=0, highlightthickness=0)
        sb = tk.Scrollbar(lf, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        # Right: details + actions
        right = tk.Frame(main, bg="#111827", width=280)
        right.pack(side="right", fill="both", expand=True, padx=(4,8), pady=8)
        tk.Label(right, text="📝 习惯详情", font=("Microsoft YaHei", 11, "bold"),
                 bg="#111827", fg="#E5E7EB").pack(anchor="w", pady=(0,6))
        self.detail = tk.Text(right, bg="#1F2937", fg="#D1D5DB",
            font=("Consolas", 10), border=0, highlightthickness=0,
            state="disabled", height=12)
        self.detail.pack(fill="both", expand=True, pady=(0,8))
        # Action buttons
        btn_f = tk.Frame(right, bg="#111827")
        btn_f.pack(fill="x")
        actions = [
            ("▶ 执行", "#059669", self._run),
            ("✏ 重命名", "#2563EB", self._rename),
            ("🗑 删除", "#DC2626", self._delete),
        ]
        for txt, color, cmd in actions:
            b = tk.Button(btn_f, text=txt, command=cmd,
                bg=color, fg="white", font=("Microsoft YaHei", 9),
                border=0, padx=10, pady=4, cursor="hand2",
                activebackground=color)
            b.pack(side="left", padx=2)
        self._refresh()
        # Close handler
        self.win.protocol("WM_DELETE_WINDOW", self._close)
    def _refresh(self):
        self.listbox.delete(0, "end")
        self._items = []  # (hid, name)
        for h in self.store.all():
            cnt = h.get("run_count", 0)
            label = f"  {h['name']}  ({len(h['steps'])}步, 执行{cnt}次)"
            self.listbox.insert("end", label)
            self._items.append((h["id"], h["name"]))
        if self._items:
            self.listbox.selection_set(0)
            self._show_detail(0)
    def _on_select(self, e):
        sel = self.listbox.curselection()
        if sel: self._show_detail(sel[0])
    def _show_detail(self, idx):
        self.detail.configure(state="normal")
        self.detail.delete(1.0, "end")
        if idx >= len(self._items): return
        hid, name = self._items[idx]
        h = self.store.get(hid)
        if not h: return
        steps = h["steps"]
        clicks = sum(1 for s in steps if s[0] in ("ldown","rdown"))
        moves = sum(1 for s in steps if s[0] == "move")
        total = h["run_count"]
        last = h.get("last_run")
        if last is None:
            last = "从未"
        else:
            last = last[:19]
        detail = (
            f"  名称: {h['name']}\n"
            f"  学会时间: {h['created']}\n"
            f"  操作步数: {len(steps)} 步\n"
            f"    ├ 鼠标移动: {moves} 次\n"
            f"    └ 点击操作: {clicks} 次\n"
            f"  执行次数: {total} 次\n"
            f"  上次执行: {last}\n"
        )
        if steps:
            detail += f"\n  ── 操作序列 ──\n"
            for i, s in enumerate(steps[:30]):
                tp = {"move":"移动到","ldown":"左击↓","lup":"左击↑",
                      "rdown":"右击↓","rup":"右击↑"}.get(s[0], s[0])
                detail += f"  {i+1}. {tp} ({s[1]},{s[2]})\n"
            if len(steps) > 30:
                detail += f"  ... 还有 {len(steps)-30} 步\n"
        self.detail.insert(1.0, detail)
        self.detail.configure(state="disabled")
    def _run(self):
        sel = self.listbox.curselection()
        if not sel: return
        hid, name = self._items[sel[0]]
        h = self.store.get(hid)
        if not h: return
        ok = messagebox.askyesno("执行确认",
            f"即将自动执行「{h['name']}」\n({len(h['steps'])}步操作)\n\n"
            f"⚠ 执行期间不要动鼠标键盘\n\n确定要执行吗？",
            parent=self.win)
        if not ok: return
        self.win.withdraw()
        # countdown
        cw = tk.Toplevel(self.app.root)
        cw.overrideredirect(True); cw.attributes("-topmost", True)
        cw.configure(bg="#111827")
        cw.geometry("200x100+{}+{}".format(
            self.app.root.winfo_screenwidth()//2-100,
            self.app.root.winfo_screenheight()//2-50))
        lbl = tk.Label(cw, text="3", font=("Arial", 48, "bold"),
                       fg="#7C3AED", bg="#111827")
        lbl.pack(expand=True)
        def countdown(n):
            if n <= 0:
                cw.destroy()
                self.app.player.play(h["steps"], lambda: self.app.sprite.set_face("happy"))
                self.app.sprite.set_face("working")
                self.store.ran(hid)
                return
            lbl.configure(text=str(n))
            cw.after(1000, countdown, n-1)
        countdown(3)
    def _rename(self):
        sel = self.listbox.curselection()
        if not sel: return
        hid, name = self._items[sel[0]]
        new = simpledialog.askstring("重命名", "输入新名称:", initialvalue=name,
                                     parent=self.win)
        if new: self.store.rename(hid, new); self._refresh()
    def _delete(self):
        sel = self.listbox.curselection()
        if not sel: return
        hid, name = self._items[sel[0]]
        ok = messagebox.askyesno("确认删除", f"删除习惯「{name}」?", parent=self.win)
        if ok: self.store.delete(hid); self._refresh()
    def _close(self):
        self.win.destroy()
        self.win = None

# =====================================================
#  学习日志窗口
# =====================================================
class LogWindow:
    def __init__(self, app):
        self.app = app
        self.win = None
    def show(self):
        try:
            self._show_impl()
        except Exception:
            import traceback
            err = traceback.format_exc()
            try:
                messagebox.showerror("日志加载失败", err, parent=self.app.root)
            except:
                pass
    def _show_impl(self):
        if self.win and self.win.winfo_exists():
            self.win.lift(); return
        self.win = tk.Toplevel(self.app.root)
        self.win.title("📅 精灵助手 - 学习日志")
        self.win.geometry("600x400")
        self.win.configure(bg="#111827")
        # Header
        tk.Label(self.win, text="📅 学习日志", font=("Microsoft YaHei", 14, "bold"),
                 bg="#1F2937", fg="white").pack(fill="x", padx=0, pady=0, ipady=12)
        # Content
        f = tk.Frame(self.win, bg="#111827")
        f.pack(fill="both", expand=True, padx=12, pady=8)
        self.text = tk.Text(f, bg="#1F2937", fg="#D1D5DB",
            font=("Consolas", 10), border=0, highlightthickness=0,
            state="disabled")
        sb = tk.Scrollbar(f, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)
        self._load_log()
    def _load_log(self):
        self.text.configure(state="normal")
        self.text.delete(1.0, "end")
        logs = self.app.store.daily_log(days=14)
        if not logs:
            self.text.insert("end", "  还没有学习记录，开始录制吧！")
        for l in logs:
            self.text.insert("end", f"\n  📅 {l['date']}\n")
            self.text.insert("end", "  " + "─"*40 + "\n")
            for e in l["entries"]:
                self.text.insert("end",
                    f"    {e['time']}  {e['action']}「{e['name']}」"
                    f" ({e['steps']}步)\n")
            self.text.insert("end", "\n")
        self.text.configure(state="disabled")

# =====================================================
#  主应用
# =====================================================
class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.store = Store()
        self.recorder = Recorder()
        self.player = Player()
        self.sprite = DesktopSprite(self.root, self)
        self.panel = ControlPanel(self)
        self.log_win = LogWindow(self)
        # 注册热键
        self._register_hotkey()
        # 热键按下去抖
        self._hotkey_last_r = False
        # 自动检查今日首次
        self._daily_check()
    def _register_hotkey(self):
        hwnd = self._get_hwnd()
        user32.RegisterHotKey(hwnd, HKID_RECORD, MOD_CTRL|MOD_SHIFT, VK_R)
    def _get_hwnd(self):
        """Get a hidden window handle for hotkey messages"""
        return kernel32.GetModuleHandleW(None)
    def _poll_hotkey(self):
        try:
            ctrl = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
            shift = bool(user32.GetAsyncKeyState(0x10) & 0x8000)
            r = bool(user32.GetAsyncKeyState(0x52) & 0x8000)
            if ctrl and shift and r and not self._hotkey_last_r:
                self._toggle_recording()
            self._hotkey_last_r = r
        except:
            pass
        self.root.after(200, self._poll_hotkey)
    def _toggle_recording(self):
        try:
            if self.recorder.recording:
                self.stop_recording()
            else:
                self.start_recording()
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            self.sprite.set_face("idle")
            self._notify("❌ 操作失败", str(e)[:50])
    def start_recording(self):
        if self.recorder.recording: return
        self.recorder.start()
        self.sprite.set_face("recording")
        self.sprite.set_recording_menu(True)
        # show notification
        self._notify("🔴 开始录制", "Ctrl+Shift+R 停止录制")
    def stop_recording(self):
        if not self.recorder.recording: return
        try:
            actions = self.recorder.stop()
        except:
            self._notify("❌ 停止录制失败", "")
            self.sprite.set_face("idle")
            return
        self.sprite.set_face("thinking")
        self.sprite.set_recording_menu(False)
        if len(actions) < 3:
            self._notify("⏹ 录制取消", "操作太少，未保存")
            self.sprite.set_face("idle")
            return
        cleaned = self._clean_actions(actions)
        # 临时父窗口用于对话框
        dlg_parent = tk.Toplevel(self.root)
        dlg_parent.geometry("+{}+{}".format(
            self.root.winfo_screenwidth()//2-100,
            self.root.winfo_screenheight()//2-50))
        dlg_parent.withdraw()
        name = simpledialog.askstring(
            "命名习惯",
            f"记录到 {len(cleaned)} 步操作\n给它取个名字:",
            initialvalue=f"操作_{datetime.now().strftime('%H%M')}",
            parent=dlg_parent)
        dlg_parent.destroy()
        if not name:
            self._notify("⏹ 录制取消", "未命名")
            self.sprite.set_face("idle")
            return
        try:
            self.store.add(name, cleaned)
        except Exception as e:
            self._notify("❌ 保存失败", str(e)[:50])
            self.sprite.set_face("idle")
            return
        self.sprite.set_face("happy")
        self._notify("✅ 学会新习惯！", f"「{name}」({len(cleaned)}步)")
        self.root.after(3000, lambda: self.sprite.set_face("idle"))
    def _clean_actions(self, actions):
        """压缩连续移动和无效移动"""
        if not actions: return actions
        cleaned = [actions[0]]
        for a in actions[1:]:
            last = cleaned[-1]
            if a[0] == "move" and last[0] == "move":
                # 跳过大距离移动中的中间点
                dx = abs(a[1]-last[1]); dy = abs(a[2]-last[2])
                if dx < 3 and dy < 3:
                    continue  # 微小移动
                # 每隔4个点保留一个
                if dx < 30 and dy < 30:
                    continue
            cleaned.append(a)
        # 限制最大步数
        if len(cleaned) > 500:
            # 保留关键点
            key_points = [a for a in cleaned if a[0] != "move"]
            move_count = len(cleaned) - len(key_points)
            keep_moves = min(move_count, 500 - len(key_points))
            moves = [a for a in cleaned if a[0] == "move"]
            step = max(1, len(moves) // max(1, keep_moves))
            moves = moves[::step][:keep_moves]
            cleaned = sorted(key_points + moves, key=lambda x: x[3])
        return cleaned
    def show_panel(self):
        try:
            self.panel.show()
        except Exception:
            import traceback; traceback.print_exc()
    def show_log(self):
        try:
            self.log_win.show()
        except Exception:
            import traceback; traceback.print_exc()
    def quit(self):
        self.root.quit()
        sys.exit(0)
    def _notify(self, title, msg):
        """Show a transient notification near the sprite"""
        n = tk.Toplevel(self.root)
        n.overrideredirect(True)
        n.attributes("-topmost", True)
        n.configure(bg="#1F2937")
        sx = self.sprite.win.winfo_x()
        sy = self.sprite.win.winfo_y()
        n.geometry(f"220x60+{sx-40}+{sy-70}")
        tk.Label(n, text=title, font=("Microsoft YaHei", 10, "bold"),
                 fg="#7C3AED", bg="#1F2937").pack(pady=(6,0))
        tk.Label(n, text=msg, font=("Microsoft YaHei", 9),
                 fg="#D1D5DB", bg="#1F2937").pack()
        n.after(2500, n.destroy)
    def _daily_check(self):
        """Check if first run today"""
        today = str(date.today())
        key = "last_open"
        last = self.store.data.get(key)
        if last != today:
            self.store.data[key] = today
            self.store.save()
            count = len(self.store.all())
            if count > 0:
                self._notify(f"📅 {today}",
                    f"已学会 {count} 个习惯，继续加油！")
        self.root.after(60000, self._daily_check)
    def run(self):
        self.sprite.set_face("idle")
        try:
            self.root.mainloop()
        except:
            import traceback; traceback.print_exc()

if __name__ == "__main__":
    try:
        App().run()
    except Exception:
        import traceback
        traceback.print_exc()
        input("按 Enter 退出...")
