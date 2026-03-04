#!/home/jsjeong/.openclaw/skills/ocr-handler/venv/bin/python3
import sys
import json
# import pytesseract (Removed: using EasyOCR)
from PIL import Image
import os

def classify_text(text):
    """
    Simple keyword-based classifier.
    Expand this logic or replace with an ML model later.
    """
    text_lower = text.lower()
    
    # Example categories
    if any(k in text_lower for k in ['total', 'amount', 'price', 'receipt', 'invoice']):
        return "Receipt/Invoice"
    if any(k in text_lower for k in ['meeting', 'agenda', 'minutes', 'date:', 'time:']):
        return "Meeting Notes"
    if any(k in text_lower for k in ['code', 'function', 'import', 'class ', 'def ']):
        return "Code Snippet"
    
    return "Unclassified"

def extract_biz_info(text):
    import re
    # Pattern for KR biz number: 123-45-67890
    biz_pattern = re.compile(r'(\d{3}-\d{2}-\d{5})')
    
    # Try to find Seller biz number first (near '판매자', '공급자', '사업자')
    lines = text.split('\n')
    seller_biz = None
    seller_name = None
    
    for i, line in enumerate(lines):
        if '판매자' in line or '공급자' in line or '상호' in line:
            # Look in this line and next 3 lines for biz number and name
            context = lines[i:i+4]
            for c_line in context:
                m = biz_pattern.search(c_line)
                if m and not seller_biz:
                    seller_biz = m.group(1)
                
                # Heuristic for name: if line has '상호' or just look for text near keys
                if ('상호' in c_line or '명' in c_line) and not seller_name:
                    # Clean up: remove labels like '판매자상호', '대표자명'
                    clean = re.sub(r'(판매자|공급자)?(상호|명|사업자등록번호|등록번호)[:\s]*', '', c_line).strip()
                    if len(clean) > 1 and not biz_pattern.search(clean) and '주식회사' not in clean and '네이버파이낸셜' not in clean:
                         # Start with simple heuristic: first non-label text found in context
                         seller_name = clean

    # Fallback: just search whole text for any biz number
    if not seller_biz:
        m = biz_pattern.search(text)
        if m: seller_biz = m.group(1)

    return {"biz_num": seller_biz, "name": seller_name}

def process_image(image_path):
    if not os.path.exists(image_path):
        return {"error": f"File not found: {image_path}"}

    temp_png = None
    target_path = image_path

    try:
        # Handle PDF: Try text extraction first (pdftotext), fallback to OCR
        if image_path.lower().endswith('.pdf'):
            import subprocess
            import tempfile
            
            # Try extracting embedded text
            try:
                res = subprocess.run(['pdftotext', '-layout', image_path, '-'], capture_output=True, text=True, timeout=10)
                if res.returncode == 0 and len(res.stdout.strip()) > 50:
                    clean_text = res.stdout.strip()
                    category = classify_text(clean_text)
                    return {
                        "category": category,
                        "text_length": len(clean_text),
                        "preview": clean_text[:100].replace('\n', ' '), 
                        "full_text": clean_text,
                        "method": "pdftotext"
                    }
            except Exception:
                pass 

            # Convert to image for OCR
            base_name = os.path.splitext(os.path.basename(image_path))[0]
            temp_dir = tempfile.gettempdir()
            subprocess.run(['pdftoppm', '-png', '-f', '1', '-l', '1', image_path, os.path.join(temp_dir, base_name)], check=True)
            
            temp_png = os.path.join(temp_dir, f"{base_name}-1.png")
            if os.path.exists(temp_png):
                target_path = temp_png
            else:
                return {"error": "Failed to convert PDF to PNG"}

        # Use EasyOCR
        import easyocr
        import numpy as np
        import cv2
        
        # Enable GPU
        reader = easyocr.Reader(['ko', 'en'], gpu=True)
        
        # Load via PIL -> numpy to avoid OpenCV path issues
        img = Image.open(target_path)
        # Handle orientation from EXIF (important for photos)
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except:
            pass

        img_np = np.array(img)

        # --- Auto-Crop Logic ---
        try:
            # Convert to BGR for OpenCV
            if img_np.ndim == 2: # Grayscale
                cv_img = cv2.cvtColor(img_np, cv2.COLOR_GRAY2BGR)
            elif img_np.shape[2] == 4: # RGBA
                cv_img = cv2.cvtColor(img_np, cv2.COLOR_RGBA2BGR)
            else:
                cv_img = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

            gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
            # Edge detection
            edges = cv2.Canny(gray, 50, 200)
            # Find contours
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # Find largest contour by area
                largest = max(contours, key=cv2.contourArea)
                x, y, w, h = cv2.boundingRect(largest)
                
                # If the largest contour covers a significant portion (e.g., > 10% area), crop it
                img_area = cv_img.shape[0] * cv_img.shape[1]
                if w * h > img_area * 0.1:
                    # Add a little padding
                    pad = 20
                    x = max(0, x - pad)
                    y = max(0, y - pad)
                    w = min(cv_img.shape[1] - x, w + 2*pad)
                    h = min(cv_img.shape[0] - y, h + 2*pad)
                    
                    # Crop original numpy array (RGB)
                    img_np = img_np[y:y+h, x:x+w]
        except Exception as e:
            pass # Continue with original if crop fails
        # -----------------------
        
        result_list = reader.readtext(img_np, detail=0)
        
        full_text = '\n'.join(result_list)
        clean_text = full_text.strip()
        category = classify_text(clean_text)
        biz_info = extract_biz_info(clean_text)

        return {
            "category": category,
            "text_length": len(clean_text),
            "preview": clean_text[:100].replace('\n', ' '), 
            "full_text": clean_text,
            "biz_info": biz_info,
            "method": "easyocr"
        }
    except Exception as e:
        return {"error": f"EasyOCR failed: {str(e)}"}
    finally:
        if temp_png and os.path.exists(temp_png):
            try:
                os.remove(temp_png)
            except:
                pass

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python3 process.py <image_path>"}))
        sys.exit(1)

    image_path = sys.argv[1]
    result = process_image(image_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
