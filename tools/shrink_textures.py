import sys,struct,json,io
from PIL import Image
def retex(src,dst,size=768,q=78):
    b=open(src,'rb').read(); n=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+n]); bin0=20+n+8
    imgv={im['bufferView'] for im in j.get('images',[])}; out=bytearray()
    for i,v in enumerate(j['bufferViews']):
        d=b[bin0+v.get('byteOffset',0):bin0+v.get('byteOffset',0)+v['byteLength']]
        if i in imgv:
            im=Image.open(io.BytesIO(d))
            if max(im.size)>size:
                im=im.convert('RGB'); im.thumbnail((size,size),Image.LANCZOS); buf=io.BytesIO(); im.save(buf,'JPEG',quality=q); d=buf.getvalue()
        while len(out)%4: out.append(0)
        v['byteOffset']=len(out); v['byteLength']=len(d); out+=d
    while len(out)%4: out.append(0)
    j['buffers'][0]['byteLength']=len(out); js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*(-len(js)%4)
    open(dst,'wb').write(struct.pack('<III',0x46546C67,2,28+len(js)+len(out))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(out),0x004E4942)+bytes(out))
for f in sys.argv[1:]: retex(f,f)
