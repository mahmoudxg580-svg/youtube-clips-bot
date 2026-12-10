import os, sys, time, subprocess
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from downloader import get_info, download
from segments import pick_segments
from editor import make_clip

url = sys.argv[1]
work = '/tmp/pipe'
os.makedirs(work, exist_ok=True)

t = time.time(); info = get_info(url)
print('info:', info.get('title'), 'dur=', info.get('duration'), 'in', round(time.time()-t, 1), 's', flush=True)

t = time.time(); path, info2 = download(url, work)
print('download:', path, round(time.time()-t, 1), 's', os.path.getsize(path)//1024, 'KB', flush=True)

t = time.time(); segs = pick_segments(path, float(info.get('duration') or 0), 25, 60, 3)
print('segments:', [(round(s.start,1), round(s.end,1)) for s in segs], 'in', round(time.time()-t, 1), 's', flush=True)

if segs:
    s = segs[0]
    t = time.time(); make_clip(path, s.start, s.end, work + '/clip_1.mp4')
    print('clip:', round(time.time()-t, 1), 's', os.path.getsize(work+'/clip_1.mp4')//1024, 'KB', flush=True)
    out = subprocess.run(['ffprobe','-v','quiet','-show_entries','stream=codec_name,width,height','-of','csv=p=0', work+'/clip_1.mp4'], capture_output=True, text=True)
    print('probe:', out.stdout.strip(), flush=True)
print('PIPELINE_OK', flush=True)
