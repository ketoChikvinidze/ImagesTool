import os, io, base64, requests, threading
import customtkinter as ctk
from bs4 import BeautifulSoup
from PIL import Image
from concurrent.futures import ThreadPoolExecutor

IMGBB_API_KEY = "13e886aa39d7ff7f714eb38ec83b3f78"
HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}

def get_direct_link(url):
    url = url.strip()
    if not url: return None
    if url.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')): return url
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        og_image = soup.find('meta', property='og:image')
        if og_image and og_image.get('content'):
            return og_image['content']
    except Exception:
        pass
    return None

def make_white_square(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
        img = img.convert('RGBA')
        mask = img
    else:
        img = img.convert('RGB')
        mask = None
    max_dim = max(img.size)
    new_img = Image.new("RGB", (max_dim, max_dim), "white")
    x = (max_dim - img.size[0]) // 2
    y = (max_dim - img.size[1]) // 2
    new_img.paste(img, (x, y), mask)
    
    output_buffer = io.BytesIO()
    new_img.save(output_buffer, format="JPEG", quality=90)
    return output_buffer.getvalue()

def upload_to_imgbb(image_bytes):
    url = "https://api.imgbb.com/1/upload"
    payload = {
        "key": IMGBB_API_KEY,
        "image": base64.b64encode(image_bytes).decode('utf-8')
    }
    try:
        response = requests.post(url, data=payload, timeout=20)
        response.raise_for_status()
        res_json = response.json()
        if res_json.get('success'):
            return res_json['data']['url']
    except Exception:
        pass
    return None

def process_single_url(url):
    try:
        direct_url = get_direct_link(url)
        if not direct_url: return f"ERROR_EXTRACTING: {url}"
        img_response = requests.get(direct_url, headers=HEADERS, timeout=15)
        img_response.raise_for_status()
        squared_image = make_white_square(img_response.content)
        new_link = upload_to_imgbb(squared_image)
        return new_link if new_link else f"ERROR_UPLOADING: {url}"
    except Exception as e:
        return f"ERROR_PROCESSING ({e}): {url}"

class LinkSizeApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("LinkSize AI")
        self.geometry("600x500")
        ctk.set_appearance_mode("dark")

        self.input_label = ctk.CTkLabel(self, text="Paste Original Links (one per line):")
        self.input_label.pack(pady=(10, 0))
        self.input_box = ctk.CTkTextbox(self, height=150)
        self.input_box.pack(padx=20, pady=5, fill="x")

        self.process_btn = ctk.CTkButton(self, text="Process Links", command=self.start_processing)
        self.process_btn.pack(pady=10)

        self.output_label = ctk.CTkLabel(self, text="Generated ImgBB Links:")
        self.output_label.pack(pady=(10, 0))
        self.output_box = ctk.CTkTextbox(self, height=150)
        self.output_box.pack(padx=20, pady=5, fill="x")

    def start_processing(self):
        self.process_btn.configure(state="disabled", text="Processing...")
        self.output_box.delete("1.0", "end")
        links = [link.strip() for link in self.input_box.get("1.0", "end").split("\n") if link.strip()]
        
        threading.Thread(target=self.process_links, args=(links,), daemon=True).start()

    def process_links(self, links):
        with ThreadPoolExecutor(max_workers=10) as executor:
            for result in executor.map(process_single_url, links):
                self.after(0, self.append_result, result)
        
        self.after(0, self.reset_button)

    def append_result(self, text):
        self.output_box.insert("end", text + "\n")

    def reset_button(self):
        self.process_btn.configure(state="normal", text="Process Links")

if __name__ == "__main__":
    app = LinkSizeApp()
    app.mainloop()
