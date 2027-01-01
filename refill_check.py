"""Local visual check for newly discovered files. Nothing is sent to a model API."""
from functools import lru_cache
from pathlib import Path
import io
import subprocess
import tempfile
import urllib.request

from PIL import Image, ImageOps


@lru_cache(maxsize=1)
def model():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    base = 'https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/'
    with tempfile.TemporaryDirectory() as tmp:
        def fetch(name):
            path = Path(tmp, name.split('/')[-1])
            with urllib.request.urlopen(base + name, timeout=90) as src, path.open('wb') as out:
                for block in iter(lambda: src.read(1024*1024), b''):
                    out.write(block)
            return str(path)
        tokenizer = Tokenizer.from_file(fetch('tokenizer.json'))
        tokenizer.no_padding()
        def session(name):
            return ort.InferenceSession(fetch('onnx/'+name+'_model_quantized.onnx'),
                                        opts, providers=['CPUExecutionProvider'])
        return tokenizer, session('text'), session('vision')


def unit(x):
    import numpy as np
    return x / np.maximum(1e-8, np.linalg.norm(x, axis=-1, keepdims=True))


@lru_cache(maxsize=512)
def text_vector(text):
    import numpy as np
    tokenizer, text_model, _ = model()
    ids = np.asarray([tokenizer.encode(text).ids], dtype=np.int64)
    values = {'input_ids':ids, 'attention_mask':np.ones_like(ids)}
    inputs = {x.name:values[x.name] for x in text_model.get_inputs()}
    return unit(text_model.run(['text_embeds'], inputs)[0])[0]


def accepts(image, target, video=False):
    import numpy as np
    _, _, vision = model()
    rgb = ImageOps.pad(image.convert('RGB'), (224,224), Image.Resampling.BICUBIC, color=(127,127,127))
    pixels = np.asarray(rgb, dtype=np.float32)/255.
    pixels = (pixels - np.array([.48145466,.4578275,.40821073], dtype=np.float32)) / np.array([.26862954,.26130258,.27577711],dtype=np.float32)
    vector = unit(vision.run(['image_embeds'], {'pixel_values':pixels.transpose(2,0,1)[None]})[0])[0]
    prompt = 'a photograph of a person ' + target if video else 'a clear photograph of ' + target
    alternatives = ['a drawing or cartoon','a logo, text or diagram','a blurry picture','a naked person',
                    'a weapon or a violent scene','an unrelated object','a crowd of people']
    if video:
        activity = target.split()[0]
        alternatives += ['a wild animal '+activity, 'a fish '+activity, 'a bird '+activity,
                         'a dog '+activity, 'an underwater wildlife documentary',
                         'an animal in a zoo', 'an animated character '+activity]
        alternatives += ['an empty scene without a person', 'a closeup of an object with no human action',
                         'an animal doing a trick', 'a static photo of an object']
    if not video:
        alternatives += ['a toy or miniature model', 'a portrait of a person']
        if target.lower() in {'orange', 'apple', 'pineapple', 'lemon', 'grape'}:
            alternatives += ['a glass of juice', 'a bottle of juice']
        if target.lower() in {'orange','apple','banana','cherry','peach','pear','lemon','grape'}:
            prompt = 'a photograph of the whole fruit ' + target
    score = float(vector @ text_vector(prompt))
    return score >= .24 and score > max(float(vector @ text_vector(x)) for x in alternatives) + .012


def clip_matches(path, phrase):
    hits = 0
    for seconds in (0.5, 2, 3.5):
        data = subprocess.check_output(['ffmpeg','-v','error','-ss',str(seconds),'-i',str(path),
            '-frames:v','1','-vf','scale=400:-2','-f','image2pipe','-vcodec','png','pipe:1'],
            timeout=20,stderr=subprocess.DEVNULL)
        hits += accepts(Image.open(io.BytesIO(data)), phrase, video=True)
    return hits >= 2
