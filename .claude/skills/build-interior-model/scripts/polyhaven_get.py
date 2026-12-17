"""從 Poly Haven（CC0）下載材質、家具模型與 HDRI 到 ph/ 目錄。
用法：python polyhaven_get.py tex wood_floor concrete_wall_006 …
      python polyhaven_get.py model coffee_table_round_01 …
      python polyhaven_get.py hdri kloofendal_48d_partly_cloudy_puresky
需能連線 api.polyhaven.com 與 dl.polyhaven.org。清單：https://api.polyhaven.com/assets?t=models&categories=furniture
"""
import json, sys, urllib.request, os, pathlib
API='https://api.polyhaven.com/files/'
_o=urllib.request.build_opener(); _o.addheaders=[('User-Agent','Mozilla/5.0 (asset-fetch)')]; urllib.request.install_opener(_o)
def get(url, dest):
    dest=pathlib.Path(dest); dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists(): urllib.request.urlretrieve(url, dest)
def files(i): return json.load(urllib.request.urlopen(API+i))
def tex(i, res='1k'):
    f=files(i); out={}
    for k,key in (('diff','Diffuse'),('rough','Rough'),('nor','nor_gl'),('ao','AO')):
        if key in f and res in f[key]:
            u=f[key][res]['jpg']['url'] if 'jpg' in f[key][res] else f[key][res]['png']['url']
            p=f'ph/tex/{i}/{k}{os.path.splitext(u)[1]}'; get(u,p); out[k]=p
    return out
def model(i, res='1k'):
    g=files(i)['gltf']; r=res if res in g else sorted(g)[0]; g=g[r]['gltf']
    base=f'ph/models/{i}/'; get(g['url'], base+os.path.basename(g['url']))
    for rel,v in g.get('include',{}).items(): get(v['url'], base+rel)
    return base+os.path.basename(g['url'])
def hdri(i,res='2k'):
    u=files(i)['hdri'][res]['hdr']['url']; p=f'ph/hdri/{i}.hdr'; get(u,p); return p
if __name__=='__main__':
    kind=sys.argv[1]
    for i in sys.argv[2:]:
        try: print(i, {'tex':tex,'model':model,'hdri':hdri}[kind](i))
        except Exception as e: print(i,'FAIL',e)
