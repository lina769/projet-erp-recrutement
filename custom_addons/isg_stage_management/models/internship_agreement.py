import logging

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

# Paramètres système (Paramètres > Technique > Paramètres système)
PARAM_WEBHOOK_URL = 'isg_stage_management.n8n_webhook_url'
DEFAULT_WEBHOOK_URL = 'http://n8n:5678/webhook/generer-convention'
PARAM_SIGNED_WEBHOOK_URL = 'isg_stage_management.n8n_signed_webhook_url'
DEFAULT_SIGNED_WEBHOOK_URL = 'http://n8n:5678/webhook/convention-signee'
WEBHOOK_TIMEOUT = 30


class IsgStageAgreement(models.Model):
    _name = 'isg.stage.agreement'
    _description = 'Convention de stage'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        string='Référence de la convention',
        required=True, copy=False, readonly=True, default='Nouvelle convention',
    )
    applicant_id = fields.Many2one(
        'hr.applicant', string='Candidat', required=True,
        tracking=True, ondelete='restrict', index=True)
    job_id = fields.Many2one(
        'hr.job', string='Offre de stage', required=True,
        compute='_compute_job_id', store=True, readonly=False,
        tracking=True, index=True)
    partner_company_id = fields.Many2one(
        'res.partner', string='Entreprise partenaire',
        related='job_id.partner_company_id', store=True, index=True)

    applicant_partner_id = fields.Many2one(
        'res.partner', string='Contact du candidat',
        related='applicant_id.partner_id', store=True, index=True)
    candidate_name = fields.Char(related='applicant_id.partner_name', string='Nom du candidat')
    candidate_email = fields.Char(related='applicant_id.email_from', string='E-mail du candidat')

    responsable_id = fields.Many2one(
        'res.users', string='Responsable',
        default=lambda self: self.env.user, tracking=True,
        help="Responsable du suivi de cette convention côté école.")
    subject = fields.Char(string='Sujet du stage', required=True, tracking=True)
    start_date = fields.Date(string='Date de début', required=True, tracking=True)
    end_date = fields.Date(string='Date de fin', required=True, tracking=True)
    duration_days = fields.Integer(string='Durée (jours)', compute='_compute_duration_days')
    supervisor = fields.Char(string='Encadrant')
    supervisor_email = fields.Char(string="E-mail de l'encadrant")

    state = fields.Selection(
        [('draft', 'Brouillon'),
         ('sent', 'Envoyée'),
         ('signed', 'Signée'),
         ('completed', 'Terminée')],
        string='État', default='draft', required=True,
        tracking=True, copy=False, index=True)
    sent_date = fields.Datetime(string="Date d'envoi", readonly=True, copy=False)
    signed_date = fields.Date(string='Date de signature', copy=False)

    matching_score = fields.Float(
        string='Score de matching (%)',
        related='applicant_id.isg_matching_score', store=True, digits=(5, 1))
    attachment_count = fields.Integer(
        string='Documents', compute='_compute_attachment_count')

    # ------------------------------------------------------------------
    # Calculs et contraintes
    # ------------------------------------------------------------------
    @api.depends('applicant_id')
    def _compute_job_id(self):
        for rec in self:
            if rec.applicant_id.job_id:
                rec.job_id = rec.applicant_id.job_id
            elif not rec.job_id:
                rec.job_id = False

    @api.depends('start_date', 'end_date')
    def _compute_duration_days(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date >= rec.start_date:
                rec.duration_days = (rec.end_date - rec.start_date).days + 1
            else:
                rec.duration_days = 0

    def _compute_attachment_count(self):
        data = self.env['ir.attachment']._read_group(
            [('res_model', '=', self._name), ('res_id', 'in', self.ids)],
            ['res_id'], ['__count'])
        counts = dict(data)
        for rec in self:
            rec.attachment_count = counts.get(rec.id, 0)

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for rec in self:
            if rec.start_date and rec.end_date and rec.end_date < rec.start_date:
                raise ValidationError(_(
                    "La date de fin du stage doit être postérieure ou égale à la date de début."))

    # ------------------------------------------------------------------
    # CRUD : référence automatique (CONV/2026/0001)
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # L'offre se déduit de la candidature si elle n'est pas fournie
            # (appel API, workflow n8n...) : la colonne est obligatoire en base.
            if not vals.get('job_id') and vals.get('applicant_id'):
                applicant = self.env['hr.applicant'].browse(vals['applicant_id'])
                vals['job_id'] = applicant.job_id.id
            if not vals.get('name') or vals['name'] in ('Nouvelle convention', '/'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'isg.stage.agreement') or 'Nouvelle convention'
        return super().create(vals_list)

    def unlink(self):
        if any(rec.state in ('signed', 'completed') for rec in self):
            raise UserError(_("Une convention signée ou terminée ne peut pas être supprimée."))
        return super().unlink()

    # ------------------------------------------------------------------
    # Passerelle n8n
    # ------------------------------------------------------------------
    def _get_missing_fields(self):
        """Liste des informations à compléter avant de générer la convention."""
        self.ensure_one()
        missing = []
        if not self.applicant_id:
            missing.append(_("Candidat"))
        if not self.candidate_email:
            missing.append(_("E-mail du candidat"))
        if not self.job_id:
            missing.append(_("Offre de stage"))
        if not self.partner_company_id:
            missing.append(_("Entreprise partenaire (sur l'offre de stage)"))
        if not self.subject:
            missing.append(_("Sujet du stage"))
        if not self.start_date:
            missing.append(_("Date de début"))
        if not self.end_date:
            missing.append(_("Date de fin"))
        if not self.supervisor:
            missing.append(_("Encadrant"))
        return missing

    @api.model
    def format_address(self, partner):
        """Adresse sur une ligne, sans lignes vides (public : utilisé par le rapport QWeb)."""
        if not partner:
            return ''
        lines = (partner._display_address(without_company=True) or '').split('\n')
        parts = [' '.join(line.split()) for line in lines]
        return ', '.join(part for part in parts if part)

    def _prepare_webhook_payload(self):
        """Données envoyées au workflow n8n n°2 (format plat, simple à lire dans n8n)."""
        self.ensure_one()
        company = self.partner_company_id
        applicant = self.applicant_id
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        return {
            'agreement_id': self.id,
            'reference': self.name,
            'state': self.state,
            # candidat
            'candidate': applicant.partner_name or applicant.display_name or '',
            'candidate_email': applicant.email_from or '',
            'candidate_phone': applicant.partner_phone or '',
            'candidate_city': applicant.isg_city or '',
            'candidate_degree': applicant.type_id.name or '',
            # entreprise
            'company': company.name or '',
            'company_email': company.email or '',
            'company_phone': company.phone or '',
            'company_address': self.format_address(company),
            # offre et stage
            'job': self.job_id.name or '',
            'job_id': self.job_id.id,
            'subject': self.subject or '',
            'start_date': fields.Date.to_string(self.start_date) if self.start_date else '',
            'end_date': fields.Date.to_string(self.end_date) if self.end_date else '',
            'duration_days': self.duration_days,
            'supervisor': self.supervisor or '',
            'supervisor_email': self.supervisor_email or '',
            'responsable': self.responsable_id.name or '',
            'responsable_email': self.responsable_id.email or '',
            'matching_score': self.matching_score,
            'odoo_url': base_url,
        }

    def action_generate_agreement(self):
        """Bouton « Générer la convention » : appelle le webhook du workflow n8n n°2."""
        self.ensure_one()
        if self.state not in ('draft', 'sent'):
            raise UserError(_("Seule une convention en brouillon ou envoyée peut être (re)générée."))

        missing = self._get_missing_fields()
        if missing:
            raise UserError(_(
                "Complétez ces informations avant de générer la convention :\n- %s",
                "\n- ".join(missing)))

        url = self.env['ir.config_parameter'].sudo().get_param(
            PARAM_WEBHOOK_URL, DEFAULT_WEBHOOK_URL)
        payload = self._prepare_webhook_payload()

        try:
            response = requests.post(url, json=payload, timeout=WEBHOOK_TIMEOUT)
        except requests.exceptions.RequestException as error:
            _logger.warning("Appel n8n impossible (%s) : %s", url, error)
            raise UserError(_(
                "Impossible de contacter n8n (%(url)s).\n"
                "Vérifiez que le conteneur n8n tourne (docker compose ps).\n"
                "Détail : %(error)s", url=url, error=error))

        if response.status_code == 404:
            raise UserError(_(
                "Le webhook n8n n'est pas en écoute (erreur 404).\n"
                "Ouvrez le workflow n°2 dans n8n et activez-le (bouton « Active »).\n"
                "URL appelée : %s", url))
        if not response.ok:
            raise UserError(_(
                "n8n a répondu par une erreur (code %(code)s).\nDétail : %(detail)s",
                code=response.status_code, detail=(response.text or '')[:300]))

        try:
            answer = response.json()
        except ValueError:
            answer = {}
        if not isinstance(answer, dict):
            answer = {}

        # Cas : n8n signale des informations manquantes (étape 9 du workflow)
        if answer.get('status') == 'missing':
            fields_list = answer.get('missing_fields') or []
            self.message_post(body=_(
                "n8n demande des informations complémentaires : %s",
                ", ".join(str(f) for f in fields_list) or _("non précisées")))
            raise UserError(_(
                "n8n signale des informations manquantes :\n- %s",
                "\n- ".join(str(f) for f in fields_list) or _("non précisées")))

        # n8n confirme explicitement la fin du traitement : on passe à « Envoyée »
        if answer.get('status') == 'ok' and self.state == 'draft':
            self.write({'state': 'sent', 'sent_date': fields.Datetime.now()})
        self.message_post(body=_("Génération de la convention demandée au workflow n8n."))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Succès"),
                'message': _("Les informations de la convention ont été envoyées à n8n."),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    # ------------------------------------------------------------------
    # Changements d'état
    # ------------------------------------------------------------------
    def action_mark_sent(self):
        self.filtered(lambda r: r.state == 'draft').write(
            {'state': 'sent', 'sent_date': fields.Datetime.now()})

    def action_mark_signed(self):
        for rec in self:
            if rec.state != 'sent':
                raise UserError(_("Seule une convention envoyée peut être marquée comme signée."))
        self.write({'state': 'signed', 'signed_date': fields.Date.context_today(self)})
        for rec in self:
            rec._notify_n8n_signed()

    def _notify_n8n_signed(self):
        """Prévient le workflow n8n n°2 que la convention est signée.

        Au mieux : si n8n est éteint ou répond une erreur, la signature reste
        enregistrée et un message est ajouté dans le chatter.
        """
        self.ensure_one()
        url = self.env['ir.config_parameter'].sudo().get_param(
            PARAM_SIGNED_WEBHOOK_URL, DEFAULT_SIGNED_WEBHOOK_URL)
        payload = self._prepare_webhook_payload()
        payload['signed_date'] = fields.Date.to_string(self.signed_date) if self.signed_date else ''
        try:
            response = requests.post(url, json=payload, timeout=WEBHOOK_TIMEOUT)
            if not response.ok:
                raise requests.exceptions.RequestException(
                    "code %s" % response.status_code)
        except requests.exceptions.RequestException as error:
            _logger.warning("Webhook n8n « signée » impossible (%s) : %s", url, error)
            self.message_post(body=_(
                "Convention signée, mais n8n n'a pas pu être prévenu (%s).", error))
            return False
        self.message_post(body=_("n8n a été prévenu de la signature de la convention."))
        return True

    def action_generer_pdf(self):
        """Génère le PDF de la convention et le joint à l'enregistrement.

        Méthode publique, appelable en RPC (n8n) : retourne l'identifiant de la
        pièce jointe créée et son nom de fichier.
        """
        self.ensure_one()
        report = self.env.ref('isg_stage_management.action_report_isg_stage_agreement')
        pdf, _fmt = report._render_qweb_pdf(report.report_name, self.ids)
        filename = '%s.pdf' % (self.name or 'convention').replace('/', '-')
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'raw': pdf,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })
        return {'attachment_id': attachment.id, 'filename': filename}

    def action_mark_completed(self):
        for rec in self:
            if rec.state != 'signed':
                raise UserError(_("Seule une convention signée peut être marquée comme terminée."))
        self.write({'state': 'completed'})

    def action_reset_draft(self):
        for rec in self:
            if rec.state == 'completed':
                raise UserError(_("Une convention terminée ne peut pas revenir en brouillon."))
        self.write({'state': 'draft', 'sent_date': False, 'signed_date': False})

    def action_view_attachments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Documents"),
            'res_model': 'ir.attachment',
            'view_mode': 'list,form',
            'domain': [('res_model', '=', self._name), ('res_id', '=', self.id)],
            'context': {'default_res_model': self._name, 'default_res_id': self.id},
        }
