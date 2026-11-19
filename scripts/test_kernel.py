# 验证编号、扩展字段、受限解压和导出往返。
import sys,tempfile,json,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
import package_manager as p
import worker

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);p.LIBRARY=root/'library';source=root/'source';source.mkdir()
        data=b'FWS'+bytes([9])+(8).to_bytes(4,'little');(source/'game.swf').write_bytes(data)
        (source/'game.json').write_text(json.dumps({'id':'user-abc123','title':'测试','extra':{'kept':True}}))
        folder=p.ingest(source);m=worker.read(folder)
        assert m['id']=='offical-100000' and m['sourceGameId']=='user-abc123' and m['extra']['kept'] and m['status']==''
        worker.dispatch('save',{'id':m['id'],'metadata':{'title':'新名称','localVersion':'2.0.0','id':'offical-other','tags':['经营']}})
        assert worker.read(folder)['id']==m['id']
        p.export(folder,root/'out.zip');assert p.ingest(root/'out.zip')==folder
        try:p.validate_swf(b'FWS'+bytes([9])+(99).to_bytes(4,'little'))
        except ValueError:pass
        else:raise AssertionError('truncated SWF accepted')
        with zipfile.ZipFile(root/'bad.zip','w') as z:z.writestr('../outside','bad')
        try:p.ingest(root/'bad.zip')
        except ValueError:pass
        else:raise AssertionError('zip traversal accepted')
        (source/'game.swf').write_bytes(b'FWS'+bytes([9])+(9).to_bytes(4,'little')+b'x')
        try:p.ingest(source)
        except ValueError:pass
        else:raise AssertionError('id conflict accepted')
        (source/'game.json').unlink()
        assert p.ingest(source).name == 'offical-100001'
        assert p.ingest(source).name == 'offical-100001'
        print('PASS: namespace, immutable ID, metadata, ZIP roundtrip, SWF validation, traversal, conflict')
if __name__=='__main__':main()
