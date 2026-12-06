"""
QR Code generation module for InfraMitra.
Generates printable, high-contrast QR codes with branded label banners.
"""
from pathlib import Path
import qrcode
from PIL import Image, ImageDraw, ImageFont
from config import Config

def generate_location_qr(location_id, asset_name="", facility_name="", base_url=None):
    """
    Generate a branded QR code image for a specific location.
    Saves to Config.QR_FOLDER as <location_id>.png and returns the filename.
    """
    Config.init_app()
    location_id = location_id.strip().upper()
    qr_filename = f"{location_id}.png"
    save_path = Config.QR_FOLDER / qr_filename

    # Determine reporting URL
    host_url = (base_url or Config.APP_BASE_URL).rstrip("/")
    target_url = f"{host_url}/report?location_id={location_id}"

    # Generate QR Matrix
    qr = qrcode.QRCode(
        version=None, # Auto-detect size
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(target_url)
    qr.make(fit=True)

    # Base QR image in dark slate
    qr_img = qr.make_image(fill_color="#0f172a", back_color="#ffffff").convert("RGB")
    width, height = qr_img.size

    # Add placard label below the QR
    banner_height = 65
    canvas = Image.new("RGB", (width, height + banner_height), "#ffffff")
    canvas.paste(qr_img, (0, 0))

    draw = ImageDraw.Draw(canvas)
    # Divider line
    draw.line([(15, height), (width - 15, height)], fill="#cbd5e1", width=2)

    font = ImageFont.load_default()

    brand_text = "InfraMitra • Scan to Report Problem"
    loc_text = f"Location ID: {location_id}"

    # Draw centered labels
    draw.text((width // 2, height + 18), brand_text, fill="#0284c7", anchor="mm", font=font)
    draw.text((width // 2, height + 38), loc_text, fill="#0f172a", anchor="mm", font=font)

    canvas.save(save_path)
    return qr_filename
