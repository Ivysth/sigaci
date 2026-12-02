import json, os
from playwright.sync_api import sync_playwright
B="http://127.0.0.1:5000"
VP={"movil":(390,844),"tablet":(820,1180),"laptop":(1440,900)}
CRED={"ciudadano":("ana@correo.com","Ciudad2026"),"funcionario":("luis@penonome.gob.pa","Municipio2026"),"administrador":("admin@penonome.gob.pa","Municipio2026")}
res=[]
def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
def small_targets(page):
    return page.evaluate("""()=>[...document.querySelectorAll('a,button,input,select,textarea')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);
      return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&e.type!=='hidden'&&(r.height<43.5)&&!e.closest('.side:not(.open)')&&!(e.matches('a')&&e.closest('p,.sub,td,li')&&!e.closest('.nav'))}).map(e=>(e.tagName+'.'+e.className+':'+(e.textContent||e.name||'').trim().slice(0,20)+' h='+Math.round(e.getBoundingClientRect().height)))""")
with sync_playwright() as p:
    br=p.chromium.launch(executable_path=None) if False else p.chromium.launch()
    for vn,(w,h) in VP.items():
        ctx=br.new_context(viewport={"width":w,"height":h},device_scale_factor=1,has_touch=(vn!="laptop"),is_mobile=(vn=="movil"))
        pg=ctx.new_page()
        def shot(n,full=True):
            pg.wait_for_timeout(250); pg.screenshot(path=f"evidencias/capturas/{vn}_{n}.png",full_page=full)
            res.append((vn,n,overflow(pg),small_targets(pg)))
        pg.goto(B+"/acceso"); shot("01_acceso")
        for portal in CRED:
            pg.goto(f"{B}/login/{portal}"); 
            if portal=="ciudadano": shot("02_login_ciudadano")
        pg.goto(B+"/registro"); shot("03_registro_vacio")
        pg.fill("#nombre","Pedro Gil"); pg.fill("#correo","pedro@correo.com"); pg.fill("#password","pedro123"); pg.fill("#password2","pedro12"); pg.fill("#telefono","6000-1111")
        shot("04_registro_clave_debil")
        pg.fill("#password","Seguro2026a"); pg.fill("#password2","Seguro2026a"); shot("05_registro_clave_ok")
        for portal,(c,pw) in CRED.items():
            pg.goto(f"{B}/login/{portal}"); pg.fill("#correo",c); pg.fill("#password",pw); pg.click("button[type=submit]"); pg.wait_for_url("**/panel")
            if vn=="movil" or vn=="tablet": shot(f"06_panel_{portal}_cerrado")
            else: shot(f"06_panel_{portal}")
            if vn!="laptop":
                pg.click("[data-menu]"); pg.wait_for_timeout(350); shot(f"07_menu_{portal}",full=False); pg.click("#scrim") if False else pg.keyboard.press("Escape")
            if portal!="ciudadano":
                pg.goto(B+"/incidencias"); shot(f"08_incidencias_{portal}")
            else:
                pg.goto(B+"/incidencias/nueva"); shot("08_nueva_ciudadano")
            if portal=="administrador":
                pg.goto(B+"/administracion"); shot("09_admin_usuarios")
                pg.select_option("#rol","administrador"); shot("09b_admin_rol_admin")
            pg.context.clear_cookies()
        ctx.close()
    # pruebas de comportamiento
    ctx=br.new_context(viewport={"width":390,"height":844}); pg=ctx.new_page()
    pg.goto(B+"/registro"); pg.fill("#nombre","Pedro Gil"); pg.fill("#correo","pedro@correo.com")
    beh={}
    for clave in ["corta","abcdefgh1","ABCDEFGH1","Abcdefgh","Pedro12345","Seguro2026a"]:
        pg.fill("#password",clave)
        beh[clave]=dict(ok=pg.evaluate("[...document.querySelectorAll('.reglas li.ok')].map(l=>l.dataset.r)"),valida=pg.evaluate("document.querySelector('#password').checkValidity()"))
    pg.goto(B+"/login/funcionario"); pg.fill("#correo","ana@correo.com"); pg.fill("#password","Ciudad2026"); pg.click("button[type=submit]"); pg.wait_for_timeout(400)
    beh["portal_incorrecto"]=pg.inner_text(".msg")
    pg.screenshot(path="evidencias/capturas/movil_10_portal_incorrecto.png")
    br.close()
for r in res: print(r[0],r[1],"overflow=",r[2],"pequenos=",len(r[3]), r[3][:4])
print(json.dumps(beh,ensure_ascii=False,indent=1))
