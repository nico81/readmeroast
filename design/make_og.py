"""Regenerate public/og.png (1200x630 social preview). Run from project root:
    .venv/bin/python design/make_og.py
Needs Pillow (pip install Pillow) and DejaVu mono fonts (Debian default).
Bump og.png?v= in index.html after regenerating so Cloudflare/X refetch it.
"""

from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1200, 630
bg = (12, 11, 10); fg = (230, 235, 227); green = (63, 224, 107)
muted = (127, 138, 124); card_bg = (16, 19, 15); border = (40, 48, 36)
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONOB = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
f_title = ImageFont.truetype(MONOB, 92); f_tag = ImageFont.truetype(MONO, 37)
f_prompt = ImageFont.truetype(MONO, 26); f_card = ImageFont.truetype(MONO, 27)
f_foot = ImageFont.truetype(MONO, 24)

img = Image.new("RGB", (W, H), bg)
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
gd.ellipse([W // 2 - 520, -320, W // 2 + 520, 240], fill=(63, 224, 107, 60))
glow = glow.filter(ImageFilter.GaussianBlur(120))
img.paste(Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"), (0, 0))
d = ImageDraw.Draw(img); PAD = 80

d.text((PAD, 96), "~/readme-roast ❯ roast --please", font=f_prompt, fill=green)
d.text((PAD, 150), "readme roast", font=f_title, fill=fg)
d.text((PAD, 272), "your readme, but like a human wrote it at 2am", font=f_tag, fill=green)

cx0, cy0, cx1, cy1 = PAD, 350, W - PAD, 512
d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=14, fill=card_bg, outline=border, width=2)
for i in range(3):
    d.ellipse([cx0 + 22 + i * 22, cy0 + 20, cx0 + 32 + i * 22, cy0 + 30], fill=(60, 70, 56))
d.text((cx0 + 26, cy0 + 52), "$ roast octocat/hello-world", font=f_card, fill=muted)
line2 = "❯ so yeah, it prints hello world. groundbreaking. "
tx = cx0 + 26
d.text((tx, cy0 + 90), line2, font=f_card, fill=fg)
end_x = tx + d.textlength(line2, font=f_card)
d.rectangle([end_x, cy0 + 92, end_x + 15, cy0 + 118], fill=green)

d.text((PAD, H - 66), "rewrites via groq  ·  runs on a raspberry pi", font=f_foot, fill=muted)
img.save("public/og.png", optimize=True)
print("wrote public/og.png", img.size)
