from odoo import api, fields, models
class Device(models.Model):
    _name='byteforce.device'; _description='Registered Device'; _inherit=['mail.thread']
    name=fields.Char(required=True); partner_id=fields.Many2one('res.partner',required=True)
    category=fields.Char(); brand=fields.Char(); model_name=fields.Char(); serial=fields.Char(); purchase_date=fields.Date()
class Guide(models.Model):
    _name='byteforce.guide'; _description='Repair Guide'
    name=fields.Char(required=True); category=fields.Char(index=True); device=fields.Char(index=True)
    difficulty=fields.Selection([('easy','Easy'),('medium','Medium'),('hard','Hard')],default='medium')
    tools=fields.Text(); safety=fields.Text(); steps=fields.Html(); source_url=fields.Char(); active=fields.Boolean(default=True)
class Center(models.Model):
    _name='byteforce.center'; _description='Maintenance Center'; _inherit=['mail.thread']
    name=fields.Char(required=True); partner_id=fields.Many2one('res.partner')
    city=fields.Char(index=True); address=fields.Char(); phone=fields.Char(); whatsapp=fields.Char()
    latitude=fields.Float(digits=(10,7)); longitude=fields.Float(digits=(10,7))
    specialties=fields.Char(); experience_years=fields.Integer(); verified=fields.Boolean()
    state=fields.Selection([('pending','Pending'),('approved','Approved'),('suspended','Suspended'),('rejected','Rejected')],default='pending')
    review_ids=fields.One2many('byteforce.review','center_id'); rating=fields.Float(compute='_compute_rating',store=True)
    @api.depends('review_ids.rating')
    def _compute_rating(self):
        for r in self: r.rating=sum(r.review_ids.mapped('rating'))/len(r.review_ids) if r.review_ids else 0
class Diagnosis(models.Model):
    _name='byteforce.diagnosis'; _description='Diagnosis'; _inherit=['mail.thread']
    name=fields.Char(default='Diagnosis',required=True); partner_id=fields.Many2one('res.partner')
    device_id=fields.Many2one('byteforce.device'); category=fields.Char(); brand=fields.Char(); model_name=fields.Char()
    fault=fields.Char(); description=fields.Text(); severity=fields.Selection([('low','Low'),('moderate','Moderate'),('high','High'),('critical','Critical')],default='moderate')
    result=fields.Text(); guide_id=fields.Many2one('byteforce.guide'); feedback=fields.Selection([('accurate','Accurate'),('inaccurate','Inaccurate')])
class RepairRequest(models.Model):
    _name='byteforce.repair.request'; _description='Repair Request'; _inherit=['mail.thread','mail.activity.mixin']
    name=fields.Char(default='New',required=True,copy=False); partner_id=fields.Many2one('res.partner',required=True)
    center_id=fields.Many2one('byteforce.center'); diagnosis_id=fields.Many2one('byteforce.diagnosis')
    device_id=fields.Many2one('byteforce.device'); description=fields.Text(); appointment=fields.Datetime()
    state=fields.Selection([('draft','Draft'),('sent','Sent'),('accepted','Accepted'),('in_progress','In Progress'),('done','Done'),('cancelled','Cancelled')],default='draft',tracking=True)
    @api.model_create_multi
    def create(self,vals):
        for v in vals:
            if v.get('name','New')=='New': v['name']=self.env['ir.sequence'].next_by_code('byteforce.repair.request') or 'New'
        return super().create(vals)
class Review(models.Model):
    _name='byteforce.review'; _description='Review'
    center_id=fields.Many2one('byteforce.center',required=True); partner_id=fields.Many2one('res.partner')
    request_id=fields.Many2one('byteforce.repair.request'); rating=fields.Integer(default=5); comment=fields.Text()
class Message(models.Model):
    _name='byteforce.request.message'; _description='Request Message'
    request_id=fields.Many2one('byteforce.repair.request',required=True); partner_id=fields.Many2one('res.partner'); body=fields.Text(required=True)
