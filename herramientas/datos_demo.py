import os, sys
os.environ["SIGACI_DB_NAME"]="sigaci_demo"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pymysql, app as S, db
c=S.app.config
con=pymysql.connect(host=c["DB_HOST"],port=c["DB_PORT"],user=c["DB_USER"],password=c["DB_PASSWORD"]); con.cursor().execute("DROP DATABASE IF EXISTS sigaci_demo"); con.close()
with S.app.app_context():
    db.init_db()
    S.crear_usuario("Marta Administradora","admin@penonome.gob.pa","Municipio2026","administrador")
    S.crear_usuario("Luis Obras","luis@penonome.gob.pa","Municipio2026","funcionario",None,None,1)
    ana=S.crear_usuario("Ana Pérez","ana@correo.com","Ciudad2026","ciudadano","6123-4567","8-100-200")
    datos=[("Baches y Pavimentación","Calle 5, frente a la escuela","Hueco grande en la vía",8.5167,-80.3567),
           ("Luminaria Apagada","Av. Central","Poste sin luz desde hace una semana",8.5190,-80.3540),
           ("Acumulación de Basura","Barrio Nuevo","Escombros en la esquina",8.5130,-80.3600),
           ("Fuga de Agua Potable","Calle 3","Fuga constante en la acera",8.5150,-80.3510)]
    ids=[S.registrar_incidencia(ana,cat,d,u,"Alta" if i==0 else "Media",la,lo)[0] for i,(cat,d,u,la,lo) in enumerate(datos)]
    adm=db.consulta("SELECT * FROM usuarios WHERE rol='administrador'",uno=True)
    inc=db.consulta(S.SELECT_INC+"WHERE i.id_incidencia=%s",(ids[0],),uno=True)
    S.cambiar_estado(inc,"En proceso","Cuadrilla asignada",adm)
print("sembrado")
