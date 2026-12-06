# 探测 SWF 内的相对资源引用，并把同源资源写进可离线播放的游戏包。
import hashlib
import re
import zlib
from urllib.parse import urljoin, urlsplit
import requests

ENABLED = True
MAX_RESOURCES = 24
MAX_RESOURCE = 512 * 1024
EXTENSIONS = r'xml|json|txt|png|jpg|jpeg|webp|mp3'
RELATIVE = re.compile(rf'(?:[A-Za-z0-9_-]{{1,64}}/){{0,3}}[A-Za-z0-9_-]{{1,96}}\.(?:{EXTENSIONS})')
REFERENCES = re.compile(rf'(?<![A-Za-z0-9_.:/?=&%\\-])(?:[A-Za-z0-9_-]{{1,64}}/){{0,3}}[A-Za-z0-9_-]{{1,96}}\.(?:{EXTENSIONS})(?![A-Za-z0-9_.:/?=&%\\-])'.encode())
# 动态拼接的路径不会以完整文本出现在 SWF 中。按已验证的版本补充线索。
VERIFIED = {
    'f273c223ad4d13426c81741bf72afaa4ad8c0b86d805afbec626826f4bf78ebf':
        ('levels/ae2beeaff0b55fac7a47a461fa1abd9e.xml',),
}


def valid_path(name):
    if not isinstance(name, str) or not RELATIVE.fullmatch(name):
        return False
    return all(not re.fullmatch(r'CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]', part, re.I)
               for part in name.rsplit('.', 1)[0].split('/'))


def resource_paths(swf):
    from package_manager import validate_swf
    validate_swf(swf)
    body = zlib.decompress(swf[8:]) if swf[:3] == b'CWS' else swf[8:]
    found = dict.fromkeys(VERIFIED.get(hashlib.sha256(swf).hexdigest(), ()))
    for match in REFERENCES.finditer(body):
        name = match[0].decode('ascii')
        if valid_path(name):
            found.setdefault(name, None)
        if len(found) >= MAX_RESOURCES:
            break
    return tuple(found)


def fetch(swf_url, referer, path):
    origin = urlsplit(swf_url)
    if origin.scheme not in ('http', 'https') or not origin.hostname or origin.username or origin.password:
        raise ValueError('SWF 地址无效')
    with requests.get(urljoin(swf_url, path), headers={'Referer': referer, 'User-Agent': 'Mozilla/5.0'},
                      stream=True, timeout=(3, 5), allow_redirects=False) as response:
        if response.status_code != 200 or 'html' in response.headers.get('Content-Type', '').lower():
            return None
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > MAX_RESOURCE:
                raise ValueError('外部资源超过大小限制')
        return bytes(data) or None


def supplement(folder, manifest, swf, swf_url, referer):
    if not ENABLED:
        return []
    paths = resource_paths(swf)
    names = list(manifest.get('resources', []))
    keys = {name.lower() for name in names}
    known = VERIFIED.get(hashlib.sha256(swf).hexdigest(), ())
    warnings = []
    for name in paths:
        if len(names) >= MAX_RESOURCES:
            break
        if name.lower() in keys:
            continue
        target = folder / 'resources' / name
        if not target.resolve().is_relative_to(folder.resolve()):
            continue
        try:
            data = fetch(swf_url, referer, name)
            if data:
                target.parent.mkdir(parents=True, exist_ok=True)
                temp = target.with_suffix(target.suffix + '.tmp')
                temp.write_bytes(data)
                temp.replace(target)
                names.append(name)
                keys.add(name.lower())
            elif name in known:
                warnings.append(f'原站未返回已知关卡资源：{name}')
        except (OSError, ValueError, requests.RequestException) as error:
            warnings.append(f'资源补齐失败（{name}）：{error}')
            if isinstance(error, requests.RequestException):
                break
    if names:
        manifest['resources'] = names
    return warnings
