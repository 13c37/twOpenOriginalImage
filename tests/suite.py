"""Release checks for twOpenOriginalImage.

Runs the userscript on a simulated x.com page in headless Chromium and checks the viewer, downloads,
scrolling, settings and fonts. Photos are served locally with an artificial delay; one photo exists
only as PNG to exercise the format fallback.

    pip install -r tests/requirements.txt && python -m playwright install chromium
    python tests/suite.py                # tests ../twOpenOriginalImage.user.js
    python tests/suite.py path/to/other.user.js
    python tests/suite.py --part 2/4     # only every 4th section, starting with the 2nd (ci runs the parts side by side)
"""
import argparse, asyncio, base64, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

BASE = Path(__file__).resolve().parent
CACHE = BASE / '.cache'
ARGS = argparse.ArgumentParser()
ARGS.add_argument('script', nargs='?', default=BASE.parent / 'twOpenOriginalImage.user.js')
ARGS.add_argument('--part', default='1/1')
ARGS = ARGS.parse_args()
SCRIPT = Path(ARGS.script).resolve()
DELAY = 0.4                 # simulated download time per full-size photo
PNG_ONLY = {'111_5'}        # photo 5 of the 20-photo post exists only as png
R = []
SECTIONS = []

def section(run):
    """A group of checks with its own browser; sections don't depend on each other and may run in any order."""
    SECTIONS.append(run)
    return run

def check(name, ok, info=''):
    R.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + (('  [' + str(info) + ']') if info != '' else ''), flush=True)

async def make_images(img):
    """Draw the 20 test photos (jpg + png) with the browser's canvas: no image library needed."""
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None)
        pg = await b.new_page()
        files = await pg.evaluate("""() => {
            const out = {};
            for (let i = 0; i < 20; i++) {
                const c = document.createElement('canvas');
                c.width = 1600; c.height = (i % 3) ? 1200 : 2000;
                const g = c.getContext('2d');
                g.fillStyle = `hsl(${i * 18}, 60%, 55%)`; g.fillRect(0, 0, c.width, c.height);
                g.fillStyle = '#fff'; g.font = '48px sans-serif'; g.fillText('photo ' + (i + 1), 40, 80);
                out[`p${i + 1}.jpg`] = c.toDataURL('image/jpeg', 0.85).split(',')[1];
                out[`p${i + 1}.png`] = c.toDataURL('image/png').split(',')[1];
            }
            return out;
        }""")
        await b.close()
    for name, data in files.items():
        (img / name).write_bytes(base64.b64decode(data))

def prepare():
    """Test photos + the GM_config build pinned in the script's @require."""
    img = CACHE / 'img'
    img.mkdir(parents=True, exist_ok=True)
    if not (img / 'p20.png').exists():
        asyncio.run(make_images(img))
    url = re.search(r'@require\s+(\S+gm_config\.js)', SCRIPT.read_text(encoding='utf-8')).group(1)
    gm = CACHE / ('gm_config_' + re.sub(r'\W', '_', url)[-60:] + '.js')
    if not gm.exists():
        gm.write_bytes(urllib.request.urlopen(url, timeout=60).read())
    return img, gm

OV = "[id$=_image_overlay_container]"; LD = "[id$=_image_overlay_loading]"; HD = "[id$=_image_overlay_header]"

async def setup(p, query='', locale='en-US', fixture='fixture.html', path='/home', color_scheme='light', reduced_motion='no-preference'):
    b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None)
    ctx = await b.new_context(viewport={'width': 1280, 'height': 720}, locale=locale, color_scheme=color_scheme, reduced_motion=reduced_motion)
    st = {'errs': [], 'reqs': [], 't0': time.time()}
    async def x(r): await r.fulfill(path=BASE / fixture, content_type='text/html')
    async def local(r):
        f = r.request.url.split('/')[-1]
        await r.fulfill(path=SCRIPT if f == 'script.user.js' else GM_CONFIG, content_type='application/javascript')
    async def pbs(r):
        u = r.request.url; m = re.search(r'/media/(\d+)_(\d+)', u); fm = re.search(r'format=(\w+)', u) or re.search(r'\.(jpg|png)', u)
        key = f'{m.group(1)}_{m.group(2)}'; fm = fm.group(1) if fm else 'jpg'; orig = 'name=orig' in u
        st['reqs'].append((time.time() - st['t0'], key, fm, orig))
        if (key in PNG_ONLY and fm != 'png') or fm not in ('jpg', 'png'):
            await r.fulfill(status=404, body=''); return
        if orig: await asyncio.sleep(DELAY)
        n = (int(m.group(2)) - 1) % 20 + 1
        await r.fulfill(path=IMG / f'p{n}.{fm}', content_type='image/' + ('jpeg' if fm == 'jpg' else 'png'), headers={'access-control-allow-origin': '*'})
    async def abs_(r): await r.fulfill(body='', content_type='application/javascript')  # entry script of the new client
    await ctx.route('https://abs.twimg.com/**', abs_)
    await ctx.route('https://x.com/**', x); await ctx.route('https://local.test/**', local); await ctx.route('https://pbs.twimg.com/**', pbs)
    pg = await ctx.new_page()
    pg.on('pageerror', lambda e: st['errs'].append(str(e)))
    await pg.goto('https://x.com' + path + query); await started(pg)
    return b, ctx, pg, st
async def ev(pg,js): return await pg.evaluate(js)
async def until(pg, js, timeout=5000):
    """Wait until js is true. On timeout just go on: the check that follows fails and shows what is there."""
    try: await pg.wait_for_function(js, timeout=timeout)
    except PlaywrightTimeoutError: pass
async def still(pg, js, ms=300):
    """Wait until the value of js has not changed for ms (end of a scroll, slide or glide)."""
    await pg.evaluate("""([js,ms])=>new Promise(done=>{const read=eval(js),t0=performance.now();let last=JSON.stringify(read()),since=t0;
      const tick=()=>{const v=JSON.stringify(read()),now=performance.now();if(v!==last){last=v;since=now}if(now-since>=ms||now-t0>8000)done();else requestAnimationFrame(tick)};requestAnimationFrame(tick)})""", [js, ms])
async def quiet(pg, ms=250):
    """Wait until the page's dom has not changed for ms: the script scans at most every 100 ms, so it has caught up by then."""
    await pg.evaluate("""ms=>new Promise(done=>{const t0=performance.now();let since=t0;const o=new MutationObserver(()=>{since=performance.now()});
      o.observe(document,{childList:true,subtree:true,attributes:true,characterData:true});
      const tick=()=>{const now=performance.now();if(now-since>=ms||now-t0>8000){o.disconnect();done()}else setTimeout(tick,25)};tick()})""", ms)
async def started(pg):
    """The script has registered its menu entry and is done with the page."""
    await until(pg, '()=>window.__menu&&__menu.length>0'); await quiet(pg)
async def ready(pg,t=20000):
    await pg.wait_for_function(f"()=>{{const l=document.querySelector('{LD}');return l&&getComputedStyle(l).display=='none'}}",timeout=t)
async def status(pg): return (await ev(pg,"()=>document.querySelector('[class$=_status_overlay]').textContent")).strip()
async def shown(pg, n, t=12000):
    """Media ids of the photos in the viewer, in order (None: not loaded yet). Waits for n loaded ones; returns what is there on timeout."""
    js = f"[...document.querySelectorAll('{OV} img.original-image')].map(i=>(i.src.match(/media\\/([^?.:]+)/)||[])[1])"
    try:
        await pg.wait_for_function(f"n=>{js}.filter(Boolean).length>=n", arg=n, timeout=t)
    except PlaywrightTimeoutError:
        pass
    await pg.wait_for_timeout(400)
    return await ev(pg, f"()=>{js}")
VIEWER = f"()=>{{const c=document.querySelector('{OV}');return !!c&&getComputedStyle(c).display!='none'}}"
async def viewer_open(pg): return await ev(pg, VIEWER)
async def viewer_post(pg):
    """[post url, display name, user name] the open viewer works with."""
    return await ev(pg, "()=>{const a=document.querySelector('a[class$=_close_overlay]');return a?[a.href,a.getAttribute('data-fullname'),a.getAttribute('data-username')]:null}")
async def close_viewer(pg):
    await pg.keyboard.press('Escape'); await until(pg, f'()=>!({VIEWER})()')
STATUS = "document.querySelector('[class$=_status_overlay]')?.textContent.trim()"
async def moved(pg):
    """The viewer has come to rest after a key, wheel or drag."""
    await still(pg, f"()=>{{const o=document.querySelector('{OV}'),c=document.querySelector('[class*=_image_overlay_image_container]');return [{STATUS},o?.scrollTop,o?.scrollLeft,c&&getComputedStyle(c).transform]}}")
def label(key): return f"[...document.querySelectorAll('{HD} .help-item')].map(e=>e.textContent).find(t=>t.startsWith('[{key}]'))"
SETTINGS = "()=>{const f=document.querySelector('iframe[id$=Config]');return !!f&&getComputedStyle(f).display!='none'}"
async def settings_shown(pg):
    """The settings frame is up, filled and laid out."""
    await until(pg, f"()=>({SETTINGS})()&&!!document.querySelector('iframe[id$=Config]').contentDocument?.querySelector('[id$=Config_resetLink]')")
    await still(pg, "()=>{const w=document.querySelector('iframe[id$=Config]')?.contentDocument?.querySelector('[id$=Config_wrapper]'),r=w?.getBoundingClientRect();return r&&[r.x,r.y,r.width,r.height,w.ownerDocument.body.dataset.theme]}", 200)
async def buttons(pg):
    """[article id, sits in an action bar] for every post button."""
    return await ev(pg, """()=>[...document.querySelectorAll('.twOpenOriginalImageButton')].map(c=>{const g=c.closest('.bar,[role=group]');
        return [c.closest('article')?.id, !!g && !!g.querySelector('[data-engagement-action="reply"]')]}).sort()""")
def ids(post, n): return [f'{post}_{i}' for i in range(1, n + 1)]
def cfg_query(**options): return '?cfg=' + urllib.parse.quote(json.dumps(options))

# ==== x's redesigned web client: no #react-root, data-testid or <time> (fixture_new.html) ====
new = {'fixture': 'fixture_new.html'}
def photo(path): return f'a[href="{path}"]'

@section
async def new_timeline(p):
    # ---- F: timeline ----
    b,ctx,pg,st=await setup(p,**new)
    st['reqs'].clear()
    await pg.click(photo('/nasa/status/111/photo/2')); await until(pg, VIEWER)
    check('F1 new client: clicking a photo opens the viewer', await viewer_open(pg))
    nav=await ev(pg,'__nav')
    check('F2 new client: x does not also get the click', await viewer_open(pg) and nav==[], nav)
    got=await shown(pg,20)
    check('F3 new client: all 20 photos, though only 4 are on the page', got==ids('111',20), (len(got),got[:5]))
    orig=[r[1] for r in st['reqs'] if r[3]]
    check('F4 new client: clicked photo requested first', orig[:1]==['111_2'], orig[:3])
    info=await viewer_post(pg)
    check('F5 new client: viewer has the post url and author', info==['https://x.com/nasa/status/111','NASA Artemis','nasa'], info)
    link=await ev(pg,f"()=>document.querySelector('{OV} a.image-link')?.href")
    check('F6 new client: viewer photo links point to the post', link=='https://x.com/nasa/status/111/photo/1', link)
    await close_viewer(pg)
    await pg.click(photo('/carol/status/666/photo/1')); got=await shown(pg,6)
    check('F7 new client: full list from tweet.media_entities2, video skipped', got==ids('666',6), got)
    await close_viewer(pg)
    await ev(pg,'()=>{__nav.length=0}')
    await pg.click('#t555 img[src*="/media/"]'); await pg.wait_for_timeout(500)
    nav=await ev(pg,'__nav')
    check('F8 new client: video post is left to x', not await viewer_open(pg) and nav==['/vic/status/555'], nav)
    await close_viewer(pg)
    await ev(pg,'()=>{__nav.length=0}')
    await pg.click(photo('/spacex/status/222/photo/1'),modifiers=['Control']); await pg.wait_for_timeout(500)
    nav=await ev(pg,'__nav')
    check('F9 new client: ctrl+click is left to x', not await viewer_open(pg) and '/spacex/status/222/photo/1' in nav, nav)
    await close_viewer(pg)
    await ev(pg,'()=>{__nav.length=0;__xhr.length=0}')
    await pg.click(photo('/spacex/status/222/photo/1'),modifiers=['Shift']); await until(pg,'()=>__xhr.length>0'); await pg.wait_for_timeout(300)  # and no second one
    xhr,nav=await ev(pg,'[__xhr,__nav]')
    check('F10 new client: shift+click downloads that photo in original size', len(xhr)==1 and '/media/222_1' in xhr[0] and 'name=orig' in xhr[0] and nav==[], (xhr,nav))
    await pg.click(photo('/spacex/status/222/photo/1')); got=await shown(pg,1)
    check('F11 new client: photo with its own alt text', got==['222_1'], got)
    await close_viewer(pg)
    await ev(pg,'()=>{scrollTo(0,0);__addPost()}'); await quiet(pg)
    await pg.click(photo('/late/status/1234/photo/2')); got=await shown(pg,2)
    check('F12 new client: post rendered later works too', got==ids('1234',2), got)
    check('F13 new client: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_quotes(p):
    # ---- G: quote posts ----
    b,ctx,pg,st=await setup(p,**new)
    await pg.click(photo('/alice/status/333/photo/1')); got=await shown(pg,3)
    check('G1 new client: quote post shows own photos, then quoted ones', got==['333_1','444_1','444_2'], got)
    await b.close()
    b,ctx,pg,st=await setup(p,**new)
    st['reqs'].clear()
    await pg.click(photo('/bob/status/444/photo/2')); got=await shown(pg,3)
    orig=[r[1] for r in st['reqs'] if r[3]]; info=await viewer_post(pg)
    check('G2 new client: quoted photo opens first, under the outer post', orig[:1]==['444_2'] and info==['https://x.com/alice/status/333','Alice','alice'], (orig[:2],info))
    await close_viewer(pg)
    await pg.click(photo('/erin/status/888/photo/1')); got=await shown(pg,1); info=await viewer_post(pg)
    check('G3 new client: quote of a photo, outer post has none', got==['888_1'] and info==['https://x.com/dave/status/777','Dave','dave'], (got,info))
    nav=await ev(pg,'__nav')
    check('G4 new client: quoted photo clicks do not reach x', got==['888_1'] and nav==[], nav)
    check('G5 new client: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_button_and_key(p):
    # ---- I: post button and keyboard shortcut ----
    b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True),**new)
    await until(pg,"()=>document.querySelector('.twOpenOriginalImageButton')"); await quiet(pg)
    got=await buttons(pg)
    check('I1 new client: one button per photo post, in its action bar', got==[[a,True] for a in ['t1010','t111','t222','t333','t666','t777']], got)
    bar=await ev(pg,"()=>{const b=document.querySelector('#t333 > .bar');return [b.getAttribute('role'),b.querySelectorAll(':scope > .twOpenOriginalImageButton').length,document.querySelectorAll('#t444 .twOpenOriginalImageButton').length]}")
    check('I1b new client: also on a post without any reply, repost or like, whose bar has no role; none on its quote', bar==[None,1,0], bar)
    if got:
        await pg.click('#t666 .twOpenOriginalImageButton button')
    shots=await shown(pg,6)
    check('I2 new client: post button opens that post', shots==ids('666',6), shots)
    await close_viewer(pg)
    await ev(pg,"()=>document.querySelector('[data-href=\"/alice/status/333\"]').focus()")
    await ev(pg,'()=>scrollTo(0,0)')  # focus() scrolls to the post: away again, or it would be the one on screen too
    await pg.keyboard.press('v'); shots=await shown(pg,3)
    check('I3 new client: key v opens the focused post', shots==['333_1','444_1','444_2'], shots)
    await close_viewer(pg)
    # x's own layers (dialogs, menus, pickers) behave as without the script
    layer="""(role)=>{const img=document.querySelector('#t222 img[src*="_1?"]');img.scrollIntoView({block:'center'});const r=img.getBoundingClientRect(),l=document.createElement('div');window.__picked=0;
      l.id='xlayer';l.setAttribute('role',role);if(role=='dialog')l.setAttribute('aria-modal','true');
      l.style.cssText=`position:fixed;left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;z-index:9;background:#fff`;
      l.innerHTML='<div role="menuitem" tabindex="0">item</div>';l.addEventListener('click',()=>{window.__picked++});document.body.appendChild(l)}"""
    for role in ['dialog','menu']:
        await pg.evaluate(layer,role)
        box=await pg.locator('#t222 img[src*="_1?"]').bounding_box()
        await pg.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2); await pg.wait_for_timeout(500)
        picked=await ev(pg,'()=>window.__picked')
        check(f'X1 an x {role} over a timeline photo gets the click, no viewer', picked==1 and not await viewer_open(pg), picked)
        if await viewer_open(pg): await close_viewer(pg)
        await ev(pg,"()=>document.querySelector('#xlayer [role=menuitem]').focus()")
        await pg.keyboard.press('v'); await pg.wait_for_timeout(600)
        check(f'X2 key v while an x {role} is open: no viewer', not await viewer_open(pg))
        if await viewer_open(pg): await close_viewer(pg)
        await ev(pg,"()=>document.querySelector('#xlayer').remove()")
    await ev(pg,"()=>document.querySelector('[data-href=\"/alice/status/333\"]').focus()")
    await pg.keyboard.press('v'); shots=await shown(pg,3)
    check('X3 with the layer gone, key v works again', shots==['333_1','444_1','444_2'], shots)
    check('I4 new client: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_key_on_screen(p):
    # ---- W: key v without a selected post, after scrolling (x keeps posts above the screen in the page) ----
    for q,layout,sel in [(new,'new client','#t%s'),({},'old client','[id="%s"]')]:
        b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True),**q)
        await until(pg,"()=>document.querySelector('.twOpenOriginalImageButton')"); await quiet(pg)
        # 222 fills the top of the screen, a strip of 111 still shows above it
        await ev(pg,f"()=>scrollTo(0,document.querySelector('{sel % 222}').getBoundingClientRect().top+scrollY-40)"); await quiet(pg)
        await pg.keyboard.press('v'); got=await shown(pg,1)
        check(f'W1 {layout}: key v opens the post on screen, not the one scrolled out above it', got==['222_1'], got[:3])
        if await viewer_open(pg): await close_viewer(pg)
        await ev(pg,'()=>scrollTo(0,document.body.scrollHeight)'); await quiet(pg)
        await pg.keyboard.press('v'); await pg.wait_for_timeout(600)
        check(f'W2 {layout}: no post with photos on screen, key v opens none', not await viewer_open(pg))
        if await viewer_open(pg): await close_viewer(pg)
        await ev(pg,'()=>scrollTo(0,0)'); await quiet(pg)
        await pg.keyboard.press('v'); got=await shown(pg,20)
        check(f'W3 {layout}: at the top, key v opens the first post', got==ids('111',20), got[:3])
        check(f'W4 {layout}: no page errors', not st['errs'], st['errs'][:2])
        await b.close()

@section
async def image_page(p):
    # ---- Z: the photo's own page (pbs.twimg.com), as alt+click opens it ----
    b,ctx,pg,st=await setup(p,**new)
    await ctx.grant_permissions(['clipboard-read','clipboard-write'],origin='https://pbs.twimg.com')
    await pg.goto('https://pbs.twimg.com/media/222_1?format=jpg&name=orig'); st['errs'].clear()
    # stand-ins for the userscript manager, then the script itself once the photo is there (as the manager does)
    await pg.evaluate("()=>{window.GM={getValue:async(k,d)=>d,setValue:async()=>{},registerMenuCommand:()=>{}};window.GM_info={script:{version:'TEST'}}}")
    for f in (GM_CONFIG, SCRIPT): await pg.add_script_tag(path=f)
    await until(pg,"()=>document.querySelector('.download-link')")
    bar=await ev(pg,"()=>{const a=document.querySelector('.download-link');return a&&[a.href,a.download,[...a.parentNode.children].slice(1).map(e=>e.textContent)]}")
    check('Z1 image page: the bar has the download button and all sizes', bar==['https://pbs.twimg.com/media/222_1?format=jpg&name=orig','222_1-orig.jpg',['thumb','small','900x900','medium','large','orig']], bar)
    try:
        async with pg.expect_download(timeout=4000) as d: await pg.keyboard.press('d')
        name=(await d.value).suggested_filename
    except PlaywrightTimeoutError: name=None
    check('Z2 image page: d downloads the photo', name=='222_1-orig.jpg', name)
    await pg.keyboard.press('c')
    kind=None
    for _ in range(40):
        kind=await ev(pg,"async()=>{try{return (await navigator.clipboard.read())[0]?.types}catch(e){return String(e)}}")
        if kind==['image/png']: break
        await pg.wait_for_timeout(100)
    check('Z3 image page: c copies the photo as png', kind==['image/png'], kind)
    check('Z4 image page: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_post_page(p):
    # ---- J: opened post, light theme ----
    b,ctx,pg,st=await setup(p,'?light=1',path='/spacex/status/222',**new)
    await pg.keyboard.press('v'); got=await shown(pg,1); info=await viewer_post(pg)
    check('J1 status page: key v opens the opened post', got==['222_1'] and info==['https://x.com/spacex/status/222','SpaceX','spacex'], (got,info))
    bg=await ev(pg,f"()=>{{const h=document.querySelector('{HD}');return h&&getComputedStyle(h).backgroundColor}}")
    check('J2 status page: light mode bar is white', got==['222_1'] and bg=='rgb(255, 255, 255)', bg)
    await ctx.grant_permissions(['clipboard-read','clipboard-write'],origin='https://x.com')
    await ev(pg,f"()=>{{const e=document.querySelector('{HD} .help-copy');window.__lbls=[];new MutationObserver(()=>__lbls.push(e.textContent+(e.dataset.result=='busy'?' '+getComputedStyle(e).color:''))).observe(e,{{childList:true,subtree:true,characterData:true}})}}")
    await pg.keyboard.press('c'); await until(pg,'()=>__lbls.length>1')
    seq=await ev(pg,"()=>__lbls")
    check('J8 light bar: [c]copying… in the darker amber, then [c]copied', seq[:2]==['[c]copying… rgb(179, 128, 0)','[c]copied'], seq)
    check('J3 status page: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_copy(p):
    # ---- P: key c copies the current photo ----
    b,ctx,pg,st=await setup(p,**new)
    await ctx.grant_permissions(['clipboard-read','clipboard-write'],origin='https://x.com')
    await pg.click(photo('/nasa/status/111/photo/1')); await shown(pg,2)
    await ev(pg,f"()=>{{const e=document.querySelector('{HD} .help-copy');window.__lbls=[];new MutationObserver(()=>__lbls.push(e.textContent+(e.dataset.result=='busy'?' '+getComputedStyle(e).color:''))).observe(e,{{childList:true,subtree:true,characterData:true}})}}")
    await pg.keyboard.press('c')
    try: await pg.wait_for_function(f"()=>document.querySelector('{HD} .help-copy')?.textContent=='[c]copied'",timeout=5000)
    except PlaywrightTimeoutError: pass
    lbl=await ev(pg,f"()=>document.querySelector('{HD} .help-copy')?.textContent")
    clip=await ev(pg,"""async()=>{const it=(await navigator.clipboard.read())[0];if(!it||!it.types.includes('image/png'))return it?it.types:null;
      const bmp=await createImageBitmap(await it.getType('image/png'));return [bmp.width,bmp.height]}""")
    check('P1 new client: key c copies the current photo as png', clip==[1600,2000], clip)
    check('P2 new client: bar shows [c]copied', lbl=='[c]copied', lbl)
    seq=await ev(pg,"()=>__lbls")
    check('P4 new client: bar says [c]copying… the moment c is pressed, in yellow on the dark bar, then [c]copied', seq[:2]==['[c]copying… rgb(255, 212, 0)','[c]copied'], seq)
    check('P3 new client: no page errors', not st['errs'], st['errs'][:2])
    await b.close()
@section
async def new_copy_early(p):
    # ---- P5: c spammed while the viewer is still opening must not fail ----
    b,ctx,pg,st=await setup(p,**new)
    await ctx.grant_permissions(['clipboard-read','clipboard-write'],origin='https://x.com')
    await ev(pg,f"()=>{{window.__lbls=[];let l=null;setInterval(()=>{{const e=document.querySelector('{HD} .help-copy');const t=e&&e.textContent;if(t&&t!==l){{__lbls.push(t);l=t}}}},5)}}")
    await pg.click(photo('/nasa/status/111/photo/1'))
    for _ in range(5): await pg.keyboard.press('c')
    try: await pg.wait_for_function(f"()=>document.querySelector('{HD} .help-copy')?.textContent=='[c]copied'",timeout=15000)
    except PlaywrightTimeoutError: pass
    await pg.wait_for_timeout(300)
    seq=await ev(pg,"()=>__lbls")
    clip=await ev(pg,"""async()=>{const it=(await navigator.clipboard.read())[0];if(!it||!it.types.includes('image/png'))return it?it.types:null;
      const bmp=await createImageBitmap(await it.getType('image/png'));return [bmp.width,bmp.height]}""")
    check('P5 c spammed while the viewer opens: copying…, then copied, never failed', '[c]copy failed' not in seq and '[c]copied' in seq and clip==[1600,2000], (seq,clip))
    await b.close()

@section
async def new_post_page_quote(p):
    b,ctx,pg,st=await setup(p,path='/dave/status/777',**new)
    await pg.click(photo('/erin/status/888/photo/1')); got=await shown(pg,1); info=await viewer_post(pg)
    check('J4 status page: post url when only the quote has photos', got==['888_1'] and info==['https://x.com/dave/status/777','Dave','dave'], (got,info))
    check('J5 status page: no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,'?edited=1',path='/dave/status/777',**new)
    await pg.click(photo('/erin/status/888/photo/1')); got=await shown(pg,1); info=await viewer_post(pg)
    check('J6 status page: post url of an edited post (timestamp links to /history)', got==['888_1'] and info==['https://x.com/dave/status/777','Dave','dave'], (got,info))
    check('J7 status page: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

# carousel drag: the mouse scrolls the carousel like a page, a fling glides on, a click still opens the viewer
sc = "document.querySelector('#t1010 .overflow-x-auto')"
async def rest(pg):
    """The carousel has come to rest and x's own snap is handed back."""
    await still(pg, f"()=>[{sc}.scrollLeft,{sc}.style.scrollSnapType]")
async def pos(pg): return await ev(pg,f"()=>Math.round({sc}.scrollLeft)")
async def drag(pg, dx, n=1, fling=False):
    box=await pg.locator(f'#t1010 .overflow-x-auto > :nth-child({n})').bounding_box()
    x0=box['x']+box['width']/2; y0=box['y']+box['height']/2
    await pg.mouse.move(x0,y0); await pg.mouse.down(); await pg.mouse.move(x0+dx,y0,steps=12)
    if not fling: await pg.wait_for_timeout(150)  # rest before letting go: no glide
    await pg.mouse.up()
    await rest(pg)
    return await pos(pg)
# where a photo starts: the scroll position x's own snap would settle on is the start of one of the slides
async def on_photo(pg): return await ev(pg,f"()=>{{const s={sc};return [...s.children].some(c=>Math.abs(c.offsetLeft-s.offsetLeft-s.scrollLeft)<=1)||s.scrollLeft+s.clientWidth>=s.scrollWidth-1}}")
async def active(pg):
    return await ev(pg,f"()=>{{const s={sc},cs=getComputedStyle(s),r=s.getBoundingClientRect(),m=(r.left+parseFloat(cs.scrollPaddingLeft)+r.right-parseFloat(cs.scrollPaddingRight))/2;return [...s.children].map((c,i)=>{{const q=c.getBoundingClientRect();return [i+1,Math.round(q.left+q.width/2-m)]}}).sort((a,b)=>Math.abs(a[1])-Math.abs(b[1]))[0]}}")
async def arrow(pg, which):
    await pg.click(f'#t1010 .x{which}'); await rest(pg)
    return await active(pg)

@section
async def new_carousel(p):
    # ---- L: carousel, detection, x's theme and accent colour ----
    b,ctx,pg,st=await setup(p,**new)
    await pg.click(photo('/cara/status/1010/photo/7')); got=await shown(pg,20); s=await status(pg)
    check('L1 carousel (photo inside its link, all 20 in a scroller): every photo in order', got==ids('1010',20), (len(got),got[:3]))
    check('L2 carousel: opens on the clicked photo', s=='7 / 20', s)
    bar=await ev(pg,f"()=>{{const h=document.querySelector('{HD}');const c=getComputedStyle(h);return [c.backgroundColor,c.color]}}")
    check('L3 dark mode bar uses x\'s black, not the old dim blue', bar==['rgb(0, 0, 0)','rgb(255, 255, 255)'], bar)
    check('L4 no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,'?flat=1',**new)
    await pg.click(photo('/cara/status/1010/photo/5')); got=await shown(pg,20); s=await status(pg)
    check('L11 carousel items that are the photo links themselves: each photo once, in order', got==ids('1010',20) and s=='5 / 20', (s,got[:4]))
    await b.close()

async def drags(p, q, name):
    b,ctx,pg,st=await setup(p,q,**new)
    await pg.locator(photo('/cara/status/1010/photo/1')).scroll_into_view_if_needed()
    got=await drag(pg,-300); nav=await ev(pg,'__nav')
    if q:
        check(f'L13 {name}: dragging left eases to a photo after the drop, no viewer, x gets no click', 0<got<=300 and await on_photo(pg) and not await viewer_open(pg) and nav==[], (got,nav))
        got2=await drag(pg,-60,2)
        check(f'L14 {name}: a short drag ends on a photo too', await on_photo(pg), (got,got2))
        got3=await drag(pg,20,2)
        check(f'L15 {name}: a drag back ends on a photo', await on_photo(pg), (got2,got3))
        check(f'L31 {name}: x\'s snap and smooth scrolling are handed back after the ease', await ev(pg,f"()=>[{sc}.style.scrollSnapType,{sc}.style.scrollBehavior]")==['',''], None)
    else:
        check(f'L13 {name}: dragging left scrolls 1:1 and stays there, no viewer, x gets no click', abs(got-300)<=1 and not await viewer_open(pg) and nav==[], (got,nav))
        got2=await drag(pg,-60,2)
        check(f'L14 {name}: a short drag moves just that far, no snap to a photo', abs(got2-got-60)<=1, (got,got2))
        got3=await drag(pg,20,2)
        check(f'L15 {name}: a drag back stays where it is let go', abs(got2-20-got3)<=1, (got2,got3))
    got4=await drag(pg,-100,2,fling=True)
    check(f'L19 {name}: a fling glides on past the mouse', got4>got3+100+20, (got3,got4))
    if q: check(f'L32 {name}: a fling ends on a photo', await on_photo(pg), got4)
    # quick repeated flicks: a press on the gliding carousel grabs it at once, no dead zone, no jump
    await ev(pg,f"()=>{{{sc}.scrollLeft=0}}"); await rest(pg)
    box=await pg.locator('#t1010 .overflow-x-auto > :nth-child(1)').bounding_box()
    x0=box['x']+box['width']/2; y0=box['y']+box['height']/2
    await pg.mouse.move(x0,y0); await pg.mouse.down(); await pg.mouse.move(x0-100,y0,steps=12); await pg.mouse.up()
    await pg.wait_for_timeout(60)
    await pg.mouse.down(); g1=await pos(pg); await pg.mouse.move(x0-104,y0); g2=await pos(pg)
    await pg.wait_for_timeout(200); g3=await pos(pg)
    check(f'L28 {name}: a press on a gliding carousel stops it and a 4 px move scrolls 4 px', abs(g2-g1-4)<=1 and g3==g2, (g1,g2,g3))
    await pg.mouse.move(x0-204,y0,steps=6); await pg.mouse.up(); await rest(pg); g4=await pos(pg)
    check(f'L29 {name}: a flick from that press glides on past the mouse', g4>g2+100+20, (g2,g4))
    await pg.mouse.move(x0,y0); await pg.mouse.down(); await pg.mouse.move(x0-100,y0,steps=12); await pg.mouse.up()
    await pg.wait_for_timeout(60); await pg.mouse.down(); await pg.mouse.up(); g5=await pos(pg)
    await pg.wait_for_timeout(300); g6=await pos(pg)
    check(f'L30 {name}: a click on a gliding carousel stops it and opens no viewer', (g6==g5 or (q and await on_photo(pg))) and not await viewer_open(pg), (g5,g6))
    await pg.mouse.move(100,100)
    await pg.click('#t1010 .overflow-x-auto > :nth-child(3)'); got=await shown(pg,20); s=await status(pg)
    check(f'L16 {name}: a click after dragging still opens the viewer on that photo', got==ids('1010',20) and s=='3 / 20', s)
    check(f'L17 {name}: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_carousel_drag(p): await drags(p, '', 'carousel')

@section
async def new_carousel_drag_snap(p): await drags(p, '?snap=1&slides=1', 'group/slides carousel with scroll snap')

@section
async def new_carousel_glide(p):
    # smooth: after a fling the carousel moves one way, never speeds up, and comes to rest (no crawl, no jump back and forth)
    for q,name in [('','carousel'),('?snap=1&slides=1','snap carousel'),('?xsnap=1',"x layout")]:
        b,ctx,pg,st=await setup(p,q,**new)
        await pg.locator(photo('/cara/status/1010/photo/1')).scroll_into_view_if_needed()
        box=await pg.locator('#t1010 .overflow-x-auto > :nth-child(2)').bounding_box()
        x0=box['x']+box['width']/2; y0=box['y']+box['height']/2
        await pg.mouse.move(x0,y0); await pg.mouse.down(); await pg.mouse.move(x0-90,y0,steps=10)
        await ev(pg,f"()=>{{window.__fr=[];const s={sc},f=()=>{{__fr.push(s.scrollLeft);if(__fr.length<120)requestAnimationFrame(f)}};requestAnimationFrame(f)}}")
        await pg.mouse.up(); await until(pg,'()=>__fr.length>=120')
        fr=await ev(pg,'__fr'); d=[round(fr[i+1]-fr[i],2) for i in range(len(fr)-1)]; moving=[x for x in d if abs(x)>0.01]
        one_way=all(x>=-0.01 for x in d) or all(x<=0.01 for x in d)
        slowing=all(abs(moving[i+1])<=abs(moving[i])+1.01 for i in range(1,len(moving)-1))
        check(f'L34 {name}: after a fling it moves one way, never speeds up, and rests', one_way and slowing and abs(d[-1])<0.01 and len(moving)>3, d[:40])
        if 'snap' in q: check(f'L35 {name}: it rests on a photo with x\'s snap handed back', await ev(pg,f"()=>{sc}.style.scrollSnapType")=='' and (await on_photo(pg) if 'slides' in q else (await active(pg))[1]==0), None)
        check(f'L36 {name}: no page errors', not st['errs'], st['errs'][:2])
        await b.close()

@section
async def new_carousel_x_layout(p):
    # x's own layout: snap-center slides in a scroll-padding box, prev/next buttons that step from the geometry (x's carousel code)
    b,ctx,pg,st=await setup(p,'?xsnap=1',**new)
    await pg.locator(photo('/cara/status/1010/photo/1')).scroll_into_view_if_needed()
    got=await drag(pg,-300)
    a0=await active(pg)
    check("L21 x layout: a drag moves the carousel and eases to the centred photo (x's snap)", 0<got<=400 and a0[1]==0, (got,a0))
    a1=await active(pg); a2=await arrow(pg,'prev')
    check("L22 x layout: x's back button after a drag centres the previous photo", a2[1]==0 and a2[0]<=a1[0], (a1,a2))
    a3=await arrow(pg,'next')
    check("L23 x layout: x's next button after that goes one photo forward", a3==[a2[0]+1,0], (a2,a3))
    got=await drag(pg,80,a3[0]); a4=await active(pg)
    check('L24 x layout: a short drag right ends centred on a photo', a4[1]==0, a4)
    a5=await arrow(pg,'next')
    check("L25 x layout: x's next button after that drag centres a photo", a5[1]==0, (a4,a5))
    check('L26 x layout: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_carousel_settings(p):
    b,ctx,pg,st=await setup(p,'?xsnap=1',reduced_motion='reduce',**new)
    await pg.locator(photo('/cara/status/1010/photo/1')).scroll_into_view_if_needed()
    got=await drag(pg,-100,1,fling=True); a=await active(pg)
    check('L33 reduced motion: a fling does not glide, the carousel snaps to a photo at once', abs(got)<=300 and a[1]==0 and await ev(pg,f"()=>{sc}.style.scrollSnapType")=='', (got,a))
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(CAROUSEL_DRAG=False),**new)
    await pg.locator(photo('/cara/status/1010/photo/1')).scroll_into_view_if_needed()
    got=await drag(pg,-300)
    check('L18 drag setting off: the mouse does not move the carousel', got==0 and not await viewer_open(pg), got)
    await b.close()

@section
async def new_detection(p):
    b,ctx,pg,st=await setup(p,path='/i/keyboard_shortcuts',**new)
    await until(pg,"()=>[...document.querySelectorAll('[role=dialog] kbd')].some(k=>k.textContent=='V')"); await quiet(pg)
    rows=await ev(pg,"()=>[...document.querySelectorAll('[role=dialog] li')].map(li=>[li.firstElementChild.textContent,li.querySelector('kbd').textContent])")
    check('L19 shortcut help on the new layout lists the v key once, as the last row', rows[-1]==['display original images (twopenoriginalimage)','V'] and sum(r[1]=='V' for r in rows)==1 and len(rows)==4, rows)
    check('L20 shortcut help: no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,'?noappver=1',**new)
    await pg.click(photo('/nasa/status/111/photo/1')); got=await shown(pg,20)
    check('L5 new client found by its entry script alone (no data-app-version)', got==ids('111',20), len(got))
    await b.close()
    b,ctx,pg,st=await setup(p,'?notheme=1',path='/spacex/status/222',**new)
    await pg.keyboard.press('v'); got=await shown(pg,1)
    bg=await ev(pg,f"()=>getComputedStyle(document.querySelector('{HD}')).backgroundColor")
    check('L6 no data-theme on <html>: falls back to the page colour (light)', got==['222_1'] and bg=='rgb(255, 255, 255)', bg)
    await b.close()

@section
async def new_button_look(p):
    b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True)+'&accent=purple500',**new)
    btn='#t222 .twOpenOriginalImageButton button'
    c0=await ev(pg,f"()=>getComputedStyle(document.querySelector('{btn}')).color")
    await pg.hover(btn); await still(pg,f"()=>getComputedStyle(document.querySelector('{btn}')).color",200)
    c1=await ev(pg,f"()=>getComputedStyle(document.querySelector('{btn}')).color")
    check('L7 post button: x\'s secondary text colour (dark)', c0=='rgb(113, 118, 123)', c0)
    check('L8 post button hover: x\'s accent colour', c1=='rgb(120, 86, 255)', c1)
    check('L9 no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True)+'&outer=1',**new)
    await until(pg,"()=>document.querySelector('.twOpenOriginalImageButton')"); await quiet(pg)
    got=[await buttons(pg),await ev(pg,"()=>document.querySelectorAll('#column > .twOpenOriginalImageButton').length")]
    check('I1c new client: a group around the posts is never taken for a bar', got==[[[a,True] for a in ['t1010','t111','t222','t333','t666','t777']],0], got)
    await b.close()
    # ---- U: post button follows the shared x ui rules (order after share, share's look) ----
    b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True)+'&siblings=1&shareicon=1',**new)
    order=await ev(pg,"""()=>[...document.querySelector('#t222 [role=group]').children].map(c=>c.matches('.twOpenOriginalImageButton')?'open':c.matches('.xsave-btn')?'download':c.matches('.xembed-btn')?'embed':c.matches('.xt-save-btn')?'xt-download':c.matches('.xt-embed-btn')?'xt-embed':c.querySelector('[data-engagement-action=share]')?'share':'x')""")
    check('U1 post button goes after share and every download / copy embed button (the single scripts\' and xtweaks\')', order[-6:]==['share','download','embed','xt-download','xt-embed','open'], order)
    look=await ev(pg,"""()=>{const b=document.querySelector('#t222 .twOpenOriginalImageButton button'),i=b.querySelector('svg');return [getComputedStyle(b).color,Math.round(b.getBoundingClientRect().height),Math.round(i.getBoundingClientRect().width)]}""")
    check('U2 post button copies share\'s colour, hit area and icon size', look==['rgb(10, 20, 30)',40,22], look)
    check('U3 no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(DISPLAY_ORIGINAL_BUTTONS=True),**new)
    order=await ev(pg,"""()=>[...document.querySelector('#t222 [role=group]').children].map(c=>c.matches('.twOpenOriginalImageButton')?'open':c.querySelector('[data-engagement-action=share]')?'share':'x')""")
    check('U4 without the other scripts: right after share', order[-2:]==['share','open'], order)
    await b.close()

@section
async def new_settings_theme(p):
    for q,scheme,want in [('?light=1','dark','light'),('','light','dark')]:
        b,ctx,pg,st=await setup(p,q,color_scheme=scheme,**new)
        await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
        fr=[f for f in pg.frames if f!=pg.main_frame][0]
        got=await fr.evaluate("()=>document.body.dataset.theme")
        check(f'L10 settings auto theme follows x ({want}), not the system ({scheme})', got==want, got)
        if want=='dark':
            await ev(pg,"()=>{document.documentElement.dataset.theme='light'}"); await pg.wait_for_timeout(300)
            got=await fr.evaluate("()=>document.body.dataset.theme")
            check('L12 settings auto theme switches when x switches to light while open', got=='light', got)
        await b.close()

    # x declares a dark page scheme: the settings frame must stay see-through (no opaque sheet over the page)
    b,ctx,pg,st=await setup(p,'',color_scheme='dark',**new)
    await ev(pg,"()=>{document.head.insertAdjacentHTML('beforeend','<meta name=color-scheme content=\"light dark\">');document.documentElement.style.colorScheme='dark'}")
    async def pixel():
        shot=base64.b64encode(await pg.screenshot(clip={'x':2,'y':2,'width':4,'height':4})).decode()
        return await pg.evaluate("async s=>{const i=new Image();i.src='data:image/png;base64,'+s;await i.decode();const c=document.createElement('canvas');c.width=c.height=4;const g=c.getContext('2d');g.drawImage(i,0,0);return [...g.getImageData(1,1,1,1).data].slice(0,3)}",shot)
    px0=await pixel()
    await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
    px1=await pixel()
    check("L27 settings over a dark-scheme page: the page shows through the mask", all(abs(b1-round(b0*0.45))<=3 for b0,b1 in zip(px0,px1)), (px0,px1))
    await b.close()

@section
async def new_settings_idle(p):
    # a setting that does nothing with the others as they are is hidden, a section with nothing left too
    b,ctx,pg,st=await setup(p,'',**new)
    await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    field=lambda k: f'[id$=Config_field_{k}]'
    async def seen(*keys): return [await fr.is_visible(field(k)) for k in keys]
    for what,owner,keys in [
        ("the post button's label",'DISPLAY_ORIGINAL_BUTTONS',['BUTTON_TEXT']),
        ('one photo at a time','DISPLAY_OVERLAY',['VIEWER_CAROUSEL']),
        ('places','OVERRIDE_CLICK_EVENT',['PLACE_TIMELINE','PLACE_POST','PLACE_MEDIA','PLACE_DM']),
        ('hiding the download button','DOWNLOAD_HELPER_SCRIPT_IS_VALID',['HIDE_DOWNLOAD_BUTTON_AUTOMATICALLY']),
    ]:
        await fr.set_checked(field(owner),True); on=await seen(*keys)
        await fr.set_checked(field(owner),False); off=await seen(*keys)
        check(f'L30 settings: {what} only there while it does something', all(on) and not any(off), (on,off))
    got=[await seen('DEFAULT_ACTION_ON_CLICK_EVENT'), await fr.evaluate("()=>[...document.querySelectorAll('.section_header')].filter(e=>e.offsetParent).length")]
    await fr.set_checked(field('DISPLAY_ORIGINAL_BUTTONS'),True); got+=[await seen('DEFAULT_ACTION_ON_CLICK_EVENT')]
    check('L31 settings: what a click does goes with its last user, the empty section too', got==[[False],5,[True]], got)
    reset=fr.locator('[id$=Config_resetLink]')
    colour=lambda: reset.evaluate("e=>[e.textContent,getComputedStyle(e).color]")
    got=[await colour()]; await reset.click(); got.append(await colour()); await reset.click(); await pg.wait_for_timeout(200)
    got+=[await colour(), await seen('PLACE_TIMELINE')]
    check('L32 settings: reset turns red while it asks, then brings hidden settings back',
          got==[['reset to defaults','rgb(143, 140, 137)'],['click again to reset','rgb(244, 33, 46)'],['reset to defaults','rgb(143, 140, 137)'],[True]], got)
    check('L33 settings: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_typing(p):
    # ---- M: shortcuts while typing, quick close and reopen ----
    b,ctx,pg,st=await setup(p,**new)
    await ev(pg,"()=>{const i=document.createElement('input');i.type='search';i.id='q';document.body.prepend(i);i.focus()}")
    await pg.keyboard.press('v'); await pg.wait_for_timeout(600)
    val=await ev(pg,"()=>document.getElementById('q').value")
    check('M1 key v in a search box types a v, no viewer', not await viewer_open(pg) and val=='v', val)
    await ev(pg,"()=>{document.getElementById('q').remove();document.querySelector('[data-href=\"/alice/status/333\"]').focus()}")
    await pg.keyboard.press('Control+v'); await pg.wait_for_timeout(600)
    check('M2 ctrl+v is left to the browser', not await viewer_open(pg))
    await pg.click(photo('/nasa/status/111/photo/1')); await pg.wait_for_timeout(150); await close_viewer(pg)
    await pg.click(photo('/spacex/status/222/photo/1')); got=await shown(pg,1); await pg.wait_for_timeout(3500)
    s=await status(pg)
    sz=await ev(pg,f"()=>[...document.querySelectorAll('{HD} .help-item')].map(e=>e.textContent).find(t=>t.startsWith('[s]'))")
    check('M3 photos of a viewer closed early do not disturb the next one', got==['222_1'] and s=='1 / 1' and sz=='[s]size:fit-window', (got,s,sz))
    check('M4 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def new_unknown_layout(p):
    # ---- N: fallback for a page layout the script doesn't know ----
    b,ctx,pg,st=await setup(p,'?nohooks=1',**new)
    await pg.click(photo('/nasa/status/111/photo/3')); got=await shown(pg,1); s=await status(pg); nav=await ev(pg,'__nav')
    check('N1 unknown layout: photo click still opens the viewer, with the photo that was clicked', got==['111_3'] and s=='1 / 1' and nav==[] and '/photo/' not in pg.url, (got,s,nav,pg.url))
    check('N2 the script never asks x\'s embed service, it refuses every request', 'tweet-result' not in SCRIPT.read_text(encoding='utf-8') and not any('tweet-result' in u for u in await ev(pg,'__xhr')))
    await close_viewer(pg)
    await pg.click(photo('/nasa/status/111/photo/2'),modifiers=['Control']); await pg.wait_for_timeout(500)
    nav=await ev(pg,'__nav')
    check('N3 unknown layout: ctrl+click is left to x', not await viewer_open(pg) and '/nasa/status/111/photo/2' in nav, nav)
    check('N4 no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    # profile media tab as x builds it: each tile has only the first photo
    b,ctx,pg,st=await setup(p,'?grid=1',path='/nasa/media',**new)
    await ev(pg,'()=>__xhr.length=0')
    await pg.click('#grid a[href="/nasa/status/111/photo/1"]'); got=await shown(pg,20); s=await status(pg); nav=await ev(pg,'__nav'); xhr=await ev(pg,'__xhr')
    check('N5 media tab: a tile opens the whole post from x\'s page data, no x viewer', got==ids('111',20) and s=='1 / 20' and nav==[] and '/photo/' not in pg.url, (len(got),s,nav,pg.url))
    check('N6 media tab: the page data needs no request', xhr==[] or all('pbs.twimg.com' in u for u in xhr), xhr[:3])
    check('N7 no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,'?grid=1&nostore=1',path='/nasa/media',**new)
    await pg.click('#grid a[href="/nasa/status/111/photo/1"]'); got=await shown(pg,1); nav=await ev(pg,'__nav')
    check('N8 media tab without page data: the clicked photo opens, not x\'s viewer', got==['111_1'] and nav==[] and '/photo/' not in pg.url, (got,nav,pg.url))
    await b.close()

@section
async def new_messages(p):
    # ---- Q: direct messages and the per-place switches ----
    dm_img=lambda card,i: f'#{card} img[src*="_{i}?"]'
    for path in ['/messages/123-456','/i/chat/123-456']:
        b,ctx,pg,st=await setup(p,path=path,**new)
        await pg.click('#dm-a .cover',position={'x':150,'y':30}); got=await shown(pg,2); s=await status(pg); info=await viewer_post(pg); nav=await ev(pg,'__nav')
        check(f'Q1 {path}: a shared post\'s photo opens the viewer with the photos on the card, x gets no click', got==ids('111',2) and nav==[], (len(got),nav))
        check(f'Q2 {path}: viewer has the post url', info and info[0]=='https://x.com/nasa/status/111', info)
        await close_viewer(pg)
        await pg.click('#dm-b img'); got=await shown(pg,1); info=await viewer_post(pg)
        check(f'Q3 {path}: photo inside the card link (no photo link), single photo', got==['222_1'] and info and info[0]=='https://x.com/spacex/status/222', (got,info))
        await close_viewer(pg)
        await pg.click(dm_img('dm-c','4')); got=await shown(pg,6); s=await status(pg)
        check(f'Q4 {path}: post data from the photo, opens on the clicked one', got==ids('666',6) and s=='4 / 6' and await viewer_open(pg), (got,s))
        await close_viewer(pg)
        await ev(pg,'()=>{__nav.length=0}')
        await pg.click('#dm-c img',modifiers=['Control']); await pg.wait_for_timeout(300)
        check(f'Q5 {path}: ctrl+click is left to x', not await viewer_open(pg))
        await pg.click('#dm-loose img'); await pg.wait_for_timeout(500)
        check(f'Q6 {path}: a photo that belongs to no post is left alone', not await viewer_open(pg))
        await pg.locator('#dm-shadow img').click(); got=await shown(pg,1); info=await viewer_post(pg)
        check(f'Q9 {path}: real chat markup (shadow root, absolute post link) opens the viewer', got==['222_1'] and info and info[0]=='https://x.com/spacex/status/222', (got,info))
        await close_viewer(pg)
        # an overlay above a dm photo (x's reaction picker, menus): its click is its own, not a photo click
        for card,where,kind in [('#dm-b img','page','picker'),('#dm-shadow img','shadow root','picker'),('#dm-b img','page','dialog')]:
            await pg.evaluate("""([sel,inShadow,kind])=>{const img=sel.includes('shadow')?document.querySelector('#dm-shadow').shadowRoot.querySelector('img'):document.querySelector(sel);
              const r=img.getBoundingClientRect(),p=document.createElement('div');window.__picked=0;
              p.className='picker';p.style.cssText=`position:fixed;left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;z-index:9`;
              if(kind=='dialog'){p.setAttribute('role','dialog');p.setAttribute('aria-modal','true')}
              p.innerHTML='<span role="button">emoji</span>';p.addEventListener('click',()=>{window.__picked++});
              (inShadow?img.getRootNode():document.body).appendChild(p)}""",[card,where=='shadow root',kind])
            box=await pg.locator(card).bounding_box()
            await pg.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2); await pg.wait_for_timeout(500)
            picked=await ev(pg,'()=>window.__picked')
            check(f'Q10 {path}: a click on an x {kind} above a dm photo ({where}) reaches the overlay, no viewer', picked==1 and not await viewer_open(pg), picked)
            if await viewer_open(pg): await close_viewer(pg)
            await ev(pg,"()=>{document.querySelectorAll('.picker').forEach(e=>e.remove());const s=document.querySelector('#dm-shadow').shadowRoot;s.querySelectorAll('.picker').forEach(e=>e.remove())}")
        await pg.click('#dm-b img'); got=await shown(pg,1)
        check(f'Q11 {path}: with the overlay gone the photo opens again', got==['222_1'], got)
        await close_viewer(pg)
        check(f'Q7 {path}: no page errors', not st['errs'], st['errs'][:2])
        await b.close()
    # a click on the second photo of the card starts there
    b,ctx,pg,st=await setup(p,path='/messages/123-456',**new)
    box=await pg.locator('#dm-a img:nth-of-type(2)').bounding_box()
    await pg.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2); got=await shown(pg,2); s=await status(pg)
    check('Q8 dm card without post data: shows the photos on the card, on the clicked one', got==['111_1','111_2'] and s=='2 / 2', (got,s))
    await b.close()

@section
async def new_places(p):
    # per-place switches: off = x gets the click, other places keep working
    places=[('timeline','PLACE_TIMELINE','/home','','/nasa/status/111/photo/2',None),
            ('post page','PLACE_POST','/spacex/status/222','','/spacex/status/222/photo/1',None),
            ('media grid','PLACE_MEDIA','/search','&f=media','/nasa/status/111/photo/3','nohooks=1'),
            ('profile media tab','PLACE_MEDIA','/nasa/media','','/nasa/status/111/photo/3','nohooks=1')]
    for name,opt,path,extra,href,q in places:
        query='?'+(q+'&' if q else '')+cfg_query(**{opt:False})[1:]+extra
        b,ctx,pg,st=await setup(p,query,path=path,**new)
        await pg.click(f'a[href="{href}"]'); await pg.wait_for_timeout(600); nav=await ev(pg,'__nav')
        check(f'R1 {name} switch off: x gets the click, no viewer', not await viewer_open(pg) and href in nav, (nav,))
        check(f'R2 {name} switch off: no page errors', not st['errs'], st['errs'][:2])
        await b.close()
        query='?'+(q+'&' if q else '')+cfg_query(**{opt:True})[1:]+extra
        b,ctx,pg,st=await setup(p,query,path=path,**new)
        await pg.click(f'a[href="{href}"]'); got=await shown(pg,1); nav=await ev(pg,'__nav')
        check(f'R3 {name} switch on: the viewer opens', await viewer_open(pg) and got and nav==[], (got[:2],nav))
        await b.close()

@section
async def new_places_other(p):
    b,ctx,pg,st=await setup(p,cfg_query(PLACE_DM=False),path='/messages/123-456',**new)
    await pg.click('#dm-b img'); await pg.wait_for_timeout(600); nav=await ev(pg,'__nav')
    check('R1 direct messages switch off: x gets the click, no viewer', not await viewer_open(pg) and nav==['/spacex/status/222'], nav)
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(PLACE_DM=False,PLACE_POST=False,PLACE_MEDIA=False),**new)
    await pg.click(photo('/nasa/status/111/photo/2')); got=await shown(pg,20)
    check('R4 other places off: the timeline still opens the viewer', got==ids('111',20), len(got))
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(PLACE_TIMELINE=False),**new)
    await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    r=await fr.evaluate("()=>['PLACE_TIMELINE','PLACE_POST','PLACE_MEDIA','PLACE_DM'].map(k=>{const c=document.querySelector('[id$=Config_field_'+k+']');return c&&[c.checked,c.closest('.config_var').innerText.trim()]})")
    check('R5 settings: four place switches, timeline unchecked, labels lowercase', all(r) and [x[0] for x in r]==[False,True,True,True] and all(x[1]==x[1].lower() for x in r), r)
    await b.close()
    b,ctx,pg,st=await setup(p,'?lang=ja',locale='ja-JP',**new)
    await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    r=await fr.evaluate("()=>['PLACE_TIMELINE','PLACE_POST','PLACE_MEDIA','PLACE_DM'].map(k=>{const c=document.querySelector('[id$=Config_field_'+k+']');return c&&c.closest('.config_var').innerText.trim()})")
    check('R6 settings in japanese: place labels in japanese', all(r) and all(re.search(r'[\u3040-\u30ff\u4e00-\u9fff]',x) for x in r), r)
    await b.close()

@section
async def new_failed_download(p):
    # ---- P: a photo that can't be downloaded is named once everything else is saved ----
    for action,post,bad in (('download_one','222','222_1'),('download_all','666','666_2'),('download_zip','111','111_2')):
        b,ctx,pg,st=await setup(p,cfg_query(DEFAULT_ACTION_ON_SHIFT_CLICK_EVENT=action),**new)
        said=[]
        async def dialog(d): said.append(d.message); await d.accept()
        pg.on('dialog',dialog)
        async def missing(r): await r.fulfill(status=404,body='',headers={'access-control-allow-origin':'*'})
        await ctx.route(re.compile(rf'/media/{bad}\b'),missing)
        await ev(pg,"""()=>{const Zip=window.JSZip,xhr=window.GM_xmlhttpRequest;window.__saved=0;
            window.JSZip=function(){Zip.call(this);this.generateAsync=()=>Promise.resolve(new Blob(['zip']))};
            window.GM_xmlhttpRequest=(o)=>xhr(o.responseType=='arraybuffer'?{...o,responseType:'blob'}:o);
            window.saveAs=()=>{__saved++}}""")
        await pg.click(f'#t{post} a[href$="/photo/1"]',modifiers=['Shift'])
        for _ in range(300):
            if said: break
            await pg.wait_for_timeout(50)
        await pg.wait_for_timeout(300)
        saved,zipped=await ev(pg,"()=>[__saved,__zip.filter(n=>/-img/.test(n)).length]")
        rest=[saved,zipped]=={'download_one':[0,0],'download_all':[5,0],'download_zip':[1,19]}[action]
        ok=len(said)==1 and said[0].startswith('Download failure:') and said[0].count('https://')==1 and bad in said[0]
        check(f'P {action}: one message names the photo that failed, the others are saved', ok and rest and not st['errs'], (said,saved,zipped,st['errs'][:2]))
        await b.close()

# ==== the viewer as a carousel, both on the old layout ====
@section
async def carousel(p):
    """setting VIEWER_CAROUSEL: one photo at a time, moved sideways with a transform (no layout, no scrolling)."""
    IC = '[class*=_image_overlay_image_container]'
    on_screen = f"""()=>{{const w=innerWidth;return [...document.querySelectorAll('{OV} .image-link-container')].filter(s=>{{const r=s.getBoundingClientRect();return r.right>1&&r.left<w-1}}).map(s=>s.dataset.imageNumber)}}"""
    shift = f"()=>new DOMMatrix(getComputedStyle(document.querySelector('{IC}')).transform).m41"
    async def settle(): await moved(pg)
    b,ctx,pg,st=await setup(p,cfg_query(VIEWER_CAROUSEL=True))
    st['reqs'].clear()
    await pg.click('[id="111"] a[href$="/photo/4"] img'); await ready(pg)
    x0=await ev(pg,shift)
    check('V1 carousel: opens on photo 4 already in place (no slide in from photo 1)', x0==-3*1280, x0)
    for _ in range(60):
        if len([r for r in st['reqs'] if r[3]])>2: break
        await pg.wait_for_timeout(50)
    orig=[r[1] for r in st['reqs'] if r[3]]
    check('V2 carousel: the photos next to the clicked one load right after it', orig[:3] in (['111_4','111_5','111_3'],['111_4','111_3','111_5']), orig[:4])
    vis=await ev(pg,on_screen); s=await status(pg)
    check('V3 carousel: exactly one photo on screen, the current one', vis==['4'] and s=='4 / 20', (vis,s))
    box=await ev(pg,f"()=>{{const c=document.querySelector('{OV}');c.scrollTop=500;c.scrollLeft=500;return [c.scrollTop,c.scrollLeft,document.querySelector('{OV} .image-link-container.current').getBoundingClientRect().height]}}")
    check('V4 carousel: the viewer itself never scrolls, a slot is one window high', box==[0,0,720-26], box)
    fit=await ev(pg,f"()=>{{const i=document.querySelector('{OV} .image-link-container.current img'),r=i.getBoundingClientRect();return [r.top>=26,r.bottom<=innerHeight,r.left>=0,r.right<=innerWidth]}}")
    check('V5 carousel: fit-window keeps the photo inside the window', all(fit), fit)
    lay=await ev(pg,f"()=>[...document.querySelectorAll('{OV} .image-link-container')].map(s=>s.offsetLeft).join()")
    await until(pg,f"()=>parseFloat(getComputedStyle(document.querySelector('{IC}')).transitionDuration)>0")  # off while it opens
    tr=await ev(pg,f"()=>getComputedStyle(document.querySelector('{IC}')).transitionDuration")
    check('V6 carousel: moves are animated (transform transition)', tr not in ('0s',''), tr)
    await pg.keyboard.press('j'); await settle()
    s1=await status(pg); v1=await ev(pg,on_screen); x1=await ev(pg,shift)
    check('V7 carousel: j slides to the next photo', s1=='5 / 20' and v1==['5'] and x1==-4*1280, (s1,v1,x1))
    lay2=await ev(pg,f"()=>[...document.querySelectorAll('{OV} .image-link-container')].map(s=>s.offsetLeft).join()")
    check('V8 carousel: sliding is transform only, no layout change', lay==lay2)
    await pg.keyboard.press('k'); await settle(); s2=await status(pg)
    await pg.keyboard.press('ArrowRight'); await settle(); s3=await status(pg)
    await pg.keyboard.press('ArrowLeft'); await settle(); s4=await status(pg)
    check('V9 carousel: k, → and ← move one photo each', (s2,s3,s4)==('4 / 20','5 / 20','4 / 20'), (s2,s3,s4))
    y0=await ev(pg,'scrollY')
    await pg.mouse.move(640,400)
    for _ in range(6): await pg.mouse.wheel(0,120); await pg.wait_for_timeout(30)
    await settle(); s5=await status(pg)
    check('V10 carousel: one wheel gesture moves one photo', s5=='5 / 20', s5)
    await pg.wait_for_timeout(300)
    await pg.mouse.wheel(0,-120); await settle(); s6=await status(pg)
    check('V11 carousel: wheel up goes back', s6=='4 / 20', s6)
    check('V12 carousel: the wheel never scrolls x', await ev(pg,'scrollY')==y0)
    await pg.mouse.move(1000,400); await pg.mouse.down()
    for x in range(1000,300,-50): await pg.mouse.move(x,405)
    mid=await ev(pg,shift)
    await pg.mouse.up(); await settle(); s7=await status(pg)
    check('V13 carousel: the photo follows the mouse while dragging', -4*1280<mid<-3*1280, mid)
    check('V14 carousel: dragging left goes to the next photo, viewer stays open', s7=='5 / 20' and await viewer_open(pg), s7)
    await pg.mouse.move(400,400); await pg.mouse.down()
    for x in range(400,460,10): await pg.mouse.move(x,400)
    await pg.mouse.up(); await settle(); s8=await status(pg); x8=await ev(pg,shift)
    check('V15 carousel: a short drag snaps back', s8=='5 / 20' and x8==-4*1280 and await viewer_open(pg), (s8,x8))
    await pg.keyboard.press('s'); await pg.keyboard.press('s'); await moved(pg)
    size=await ev(pg,f"()=>[...document.querySelectorAll('{HD} .help-item')].map(e=>e.textContent).find(t=>t.startsWith('[s]'))")
    await pg.mouse.move(640,400); await pg.mouse.wheel(0,200); await settle()
    sc=await ev(pg,f"()=>document.querySelector('{OV} .image-link-container.current').scrollTop"); s9=await status(pg)
    left=await ev(pg,f"()=>{{const s=document.querySelector('{OV} .image-link-container.current');return s.querySelector('img').getBoundingClientRect().left+s.scrollLeft}}")
    check('V21 carousel: a photo wider than the window can be scrolled to its left edge', left==0, left)
    check('V16 carousel: a photo bigger than the window scrolls first (size full)', 'full' in (size or '') and sc>0 and s9=='5 / 20', (size,sc,s9))
    await pg.keyboard.press('s'); await pg.keyboard.press('s'); await moved(pg)
    cur=await ev(pg,f"()=>document.querySelector('{OV} .image-link-container.current')?.dataset.imageNumber")
    check('V17 carousel: copy/download use the photo on screen', cur=='5', cur)
    await close_viewer(pg)
    await pg.click('[id="111"] a[href$="/photo/1"] img'); await ready(pg)
    s10=await status(pg); v10=await ev(pg,on_screen)
    check('V18 carousel: reopening starts on the clicked photo', s10=='1 / 20' and v10==['1'], (s10,v10))
    check('V19 carousel: no page errors', not st['errs'], st['errs'][:2])
    await b.close()
    b,ctx,pg,st=await setup(p,cfg_query(VIEWER_CAROUSEL=True),reduced_motion='reduce')
    await pg.click('[id="111"] a[href$="/photo/1"] img'); await ready(pg)
    tr=await ev(pg,f"()=>getComputedStyle(document.querySelector('{IC}')).transitionDuration")
    await pg.keyboard.press('j'); await pg.wait_for_timeout(50); x=await ev(pg,shift)
    check('V20 carousel: reduced motion jumps without animation', tr=='0s' and x==-1280, (tr,x))
    await b.close()

@section
async def nav(p):
    """the "Scripts" entry in x's More menu (xtweaks docs/x-ui-rules.md, rule 10; the same checks as xtweaks' tests/nav)."""
    nav = {'fixture': 'nav_fixture.html'}
    MORE, E, LIST, XMENU = 'nav button[aria-haspopup]', '[data-x-menu] [data-13c37-settings]', '[data-13c37-menu]', '[data-x-menu]'
    panel = "()=>{const f=document.querySelector('iframe[id$=Config]');return !!f&&getComputedStyle(f).display!='none'}"
    close = "()=>document.dispatchEvent(new CustomEvent('13c37:settings-open'))"
    rows = "()=>[...document.querySelectorAll('[data-x-menu] [role=menuitem]')].filter(r=>r.offsetHeight).map(r=>r.textContent.trim())"
    focus = "()=>document.activeElement.textContent.trim()"
    no_menu = "()=>!document.querySelector('[data-x-menu]')"
    async def listed(): await pg.wait_for_selector(LIST, timeout=3000); await until(pg,no_menu); await quiet(pg)
    want = ['Lists', 'Create your Space', 'Scripts', 'Settings and privacy']
    async def has(s): return await pg.locator(s).count()>0
    async def more(): await pg.click(MORE); await pg.wait_for_selector(E, timeout=3000)
    async def scripts(): await more(); await pg.click(E); await listed()
    for layout in ('new', 'old'):
        b,ctx,pg,st=await setup(p,f'?layout={layout}',**nav)
        await more()
        got=await ev(pg,"""()=>{const e=document.querySelector('[data-x-menu] [data-13c37-settings]'),x=document.querySelector('[data-x-menu] a[href="/settings"]'),all=[e,...e.querySelectorAll('*')];
            return {nav:document.querySelectorAll('nav [data-13c37-settings]').length,role:e.getAttribute('role'),
            kept:all.filter(el=>el.id||el.dataset.testid||el.hasAttribute('href')||el.dataset.icon).length,
            icon:e.querySelector('svg path').getAttribute('d')!==x.querySelector('svg path').getAttribute('d'),x:x.textContent.trim()}}""")
        r=await ev(pg,rows)
        check(f'N1 {layout}: one "Scripts" row in x\'s More menu, right above settings, with its own icon and no link; none in the nav', r==want and got=={'nav':0,'role':'menuitem','kept':0,'icon':True,'x':'Settings and privacy'}, (r,got))
        await ev(pg,"()=>renderRows()"); await pg.wait_for_timeout(100); r=await ev(pg,rows)
        check(f'N2 {layout}: x renders its rows again: the entry comes back, once', r==want, r)
        await pg.click(E); await until(pg,panel); await until(pg,no_menu)
        got=[await ev(pg,panel), await has(LIST), await has(XMENU), await ev(pg,'__nav')]
        check(f'N3 {layout}: only this script on the page: a click closes x\'s menu and opens the settings at once, x goes nowhere', got==[True,False,False,[]], got)
        await ev(pg,close); await until(pg,f'()=>!({panel})()'); await more(); r=await ev(pg,rows)
        check(f'N5 {layout}: More opened again: the entry is there, once', r==want, r)
        await pg.click('[data-x-menu] a[href="/settings"]'); got=await ev(pg,'__nav')
        check(f'N6 {layout}: x\'s own settings row still works', '/settings' in got, got)
        check(f'N7 {layout}: no page errors', not st['errs'], st['errs'][:2])
        await b.close()

        b,ctx,pg,st=await setup(p,f'?layout={layout}&other=1',**nav)
        await more()
        box=await ev(pg,"()=>{const {left,bottom}=document.querySelector('[data-x-menu]').getBoundingClientRect();return {left,bottom}}")
        await pg.click(E); await listed()
        got=await pg.evaluate("""(box)=>{const m=document.querySelector('[data-13c37-menu]');if(!m)return null;const at=m.getBoundingClientRect(),rows=[...m.querySelectorAll('[role=menuitem]')];
            const text=r=>{const g=document.createRange();g.selectNodeContents(r.lastChild);return Math.round(g.getBoundingClientRect().left)};
            return {rows:rows.map(r=>r.textContent),corner:Math.abs(at.left-box.left)<1&&Math.abs(at.bottom-box.bottom)<1,icon:!!rows[0].querySelector('svg path'),aligned:new Set(rows.map(text)).size===1}}""", box)
        check(f'N8 {layout}: two scripts: the list opens where x\'s menu was, in order, labels in line with and without an icon', got=={'rows':['twooi','xtweaks'],'corner':True,'icon':True,'aligned':True} and not await ev(pg,panel) and not await has(XMENU), got)
        at=[await ev(pg,focus)]
        for key in ('ArrowDown','ArrowDown','ArrowUp'): await pg.keyboard.press(key); at.append(await ev(pg,focus))
        check(f'N9 {layout}: the list has the focus and the arrow keys walk it', at==['twooi','xtweaks','twooi','xtweaks'], at)
        await pg.click(LIST+' >> text=twooi'); await until(pg,panel); await quiet(pg)
        got=[await ev(pg,panel), await has(LIST)]
        check(f'N10 {layout}: the twooi row opens its settings and closes the list', got==[True,False], got)
        await ev(pg,close); await until(pg,f'()=>!({panel})()')
        await scripts(); await pg.keyboard.press('Escape'); m1=await has(LIST)
        await scripts(); await pg.mouse.click(900,600); m2=await has(LIST)
        check(f'N11 {layout}: esc and a click elsewhere close the list', [m1,m2]==[False,False], [m1,m2])
        await scripts(); await pg.click(LIST+' >> text=xtweaks'); await pg.wait_for_timeout(100)
        got=[await ev(pg,'__other'), await ev(pg,panel)]
        check(f'N12 {layout}: the other script\'s row is its own', got==[1,False], got)
        await more(); at=[]
        for key in ('ArrowDown','ArrowDown','ArrowDown','ArrowDown','ArrowUp','ArrowUp','ArrowDown'): await pg.keyboard.press(key); at.append(await ev(pg,focus))
        await pg.keyboard.press('Enter'); await listed()
        got=[await has(LIST), await has(XMENU)]
        check(f'N13 {layout}: arrow keys walk x\'s menu with the entry in place, enter opens it', at==[want[i] for i in (0,1,2,3,2,1,2)] and got==[True,False], (at,got))
        check(f'N14 {layout}: no page errors', not st['errs'], st['errs'][:2])
        await b.close()

    # a script from before the move is installed too and keeps adding its entry to the nav
    b,ctx,pg,st=await setup(p,'?layout=new&older=1',**nav)
    await more()
    got=[await ev(pg,"()=>getComputedStyle(document.querySelector('nav [data-13c37-settings]')).display"), await ev(pg,rows)]
    check('N15 an older script\'s entry in the nav is hidden, the one in More is there', got==['none',want], got)
    await b.close()

# ==== the old layout (fixture.html) ====
@section
async def size_switch(p):
    """key s resizes every photo at once: the current one has to be in place in the same frame, not a moment later."""
    b,ctx,pg,st=await setup(p)
    await pg.click('[id="111"] a[href$="/photo/4"] img'); await ready(pg)
    await until(pg,f"()=>{{const i=[...document.querySelectorAll('{OV} img.original-image')];return i.length==20&&i.every(i=>i.naturalWidth>0)}}",15000); await quiet(pg); await moved(pg)
    # from the key press on: what every painted frame shows (photo under the bar, its distance to the bar, distance to the horizontal middle)
    watch=f"""()=>{{const o=document.querySelector('{OV}'),out=window.__frames=[],t0=performance.now();
        const look=()=>{{const c=o.querySelector('.image-link-container.current'),r=c.getBoundingClientRect(),n=[...o.querySelectorAll('.image-link-container')].find(e=>e.getBoundingClientRect().bottom>27);
            out.push([n.dataset.imageNumber,c.dataset.imageNumber,Math.round(r.top-26),innerWidth<o.scrollWidth?Math.round(o.scrollLeft-(o.scrollWidth-innerWidth)/2):0]);
            performance.now()-t0<600?requestAnimationFrame(look):window.__done=true}};
        window.__done=false;addEventListener('keydown',()=>requestAnimationFrame(look),{{once:true,capture:true}})}}"""
    for n in range(1,5):
        await ev(pg,watch); await pg.keyboard.press('s'); await until(pg,'()=>window.__done'); await moved(pg)
        size=await ev(pg,f"()=>{label('s')}"); frames=await ev(pg,'()=>window.__frames')
        bad=[f for f in frames if f[0]!='4' or f[1]!='4' or abs(f[2])>1 or abs(f[3])>1]
        check(f'S{n} key s keeps photo 4 in place on every frame ({size})', len(frames)>5 and not bad, (len(frames),len(bad),bad[:2]))
    check('S5 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_post(p):
    # ---- A: 20-photo post, dark ----
    b,ctx,pg,st=await setup(p)
    st['reqs'].clear(); st['t0']=time.time()
    await pg.click('[id="111"] a[href$="/photo/1"] img'); await pg.wait_for_timeout(300)
    v=await ev(pg,f"()=>{{const c=document.querySelector('{OV}'),l=document.querySelector('{LD}');return [getComputedStyle(c).display,getComputedStyle(l).display,l.innerText.trim()]}}")
    check('A1 viewer visible right after click', v[0]=='block', v[0])
    check('A2 spinner with progress text', v[1]=='block' and '0 / 20' in v[2], v[2])
    await ready(pg); t=time.time()-st['t0']
    check('A3 first photo shown fast (0.4s per photo; all-at-once took ~8s)', t<2.0, '%.2fs'%t)
    await until(pg,f"()=>{{const i=[...document.querySelectorAll('{OV} img.original-image')];return i.length==20&&i.every(i=>i.naturalWidth>0)}}",15000); await quiet(pg)
    imgs=await ev(pg,f"()=>[...document.querySelectorAll('{OV} img.original-image')].map(i=>i.naturalWidth>0)")
    check('A4 all 20 photos loaded', len(imgs)==20 and all(imgs), sum(imgs))
    orig=[r for r in st['reqs'] if r[3]]
    check('A5 clicked photo requested first and alone', orig and orig[0][1]=='111_1' and (len(orig)<2 or orig[1][0]-orig[0][0]>0.3), [o[1] for o in orig[:4]])
    dl=await ev(pg,f"()=>{{const a=[...document.querySelectorAll('{OV} .download-link')];return [a.length,a[4]&&a[4].href,a[4]&&a[4].download,a[0]&&a[0].href]}}")
    check('A6 png-only photo: download link switched to png', dl[1] and 'format=png' in dl[1] and dl[2].endswith('.png'), dl[2])
    check('A7 normal photo: download link stays jpg orig', dl[3] and 'format=jpg' in dl[3] and 'name=orig' in dl[3])
    hdr=await ev(pg,f"()=>{{const h=document.querySelector('{HD}');return [h.innerText, h.getBoundingClientRect().height]}}")
    check('A8 bar: old compact style, 26px', hdr[1]==26, hdr[1])
    check('A9 bar text all lowercase', hdr[0]==hdr[0].lower() and '[j]next' in hdr[0] and 'close [esc]' in hdr[0], hdr[0].replace('\n',' | '))
    fonts=await ev(pg,f"()=>[...new Set(['{HD} .help-item','[class$=_status_overlay]','[class$=_close_overlay]','[class$=_loading_text]','{OV} .download-link'].map(s=>{{const e=document.querySelector(s);return e?getComputedStyle(e).fontFamily.split(',')[0].trim():'missing'}}))]")
    check('A10 one font (Chirp) across bar/loading/download buttons', fonts==['TwitterChirp'], fonts)
    cv=await ev(pg,f"()=>[document.querySelector('{OV}').className,getComputedStyle(document.querySelector('[class*=_image_overlay_image_container]')).display]")
    check('A19 carousel is off by default (photos stacked, viewer scrolls)', 'carousel' not in cv[0] and cv[1]=='block', cv)
    # keys
    await pg.keyboard.press('j'); await moved(pg); s1=await status(pg)
    await pg.keyboard.press('j'); await moved(pg); s2=await status(pg)
    await pg.keyboard.press('k'); await moved(pg); s3=await status(pg)
    check('A11 keys j/j/k navigate 2,3,2', (s1,s2,s3)==('2 / 20','3 / 20','2 / 20'), (s1,s2,s3))
    size0=await ev(pg,"()=>document.querySelector('.help-item:nth-child(5)')?.textContent")
    await pg.keyboard.press('s'); await moved(pg)
    size1=await ev(pg,f"()=>[...document.querySelectorAll('{HD} .help-item')].map(e=>e.textContent).find(t=>t.startsWith('[s]'))")
    check('A12 key s changes size mode (lowercase)', size1 and size1!=size0 and size1==size1.lower(), size1)
    await pg.keyboard.press('b'); await until(pg,f"()=>{label('b')}=='[b]bgcolor:white'")
    bg=await ev(pg,f"()=>[...document.querySelectorAll('{HD} .help-item')].map(e=>e.textContent).find(t=>t.startsWith('[b]'))")
    check('A13 key b toggles background', bg=='[b]bgcolor:white', bg)
    await pg.keyboard.press('s'); await pg.keyboard.press('s'); await pg.keyboard.press('s'); await pg.keyboard.press('b'); await moved(pg)
    # wheel
    y0=await ev(pg,'scrollY')
    await pg.mouse.move(640,12)
    for _ in range(5): await pg.mouse.wheel(0,400)
    await pg.wait_for_timeout(300)
    check('A14 wheel on top bar does not scroll X', await ev(pg,'scrollY')==y0)
    await pg.mouse.move(1200,500)
    for _ in range(80): await pg.mouse.wheel(0,700)
    await moved(pg)
    bot=await ev(pg,f"()=>{{const c=document.querySelector('{OV}');return c.scrollTop+c.clientHeight>=c.scrollHeight-2}}")
    check('A15 viewer scrolls to the last photo', bot)
    check('A16 scrolling past the end does not scroll X', await ev(pg,'scrollY')==y0)
    for _ in range(80): await pg.mouse.wheel(0,-700)
    await moved(pg)
    check('A17 scrolling above the first photo does not scroll X', await ev(pg,'scrollY')==y0)
    # ZIP
    await pg.keyboard.press('z'); await until(pg,"()=>new Set(__xhr.filter(u=>u.includes('pbs.twimg.com')).map(u=>u.replace(/\\?.*/,''))).size>=20",15000); await quiet(pg)
    xhr=await ev(pg,"()=>__xhr.filter(u=>u.includes('pbs.twimg.com'))")
    p5=[u for u in xhr if '111_5' in u]
    check('A18 ZIP requests all 20 photos', len(set(re.sub(r'\?.*','',u) for u in xhr))==20, len(xhr))
    check('A19 ZIP uses the working format for the png-only photo', p5 and all('format=png' in u for u in p5), p5[:1])
    # duplicate click while open + esc
    await pg.keyboard.press('Escape'); await until(pg,f'()=>!({VIEWER})()')
    closed=await ev(pg,f"()=>[getComputedStyle(document.querySelector('{OV}')).display, getComputedStyle(document.querySelector('{HD}')).display, document.documentElement.style.overflowY]")
    check('A20 esc closes viewer and restores page scrolling', closed[0]=='none' and closed[1]=='none' and closed[2] in ('','auto','visible'), closed)
    check('A21 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_single_photo(p):
    # ---- B: single photo, light mode ----
    b,ctx,pg,st=await setup(p,'?light=1')
    await pg.evaluate('scrollTo(0,300)'); await pg.wait_for_timeout(200)
    await pg.click('[id="222"] a[href$="/photo/1"] img'); await ready(pg); await pg.wait_for_timeout(300)
    hl=await ev(pg,f"()=>{{const h=document.querySelector('{HD}');return [getComputedStyle(h).backgroundColor,h.innerText]}}")
    check('B1 light mode bar is white', hl[0]=='rgb(255, 255, 255)', hl[0])
    check('B2 1-photo post: no next/previous items', '[j]' not in hl[1], hl[1].replace('\n',' | '))
    y0=await ev(pg,'scrollY')
    for pos in [(1200,650),(640,12),(100,400),(640,700)]:
        await pg.mouse.move(*pos)
        for _ in range(6): await pg.mouse.wheel(0,500)
        for _ in range(6): await pg.mouse.wheel(0,-500)
    await pg.wait_for_timeout(400)
    check('B3 1-photo post: wheel anywhere never scrolls X', await ev(pg,'scrollY')==y0, y0)
    check('B4 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_new_tab(p):
    # ---- C: new-tab mode (overlay off); window.open backed by a same-page frame so requests are routed ----
    cfg=urllib.parse.quote(json.dumps({'DISPLAY_OVERLAY':False}))
    b,ctx,pg,st=await setup(p,'?iframeopen=1&cfg='+cfg)
    await pg.click('[id="111"] a[href$="/photo/2"] img'); await until(pg,"()=>Array.from({length:frames.length},(_,i)=>frames[i]).some(f=>[...f.document.querySelectorAll('img.original-image')].some(i=>i.naturalWidth>0))"); await quiet(pg)
    f=[f for f in pg.frames if f!=pg.main_frame][-1]
    c=await f.evaluate("()=>[...document.querySelectorAll('img.original-image')].map(i=>[i.naturalWidth,i.src.split('/').pop()])")
    check('C1 new-tab mode shows the clicked photo in original size', len(c)==1 and c[0][0]==1600 and '111_2' in c[1-1][1] and 'name=orig' in c[0][1], c)
    check('C2 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_japanese(p):
    # ---- D: Japanese UI ----
    b,ctx,pg,st=await setup(p,'',locale='ja-JP')
    await pg.click('[id="111"] a[href$="/photo/1"] img'); await ready(pg); await pg.wait_for_timeout(300)
    jt=await ev(pg,f"()=>document.querySelector('{HD}').innerText")
    check('D1 Japanese UI opens viewer', '1 / 20' in jt, jt.replace('\n',' | ')[:80])
    check('D2 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def settings_window(p):
    # ---- E: settings window ----
    b,ctx,pg,st=await setup(p)
    menu=await ev(pg,"()=>__menu.map(m=>m.n)")
    check('E1 menu entry lowercase', menu==['settings'], menu)
    await ev(pg,"()=>__menu[0].f()"); await settings_shown(pg)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    for theme in ['dark','light']:
        r=await fr.evaluate(f"""()=>{{const _v=document.querySelector('.tooi-version');if(_v&&_v.textContent=='vTEST')_v.remove();const t=document.querySelector('[id$=Config_field_UI_THEME]');t.value='{theme}';t.dispatchEvent(new Event('change',{{bubbles:true}}));
          const s=document.querySelector('.tooi-scroll');s.scrollTop=s.scrollHeight;
          const h=document.querySelector('.config_header').getBoundingClientRect(),c=document.querySelector('.tooi-credits').getBoundingClientRect(),f=document.querySelector('[id$=Config_buttons_holder]').getBoundingClientRect(),sr=s.getBoundingClientRect();
          const txt=document.body.innerText+[...document.querySelectorAll('option')].map(o=>o.textContent).join('')+[...document.querySelectorAll('[title],[placeholder]')].map(e=>(e.title||'')+(e.placeholder||'')).join('');
          return {{noOverlap: sr.top>=h.bottom-0.5 && sr.bottom<=c.top+0.5 && c.bottom<=f.top+0.5, lower: txt===txt.toLowerCase(), font:getComputedStyle(document.querySelector('.field_label')).fontFamily.split(',')[0]}}}}""")
        check(f'E2 settings {theme}: list never under header/credits/buttons', r['noOverlap'])
        check(f'E3 settings {theme}: all text lowercase', r['lower'])
        check(f'E4 settings {theme}: Chirp font', r['font']=='TwitterChirp', r['font'])
    heard=await ev(pg,"()=>{let n=0;document.addEventListener('13c37:settings-open',()=>n++);document.dispatchEvent(new CustomEvent('13c37:settings-open'));return [n, !!document.querySelector('iframe[id$=Config]')]}")
    await until(pg,f'()=>!({SETTINGS})()')
    gone=await ev(pg,"()=>!document.querySelector('iframe[id$=Config]')||getComputedStyle(document.querySelector('iframe[id$=Config]')).display=='none'")
    check('E5 another script opening its settings (13c37:settings-open) closes ours', gone, heard)
    await ev(pg,"()=>{window.__heard=0;document.addEventListener('13c37:settings-open',()=>__heard++);__menu[0].f()}"); await settings_shown(pg)
    r=await ev(pg,"()=>[__heard, !!document.querySelector('iframe[id$=Config]')&&getComputedStyle(document.querySelector('iframe[id$=Config]')).display!='none']")
    check('E6 opening our settings announces it and stays open', r==[1,True], r)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    r=await fr.evaluate("""()=>{const q=s=>document.querySelector(s),w=q('[id$=Config_wrapper]'),h=q('.config_header').getBoundingClientRect(),m=q('.tooi-credits-maintainer'),rs=q('[id$=Config_resetLink]'),bh=q('[id$=Config_buttons_holder]');
      return {title:q('.tooi-title a').href, ver:!!q('.tooi-version'), x:q('.tooi-actions .tooi-x')&&q('.tooi-actions .tooi-x').getBoundingClientRect().right>h.right-60,
        by:m&&bh.contains(m)&&m.querySelector('a').href, byRight:m&&m.getBoundingClientRect().right>rs.getBoundingClientRect().right,
        noSee:!q('[id$=Config_field_UI_TRANSLUCENT]'), noSave:getComputedStyle(q('[id$=Config_saveBtn]')).display=='none'&&getComputedStyle(q('[id$=Config_closeBtn]')).display=='none',
        width:Math.round(w.getBoundingClientRect().width), oneCol:new Set([...document.querySelectorAll('.section_header_holder')].map(s=>Math.round(s.getBoundingClientRect().left))).size==1,
        rows:Math.min(...[...document.querySelectorAll('.config_var:not(.tooi-idle)')].map(v=>v.getBoundingClientRect().height)), dialog:w.getAttribute('role')=='dialog'&&w.getAttribute('aria-modal')=='true'&&!!document.getElementById(w.getAttribute('aria-labelledby'))}}""")
    check('E8 settings layout: name link + version left, close right, maintained by 13c37 bottom right', r['title'].startswith('https://github.com/13c37/') and r['ver'] and r['x'] and r['by']=='https://github.com/13c37' and r['byRight'], r)
    check('E9 settings: no see-through option, no save/close buttons, one 560px column, rows >= 44px, dialog role', r['noSee'] and r['noSave'] and r['width']==560 and r['oneCol'] and r['rows']>=44 and r['dialog'], r)
    await ev(pg,"()=>{window.__saves=[];const g=GM_config,o=g.setValue;g.setValue=(k,v)=>{__saves.push([k,v]);return o.call(g,k,v)}}")
    r=await fr.evaluate("""()=>{const c=document.querySelector('[id$=Config_field_SWAP_IMAGE_URL]');c.checked=!c.checked;c.dispatchEvent(new Event('change',{bubbles:true}));return c.checked}""")
    await pg.wait_for_timeout(200)
    saves=await ev(pg,"()=>__saves.map(([k,v])=>{try{return JSON.parse(v).SWAP_IMAGE_URL}catch(e){return v}})")
    ls=await ev(pg,"()=>Object.keys(localStorage).map(k=>localStorage[k]).filter(v=>v.includes('SWAP_IMAGE_URL')).map(v=>JSON.parse(v).SWAP_IMAGE_URL)")
    check('E10 a change saves at once (no save button)', r in saves or r in ls, (r,saves,ls))
    r=await fr.evaluate("""async()=>{const l=document.querySelector('[id$=Config_resetLink]'),c=document.querySelector('[id$=Config_field_SWAP_IMAGE_URL]'),before=c.checked;
      l.click();const first=[l.textContent,c.checked];l.click();await new Promise(r=>setTimeout(r,50));return [before,first,l.textContent,c.checked]}""")
    check('E11 reset asks twice: first click only changes the label, second resets', r[1][0]=='click again to reset' and r[1][1]==r[0] and r[2]=='reset to defaults' and r[3]!=r[0], r)
    r=await fr.evaluate("""()=>{const w=document.querySelector('[id$=Config_wrapper]');w.focus();const f=[...w.querySelectorAll('a[href], button, input, select')].filter(e=>!e.disabled&&e.offsetParent);f[f.length-1].focus();
      document.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',keyCode:9,bubbles:true}));const a=document.activeElement===f[0];
      document.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',keyCode:9,shiftKey:true,bubbles:true}));return [a,document.activeElement===f[f.length-1]]}""")
    check('E12 tab stays inside the settings window', r==[True,True], r)
    await fr.set_checked('[id$=Config_field_DISPLAY_ORIGINAL_BUTTONS]',True)
    await pg.set_viewport_size({'width':400,'height':700}); await pg.wait_for_timeout(300)
    r=await fr.evaluate("""()=>{const w=document.querySelector('[id$=Config_wrapper]').getBoundingClientRect(),t=document.querySelector('[id$=Config_field_BUTTON_TEXT]'),v=t.closest('.config_var');
      return [Math.round(w.width),Math.round(w.height),getComputedStyle(v).flexDirection,Math.round(t.getBoundingClientRect().width)>300]}""")
    check('E13 400px wide: full screen, text field under its label', r==[400,700,'column',True], r)
    check('E7 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def settings_other_tab(p):
    # another tab saves while this one is open: change what the storage returns behind the script's back
    b,ctx,pg,st=await setup(p)
    await ev(pg,"""()=>{let stored=JSON.stringify({SWAP_IMAGE_URL:true,BUTTON_TEXT:'other tab',DEFAULT_ACTION_ON_ALT_CLICK_EVENT:'gone'});
        GM_config.getValue=async()=>stored;GM_config.setValue=async(k,v)=>{stored=window.__stored=v};__menu[0].f()}"""); await settings_shown(pg)
    fr=[f for f in pg.frames if f!=pg.main_frame][0]
    r=await fr.evaluate("""()=>{const q=(k)=>document.querySelector(`[id$=Config_field_${k}]`),c=q('DOWNLOAD_HELPER_SCRIPT_IS_VALID'),was=c.checked;
      const shown=[q('SWAP_IMAGE_URL').checked,q('BUTTON_TEXT').value,q('DEFAULT_ACTION_ON_ALT_CLICK_EVENT').value];
      c.checked=!was;c.dispatchEvent(new Event('change',{bubbles:true}));return [shown,!was]}"""); await pg.wait_for_timeout(200)
    s=await ev(pg,'()=>window.__stored&&JSON.parse(__stored)')
    check('E14 saved in another tab: the settings open with those values, unknown actions as their default', r[0]==[True,'other tab','display_one'], r[0])
    check('E15 saved in another tab: a change here keeps them', s and [s['SWAP_IMAGE_URL'],s['BUTTON_TEXT'],s['DOWNLOAD_HELPER_SCRIPT_IS_VALID']]==[True,'other tab',r[1]], s)
    check('E16 saved in another tab: no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_later_photo(p):
    # ---- K: opening on a later photo jumps straight to it ----
    b,ctx,pg,st=await setup(p)
    await ev(pg,f"""()=>{{window.__pos=[];const tick=()=>{{const o=document.querySelector('{OV}'),ic=o&&o.querySelector('[class*=_image_overlay_image_container]'),s=o&&o.querySelector('.image-link-container.start');
      if(o&&s&&getComputedStyle(o).display!='none'&&getComputedStyle(ic).visibility=='visible')__pos.push(Math.round(s.getBoundingClientRect().top));
      if(!window.__stop)requestAnimationFrame(tick)}};requestAnimationFrame(tick)}}""")
    await pg.click('[id="111"] a[href$="/photo/4"] img'); await ready(pg); await pg.wait_for_timeout(1500)
    pos=await ev(pg,'()=>{window.__stop=1;return __pos}'); s=await status(pg)
    check('K1 viewer opens on photo 4 of 20', s=='4 / 20', s)
    check('K2 photo 4 is in place from the first frame on (no scrolling through other photos)', pos and 0<=pos[-1]<=60 and max(pos)-min(pos)<=2, (len(pos),sorted(set(pos))[:8]))
    check('K3 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

@section
async def old_copy(p):
    # ---- O: key c copies the current photo as png ----
    b,ctx,pg,st=await setup(p)
    await ctx.grant_permissions(['clipboard-read','clipboard-write'],origin='https://x.com')
    await pg.click('[id="111"] a[href$="/photo/1"] img'); await ready(pg); await pg.wait_for_timeout(300)
    await pg.keyboard.press('j'); await moved(pg)
    await ev(pg,f"()=>{{const e=document.querySelector('{HD} .help-copy');window.__lbls=[];new MutationObserver(()=>__lbls.push(e.textContent+(e.dataset.result=='busy'?' '+getComputedStyle(e).color:''))).observe(e,{{childList:true,subtree:true,characterData:true}})}}")
    await pg.keyboard.press('c')
    try: await pg.wait_for_function(f"()=>document.querySelector('{HD} .help-copy')?.textContent=='[c]copied'",timeout=5000)
    except PlaywrightTimeoutError: pass
    lbl=await ev(pg,f"()=>document.querySelector('{HD} .help-copy')?.textContent")
    clip=await ev(pg,"""async()=>{const it=(await navigator.clipboard.read())[0];if(!it||!it.types.includes('image/png'))return it?it.types:null;
      const bmp=await createImageBitmap(await it.getType('image/png'));const c=document.createElement('canvas');c.width=bmp.width;c.height=bmp.height;const g=c.getContext('2d');g.drawImage(bmp,0,0);
      return [bmp.width,bmp.height,[...g.getImageData(5,5,1,1).data].slice(0,3)]}""")
    check('O1 key c copies the current photo (2 of 20) as png', clip and clip[0]==1600 and clip[1]==1200, clip)
    col=await ev(pg,f"()=>{{const e=document.querySelector('{HD} .help-copy');return e&&getComputedStyle(e).color}}")
    check('O2 bar shows [c]copied in the accent colour', lbl=='[c]copied' and col=='rgb(29, 155, 240)', (lbl,col))
    await until(pg,f"()=>document.querySelector('{HD} .help-copy')?.textContent=='[c]copy'")
    lbl=await ev(pg,f"()=>{{const e=document.querySelector('{HD} .help-copy');return e&&[e.textContent,getComputedStyle(e).color]}}")
    hcol=await ev(pg,f"()=>getComputedStyle(document.querySelector('{HD}')).color")
    check('O3 bar label goes back to [c]copy in the bar colour', lbl==['[c]copy',hcol], (lbl,hcol))
    await ev(pg,"()=>navigator.clipboard.writeText('keep')")
    await pg.keyboard.press('Control+c'); await pg.wait_for_timeout(800)
    txt=await ev(pg,"async()=>{try{return await navigator.clipboard.readText()}catch(e){return String(e)}}")
    check('O4 ctrl+c is left to the browser (no photo copied)', txt=='keep', txt)
    seq=await ev(pg,"()=>__lbls")
    check('O6 bar says [c]copying… the moment c is pressed (yellow, dark bar), then [c]copied, then [c]copy', seq[:3]==['[c]copying… rgb(255, 212, 0)','[c]copied','[c]copy'], seq)
    check('O5 no page errors', not st['errs'], st['errs'][:2])
    await b.close()

async def main():
  part, parts = map(int, ARGS.part.split('/'))
  if not 1 <= part <= parts: sys.exit(f'--part {ARGS.part}: no such part')
  sections = SECTIONS[part-1::parts]
  async with async_playwright() as p:
    for run in sections:
      t=time.time(); await run(p); print(f'---- {run.__name__}: {time.time()-t:.1f}s', flush=True)
  n=sum(ok for _,ok in R); print(f'\n{n}/{len(R)} passed (part {ARGS.part}: {len(sections)} of {len(SECTIONS)} sections)')
  return bool(R) and n==len(R)

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')  # labels like [c]copying… on a windows console
    IMG, GM_CONFIG = prepare()
    print('testing', SCRIPT.name, re.search(r'@version\s+(\S+)', SCRIPT.read_text(encoding='utf-8')).group(1))
    sys.exit(0 if asyncio.run(main()) else 1)
