from odoo import api, fields, models


class IsgStageSkill(models.Model):
    _name = 'isg.stage.skill'
    _description = 'Compétence des candidats'
    _order = 'name'

    name = fields.Char(string='Nom de la compétence', required=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Actif', default=True)
    color = fields.Integer(string='Couleur')

    job_count = fields.Integer(
        string="Offres concernées", compute='_compute_usage_counts')
    applicant_count = fields.Integer(
        string="Candidats concernés", compute='_compute_usage_counts')

    @api.depends('name')
    def _compute_usage_counts(self):
        # sudo : le comptage ne doit pas dépendre des droits de recrutement
        Job = self.env['hr.job'].sudo()
        Applicant = self.env['hr.applicant'].sudo()
        for skill in self:
            skill.job_count = Job.search_count(
                [('custom_skill_ids', 'in', skill.id)])
            skill.applicant_count = Applicant.search_count(
                [('custom_skill_ids', 'in', skill.id)])
