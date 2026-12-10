from odoo import api, fields, models

# Pondération du score de compatibilité, confirmée par la cheffe de projet :
# 70 % compétences, 20 % études, 10 % ville (le workflow n8n n°1 doit utiliser les mêmes).
WEIGHT_SKILLS = 70.0
WEIGHT_DEGREE = 20.0
WEIGHT_CITY = 10.0

# Seuils de décision (guide, workflow 1 étape 6)
THRESHOLD_SELECTED = 70.0   # >= 70 %  : Présélectionné
THRESHOLD_TO_STUDY = 40.0   # 40 à 69 % : À étudier ; < 40 % : Non retenu


class HrJob(models.Model):
    _inherit = 'hr.job'

    custom_skill_ids = fields.Many2many(
        'isg.stage.skill',
        'hr_job_custom_skill_rel',
        'job_id',
        'skill_id',
        string='Compétences demandées',
    )
    partner_company_id = fields.Many2one(
        'res.partner',
        string='Entreprise partenaire',
        domain=[('is_company', '=', True)],
        help="Entreprise partenaire responsable de cette offre.",
    )
    isg_min_degree_id = fields.Many2one(
        'hr.recruitment.degree',
        string="Niveau d'études minimum",
    )
    isg_city = fields.Char(string='Ville du stage')


class HrApplicant(models.Model):
    _inherit = 'hr.applicant'

    custom_skill_ids = fields.Many2many(
        'isg.stage.skill',
        'hr_applicant_custom_skill_rel',
        'applicant_id',
        'skill_id',
        string='Compétences personnalisées',
    )
    isg_city = fields.Char(string='Ville du candidat')
    isg_extracted_skills = fields.Text(
        string='Compétences extraites du CV',
        help="Texte libre écrit par le workflow n8n n°1 après analyse IA du CV.")

    # Score : calculé par Odoo, mais modifiable (le workflow n8n n°1 peut
    # l'écrire directement après l'analyse IA du CV).
    isg_matching_score = fields.Float(
        string='Score de matching (%)',
        compute='_compute_isg_matching',
        store=True,
        readonly=False,
        digits=(5, 1),
    )
    isg_matching_note = fields.Text(
        string='Détail du matching',
        compute='_compute_isg_matching',
        store=True,
        readonly=False,
    )
    isg_matching_level = fields.Selection(
        [('high', 'Élevé (≥ 70 %)'),
         ('medium', 'Moyen (40 à 69 %)'),
         ('low', 'Faible (< 40 %)')],
        string='Niveau de matching',
        compute='_compute_isg_matching_level',
        store=True,
    )
    isg_agreement_ids = fields.One2many(
        'isg.stage.agreement', 'applicant_id', string='Conventions de stage')
    isg_agreement_count = fields.Integer(
        string='Conventions', compute='_compute_isg_agreement_count')

    # ------------------------------------------------------------------
    @staticmethod
    def _isg_norm(text):
        return (text or '').strip().lower()

    @api.depends(
        'custom_skill_ids', 'job_id.custom_skill_ids',
        'type_id', 'job_id.isg_min_degree_id',
        'isg_city', 'job_id.isg_city',
    )
    def _compute_isg_matching(self):
        """Score = moyenne pondérée des critères que l'offre définit.

        - compétences (70) : part des compétences demandées que le candidat a
        - niveau d'études (20) : niveau du candidat >= niveau minimum
        - ville (10) : même ville que l'offre
        Un critère que l'offre ne définit pas est ignoré (le total est
        ramené à 100 sur les critères restants).
        """
        for rec in self:
            job = rec.job_id
            total_weight = 0.0
            earned = 0.0
            notes = []

            wanted = set(job.custom_skill_ids.ids)
            if wanted:
                common = wanted & set(rec.custom_skill_ids.ids)
                total_weight += WEIGHT_SKILLS
                earned += WEIGHT_SKILLS * len(common) / len(wanted)
                notes.append("Compétences : %d/%d en commun" % (len(common), len(wanted)))

            if job.isg_min_degree_id:
                total_weight += WEIGHT_DEGREE
                ok = bool(rec.type_id) and rec.type_id.sequence >= job.isg_min_degree_id.sequence
                earned += WEIGHT_DEGREE if ok else 0.0
                notes.append("Études : %s" % ("niveau suffisant" if ok else "niveau insuffisant"))

            if self._isg_norm(job.isg_city):
                total_weight += WEIGHT_CITY
                ok = self._isg_norm(rec.isg_city) == self._isg_norm(job.isg_city)
                earned += WEIGHT_CITY if ok else 0.0
                notes.append("Ville : %s" % ("identique" if ok else "différente"))

            if total_weight:
                rec.isg_matching_score = round(earned * 100.0 / total_weight, 1)
                rec.isg_matching_note = " | ".join(notes)
            else:
                rec.isg_matching_score = 0.0
                rec.isg_matching_note = "Aucun critère défini sur l'offre."

    @api.depends('isg_matching_score')
    def _compute_isg_matching_level(self):
        for rec in self:
            score = rec.isg_matching_score or 0.0
            if score >= THRESHOLD_SELECTED:
                rec.isg_matching_level = 'high'
            elif score >= THRESHOLD_TO_STUDY:
                rec.isg_matching_level = 'medium'
            else:
                rec.isg_matching_level = 'low'

    def _compute_isg_agreement_count(self):
        data = self.env['isg.stage.agreement']._read_group(
            [('applicant_id', 'in', self.ids)], ['applicant_id'], ['__count'])
        counts = {applicant.id: count for applicant, count in data}
        for rec in self:
            rec.isg_agreement_count = counts.get(rec.id, 0)

    # ------------------------------------------------------------------
    def action_isg_recompute_matching(self):
        """Bouton : recalcule le score à partir des compétences, études, ville."""
        self._compute_isg_matching()
        return True

    def action_isg_create_agreement(self):
        """Bouton : ouvre une convention de stage pré-remplie pour ce candidat."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Convention de stage',
            'res_model': 'isg.stage.agreement',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_applicant_id': self.id,
                'default_job_id': self.job_id.id,
            },
        }

    def action_isg_view_agreements(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Conventions de stage',
            'res_model': 'isg.stage.agreement',
            'view_mode': 'list,form',
            'domain': [('applicant_id', '=', self.id)],
            'context': {'default_applicant_id': self.id},
        }
