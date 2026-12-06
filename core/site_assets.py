# 提取游戏自己的封面、截图、简介和标签，不采集推荐图。
from html.parser import HTMLParser
from urllib.parse import urljoin
from pathlib import Path
import subprocess,tempfile
VOID={'img','meta','link','br','hr','input','source','area','base','embed','param','wbr','col'}
class Assets(HTMLParser):
    def __init__(self):
        super().__init__();self.stack=[];self.logo=None;self.screens=[];self.description=[];self.tags=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);scope=' '.join(c for _,c in self.stack)+' '+a.get('class','')+' '+a.get('id','')
        if tag=='meta' and a.get('property')=='og:image':self.logo=a.get('content')
        if tag=='img' and any(key in scope.lower() for key in ('screenshot','game_jieping_list')):
            src=a.get('data-src') or a.get('src')
            if src and src not in self.screens:self.screens.append(src)
        if tag not in VOID:self.stack.append((tag,a.get('class','')+' '+a.get('id','')))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:del self.stack[i:];break
    def handle_data(self,data):
        scope=' '.join(c for _,c in self.stack);text=data.strip()
        if not text:return
        if 'game_desc' in scope and self.stack[-1][0]!='span':self.description.append(text)
        if 'game_zhuanti' in scope and self.stack[-1][0]=='a':self.tags.append(text)

def png_copy(source,target):
    subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(Path(__file__).with_name('image_convert.ps1')),str(source),str(target)],check=True,capture_output=True,creationflags=0x08000000,timeout=20)

def fetch_assets(url,folder):
    from worker import get
    from HtmlAnalyse import HtmlAnalyse
    content=get(url,limit=4*1024*1024);text,_=HtmlAnalyse.decodeWebContent(content)
    parser=Assets();parser.feed(text);report=[]
    for name,link in ([('logo',parser.logo)] if parser.logo else [])+[(f'screenshot-{i+1}',s) for i,s in enumerate(parser.screens[:12])]:
        try:
            existing=next((name+ext for ext in ('.png','.jpg','.webp') if (folder/(name+ext)).is_file()),None)
            if existing:
                report.append(existing);continue
            link=urljoin(url,link)
            if link.startswith('http://'):link='https://'+link[7:]
            from package_manager import MAX_LOGO
            data=get(link,url,MAX_LOGO if name == 'logo' else 12*1024*1024)
            ext='.png' if data.startswith(b'\x89PNG\r\n\x1a\n') else '.jpg' if data.startswith(b'\xff\xd8\xff') else '.webp' if data[:4]==b'RIFF' and data[8:12]==b'WEBP' else None
            if not ext:raise ValueError('返回内容不是支持的图像')
            if name.startswith('screenshot') and ext!='.png':
                with tempfile.TemporaryDirectory() as tmp:
                    source=Path(tmp)/('source'+ext);source.write_bytes(data);png_copy(source,folder/(name+'.png'))
                ext='.png'
            else:(folder/(name+ext)).write_bytes(data)
            report.append(name+ext)
        except Exception as e:report.append('素材下载失败：'+str(e))
    return {'files':report,'description':' '.join(parser.description),'tags':parser.tags}
