import json, os, traceback, torch, soundfile as sf
from huggingface_hub import snapshot_download
import transformers.pytorch_utils as pu
if not hasattr(pu, 'isin_mps_friendly'): pu.isin_mps_friendly = torch.isin
from TTS.tts.configs.xtts_config import XttsConfig
from TTS.tts.models.xtts import Xtts
J = json.load(open('jumal.json')); os.makedirs('out', exist_ok=True)
p = snapshot_download('NightPrince/Fasih-TTS-V1', allow_patterns=['*.json', '*.pth', '*.pt', 'LICENSE*', 'COPYRIGHT*'])
c = XttsConfig(); c.load_json(p + '/config.json'); m = Xtts.init_from_config(c)
m.load_checkpoint(c, checkpoint_path=p + '/model.pth', vocab_path=p + '/vocab.json', use_deepspeed=False); m.eval()
l = torch.load(p + '/speaker_latents.pt', map_location='cpu')
for k, x in J.items():
    for s in range(6):
        try:
            torch.manual_seed(s); o = m.inference(x, 'ar', l['gpt_cond_latent'], l['speaker_embedding'], temperature=(.65, .55, .75)[s % 3], repetition_penalty=2.0, speed=(1.0, .94)[s // 3], enable_text_splitting=False)
            w = o['wav']; w = w.cpu().numpy() if hasattr(w, 'cpu') else w; sf.write(f'out/fasih_{k}_{s}.flac', w.squeeze(), 24000); print(k, s, len(w.squeeze()) / 24000, flush=True)
        except Exception: traceback.print_exc()
