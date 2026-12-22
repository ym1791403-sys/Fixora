{'name':'ByteForce','version':'17.0.1.0.0','category':'Services','summary':'Device diagnosis, repair guides, technicians and repair requests',
'depends':['base','web','website','mail','portal'],'data':['security/ir.model.access.csv','views/byteforce_views.xml','views/website_templates.xml','data/byteforce_data.xml'],
'assets':{'web.assets_frontend':['byteforce/static/src/css/byteforce.css','byteforce/static/src/js/byteforce.js']},
'application':True,'installable':True,'license':'LGPL-3'}
