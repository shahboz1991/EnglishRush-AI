"""Source-level fingerprints. Never hash the common design/template."""
from PIL import Image, ImageOps
import subprocess, io, json

def photo_fingerprint(image):
    if not isinstance(image, Image.Image): image=Image.open(image)
    image=ImageOps.exif_transpose(image).convert("L").resize((9,8),Image.Resampling.LANCZOS)
    pixels=list(image.getdata())
    bits=[pixels[y*9+x]>pixels[y*9+x+1] for y in range(8) for x in range(8)]
    return [f"{int(''.join('1' if v else '0' for v in bits),2):016x}"]

def clip_fingerprint(path):
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_format","-of","json",str(path)]))
    length=float(info["format"]["duration"])
    if length<2: raise ValueError("Stock clip too short")
    hashes=[]
    for fraction in (.15,.5,.85):
        blob=subprocess.check_output(["ffmpeg","-v","error","-ss",str(length*fraction),"-i",str(path),"-frames:v","1","-vf","scale=144:144","-f","image2pipe","-vcodec","png","-"])
        hashes.extend(photo_fingerprint(Image.open(io.BytesIO(blob))))
    return hashes

def near(a,b):
    if len(a)!=len(b) or not a: return False
    # At least two matching sampled frames for videos; one for photos.
    return sum(min((int(x,16)^int(y,16)).bit_count() for y in b)<=5 for x in a)>=(2 if len(a)>1 else 1)

def overlap(a,b):
    x=a.get("visual_fingerprints",{}); y=b.get("visual_fingerprints",{})
    return sum(any(k.split(":")[0]==j.split(":")[0] and near(v,w) for j,w in y.items()) for k,v in x.items())

def contact_sheet(items,path):
    from PIL import ImageDraw, ImageFont
    if not items: raise ValueError("Missing contact sheet sources")
    sheet=Image.new("RGB",(1200,((len(items)+2)//3)*300),"white")
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",19)
    for i,(label,source,is_video) in enumerate(items):
        if is_video:
            data=subprocess.check_output(["ffmpeg","-v","error","-ss","1","-i",str(source),"-frames:v","1","-vf","scale=320:-2","-f","image2pipe","-vcodec","png","-"])
            source=Image.open(io.BytesIO(data))
        thumb=ImageOps.contain(source.convert("RGB"),(380,245))
        x=(i%3)*400; y=(i//3)*300
        sheet.paste(thumb,(x+(400-thumb.width)//2,y+(245-thumb.height)//2))
        draw.text((x+10,y+250),label,font=font,fill="black")
    sheet.save(path,quality=90)
