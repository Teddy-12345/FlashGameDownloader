# JSON IPC 内核入口：原站解析、游戏包管理和原生文件选择，不启动旧界面。
import base64
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse, urljoin
import requests
import package_manager as packages
import resource_repair

def folder_for(identity):
    if not re.fullmatch(r'offical-[a-z0-9]{1,64}', identity or ''):
        raise ValueError('游戏编号无效')
    folder = packages.LIBRARY / identity
    if not (folder / 'game.json').is_file():
        raise ValueError('游戏档案不存在')
    return folder

def read(folder):
    return json.loads((folder / 'game.json').read_text(encoding='utf-8-sig'))

def image_url(folder,name):
    if not packages.valid_image(name):return None
    path=folder/name
    if not path.is_file() or path.stat().st_size>12*1024*1024:return None
    mime='image/png' if name.endswith('.png') else 'image/webp' if name.endswith('.webp') else 'image/jpeg'
    return 'data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')

def choose(kind, name=None):
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    try:
        if kind == 'folder': return filedialog.askdirectory(parent=root, title='选择游戏包目录')
        if kind == 'export': return filedialog.asksaveasfilename(parent=root, title='导出发行包', initialfile=name, defaultextension='.zip', filetypes=[('游戏发行包', '*.zip')])
        types = [('图像', '*.png *.jpg *.jpeg *.webp')] if kind == 'image' else [('游戏包', '*.swf *.zip')]
        return filedialog.askopenfilename(parent=root, title='选择文件', filetypes=types)
    finally:
        root.destroy()

def get(url, referer=None, limit=64*1024*1024):
    if urlparse(url).scheme not in ('https', 'http'): raise ValueError('仅支持 HTTP 或 HTTPS 地址')
    with requests.get(url, headers={'User-Agent':'Mozilla/5.0', 'Referer':referer or url}, timeout=(5,20), stream=True) as r:
        r.raise_for_status()
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>limit: raise ValueError('资源超过大小限制')
        return bytes(data)

def single_game_site(url):
    patterns = {
        '7k7k.com': ('7k7k', r'/(?:flash|swf)/[0-9]+\.htm'),
        '4399.com': ('4399', r'/flash/[0-9]+\.htm'),
        '17yy.com': ('17yy', r'/f/(?:play/)?[0-9]+\.html?'),
    }
    parsed = urlparse(url)
    if parsed.scheme in ('http', 'https') and not parsed.username and not parsed.password:
        for host, (site, pattern) in patterns.items():
            if parsed.netloc.lower() in (host, 'www.' + host) and re.fullmatch(pattern, parsed.path):
                return site
    raise ValueError('仅接受 7k7k、4399 或 17yy 的单游戏链接，不接受首页或列表页')


def download(url):
    site = single_game_site(url)
    from GameDownloader import GameDownloader
    class Progress:
        def set(self, text): pass
    downloader=GameDownloader()
    downloader.setInfo(url, '', site)
    downloader.setSwfpathVariable(Progress())
    result=downloader.getSWFPath()
    if result is None or result.type != 'swf': raise ValueError('当前仅支持独立 SWF；此页面需要额外网页资源，未入库')
    swf_url=urljoin(url,result.swfUrl)
    referer=result.newPageUrl or url
    swf=get(swf_url, referer)
    with tempfile.TemporaryDirectory() as tmp:
        source=Path(tmp)/'game.swf'; source.write_bytes(swf)
        folder=packages.ingest(source)
    m=read(folder)
    if m['title']=='game':m['title']=result.gameCleanName or m['title']
    m.setdefault('sourceUrl',url)
    warnings=resource_repair.supplement(folder, m, swf, swf_url, referer)
    try:
        from site_assets import fetch_assets
        assets=fetch_assets(url, folder)
        if not m['description']:m['description']=assets['description']
        if not m['tags']:m['tags']=assets['tags']
        for asset in assets['files']:
            if asset in ('logo.png','logo.jpg','logo.webp'): m['logo']=asset
            elif re.fullmatch(r'screenshot-\d+\.png',asset):
                if asset not in m['screenshots']:m['screenshots'].append(asset)
            else: warnings.append(asset)
        if not m.get('logo'): warnings.append('网站未提供可识别的封面，请手动添加')
        if not m['screenshots']: warnings.append('网站未提供可识别的截图，请手动添加')
    except Exception as e: warnings.append('游戏已入库，素材获取失败：'+str(e))
    packages.save(folder,m)
    return {'game':m,'warnings':warnings}

def dispatch(operation,p):
    if operation == 'list':
        packages.LIBRARY.mkdir(exist_ok=True)
        games=[]
        for f in sorted(packages.LIBRARY.glob('*/game.json'), key=lambda path: (
            int(path.parent.name.removeprefix('offical-')) if path.parent.name.removeprefix('offical-').isdigit() else 0,
            path.stat().st_ctime_ns,
        )):
            game=read(f.parent)
            game['logoDataUrl']=image_url(f.parent,game.get('logo')) if game.get('logo') else None
            games.append(game)
        return games
    if operation == 'storage':
        packages.LIBRARY.mkdir(exist_ok=True)
        os.startfile(str(packages.LIBRARY.resolve()))
        return str(packages.LIBRARY.resolve())
    if operation == 'import':
        path=choose('folder' if p.get('directory') else 'import')
        return read(packages.ingest(path)) if path else None
    if operation == 'download': return download(p.get('url','').strip())
    folder=folder_for(p.get('id'))
    m=read(folder)
    if operation == 'save':
        editable={'title','description','genre','tags','notes','localVersion'}
        values=p.get('metadata',{})
        for key in editable:
            if key not in values: continue
            value=values[key]
            if key=='tags':
                if not isinstance(value,list) or len(value)>40 or any(not isinstance(t,str) or len(t)>80 for t in value): raise ValueError('标签格式无效')
            elif not isinstance(value,str) or len(value)>10000: raise ValueError('资料格式无效')
            m[key]=value
        if not m['title'].strip() or len(m['title'])>120: raise ValueError('名称应为 1–120 字')
        removals = p.get('removeScreenshots', [])
        if not isinstance(removals, list) or any(not isinstance(name, str) or name not in m['screenshots'] for name in removals):
            raise ValueError('截图清单已变化，请重新选择游戏')
        m['screenshots'] = [name for name in m['screenshots'] if name not in removals]
        packages.save(folder,m); return m
    if operation == 'export':
        target=choose('export',m['id']+'.zip')
        if target: packages.export(folder,target)
        return target or None
    if operation == 'image':
        role=p.get('role')
        if role not in ('logo','screenshot','remove'): raise ValueError('图像类型无效')
        if role=='remove':
            name=p.get('name')
            if name == m.get('logo'): m['logo']=None
            elif name in m['screenshots']: m['screenshots'].remove(name)
            else: raise ValueError('图片不存在')
        else:
            path=choose('image')
            if not path: return None
            image = Path(path)
            limit = packages.MAX_LOGO if role == 'logo' else 12 * 1024 * 1024
            if image.stat().st_size > limit:
                raise ValueError('Logo 不得超过 4 MiB' if role == 'logo' else '截图不得超过 12 MiB')
            data = image.read_bytes()
            ext='.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8\xff') else '.webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else None
            if not ext: raise ValueError('请选择 PNG、JPG 或 WebP 图片')
            index=1
            while (folder/f'screenshot-{index}.png').exists(): index+=1
            name='logo'+ext if role=='logo' else f'screenshot-{index}.png'
            if role=='screenshot' and ext!='.png':
                from site_assets import png_copy
                png_copy(Path(path),folder/name)
            else:(folder/name).write_bytes(data)
            if role=='logo':m['logo']=name
            else:m['screenshots'].append(name)
        packages.save(folder,m); return m
    if operation=='media':
        names=([m['logo']] if m.get('logo') else [])+m.get('screenshots',[])
        media={}
        for name in names:
            if Path(name).name!=name: continue
            path=folder/name
            if path.is_file() and path.stat().st_size<=12*1024*1024:
                mime='image/png' if name.endswith('.png') else 'image/webp' if name.endswith('.webp') else 'image/jpeg'
                media[name]='data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
        return media
    raise ValueError('尚未实现的操作')

if __name__=='__main__':
    try:
        request=json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr): data=dispatch(request['operation'],request.get('payload',{}))
        reply={'ok':True,'data':data}
    except Exception as e:
        reply={'ok':False,'error':str(e)}
    print(json.dumps(reply,ensure_ascii=False))
