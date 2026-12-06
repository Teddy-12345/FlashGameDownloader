# 包管理内核：稳定编号、受限解压、完整 SWF 校验、保留扩展元数据。
import hashlib, json, re, shutil, zipfile, tempfile, zlib, os
from pathlib import Path
from resource_repair import MAX_RESOURCE, MAX_RESOURCES, valid_path
ROOT=Path(__file__).resolve().parent.parent
LIBRARY=ROOT/'library'
MAX_SWF=64*1024*1024

def validate_swf(data):
    if not 8<=len(data)<=MAX_SWF: raise ValueError('SWF 大小无效')
    length=int.from_bytes(data[4:8],'little')
    if not 8<=length<=MAX_SWF: raise ValueError('SWF 声明长度无效')
    if data[:3]==b'FWS' and length==len(data):return
    if data[:3]==b'CWS':
        try:
            decoder=zlib.decompressobj(); body=decoder.decompress(data[8:],length-7)
            if len(body)==length-8 and decoder.eof:return
        except zlib.error:pass
    raise ValueError('仅支持完整的 FWS / CWS 游戏')

# 与 FlashBox 的 Logo 导入上限一致。
MAX_LOGO = 4 * 1024 * 1024

def check_logo_size(folder, name):
    if name and (folder / name).stat().st_size > MAX_LOGO:
        raise ValueError('Logo 不得超过 4 MiB')

def valid_image(name):
    return isinstance(name,str) and bool(re.fullmatch(r'logo\.(png|jpg|webp)|screenshot-[0-9]{1,4}\.png',name))

def resource_files(folder, manifest):
    names = manifest.get('resources', [])
    if not isinstance(names, list) or len(names) > MAX_RESOURCES or any(not valid_path(name) for name in names):
        raise ValueError('游戏资源清单无效')
    if len({name.lower() for name in names}) != len(names):
        raise ValueError('游戏资源名称重复')
    files = [f'resources/{name}' for name in names]
    for name in files:
        path = folder / name
        if (not path.resolve().is_relative_to(folder.resolve())
                or not path.is_file() or not 0 < path.stat().st_size <= MAX_RESOURCE):
            raise ValueError('游戏资源缺失或大小无效')
    return files


def ingest(source):
    source=Path(source)
    if source.suffix.lower()=='.zip':
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            with zipfile.ZipFile(source) as z:
                if len(z.infolist())>2048 or sum(i.file_size for i in z.infolist())>256*1024*1024:raise ValueError('包超过解压限制')
                for i in z.infolist():
                    name=i.filename.replace('\\','/')
                    if ':' in name or not (base/name).resolve().is_relative_to(base):raise ValueError('包含非法路径')
                    if (i.external_attr>>16)&0o170000==0o120000:raise ValueError('包不允许符号链接')
                z.extractall(base)
            matches=list(base.rglob('game.swf'))
            if len(matches)!=1:raise ValueError('包必须包含唯一 game.swf')
            return ingest(matches[0].parent)
    swf=source/'game.swf' if source.is_dir() else source
    if swf.stat().st_size>MAX_SWF:raise ValueError('SWF 超过 64 MB')
    data=swf.read_bytes();validate_swf(data);digest=hashlib.sha256(data).hexdigest()
    manifest=swf.parent/'game.json'
    m=json.loads(manifest.read_text(encoding='utf-8-sig')) if manifest.exists() else {}
    if not isinstance(m,dict):raise ValueError('game.json 必须为对象')
    old=m.get('id','')
    if old and not re.fullmatch(r'(offical|user)-[a-z0-9]{1,64}',old):raise ValueError('非法编号')
    LIBRARY.mkdir(exist_ok=True)
    if old.startswith('offical-'):
        identity = 'offical-' + old.split('-', 1)[1]
    else:
        # 已入库的文件保留原编号；新发行编号独立于 SWF 的哈希。
        largest = 99999
        for record in LIBRARY.glob('offical-*/game.json'):
            item = json.loads(record.read_text(encoding='utf-8-sig'))
            if old and item.get('sourceGameId') == old and item.get('sha256') != digest:
                raise ValueError('编号已对应另一份游戏资源')
            if item.get('sha256') == digest:
                return record.parent
            suffix = record.parent.name.removeprefix('offical-')
            if suffix.isascii() and suffix.isdecimal():
                largest = max(largest, int(suffix))
        identity = f'offical-{largest + 1:06d}'
        if old:
            m['sourceGameId'] = old
    defaults=dict(title=swf.stem,description='',genre='',controls=[],variant={'kind':'original','label':''},logo=None,screenshots=[],tags=[],notes='',status='',localVersion='1.0.0')
    for k,v in defaults.items():m.setdefault(k,v)
    if not isinstance(m['screenshots'],list):raise ValueError('截图清单无效')
    names=([m['logo']] if m.get('logo') else [])+m['screenshots']
    if any(not valid_image(name) or not (swf.parent/name).is_file() for name in names):raise ValueError('素材缺失或文件名不兼容 FlashBox')
    check_logo_size(swf.parent, m.get('logo'))
    resources = resource_files(swf.parent, m)
    m.update(id=identity,sha256=digest,bytes=len(data))
    dest=LIBRARY/identity
    if dest.exists():
        existing=json.loads((dest/'game.json').read_text(encoding='utf-8'))
        if existing['sha256']!=digest:raise ValueError('编号已对应另一份游戏资源')
        return dest
    with tempfile.TemporaryDirectory(dir=LIBRARY,prefix='.import-') as tmp:
        stage=Path(tmp)/identity;stage.mkdir();(stage/'game.swf').write_bytes(data)
        for name in names:shutil.copy2(swf.parent/name,stage/name)
        for name in resources:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(swf.parent / name, target)
        save(stage,m);stage.rename(dest)
    return dest

def save(folder,metadata):
    path=folder/'game.json'
    original=json.loads(path.read_text(encoding='utf-8')) if path.exists() else metadata
    if metadata['id']!=original['id']:raise ValueError('编号不可修改')
    temp=folder/'game.json.tmp';temp.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)

def export(folder,target):
    target=Path(target)
    if target.resolve().is_relative_to(folder.resolve()):raise ValueError('导出位置不能是游戏包目录')
    m=json.loads((folder/'game.json').read_text(encoding='utf-8'));data=(folder/'game.swf').read_bytes();validate_swf(data)
    if hashlib.sha256(data).hexdigest()!=m['sha256']:raise ValueError('游戏内容已被外部修改')
    names=([m['logo']] if m.get('logo') else [])+m.get('screenshots',[])
    if any(not valid_image(n) for n in names):raise ValueError('图片名称无效')
    check_logo_size(folder, m.get('logo'))
    names += resource_files(folder, m)
    handle,temp=tempfile.mkstemp(dir=target.parent,suffix='.zip.tmp');os.close(handle)
    try:
        with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
            for name in ['game.json','game.swf']+names:z.write(folder/name,name)
        Path(temp).replace(target)
    finally:
        Path(temp).unlink(missing_ok=True)
