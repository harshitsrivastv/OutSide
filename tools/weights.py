import gdown, hashlib, sys,os
from pathlib import Path
models={
'player':('17PXFNlx-jI7VjVo_vQnB1sONjRyvoB-q','75b09c377fbf9d0791d23f6cfb689f5aed6eaa43a6818bd1fb884cf7507fffaf'),
'ball':('1isw4wx-MK9h9LMr36VvIWlJD6ppUvw7V','678fbad05134f19c5094cb8d273812ec9c6691228180d46832551ecf99ed2912'),
'pitch':('1Ma5Kt86tgpdjCTKfum79YMgNnSjcoOyf','28f68f7c4056d6d9b137efd2e7ab5f3c494039380c63831649126ced25628b36')}
def digest(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
if __name__=='__main__':
    root=Path(sys.argv[1]);root.mkdir(parents=True,exist_ok=True)
    for name,(key,sha) in models.items():
        f=root/(name+'.pt')
        if not f.exists():
            temp=f.with_suffix('.part')
            gdown.download('https://drive.google.com/uc?id='+key,str(temp),use_cookies=False)
            if digest(temp)!=sha:raise ValueError(name+' download failed SHA-256 check')
            temp.replace(f)
        if digest(f)!=sha:raise ValueError('Unexpected model checksum on '+str(f))
        print('Verified   ',name)
