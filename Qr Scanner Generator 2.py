import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import qrcode
import cv2
import numpy as np

# -------------------------
# Helper functions
# -------------------------
def pil_image_to_tk(pil_img, maxsize=(350, 350)):
    img = pil_img.copy()
    try:
        resample = Image.Resampling.LANCZOS  # Pillow 10+
    except AttributeError:
        resample = Image.ANTIALIAS           # older Pillow
    img.thumbnail(maxsize, resample)
    return ImageTk.PhotoImage(img)

def pil_to_cv2(pil_img):
    """Convert PIL Image to OpenCV BGR image"""
    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

def cv2_to_pil(cv_img):
    """Convert OpenCV BGR image to PIL Image"""
    rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)

def decode_qr_opencv_from_cvframe(frame, detector=None):
    """Return decoded strings from an OpenCV frame"""
    if detector is None:
        detector = cv2.QRCodeDetector()
    if hasattr(detector, "detectAndDecodeMulti"):
        retval, decoded_info, points, _ = detector.detectAndDecodeMulti(frame)
        if retval and decoded_info:
            return [s for s in decoded_info if s]
    data, _, _ = detector.detectAndDecode(frame)
    return [data] if data else []

def decode_qr_opencv_from_pil(pil_img, detector=None):
    cv_img = pil_to_cv2(pil_img)
    return decode_qr_opencv_from_cvframe(cv_img, detector=detector)

# -------------------------
# Main Application Class
# -------------------------
class QRApp:
    def __init__(self, root):
        self.root = root
        root.title("QR Code Generator & Scanner")
        root.state('zoomed')  # Maximized window
        root.resizable(False, False)

        style = ttk.Style(root)
        style.configure("TButton", padding=6, font=("Segoe UI", 11))
        style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"))

        header = ttk.Label(root, text="QR Code Generator & Scanner", style="Header.TLabel")
        header.pack(pady=10)

        btn_frame = ttk.Frame(root)
        btn_frame.pack(pady=6)

        ttk.Button(btn_frame, text="QR Code Generator", command=self.open_generator, width=22).grid(row=0, column=0, padx=12)
        ttk.Button(btn_frame, text="QR Code Scanner", command=self.open_scanner, width=22).grid(row=0, column=1, padx=12)

        self.panel_frame = ttk.Frame(root)
        self.panel_frame.pack(fill="both", expand=True, padx=12, pady=12)

        self.current_qr_pil = None
        self.current_qr_image_tk = None
        self.detector = cv2.QRCodeDetector()
        self.camera_running = False
        self.camera_thread = None
        self.camera_window = None

    # -------------------------
    # Generator Section
    # -------------------------
    def open_generator(self):
        for w in self.panel_frame.winfo_children():
            w.destroy()

        main_frame = ttk.Frame(self.panel_frame)
        main_frame.pack(fill="both", expand=True, padx=40, pady=20)

        left = ttk.Frame(main_frame)
        right = ttk.Frame(main_frame)
        left.pack(side="left", fill="both", expand=True, padx=(0, 30))
        right.pack(side="left", fill="y")  # moved closer to left side

        ttk.Label(left, text="Enter any Text, Link, or Personal Data:", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 6))
        
        self.text_box = tk.Text(left, width=60, height=10, wrap="word", font=("Segoe UI", 11))
        self.text_box.pack(padx=6, pady=6)
        ttk.Button(left, text="Generate QR", command=self.generate_qr).pack(pady=10)

        ttk.Label(right, text="Generated QR", font=("Segoe UI", 12, "bold")).pack(pady=(0, 6))
        self.qr_display_label = ttk.Label(right)
        self.qr_display_label.pack(padx=6, pady=6)
        self.save_button = ttk.Button(right, text="Download QR", command=self.save_current_qr, state="disabled")
        self.save_button.pack(pady=6)
        self.generated_text_label = ttk.Label(right, text="", wraplength=260, justify="left")
        self.generated_text_label.pack(pady=6)

        placeholder = Image.new("RGB", (300, 300), color=(245, 245, 245))
        self.current_qr_image_tk = pil_image_to_tk(placeholder, maxsize=(300, 300))
        self.qr_display_label.configure(image=self.current_qr_image_tk)

    def generate_qr(self):
        text = self.text_box.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning("Empty Input", "Please enter some text or link.")
            return
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=8, border=4)
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        self.show_generated_qr(img, text)

    def show_generated_qr(self, pil_img, decoded_text):
        self.current_qr_pil = pil_img
        self.current_qr_image_tk = pil_image_to_tk(pil_img, maxsize=(300, 300))
        self.qr_display_label.configure(image=self.current_qr_image_tk)
        self.generated_text_label.configure(text=f"Content encoded:\n{decoded_text}", justify="left")
        self.save_button.configure(state="normal")

    def save_current_qr(self):
        if not self.current_qr_pil:
            messagebox.showinfo("No QR", "No QR to save.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".png",
                                                 filetypes=[("PNG Image", "*.png"), ("All files", "*.*")],
                                                 title="Save QR Code as...")
        if file_path:
            try:
                self.current_qr_pil.save(file_path)
                messagebox.showinfo("Saved", f"QR code saved to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Save error", f"Could not save file: {e}")

    # -------------------------
    # Scanner Section
    # -------------------------
    def open_scanner(self):
        for w in self.panel_frame.winfo_children():
            w.destroy()

        main_frame = ttk.Frame(self.panel_frame)
        main_frame.pack(fill="both", expand=True, padx=40, pady=20)

        ttk.Label(main_frame, text="QR Code Scanner", font=("Segoe UI", 13, "bold")).pack(anchor="center", pady=(0, 10))

        # Top frame (buttons + QR preview)
        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill="x", expand=False, pady=(0, 10))

        # Left - buttons
        left_controls = ttk.Frame(top_frame)
        left_controls.pack(side="left", fill="y", padx=(0, 20))

        ttk.Button(left_controls, text="Upload QR Code from Gallery", command=self.upload_and_scan_image).pack(fill="x", pady=(4, 8))
        self.cam_button = ttk.Button(left_controls, text="Open Camera", command=self.toggle_camera)
        self.cam_button.pack(fill="x", pady=(0, 8))

        # Right - QR preview
        right_preview = ttk.Frame(top_frame)
        right_preview.pack(side="left", fill="both", expand=True, padx=(40, 0))

        ttk.Label(right_preview, text="Scanned QR Preview:", font=("Segoe UI", 12, "bold")).pack(anchor="center", pady=(0, 6))
        self.scan_image_label = ttk.Label(right_preview)
        self.scan_image_label.pack(anchor="center", pady=6)

        # Bottom - decoded text
        ttk.Label(main_frame, text="Decoded Result:", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(10, 4))
        self.decoded_text_box = tk.Text(main_frame, width=95, height=15, wrap="word", font=("Segoe UI", 11))
        self.decoded_text_box.pack(padx=10, pady=6, fill="both", expand=True)
        self.decoded_text_box.insert("1.0", "Decoded QR data will appear here...")
        self.decoded_text_box.configure(state="disabled")

    def upload_and_scan_image(self):
        filepath = filedialog.askopenfilename(
            title="Select QR image",
            filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.bmp;*.gif"), ("All files", "*.*")]
        )
        if not filepath:
            return
        try:
            pil_img = Image.open(filepath).convert("RGB")
        except Exception as e:
            messagebox.showerror("Open error", f"Could not open image: {e}")
            return

        # Show small QR preview on right
        tk_img = pil_image_to_tk(pil_img, maxsize=(200, 200))
        self.scan_image_label.configure(image=tk_img)
        self.scan_image_label.image = tk_img

        # Decode and display result
        decoded = decode_qr_opencv_from_pil(pil_img, detector=self.detector)
        self.set_decoded_text("\n\n".join(decoded) if decoded else "No QR code detected.")

    def set_decoded_text(self, text):
        self.decoded_text_box.configure(state="normal")
        self.decoded_text_box.delete("1.0", tk.END)
        self.decoded_text_box.insert("1.0", text)
        self.decoded_text_box.configure(state="disabled")

    def toggle_camera(self):
        if not self.camera_running:
            self.camera_running = True
            self.cam_button.config(text="Stop Camera")
            self.open_camera_window()
            self.camera_thread = threading.Thread(target=self.camera_loop, daemon=True)
            self.camera_thread.start()
        else:
            self.camera_running = False
            self.cam_button.config(text="Open Camera")
            self.close_camera_window()

    def open_camera_window(self):
        if self.camera_window and tk.Toplevel.winfo_exists(self.camera_window):
            return
        self.camera_window = tk.Toplevel(self.root)
        self.camera_window.title("Camera - QR Scanner")
        self.camera_window.protocol("WM_DELETE_WINDOW", self.on_camera_window_close)
        self.camera_label_in_window = ttk.Label(self.camera_window)
        self.camera_label_in_window.pack()
        ttk.Label(self.camera_window, text="Point webcam to QR code. It will stop when detected.").pack(pady=6)

    def close_camera_window(self):
        if self.camera_window:
            self.camera_window.destroy()
            self.camera_window = None

    def on_camera_window_close(self):
        self.camera_running = False
        self.cam_button.config(text="Open Camera")
        self.close_camera_window()

    def camera_loop(self):
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened():
            messagebox.showerror("Camera error", "Could not open webcam.")
            self.camera_running = False
            self.cam_button.config(text="Open Camera")
            return
        try:
            while self.camera_running:
                ret, frame = cap.read()
                if not ret:
                    continue
                frame = cv2.flip(frame, 1)
                decoded = decode_qr_opencv_from_cvframe(frame, detector=self.detector)
                if decoded:
                    combined = "\n\n".join(decoded)
                    self.set_decoded_text(combined)
                    self.camera_running = False
                    self.cam_button.after(0, lambda: self.cam_button.config(text="Open Camera"))
                    if self.camera_window:
                        self.camera_window.after(500, self.close_camera_window)
                    break
                pil_img = cv2_to_pil(frame)
                tk_img = pil_image_to_tk(pil_img, maxsize=(640, 480))
                if self.camera_window:
                    self.camera_label_in_window.after(0, lambda img=tk_img: self.camera_label_in_window.configure(image=img))
                    self.camera_label_in_window.image = tk_img
        finally:
            cap.release()
            self.camera_running = False
            self.cam_button.after(0, lambda: self.cam_button.config(text="Open Camera"))
            if self.camera_window:
                self.camera_window.after(0, self.close_camera_window)

# -------------------------
# Run App
# -------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = QRApp(root)
    root.mainloop()
