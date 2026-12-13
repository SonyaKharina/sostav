#!/usr/bin/env python3
"""Static generator. Preview includes drafts; release only approved, due articles."""
import argparse, datetime as dt, hashlib, html, json, re, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
T=json.loads((ROOT/'content/taxonomy.json').read_text(encoding='utf-8')); R={x['id']:x for x in T['rubrics']}; M={x['id']:x for x in T['materials']}
E=lambda x:html.escape(str(x),quote=True)
NOW=dt.datetime.now(dt.timezone.utc)

def digest(a):
 return hashlib.sha256(json.dumps({k:v for k,v in a.items() if k not in ('approval','status','published_at')},sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def date(s):
 if not s:return None
 d=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('Дата должна содержать часовой пояс')
 return d

def images(a):
 return [a['cover']]+[b for b in a['blocks'] if b['type']=='image']+[im for b in a['blocks'] if b['type'] in ('image_pair','gallery') for im in b['images']]

def read_articles():
 data=[json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT/'content/articles').glob('*.json'))]; ids=set(); slugs=set()
 for a in data:
  if a['id'] in ids or a['slug'] in slugs:raise ValueError('Duplicate ID/slug: '+a['id'])
  ids.add(a['id']);slugs.add(a['slug'])
  if not re.fullmatch(r'[a-z0-9-]+',a['slug']):raise ValueError('Invalid slug')
  if a['rubric'] not in R or not a['materials'] or any(m not in M for m in a['materials']):raise ValueError('Invalid taxonomy: '+a['id'])
  if a['status'] not in ('draft','in_review','approved','rejected','blocked'):raise ValueError('Invalid status')
  for k in ('title','lead','author','id','cover','blocks','tags','sources'):
   if not a.get(k) and k!='sources':raise ValueError(f'{a["id"]}: missing {k}')
  for b in images(a):
   if not re.fullmatch(r'[a-z0-9-]+\.webp',b['image']) or not (ROOT/'assets/images'/b['image']).is_file():raise ValueError('Missing/invalid image '+b['image'])
 return sorted(data,key=lambda a:(a.get('order',999),a['id']))

def editorial_errors(a):
 errors=[]; sources=a.get('sources',[]); ids={s.get('id') for s in sources}
 if len(ids)<3 or None in ids or len(ids)!=len(sources):errors.append('Нужны ≥3 разных источника с ID')
 if not any(s.get('kind') in ('primary','authoritative') for s in sources):errors.append('Нужен первичный/профильный источник')
 for s in sources:
  if not all(s.get(k) for k in ('id','title','url','accessed_at','kind','verified')) or not re.match(r'^https?://',s.get('url','')):errors.append('Источник не проверен или неполон')
 for b in a['blocks']:
  if b['type'] in ('text','fact','quote','comparison') and (not b.get('source_ids') or not set(b['source_ids'])<=ids):errors.append('Абзац без подтверждённых source_ids')
  if b['type'] not in ('heading','text','image','takeaway','comparison','quote','fact','image_pair','gallery'):errors.append('Неизвестный тип блока')
 if not any(b['type']=='takeaway' for b in a['blocks']):errors.append('Нет вывода')
 if not any(b['type']=='heading' for b in a['blocks']):errors.append('Нет подзаголовков')
 for b in images(a):
  if not b.get('alt') or b.get('origin') not in ('generated','own','licensed'):errors.append('Нет происхождения/alt изображения')
  if b.get('origin')=='generated' and not b.get('purpose'):errors.append('Не указано назначение генерации')
  if b.get('origin')=='licensed' and not all(b.get(k) for k in ('source','author','license')):errors.append('Нет сведений о правах')
 return list(dict.fromkeys(errors))

def minutes(a):return max(1,round(sum(len(b.get('text','').split()) for b in a['blocks'])/180+.49))
def photo(img,p,cls='',alt='',lazy=True):return f'<img class="{cls}" src="{p}assets/images/{E(img)}" alt="{E(alt)}" {"loading=\"lazy\"" if lazy else "fetchpriority=\"high\""} decoding="async">'
def label(a,p):return f'<a class="eyebrow rubric" href="{p}rubrics/{a["rubric"]}.html">{E(R[a["rubric"]]["name"])}</a>'
def article_link(a,p):return p+'articles/'+a['slug']+'.html'
def card(a,p,num=None):
 href=article_link(a,p); m=' / '.join(M[x]['name'] for x in a['materials']); search=' '.join([a['title'],a['lead'],R[a['rubric']]['name'],m,*a['tags'],*(b.get('text','') for b in a['blocks'])]);
 return f'''<article class="article-card" data-card data-rubric="{a['rubric']}" data-materials="{' '.join(a['materials'])}" data-search="{E(search)}"><a class="card-image" href="{href}" aria-label="{E(a['title'])}">{photo(a['cover']['image'],p,alt=a['cover']['alt'])}<span class="image-index">{a['order']:02d}</span></a><div class="card-meta">{label(a,p)}<span>{minutes(a)} мин</span></div><h3><a href="{href}">{E(a['title'])}</a></h3><p>{E(a['lead'])}</p></article>'''
def material_card(m,p,data):
 count=sum(m['id'] in a['materials'] for a in data); return f'''<a class="material-card" href="{p}materials/{m['id']}.html">{photo(m['image'],p,alt=m['name']+' — концептуальная иллюстрация')}<div><h3>{E(m['name'])}</h3><span>{count:02d} / ↗</span></div></a>'''
# Analytics is intentionally disabled in preview builds and until consent.
METRICA_UI = r'''<style>
.analytics-panel[hidden]{display:none!important}
.analytics-panel{position:fixed;bottom:20px;right:20px;z-index:1000;width:min(420px,calc(100% - 40px));box-sizing:border-box;background:#F1EEE7;color:#1D1D1B;border:1px solid #1D1D1B;padding:20px;font:inherit;box-shadow:0 4px 20px #0002}
.analytics-panel p{font-size:14px;line-height:1.55;margin:0 0 12px}.analytics-panel strong{display:block;margin-bottom:8px}.analytics-buttons{display:flex;flex-wrap:wrap;gap:8px}.analytics-panel button{font:inherit;font-size:13px;padding:10px 14px;cursor:pointer;border:1px solid #1D1D1B;background:transparent;color:#1D1D1B}.analytics-panel button[data-choice="yes"]{background:#3154FF;color:#fff;border-color:#3154FF}.analytics-settings{font:inherit;text-align:left;background:none;color:inherit;border:0;padding:0;cursor:pointer;text-decoration:underline;text-underline-offset:3px}
</style>
<div class="analytics-panel" id="analytics-panel" role="region" aria-label="Настройки аналитики" hidden>
<strong>Аналитика сайта.</strong><p>С вашего согласия мы используем Яндекс Метрику и файлы cookie для оценки посещаемости и чтения статей. Вы можете отказаться или изменить выбор внизу страницы.</p>
<p><a href="__PREFIX__policy.html#analytics">Подробнее об аналитике</a></p>
<div class="analytics-buttons"><button type="button" data-choice="yes">Разрешить аналитику</button><button type="button" data-choice="no">Отказаться</button></div></div>
<script>
(function(){
  const key = 'sostav.analytics.115056976.v1';
  const panel = document.getElementById('analytics-panel');
  const settings = document.getElementById('analytics-settings');
  let loaded = false;
  function readChoice(){try{return localStorage.getItem(key);}catch(e){return null;}}
  function saveChoice(value){try{localStorage.setItem(key,value);return true;}catch(e){return false;}}
  function loadMetrica(){
    if(loaded || location.protocol !== 'https:' && location.protocol !== 'http:') return;
    loaded = true;
    (function(m,e,t,r,i,k,a){
        m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
        m[i].l=1*new Date();
        for (var j = 0; j < document.scripts.length; j++) {if (document.scripts[j].src === r) { return; }}
        k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
    })(window, document,'script','https://mc.yandex.ru/metrika/tag.js?id=115056976', 'ym');
    ym(115056976, 'init', {ssr:true, clickmap:true, referrer: document.referrer, url: location.href, accurateTrackBounce:true, trackLinks:true, webvisor:false});
  }
  const choice=readChoice();
  if(choice==='yes') loadMetrica();
  else if(choice!=='no') panel.hidden=false;
  settings.addEventListener('click',function(){panel.hidden=false;panel.querySelector('button').focus();});
  panel.querySelectorAll('button[data-choice]').forEach(function(button){
    button.addEventListener('click',function(){
      const value=button.dataset.choice;
      const saved=saveChoice(value);
      panel.hidden=true;
      if(value==='yes'){loadMetrica();}
      else if(loaded){if(window.ym) window.ym(115056976,'destruct'); if(saved) location.reload();}
    });
  });
})();
</script>'''

def page(title,body,p,mode,active='',description=''):
 analytics=METRICA_UI.replace("__PREFIX__",p) if mode=="release" else ""
 analytics_settings='<button type="button" class="analytics-settings" id="analytics-settings">Настройки аналитики</button>' if mode=="release" else ""
 preview='<div class="preview-notice">Редакционный прототип · тексты на проверке, не опубликованы</div>' if mode=='preview' else ''
 nav=''.join(f'<a {"aria-current=\"page\"" if active==k else ""} href="{p}{u}">{t}</a>' for k,u,t in [('journal','journal.html','Журнал'),('library','library.html','Библиотека'),('about','about.html','О проекте')]); rub=''.join(f'<a href="{p}rubrics/{r["id"]}.html" {"aria-current=\"page\"" if active==r['id'] else ""}>{r["name"]}</a>' for r in R.values());
 return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{E(description or 'состав. — визуальное медиа о материалах и вещах.')}" ><title>{E(title)} | состав.</title><link rel="icon" href="{p}assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="{p}assets/css/style.css"><script defer src="{p}assets/js/site.js"></script></head><body>{preview}<a class="skip" href="#main">К содержанию</a><header class="header"><div class="topline"><span>Независимый журнал о материалах</span><span>Из чего сделаны вещи.</span></div><div class="masthead"><a class="brand" href="{p}index.html" aria-label="состав. — главная">состав<span>.</span></a><nav class="main-nav" id="main-nav" aria-label="Основное меню">{nav}</nav><div class="nav-actions"><a class="search-link" href="{p}journal.html?search=1" aria-label="Поиск"><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg></a><button type="button" class="menu-toggle" aria-expanded="false" aria-controls="main-nav" aria-label="Открыть меню">☰</button></div></div><nav class="rubric-nav" aria-label="Рубрики">{rub}</nav></header><main id="main">{body}</main><footer class="footer"><div><a class="brand" href="{p}index.html">состав<span>.</span></a><p>Понимать вещи через то, из чего они сделаны.</p></div><nav aria-label="Нижнее меню"><a href="{p}journal.html">Журнал</a><a href="{p}library.html">Библиотека</a><a href="{p}about.html">О проекте</a><a href="{p}policy.html">Редакционная политика</a>{analytics_settings}</nav><div class="footer-end"><span>© состав. · учебный медиапроект</span><span>Материал имеет значение.</span></div></footer>{analytics}</body></html>'''
def heading(k,t,lead):return f'<section class="page-intro wrap"><div class="eyebrow">{E(k)}</div><h1>{E(t)}</h1><p>{E(lead)}</p></section>'
def empty():return '<div class="empty">Публикации по этой теме появятся в следующих выпусках.</div>'
def render_blocks(a,p,mode):
 out=[]; source_index={s['id']:i+1 for i,s in enumerate(a['sources'])}
 for b in a['blocks']:
  typ=b['type']; txt=E(b.get('text',''))
  if typ=='heading':out.append(f'<h2>{txt}</h2>')
  elif typ=='text':
   refs=''.join(f'<a class="source-ref" href="#source-{source_index[s]}">[{source_index[s]}]</a>' for s in b.get('source_ids',[]) if s in source_index)
   out.append(f'<p>{txt} {refs}</p>')
  elif typ=='image':out.append(f'<figure class="inline-figure">{photo(b["image"],p,alt=b["alt"])}<figcaption>{E(b.get("caption",""))}'+(' · ИИ-иллюстрация' if b.get('origin')=='generated' else '')+'</figcaption></figure>')
  elif typ=='takeaway':out.append(f'<aside class="takeaway"><div class="eyebrow">главное.</div><p>{txt}</p></aside>')
  elif typ in ('fact','quote'):out.append(f'<blockquote>{txt}</blockquote>')
  elif typ=='comparison':
   out.append('<div class="table-scroll"><table><thead><tr>'+''.join(f'<th>{E(x)}</th>' for x in b['headers'])+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{E(x)}</td>' for x in row)+'</tr>' for row in b['rows'])+'</tbody></table></div>')
  elif typ in ('image_pair','gallery'):
   out.append('<div class="inline-gallery">'+''.join(f'<figure>{photo(x["image"],p,alt=x["alt"])}<figcaption>{E(x.get("caption",""))}{" · ИИ-иллюстрация" if x.get("origin")=="generated" else ""}</figcaption></figure>' for x in b['images'])+'</div>')
 return ''.join(out)
def build(mode,out):
 all_data=read_articles(); data=[]
 for a in all_data:
  if mode=='preview':data.append(a);continue
  if a['status']!='approved':continue
  errs=editorial_errors(a)
  if not a.get('approval') or a['approval'].get('hash')!=digest(a) or not a['approval'].get('editor'):errs.append('Нет одобрения текущей версии')
  if errs:raise ValueError(a['id']+': '+'; '.join(errs))
  if not date(a.get('scheduled_at')) or date(a['scheduled_at'])<=NOW:data.append(a)
 if mode=='release':
  data.sort(key=lambda a: (date(a.get('published_at') or a.get('scheduled_at')) or dt.datetime.min.replace(tzinfo=dt.timezone.utc),-a.get('order',0)),reverse=True)
 if out.resolve() not in ((ROOT/'preview').resolve(),(ROOT/'dist').resolve()):raise ValueError('Output must be preview/ or dist/')
 if out.exists():shutil.rmtree(out)
 out.mkdir(parents=True);shutil.copytree(ROOT/'assets',out/'assets'); (out/'.nojekyll').touch()
 if mode=='release':
  css=out/'assets/css/style.css';css.write_text(re.sub(r'\.(?:preview-notice|draft-warning)\{[^}]*\}', '', css.read_text(encoding='utf-8')), encoding='utf-8')
 def write(path,title,body,p='',active='',description=''):
  f=out/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(page(title,body,p,mode,active,description),encoding='utf-8')
 featured=next((a for a in data if a.get('featured')),data[0] if data else None)
 newest=[a for a in data if a!=featured][:3]
 hero=f'''<section class="hero"><div class="hero-copy"><span class="eyebrow">Материальная грамотность / 01</span><h1>Материал<br>имеет<br><i>значение.</i></h1><p>О качестве, свойствах, стоимости и жизни вещей через материалы, из которых они сделаны.</p><a class="hero-link" href="journal.html">Исследовать журнал <span>↗</span></a></div><div class="hero-image">{photo('hero.webp','',alt='Редакционная композиция из дерева, ткани, камня и металла',lazy=False)}<span class="hero-caption">Форма. Фактура. Состав. · ИИ-иллюстрация</span></div></section>'''
 feature=f'''<section class="wrap section"><div class="section-head"><div><div class="eyebrow">01 / исследование</div><h2>Выбор редакции.</h2></div><a class="arrow-link" href="journal.html">Весь журнал ↗</a></div><div class="feature"><a href="{article_link(featured,'')}">{photo(featured['cover']['image'],'',alt=featured['cover']['alt'])}</a><div class="feature-copy">{label(featured,'')}<h3><a href="{article_link(featured,'')}">{E(featured['title'])}</a></h3><p>{E(featured['lead'])}</p><a class="arrow-link" href="{article_link(featured,'')}">Читать исследование ↗</a></div></div></section>''' if featured else '<section class="wrap section">'+empty()+'</section>'
 news=f'''<section class="wrap section"><div class="section-head"><div><div class="eyebrow">02 / журнал</div><h2>Новое в журнале.</h2></div><a class="arrow-link" href="journal.html">Все материалы ↗</a></div><div class="article-grid">{''.join(card(a,'') for a in newest)}</div></section>''' if newest else ''
 lib=f'''<section class="library-band"><div class="wrap section"><div class="section-head"><div><div class="eyebrow">03 / библиотека</div><h2>Изучить материал.</h2></div><a class="arrow-link" href="library.html">Вся библиотека ↗</a></div><div class="material-grid">{''.join(material_card(m,'',data) for m in M.values())}</div></div></section>'''
 collection=[a for a in data if a['rubric'] in ('formula','para')][:3]
 selection=f'''<section class="wrap section"><div class="section-head"><div><div class="eyebrow">04 / подборка</div><h2>Всё дело в составе.</h2></div><a class="arrow-link" href="rubrics/formula.html">Рубрика формула. ↗</a></div><div class="article-grid">{''.join(card(a,'') for a in collection)}</div></section>''' if collection else ''
 manifest='<section class="wrap section"><div class="manifest"><span class="eyebrow">05 / о медиа</span><h2>Понимать вещь через то, из чего она сделана.</h2><a class="arrow-link" href="about.html">О проекте ↗</a></div></section>'
 write('index.html','Материал имеет значение',hero+feature+news+lib+selection+manifest)
 filters=f'''<div class="filters"><label>Поиск<input id="search" type="search" placeholder="Кашемир, кожа, уход…"></label><label>Рубрика<select id="rubric"><option value="">Все рубрики</option>{''.join(f'<option value="{r["id"]}">{r["name"]}</option>' for r in R.values())}</select></label><label>Материал<select id="material"><option value="">Все материалы</option>{''.join(f'<option value="{m["id"]}">{m["name"]}</option>' for m in M.values())}</select></label><button id="reset" type="button">Сбросить ↺</button></div>'''
 write('journal.html','Журнал',heading('01 / журнал','Журнал.','Исследования материалов, их свойств и жизни вещей.')+f'<section class="wrap section compact">{filters}<p id="result-count" role="status">Материалов: {len(data)}</p><div class="article-grid" id="results">'+''.join(card(a,'') for a in data)+'</div><div id="no-results" class="empty" hidden>По вашему запросу ничего не найдено.</div>'+('' if data else empty())+'</section>',active='journal')
 write('library.html','Библиотека',heading('02 / библиотека','Библиотека.','Выберите материал, чтобы изучить связанные с ним исследования.')+'<section class="wrap section compact"><div class="material-grid">'+''.join(material_card(m,'',data) for m in M.values())+'</div></section>',active='library')
 for r in R.values():
  d=[a for a in data if a['rubric']==r['id']];write('rubrics/'+r['id']+'.html',r['name'],heading('журнал / рубрика',r['name'],r['description'])+'<section class="wrap section compact"><div class="article-grid">'+''.join(card(a,'../') for a in d)+'</div>'+('' if d else empty())+'</section>','../',r['id'])
 for m in M.values():
  d=[a for a in data if m['id'] in a['materials']];write('materials/'+m['id']+'.html',m['name'],heading('библиотека / материал',m['name'],m['description'])+'<section class="wrap section compact"><div class="article-grid">'+''.join(card(a,'../') for a in d)+'</div>'+('' if d else empty())+'</section>','../','library')
 for a in data:
  p='../'; related=sorted([x for x in data if x!=a],key=lambda x:-(3*len(set(a['tags'])&set(x['tags']))+2*len(set(a['materials'])&set(x['materials']))+(a['rubric']==x['rubric'])))[:3]
  if a['sources']:
   sourcehtml='<ol>'+''.join(f'<li id="source-{i}"><a href="{E(s["url"])}" rel="noopener noreferrer" target="_blank">{E(s["title"])}</a><small>Дата обращения: {E(s.get("accessed_at",""))}</small></li>' for i,s in enumerate(a['sources'],1))+'</ol>'
  else:sourcehtml='<p class="draft-warning">Фактическая база ещё не утверждена. Ниже — направления поиска, а не использованные и проверенные источники.</p><ul>'+''.join(f'<li>{E(s)}</li>' for s in a.get('research_candidates',[]))+'</ul>'
  date_label=E(date(a['published_at']).strftime('%d.%m.%Y')) if a.get('published_at') else ('Черновик' if mode=='preview' and a['status']!='approved' else 'Стартовый выпуск' if not a.get('scheduled_at') else 'Редакционный выпуск')
  topic_meta=''.join(f'<meta itemprop="about" content="{E(t)}">' for t in a['tags'])
  published_meta=f'<meta itemprop="datePublished" content="{E(a["published_at"])}">' if a.get('published_at') else ''
  breadcrumb=f'<div class="breadcrumbs" itemscope itemtype="https://schema.org/BreadcrumbList"><span itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" href="{p}journal.html"><span itemprop="name">Журнал</span></a><meta itemprop="position" content="1"></span> / <span itemprop="itemListElement" itemscope itemtype="https://schema.org/ListItem"><a itemprop="item" class="eyebrow rubric" href="{p}rubrics/{a["rubric"]}.html"><span itemprop="name">{E(R[a["rubric"]]["name"])}</span></a><meta itemprop="position" content="2"></span></div>'
  body=f'''<article itemscope itemtype="https://schema.org/Article"><meta itemprop="identifier" content="{E(a['id'])}">{topic_meta}{published_meta}<header class="story-head wrap">{breadcrumb}<h1 itemprop="headline">{E(a['title'])}</h1><p class="lead" itemprop="description">{E(a['lead'])}</p><div class="story-meta"><span itemprop="author">{E(a['author'])}</span><span>{minutes(a)} мин чтения</span><span>{date_label}</span></div></header><figure class="story-cover wrap">{photo(a['cover']['image'],p,alt=a['cover']['alt'],lazy=False)}<figcaption>{'Концептуальная ИИ-иллюстрация' if a['cover']['origin']=='generated' else E(a['cover'].get('caption',''))}</figcaption></figure><div class="reading"><div itemprop="articleBody">{render_blocks(a,p,mode)}</div><section class="sources"><h2>Источники.</h2>{sourcehtml}</section><div class="tags">{''.join(f'<a href="{p}journal.html?q={E(__import__("urllib.parse",fromlist=["quote"]).quote(t))}">{E(t)}</a>' for t in a['tags'])}</div></div></article>'''
  if related:body+='<section class="wrap section"><div class="section-head"><h2>Читайте также.</h2></div><div class="article-grid">'+''.join(card(x,p) for x in related)+'</div></section>'
  write('articles/'+a['slug']+'.html',a['title'],body,p,a['rubric'],a['lead'])
 about=heading('03 / о проекте','Материал имеет значение.','состав. — визуальное медиа о вещах через материалы, из которых они сделаны.')+f'<section class="wrap about-image">{photo("about.webp","",alt="Композиция материалов")}</section><section class="reading"><h2>Понимать вещи.</h2><p>Мы исследуем качество, стоимость, функциональность, старение и уход. Помогаем выбирать вещи с учётом их свойств и сценариев использования.</p><h2>Три принципа.</h2><p><strong>Material-first.</strong> Материал в центре исследования.</p><p><strong>Consumer-first.</strong> Профессиональное знание переводится в практические решения.</p><p><strong>Editorial-first.</strong> Точная информация сочетается с выразительной визуальной подачей.</p><a class="arrow-link" href="policy.html">Редакционная политика ↗</a></section>'
 write('about.html','О проекте',about,active='about')
 policy=heading('редакция / правила','Редакционная политика.','Источник вопроса и источник ответа — не одно и то же.')+'''<section class="reading"><h2>Достоверность.</h2><p>Ключевые факты должны подтверждаться проверяемыми источниками. Комментарии и отзывы помогают выявлять вопросы аудитории, но не заменяют профессиональную проверку.</p><h2>Работа с ИИ.</h2><p>ИИ помогает искать, структурировать и готовить черновики. Решение о достоверности и публикации принимает редактор.</p><h2>Изображения.</h2><p>Генеративные иллюстрации не считаются документальными доказательствами. Происхождение визуалов указывается, а права использования сторонних материалов проверяются.</p><h2>Исправления.</h2><p>Существенные фактические ошибки исправляются после повторной проверки с отметкой об изменениях.</p><h2>Редакционный выпуск.</h2><p>Сайт открывается стартовой подборкой из десяти материалов. Плановое время следующих выпусков — пятница, 12:00 по Москве. Материал без одобрения переносится.</p><h2 id="analytics">Аналитика и файлы cookie.</h2><p>С вашего разрешения сайт использует Яндекс Метрику для анализа посещаемости, переходов и взаимодействия с публикациями. Сервис может получать технические сведения о браузере и устройстве, IP-адрес, адрес посещённой страницы и сведения о действиях на сайте и использовать файлы cookie. Вебвизор и электронная коммерция не подключены. Выбор сохраняется в браузере; изменить его можно через «Настройки аналитики» внизу любой страницы. При отказе счётчик не загружается на следующих страницах. Подробнее — <a href="https://yandex.ru/legal/confidential/" rel="noopener noreferrer" target="_blank">Политика конфиденциальности Яндекса</a>.</p></section>'''
 write('policy.html','Редакционная политика',policy)
 write('404.html','Страница не найдена',heading('404','Страница не найдена.','Вернитесь в журнал, чтобы продолжить исследование.')+'<section class="wrap section"><a class="arrow-link" href="index.html">На главную ↗</a></section>')
 print(f'{mode}: {len(data)} articles → {out}')

if __name__=='__main__':
 ap=argparse.ArgumentParser();g=ap.add_mutually_exclusive_group(required=True);g.add_argument('--preview',action='store_true');g.add_argument('--release',action='store_true');ap.add_argument('--out',type=Path);args=ap.parse_args();mode='preview' if args.preview else 'release';build(mode,args.out or ROOT/('preview' if args.preview else 'dist'))
