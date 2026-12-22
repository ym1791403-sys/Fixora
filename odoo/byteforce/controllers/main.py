from odoo import http
from odoo.http import request
class ByteForce(http.Controller):
    @http.route(['/byteforce','/byteforce/guides'],type='http',auth='public',website=True)
    def guides(self,search=None,category=None,**kw):
        domain=[('active','=',True)]
        if search: domain += ['|',('name','ilike',search),('device','ilike',search)]
        if category: domain += [('category','ilike',category)]
        return request.render('byteforce.guides_page',{'guides':request.env['byteforce.guide'].sudo().search(domain,limit=100)})
    @http.route(['/byteforce/centers'],type='http',auth='public',website=True)
    def centers(self,city=None,**kw):
        domain=[('state','=','approved'),('verified','=',True)]
        if city: domain += [('city','ilike',city)]
        return request.render('byteforce.centers_page',{'centers':request.env['byteforce.center'].sudo().search(domain)})
    @http.route(['/byteforce/request'],type='http',auth='user',website=True,methods=['GET','POST'],csrf=True)
    def repair_request(self,**post):
        if request.httprequest.method=='POST':
            rec=request.env['byteforce.repair.request'].sudo().create({
                'partner_id':request.env.user.partner_id.id,
                'center_id':int(post['center_id']) if post.get('center_id') else False,
                'description':post.get('description'),'state':'sent'})
            return request.redirect('/my')
        return request.render('byteforce.request_page',{'centers':request.env['byteforce.center'].sudo().search([('state','=','approved')])})
