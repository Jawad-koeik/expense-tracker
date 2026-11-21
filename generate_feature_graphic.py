import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def create_feature_graphic():
    width = 1024
    height = 500

    # Base background: Deep dark slate
    img = Image.new("RGBA", (width, height), (15, 23, 42, 255)) # #0f172a
    draw = ImageDraw.Draw(img)

    # 1. Vibrant ambient glow behind left emblem and right text
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    
    # Left emerald radial glow
    glow_draw.ellipse([80, 80, 480, 480], fill=(16, 185, 129, 75)) # #10b981
    # Right cyan/blue subtle glow
    glow_draw.ellipse([600, 50, 950, 400], fill=(6, 182, 212, 50)) # #06b6d4
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    img = Image.alpha_composite(img, glow)

    # 2. Draw Sleek App Icon on Left (size 240x240)
    icon_size = 240
    icon_x = 100
    icon_y = (height - icon_size) // 2

    # Squircle icon background
    icon_bg = Image.new("RGBA", (icon_size, icon_size), (0, 0, 0, 0))
    ibg_draw = ImageDraw.Draw(icon_bg)
    radius = int(icon_size * 0.22)
    ibg_draw.rounded_rectangle([0, 0, icon_size, icon_size], radius=radius, fill=(9, 13, 22, 255))

    # Icon internal glow
    iglow = Image.new("RGBA", (icon_size, icon_size), (0, 0, 0, 0))
    iglow_draw = ImageDraw.Draw(iglow)
    iglow_draw.ellipse([40, 40, icon_size - 40, icon_size - 40], fill=(16, 185, 129, 90))
    iglow = iglow.filter(ImageFilter.GaussianBlur(35))
    icon_bg = Image.alpha_composite(icon_bg, iglow)

    # Emblem mask
    imask = Image.new("L", (icon_size, icon_size), 0)
    imask_draw = ImageDraw.Draw(imask)
    imask_draw.rounded_rectangle([0, 0, icon_size, icon_size], radius=radius, fill=255)

    # Emblem drawing
    emblem = Image.new("RGBA", (icon_size, icon_size), (0, 0, 0, 0))
    edraw = ImageDraw.Draw(emblem)
    s = icon_size / 512.0

    stem_x = int(140 * s)
    stem_w = int(54 * s)
    edraw.rounded_rectangle([stem_x, int(110 * s), stem_x + stem_w, int(400 * s)], radius=int(20 * s), fill=(16, 185, 129, 255))

    arm_top = [(int(200 * s), int(260 * s)), (int(340 * s), int(110 * s)), (int(400 * s), int(110 * s)), (int(240 * s), int(290 * s))]
    edraw.polygon(arm_top, fill=(6, 182, 212, 255))

    arm_bottom = [(int(220 * s), int(265 * s)), (int(370 * s), int(400 * s)), (int(315 * s), int(400 * s)), (int(175 * s), int(310 * s))]
    edraw.polygon(arm_bottom, fill=(245, 158, 11, 255))

    lightning = [(int(260 * s), int(130 * s)), (int(210 * s), int(270 * s)), (int(275 * s), int(270 * s)), (int(225 * s), int(390 * s)), (int(310 * s), int(230 * s)), (int(245 * s), int(230 * s))]
    edraw.polygon(lightning, fill=(251, 191, 36, 255))

    icon_final = Image.new("RGBA", (icon_size, icon_size), (0, 0, 0, 0))
    icon_final.paste(icon_bg, (0, 0), imask)
    icon_final = Image.alpha_composite(icon_final, emblem)

    # Icon border highlight
    iborder = ImageDraw.Draw(icon_final)
    iborder.rounded_rectangle([0, 0, icon_size - 1, icon_size - 1], radius=radius, outline=(255, 255, 255, 50), width=2)

    # Paste icon into main canvas
    img.paste(icon_final, (icon_x, icon_y), icon_final)

    # 3. Typography (Brand name & Taglines)
    text_draw = ImageDraw.Draw(img)

    # Attempt to load Arial / Segoe UI / Trebuchet
    font_large = None
    font_mid = None
    font_small = None
    for font_name in ["segoeuib.ttf", "arialbd.ttf", "arial.ttf"]:
        try:
            font_large = ImageFont.truetype(font_name, 68)
            font_mid = ImageFont.truetype(font_name, 28)
            font_small = ImageFont.truetype(font_name, 20)
            break
        except Exception:
            continue

    if not font_large:
        font_large = ImageFont.load_default()
        font_mid = ImageFont.load_default()
        font_small = ImageFont.load_default()

    text_x = 380

    # Brand Title: KashFlow
    text_draw.text((text_x, 135), "KashFlow", fill=(255, 255, 255, 255), font=font_large)

    # Tagline: Smart Personal Finance Advisor
    text_draw.text((text_x, 225), "Smart Personal Finance & Expense Tracker", fill=(16, 185, 129, 255), font=font_mid)

    # Feature Pills / Badges
    pills = ["100% Free", "Daily Allowance", "50/30/20 Rule", "Zero Ads • Private"]
    px = text_x
    py = 285
    pill_h = 36
    for p in pills:
        bbox = text_draw.textbbox((0, 0), p, font=font_small)
        tw = bbox[2] - bbox[0]
        pill_w = tw + 28
        
        # Draw glass pill background
        pill_bg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        p_draw = ImageDraw.Draw(pill_bg)
        p_draw.rounded_rectangle([px, py, px + pill_w, py + pill_h], radius=18, fill=(255, 255, 255, 20), outline=(255, 255, 255, 40), width=1)
        img = Image.alpha_composite(img, pill_bg)

        # Draw text inside pill
        t_draw = ImageDraw.Draw(img)
        t_draw.text((px + 14, py + 8), p, fill=(241, 245, 249, 255), font=font_small)

        px += pill_w + 14

    # Convert to RGB (Google Play requirements: JPEG or 24-bit PNG with no alpha)
    final_rgb = img.convert("RGB")
    out_path = "c:/Users/UserPc/expense-tracker/static/icons/feature-graphic-1024x500.png"
    final_rgb.save(out_path, format="PNG")
    print(f"Feature graphic successfully created: {out_path} ({final_rgb.size[0]}x{final_rgb.size[1]})")

if __name__ == "__main__":
    create_feature_graphic()
