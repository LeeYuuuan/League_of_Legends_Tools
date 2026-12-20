const $ = id => document.getElementById(id);
let state, selected, editing, busy = false;
const playerName = p => p.name || 'Player ' + p.local_id;
const accountName = a => a.name || 'Account ' + a.id;
const riotId = a => accountName(a) + (a.tag ? '#' + a.tag : '');
const linked = p => state.accounts.filter(a => a.players.includes(p.local_id));

function el(tag, cls, text) {
  const node = document.createElement(tag);
  node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}
function button(text, action, cls = '') {
  const b = el('button', cls, text);
  b.type = 'button';
  b.onclick = action;
  return b;
}
function avatar(text, hero = false, icon = null) {
  const box = el('span', hero ? 'avatar hero' : 'avatar', Array.from(text)[0].toUpperCase());
  if (Number.isInteger(icon) && icon >= 0) {
    const image = el('img');
    image.alt = '';
    image.loading = 'lazy';
    image.onerror = () => image.remove();
    image.src = '/icons/' + icon + '.jpg';
    box.append(image);
  }
  return box;
}

function playerIcon(p) {
  return linked(p).find(a => Number.isInteger(a.icon))?.icon;
}
for (let i=0; i<88; i++) {
  const x = i<44 ? i*4 : 900-(i-44)*4;
  const y = (i<44 ? 86 : 98) + Math.min(x,900-x)*0.30;
  const scale = 0.5 + Math.abs(Math.sin(i*17))*0.95;
  const tree = document.createElementNS('http://www.w3.org/2000/svg','use');
  tree.setAttribute('href','#tree');
  tree.setAttribute('transform','translate('+x+' '+(y-30*scale)+') scale('+scale+')');
  $('forest').append(tree);
}

async function request(action, data) {
  if (busy) return;
  busy = true;
  $('sync').disabled = true;
  $('error').textContent = '';
  if (action === 'sync') $('status').textContent = 'Syncing…';
  try {
    const res = await fetch('/api/'+action, data ? {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
    } : {});
    const result = await res.json();
    if (!res.ok) throw Error(result.error || 'Unable to update roster.');
    state = result;
    selected = state.selected ?? selected ?? state.players[0]?.local_id;
    $('query').value = '';
    $('modal').close();
    $('status').textContent = state.current == null ? 'Local database' : 'Last sync · ' +
      riotId(state.accounts.find(a=>a.id===state.current));
    render();
  } catch (err) {
    const target = $('modal').open ? 'error' : 'status';
    $(target).textContent = err instanceof TypeError ? 'Local server unavailable' : err.message;
    if (action === 'sync') {
      state.current = null;
      render();
    }
  } finally {
    busy = false;
    $('sync').disabled = false;
  }
}

function render() {
  const q = $('query').value.trim().toLowerCase();
  const visible = state.players.filter(p=>playerName(p).toLowerCase().includes(q) ||
    linked(p).some(a=>riotId(a).toLowerCase().includes(q)));
  const p = visible.find(v=>v.local_id===selected) || visible[0];
  $('count').textContent = visible.length;
  $('players').replaceChildren();
  for (const item of visible) {
    const b = button('', ()=>{selected=item.local_id; render();}, 'person'+(item===p?' active':''));
    const info = el('span','',playerName(item));
    const n = item.account_ids.length;
    info.append(el('p','', n+' account'+(n===1?'':'s')));
    b.append(avatar(playerName(item),false,playerIcon(item)),info);
    $('players').append(b);
  }
  const card = $('profile');
  card.replaceChildren();
  $('details').hidden = !p;
  if (!p) {
    card.append(avatar('L',true), el('h1','',q?'No matching players':'Your roster'),
      el('p','',q?'Try another nickname or Riot ID.':'Sync your League account or add a player to begin.'),
      button('Add player',()=>edit(null)));
    return;
  }
  const line = el('div','identity'), info = el('div');
  info.append(el('h1','',playerName(p)),el('p','', 'Player '+String(p.local_id).padStart(3,'0')+
    '   ·   Gender: '+(p.gender||'—')+'   ·   Discord ID: '+(p.discord_id||'—')));
  line.append(info,button('Edit profile',()=>edit(p)));
  card.append(avatar(playerName(p),true,playerIcon(p)),line);
  $('manage').onclick = ()=>manage(p);
  $('accounts').replaceChildren();
  if (!p.account_ids.length) $('accounts').append(el('p','panel row','No accounts linked.'));
  for (const a of linked(p)) {
    const row = el('div','panel row'), body = el('div');
    const title = el('b','',accountName(a));
    title.append(el('span','tag',a.tag?' #'+a.tag:''));
    body.append(title,el('p','', 'Account '+a.id+'   ·   Level '+(a.level??'—')+
      '   ·   '+(a.xp==null?'XP unavailable':a.xp+'% XP')+(a.players.length>1?'   ·   Shared':'')));
    if (a.xp!=null) {
      const bar = el('progress');
      bar.max=100;
      bar.value=a.xp;
      bar.setAttribute('aria-label','Level progress');
      body.append(bar);
    }
    row.append(avatar(accountName(a),false,a.icon),body);
    if (a.id===state.current) row.append(el('span','badge','Synced'));
    $('accounts').append(row);
  }
}

function dialog(caption, profile) {
  $('caption').textContent=caption;
  $('fields').hidden=!profile;
  $('links').replaceChildren();
  $('error').textContent='';
  $('modal').showModal();
}
function edit(p) {
  editing=p?.local_id??null;
  for(const key of ['name','gender','discord_id']) $('form').elements[key].value=p?.[key]||'';
  dialog(p?'Edit profile':'Add player',true);
}
function manage(p) {
  dialog('Manage links',false);
  if (state.current == null) $('links').append(el('p','','Sync a League account first.'));
  for (const a of state.accounts) {
    const row=el('div','line'), has=a.players.includes(p.local_id);
    const data={player:p.local_id,account:a.id};
    row.append(el('b','',riotId(a)), el('p','','Linked to '+state.players
      .filter(v=>a.players.includes(v.local_id)).map(playerName).join(', ')));
    if (!has || a.players.length>1) {
      const action=has?'unlink':'link';
      row.append(button(has?'Unlink':'Link',()=>request(action,data)));
      row.append(button('Transfer here',()=>{
        if(confirm('Remove all other links for '+riotId(a)+' and assign it only to '+playerName(p)+'?'))
          request('transfer',data);
      }));
    }
    $('links').append(row);
  }
}
$('form').onsubmit=e=>{
  e.preventDefault();
  if (!$('fields').hidden) request('profile',{player:editing,...Object.fromEntries(new FormData(e.target))});
};
$('query').oninput=()=>{if(state) render();};
$('add').onclick=()=>edit(null);
$('close').onclick=()=>$('modal').close();
$('sync').onclick=()=>request('sync',{});
request('roster').then(()=>{if(state && state.current == null) request('sync',{});});


async function checkUpdates() {
  if (busy || !state || document.hidden || $('modal').open) return;
  const previous = state;
  try {
    const revision = await (await fetch('/api/revision')).json();
    if (revision === previous.revision) return;
    const next = await (await fetch('/api/roster')).json();
    if (busy || state !== previous || $('modal').open) return;
    state = next;
    render();
  } catch {
    $('status').textContent = 'Local server unavailable';
  }
}
setInterval(checkUpdates, 1500);
document.addEventListener('visibilitychange', checkUpdates);
