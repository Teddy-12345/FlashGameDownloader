// 极简整理工作台：组件库控件、请求互斥与编辑状态归属。
import './ui/library.css';
import './style.css';
import './ui/delete-action.css';
import { icon } from './ui/icons';
import { request } from './api/backend';
import type { Game } from './api/contracts';

const escape = (s: string) => s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
document.querySelector<HTMLDivElement>('#app')!.innerHTML = `
<header><div class="app-mark">${icon('folder')}</div><div><h1>FlashGameDownloader</h1><p>Flash 游戏包整理工具</p></div></header>
<section class="download-bar" aria-label="网站下载"><label class="sr-only" for="url">游戏页面地址</label><input class="input" id="url" type="url" placeholder="粘贴游戏网址"><button class="ui-button toolbar-icon" id="download" aria-label="下载入库" title="下载入库">${icon('download')}</button><button class="ui-button toolbar-icon" id="import" aria-label="导入包" title="导入包">${icon('plus')}</button><button class="ui-button toolbar-icon" id="import-folder" aria-label="打开存储文件夹" title="打开存储文件夹">${icon('folder')}</button><button class="ui-button" id="batch-open">批量下载</button></section>
<main><aside><div class="rail-heading"><h2>本地游戏</h2><span id="count">0</span></div><div class="filter">${icon('search')}<input id="search" aria-label="搜索本地游戏" placeholder="搜索名称或编号"></div><nav id="games" aria-label="本地游戏列表"></nav></aside>
<section class="editor-area"><div id="empty" class="empty"><div class="empty-symbol">${icon('folder')}</div><h2>整理一份游戏包</h2><p>下载游戏，或导入本地 SWF / ZIP 文件。</p><p>补充资料后，即可导出发行包。</p><button class="ui-button" id="empty-import">导入本地游戏</button></div>
<form id="editor" hidden><div class="editor-heading"><div><h2>游戏资料</h2><code id="identity"></code></div></div>
<div class="form-grid"><label class="field">名称<input class="input" name="title" maxlength="120" required></label><label class="field">本地版本<input class="input" name="localVersion" maxlength="80" placeholder="1.0.0"></label><label class="field">状态<input class="input" disabled placeholder="[占位符]"></label><label class="field">标签<input class="input" name="tags" placeholder="使用逗号分隔"></label><label class="field">简介<textarea class="input" name="description" rows="3" maxlength="10000" placeholder="游戏内容与玩法介绍"></textarea></label><label class="field">备注<textarea class="input" name="notes" rows="2" maxlength="10000" placeholder="本地整理备注"></textarea></label></div>
<section class="media-section"><div class="section-heading"><h3>图像素材</h3></div><div id="media" class="media-strip"></div><div class="media-actions"><button class="ui-button" type="button" id="logo">设置 Logo</button><button class="ui-button" type="button" id="screenshot">添加截图</button></div></section></form></section></main>
<footer><div class="status" role="status" aria-live="polite"><span class="status-badge" id="status" data-state="idle">已就绪</span></div><div class="footer-actions"><button class="ui-button" id="save" disabled>${icon('save')}保存</button><button class="ui-button ui-button--primary" id="export" disabled>${icon('upload')}导出</button></div></footer>
<dialog class="panel-dialog batch-dialog" id="batch">
<h2>批量下载</h2>
<label class="field batch-field" for="batch-links">每行一个游戏链接</label>
<textarea class="input" id="batch-links" rows="6" placeholder="https://www.7k7k.com/flash/142262.htm"></textarea>
<p id="batch-progress" role="status">支持 7k7k、4399 和 17yy 的单游戏页。</p>
<ol id="batch-results" aria-label="下载结果"></ol>
<div class="dialog-actions"><button class="ui-button" id="batch-close">关闭</button><button class="ui-button" id="batch-stop" disabled>停止</button><button class="ui-button ui-button--primary" id="batch-start">开始</button></div>
</dialog>
<dialog class="panel-dialog" id="confirm"><h2>保留当前修改？</h2><p>切换游戏前，请选择保存或放弃当前修改。</p><div class="dialog-actions"><button class="ui-button" data-answer="cancel">取消</button><button class="ui-button" data-answer="discard">放弃修改</button><button class="ui-button ui-button--primary" data-answer="save">保存并继续</button></div></dialog>`;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const form = $<HTMLFormElement>('editor');
const field = (key: string) => form.elements.namedItem(key) as HTMLInputElement;
let games: Game[] = [], current: Game | undefined, dirty = false, busy = false, mediaGeneration = 0;
const pendingRemovals = new Set<string>();
type StatusKind = 'idle' | 'success' | 'progress' | 'warning' | 'error';
let statusTimer: ReturnType<typeof setTimeout> | undefined;
function status(text: string, error = false) {
  clearTimeout(statusTimer);
  const idle = text === '就绪' || text === '已就绪';
  const kind: StatusKind = idle ? 'idle' : error ? 'error' : text.includes('尚未保存') || text.includes('未提供') || text.includes('失败') || text.includes('取消') ? 'warning' : /正在|选择|读取/.test(text) ? 'progress' : 'success';
  $('status').textContent = idle ? '已就绪' : text;
  $('status').dataset.state = kind;
  $('status').title = idle ? '已就绪' : text;
  scheduleIdle();
}

function scheduleIdle() {
  clearTimeout(statusTimer);
  if(['idle','progress'].includes($('status').dataset.state || 'idle')) return;
  statusTimer=setTimeout(()=>{if(busy)scheduleIdle();else status('已就绪');},5000);
}
document.addEventListener('pointerdown',scheduleIdle);
document.addEventListener('input',scheduleIdle);

function setBusy(value: boolean) {
  busy=value; document.body.classList.toggle('busy', value);
  document.querySelectorAll<HTMLButtonElement>('button').forEach(b => b.disabled = !b.closest('#confirm, #batch') && (value || (['save','export','logo','screenshot'].includes(b.id) && !current)));
  form.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('input[name],textarea').forEach(e=>e.disabled=value);
  $('games').setAttribute('aria-busy', String(value));
}
async function run(fn: () => Promise<void>) {
  if(busy) return;
  setBusy(true);
  try { await fn(); } catch(e) { status(e instanceof Error ? e.message : String(e), true); }
  finally { setBusy(false); }
}
function renderList() {
  const query=$<HTMLInputElement>('search').value.trim().toLowerCase();
  const filtered=games.filter(g=>(g.title+' '+g.id).toLowerCase().includes(query));
  $('count').textContent=String(games.length);
  const nav=$('games');
  const rows=new Map(Array.from(nav.querySelectorAll<HTMLButtonElement>('.game-row')).map(row=>[row.dataset.id!,row]));
  nav.querySelector('.list-empty')?.remove();
  for(const [index,g] of filtered.entries()) {
    const row=rows.get(g.id) || document.createElement('button');
    row.className='game-row';row.dataset.id=g.id;
    row.setAttribute('aria-current',String(g.id===current?.id));
    row.title=g.title;
    const markup=`<span class="game-logo">${g.logoDataUrl ? `<img src="${g.logoDataUrl}" alt="" draggable="false">` : `<span>${escape(g.title.trim().slice(0,1))}</span>`}</span><span class="game-label"><strong>${escape(g.title)}</strong><small>${escape(g.localVersion || '1.0.0')}</small></span>`;
    if(row.innerHTML!==markup)row.innerHTML=markup;
    if(nav.children[index]!==row)nav.insertBefore(row,nav.children[index] || null);
    rows.delete(g.id);
  }
  rows.forEach(row=>row.remove());
  if(!filtered.length)nav.innerHTML='<p class="list-empty">没有匹配的游戏</p>';
}
async function refresh() { games=await request<Game[]>('list'); renderList(); }
async function load(game: Game) {
  current=game; dirty=false; pendingRemovals.clear(); $('empty').hidden=true; form.hidden=false;
  $('identity').textContent=game.id;
  for(const key of ['title','localVersion','description','notes']) field(key).value=String(game[key as keyof Game] || '');
  field('tags').value=(game.tags || []).join(', ');
  renderList(); await renderMedia();
}
async function renderMedia() {
  if(!current) return;
  const generation=++mediaGeneration, game=current;
  $('media').innerHTML='<span class="media-loading">读取素材…</span>';
  const assets=await request<Record<string,string>>('media',{id:game.id});
  if(generation!==mediaGeneration)return;
  const names=game.screenshots.filter(name=>!pendingRemovals.has(name));
  $('media').innerHTML=names.map(name=>`<figure><img src="${assets[name] || ''}" alt="游戏截图"><button type="button" class="delete-action media-remove" data-remove="${escape(name)}" aria-label="删除截图 ${escape(name)}" title="删除截图">${icon('close')}</button></figure>`).join('') || '<p class="media-empty">尚未添加截图</p>';
}
async function save() {
  if(!current)return;
  if(!form.reportValidity()) throw new Error('请补全有效的游戏资料');
  current=await request<Game>('save',{id:current.id,removeScreenshots:[...pendingRemovals],metadata:{title:field('title').value.trim(),localVersion:field('localVersion').value.trim(),description:field('description').value,notes:field('notes').value,tags:field('tags').value.split(/[,，]/).map(t=>t.trim()).filter(Boolean)}});
  pendingRemovals.clear(); dirty=false; await refresh(); status('资料已保存');
}
async function leave(): Promise<boolean> {
  if(!dirty)return true;
  // 对话框使用组件库的完整弹窗和按钮规格。
  const dialog=$<HTMLDialogElement>('confirm');
  const answer=await new Promise<string>(resolve=>{
    const click=(event: Event)=>{const button=(event.target as HTMLElement).closest<HTMLElement>('[data-answer]');if(button){dialog.close();finish(button.dataset.answer!);}};
    const cancel=(event: Event)=>{event.preventDefault();dialog.close();finish('cancel');};
    const finish=(value:string)=>{dialog.removeEventListener('click',click);dialog.removeEventListener('cancel',cancel);resolve(value);};
    dialog.addEventListener('click',click); dialog.addEventListener('cancel',cancel);dialog.showModal();
  });
  if(answer==='save'){await save();return true;} return answer==='discard';
}
async function importGame(directory=false) {
  if(!await leave())return;
  status('选择游戏包…');const game=await request<Game|null>('import',{directory});
  if(game){await refresh();await load(game);status('游戏包已入库');}else status('已取消导入');
}
$('import').onclick=()=>void run(()=>importGame());
$('empty-import').onclick=()=>void run(()=>importGame());
$('import-folder').onclick=()=>void run(async()=>{await request<string>('storage');status('已打开存储文件夹');});
$('download').onclick=()=>void run(async()=>{
  const url=$<HTMLInputElement>('url').value.trim();
  if(!url)throw new Error('请填写游戏页面地址');
  if(!await leave())return;
  status('正在下载游戏与网站素材…');
  const result=await request<{game:Game;warnings:string[]}>('download',{url});
  await refresh();await load(result.game);status(result.warnings.length ? result.warnings.join('；') : '游戏与素材已入库');
});
$('save').onclick=()=>void run(save);
$('export').onclick=()=>void run(async()=>{
  if(pendingRemovals.size) throw new Error('请先保存截图修改');
  await save();
  const id = current!.id;
  status('选择发行包保存位置…');
  const path = await request<string | null>('export', { id });
  status(path ? `已导出 ${id}，可上传至 FlashBox 文件仓库：${path}` : '已取消导出');
});
for(const [id,role] of [['logo','logo'],['screenshot','screenshot']]) $(id).onclick=()=>void run(async()=>{
  const game=await request<Game|null>('image',{id:current!.id,role});
  if(game){current=game;await refresh();await renderMedia();status('素材已更新');}else status('已取消选择');
});
$('media').onclick = event => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>('[data-remove]');
  if (!button || busy || !current) return;
  pendingRemovals.add(button.dataset.remove!);
  dirty = true;
  button.closest('figure')?.remove();
  if (!$('media').querySelector('figure')) {
    $('media').innerHTML = '<p class="media-empty">尚未添加截图</p>';
  }
  status('截图已移除，尚未保存');
};
$('games').onclick=event=>{const button=(event.target as HTMLElement).closest<HTMLElement>('[data-id]');if(button && button.dataset.id!==current?.id)void run(async()=>{if(await leave()){const game=games.find(g=>g.id===button.dataset.id);if(game){await load(game);status('就绪');}}});};
$('search').oninput=renderList;
form.oninput=()=>{dirty=true;status('资料已修改，尚未保存');};
form.onsubmit=event=>{event.preventDefault();void run(save);};
window.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key==='s'){event.preventDefault();void run(save);}});
window.addEventListener('beforeunload',event=>{if(dirty||busy){event.preventDefault();}});
void run(async()=>{await refresh();status('就绪');});

// 桌面工具禁用浏览器右键菜单；输入与文本选择仍由表单控件处理。
document.addEventListener('contextmenu', event => event.preventDefault());

// 批量任务逐条调用下载内核，停止时保留已完成结果。
const batchDialog = $<HTMLDialogElement>('batch');
const batchLinks = $<HTMLTextAreaElement>('batch-links');
let batchRunning = false;
let batchStop = false;
$('batch-open').onclick = () => batchDialog.showModal();
$('batch-close').onclick = () => batchDialog.close();
batchDialog.addEventListener('cancel', event => {
  if (batchRunning) event.preventDefault();
});
$('batch-stop').onclick = () => {
  batchStop = true;
  $<HTMLButtonElement>('batch-stop').disabled = true;
  $('batch-progress').textContent = '正在停止，当前游戏处理完成后退出。';
};
$('batch-start').onclick = () => void run(async () => {
  const links = [...new Set(batchLinks.value.split(/\s+/).filter(Boolean))];
  const progress = $('batch-progress');
  if (!links.length || links.length > 100) {
    progress.textContent = '请输入 1–100 个游戏链接。';
    return;
  }
  batchStop = false;
  batchRunning = true;
  batchLinks.disabled = true;
  const start = $<HTMLButtonElement>('batch-start');
  const stop = $<HTMLButtonElement>('batch-stop');
  const close = $<HTMLButtonElement>('batch-close');
  start.disabled = close.disabled = true;
  stop.disabled = false;
  $('batch-results').replaceChildren();
  let completed = 0;
  let succeeded = 0;
  try {
    for (const link of links) {
      if (batchStop) break;
      progress.textContent = `正在处理 ${completed + 1} / ${links.length}`;
      const row = document.createElement('li');
      try {
        const result = await request<{game: Game; warnings: string[]}>('download', {url: link});
        succeeded++;
        row.textContent = result.game.title + (result.warnings.length ? ' · ' + result.warnings.join('；') : ' · 已入库');
        row.dataset.state = result.warnings.length ? 'warning' : 'success';
      } catch (error) {
        row.dataset.state = 'error';
        row.textContent = `${link} · ${error instanceof Error ? error.message : String(error)}`;
      }
      completed++;
      $('batch-results').append(row);
    }
    progress.textContent = `${batchStop ? '已停止' : '已完成'} · 成功 ${succeeded} · 失败 ${completed - succeeded} · 未处理 ${links.length - completed}`;
    await refresh();
  } finally {
    batchRunning = false;
    batchLinks.disabled = start.disabled = close.disabled = false;
    stop.disabled = true;
  }
});


