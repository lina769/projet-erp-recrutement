from odoo import _, http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal


class IsgStagePortal(CustomerPortal):
    """Portail des entreprises partenaires (offres, candidats) et conventions."""

    # ------------------------------------------------------------------
    # Outils
    # ------------------------------------------------------------------
    def _isg_company_partner(self):
        return request.env.user.partner_id.commercial_partner_id

    def _isg_company_offers(self):
        """Offres dont l'entreprise partenaire est celle de l'utilisateur."""
        return request.env['hr.job'].sudo().search(
            [('partner_company_id', '=', self._isg_company_partner().id)],
            order='name')

    def _isg_get_offer(self, job_id):
        """Retourne l'offre si elle appartient à l'entreprise de l'utilisateur."""
        job = request.env['hr.job'].sudo().browse(job_id).exists()
        if not job or job.partner_company_id != self._isg_company_partner():
            raise AccessError(_("Cette offre n'appartient pas à votre entreprise."))
        return job

    def _isg_applicants(self, offers):
        return request.env['hr.applicant'].sudo().search(
            [('job_id', 'in', offers.ids)],
            order='isg_matching_score desc, id desc')

    # ------------------------------------------------------------------
    # Accueil du portail : compteurs
    # ------------------------------------------------------------------
    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'stage_offer_count' in counters:
            values['stage_offer_count'] = len(self._isg_company_offers())
        if 'stage_agreement_count' in counters:
            values['stage_agreement_count'] = request.env[
                'isg.stage.agreement'].search_count([])
        return values

    # ------------------------------------------------------------------
    # Offres
    # ------------------------------------------------------------------
    @http.route('/my/stage/offers', type='http', auth='user', website=True)
    def my_stage_offers(self, **kwargs):
        offers = self._isg_company_offers()
        return request.render('isg_stage_management.portal_stage_offers', {
            'offers': offers,
            'page_name': 'stage_offers',
        })

    @http.route('/my/stage/offers/<int:job_id>', type='http', auth='user',
                website=True)
    def my_stage_offer_detail(self, job_id, saved=None, **kwargs):
        try:
            job = self._isg_get_offer(job_id)
        except AccessError:
            return request.redirect('/my/stage/offers')
        env = request.env
        return request.render('isg_stage_management.portal_stage_offer_detail', {
            'offer': job,
            'applicants': self._isg_applicants(job),
            'degrees': env['hr.recruitment.degree'].sudo().search([]),
            'saved': bool(saved),
            'page_name': 'stage_offers',
        })

    @http.route('/my/stage/offers/<int:job_id>/update', type='http',
                auth='user', website=True, methods=['POST'])
    def my_stage_offer_update(self, job_id, **post):
        try:
            job = self._isg_get_offer(job_id)
        except AccessError:
            return request.redirect('/my/stage/offers')

        vals = {}
        name = (post.get('name') or '').strip()
        if name:
            vals['name'] = name[:200]
        vals['isg_city'] = (post.get('isg_city') or '').strip()[:100]
        try:
            vals['no_of_recruitment'] = max(1, int(post.get('no_of_recruitment') or 1))
        except ValueError:
            pass
        degree = post.get('isg_min_degree_id')
        if degree and degree.isdigit():
            if request.env['hr.recruitment.degree'].sudo().browse(int(degree)).exists():
                vals['isg_min_degree_id'] = int(degree)
        elif degree == '':
            vals['isg_min_degree_id'] = False
        job.write(vals)
        return request.redirect('/my/stage/offers/%d?saved=1' % job.id)

    # ------------------------------------------------------------------
    # Candidats de l'entreprise
    # ------------------------------------------------------------------
    @http.route('/my/stage/applicants', type='http', auth='user', website=True)
    def my_stage_applicants(self, **kwargs):
        offers = self._isg_company_offers()
        return request.render('isg_stage_management.portal_stage_applicants', {
            'applicants': self._isg_applicants(offers),
            'page_name': 'stage_applicants',
        })

    # ------------------------------------------------------------------
    # Conventions (entreprise concernée ou étudiant concerné)
    # ------------------------------------------------------------------
    @http.route('/my/stage/agreements', type='http', auth='user', website=True)
    def my_stage_agreements(self, **kwargs):
        # Les règles d'accès (ir.rule) limitent déjà aux conventions de l'utilisateur ;
        # sudo() ensuite : le gabarit lit l'offre (hr.job), interdite au portail.
        agreements = request.env['isg.stage.agreement'].search([]).sudo()
        return request.render('isg_stage_management.portal_stage_agreements', {
            'agreements': agreements,
            'page_name': 'stage_agreements',
        })

    @http.route('/my/stage/agreements/<int:agreement_id>/pdf', type='http',
                auth='user', website=True)
    def my_stage_agreement_pdf(self, agreement_id, **kwargs):
        try:
            agreement = request.env['isg.stage.agreement'].browse(agreement_id)
            agreement.check_access('read')
        except (AccessError, MissingError):
            return request.redirect('/my/stage/agreements')
        report = request.env.ref(
            'isg_stage_management.action_report_isg_stage_agreement').sudo()
        pdf, _fmt = report._render_qweb_pdf(report.report_name, [agreement.id])
        filename = (agreement.name or 'convention').replace('/', '-')
        return request.make_response(pdf, headers=[
            ('Content-Type', 'application/pdf'),
            ('Content-Length', len(pdf)),
            ('Content-Disposition', 'attachment; filename="%s.pdf"' % filename),
        ])
