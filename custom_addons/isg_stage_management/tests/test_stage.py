from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


def _fake_response(status=200, json_data=None, text=''):
    resp = MagicMock()
    resp.status_code = status
    resp.ok = status < 400
    resp.text = text
    if json_data is None:
        resp.json.side_effect = ValueError('no json')
    else:
        resp.json.return_value = json_data
    return resp


@tagged('post_install', '-at_install')
class TestIsgStage(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Skill = cls.env['isg.stage.skill']
        cls.py = Skill.create({'name': 'T-Python'})
        cls.sql = Skill.create({'name': 'T-SQL'})
        cls.odoo = Skill.create({'name': 'T-Odoo'})
        cls.degree_bac = cls.env['hr.recruitment.degree'].create({'name': 'T-Bac', 'sequence': 10})
        cls.degree_master = cls.env['hr.recruitment.degree'].create({'name': 'T-Master', 'sequence': 30})
        cls.company = cls.env['res.partner'].create({
            'name': 'Entreprise Test', 'is_company': True, 'email': 'rh@test.tn',
            'city': 'Sousse'})
        cls.job = cls.env['hr.job'].create({
            'name': 'Stage Dev',
            'partner_company_id': cls.company.id,
            'custom_skill_ids': [(6, 0, [cls.py.id, cls.sql.id, cls.odoo.id])],
            'isg_min_degree_id': cls.degree_bac.id,
            'isg_city': 'Sousse',
        })
        cls.applicant = cls.env['hr.applicant'].create({
            'partner_name': 'Ali Test', 'email_from': 'ali@test.tn',
            'job_id': cls.job.id})

    def _agreement(self, **kw):
        vals = {
            'applicant_id': self.applicant.id,
            'subject': 'Plateforme de recrutement',
            'start_date': '2027-02-01', 'end_date': '2027-06-30',
            'supervisor': 'M. Encadrant',
        }
        vals.update(kw)
        return self.env['isg.stage.agreement'].create(vals)

    # ---------------- matching ----------------
    def test_score_partial_then_full(self):
        # aucune compétence, pas d'études, pas de ville -> 0 %
        self.assertEqual(self.applicant.isg_matching_score, 0.0)
        self.assertEqual(self.applicant.isg_matching_level, 'low')
        # 2 compétences sur 3 : 70 * 2/3 = 46,67 sur 100 -> 46,7 %
        self.applicant.custom_skill_ids = [(6, 0, [self.py.id, self.sql.id])]
        self.assertEqual(self.applicant.isg_matching_score, 46.7)
        self.assertEqual(self.applicant.isg_matching_level, 'medium')
        # + études suffisantes (20) + même ville (10, casse et espaces ignorés)
        # -> 46,67 + 20 + 10 = 76,67 -> 76,7 %
        self.applicant.write({'type_id': self.degree_master.id, 'isg_city': ' sousse '})
        self.assertEqual(self.applicant.isg_matching_score, 76.7)
        self.assertEqual(self.applicant.isg_matching_level, 'high')

    def test_score_degree_insufficient(self):
        job = self.job.copy({'name': 'Stage Master', 'isg_min_degree_id': self.degree_master.id})
        app = self.env['hr.applicant'].create({
            'partner_name': 'Sara', 'job_id': job.id,
            'type_id': self.degree_bac.id, 'isg_city': 'Sousse',
            'custom_skill_ids': [(6, 0, [self.py.id, self.sql.id, self.odoo.id])]})
        # 70 (compétences) + 0 (études) + 10 (ville) = 80
        self.assertEqual(app.isg_matching_score, 80.0)

    def test_score_ignores_undefined_criteria(self):
        job = self.env['hr.job'].create({
            'name': 'Stage skills only', 'custom_skill_ids': [(6, 0, [self.py.id])]})
        app = self.env['hr.applicant'].create({
            'partner_name': 'Omar', 'job_id': job.id,
            'custom_skill_ids': [(6, 0, [self.py.id])]})
        self.assertEqual(app.isg_matching_score, 100.0)
        empty_job = self.env['hr.job'].create({'name': 'Stage vide'})
        app2 = self.env['hr.applicant'].create({'partner_name': 'X', 'job_id': empty_job.id})
        self.assertEqual(app2.isg_matching_score, 0.0)

    def test_score_weights_70_20_10(self):
        # chaque critère seul, avec les trois critères définis sur l'offre
        only_skills = self.env['hr.applicant'].create({
            'partner_name': 'S', 'job_id': self.job.id,
            'custom_skill_ids': [(6, 0, [self.py.id, self.sql.id, self.odoo.id])]})
        self.assertEqual(only_skills.isg_matching_score, 70.0)
        only_degree = self.env['hr.applicant'].create({
            'partner_name': 'D', 'job_id': self.job.id, 'type_id': self.degree_master.id})
        self.assertEqual(only_degree.isg_matching_score, 20.0)
        only_city = self.env['hr.applicant'].create({
            'partner_name': 'C', 'job_id': self.job.id, 'isg_city': 'Sousse'})
        self.assertEqual(only_city.isg_matching_score, 10.0)

    def test_score_can_be_written_by_n8n(self):
        self.applicant.write({'isg_matching_score': 91.5})
        self.assertEqual(self.applicant.isg_matching_score, 91.5)
        self.assertEqual(self.applicant.isg_matching_level, 'high')

    # ---------------- convention ----------------
    def test_agreement_defaults_and_sequence(self):
        ag = self._agreement()
        self.assertTrue(ag.name.startswith('CONV/'), ag.name)
        self.assertEqual(ag.state, 'draft')
        self.assertEqual(ag.job_id, self.job)
        self.assertEqual(ag.partner_company_id, self.company)
        self.assertEqual(ag.duration_days, 150)
        self.assertNotEqual(ag.name, self._agreement().name)

    def test_agreement_dates_constraint(self):
        with self.assertRaises(ValidationError):
            self._agreement(start_date='2027-07-01', end_date='2027-06-01')

    def test_agreement_workflow_states(self):
        ag = self._agreement()
        with self.assertRaises(UserError):
            ag.action_mark_signed()          # pas encore envoyée
        ag.action_mark_sent()
        self.assertEqual(ag.state, 'sent')
        self.assertTrue(ag.sent_date)
        with patch('requests.post', return_value=_fake_response(200, {})):
            ag.action_mark_signed()
        self.assertEqual(ag.state, 'signed')
        self.assertTrue(ag.signed_date)
        with self.assertRaises(UserError):
            ag.unlink()                      # signée : suppression interdite
        ag.action_mark_completed()
        self.assertEqual(ag.state, 'completed')
        with self.assertRaises(UserError):
            ag.action_reset_draft()

    def test_generate_requires_complete_data(self):
        ag = self._agreement(supervisor=False)
        with patch('requests.post') as post:
            with self.assertRaises(UserError) as ctx:
                ag.action_generate_agreement()
            self.assertIn('Encadrant', str(ctx.exception))
            post.assert_not_called()

    def test_generate_calls_webhook_with_payload(self):
        ag = self._agreement()
        with patch('requests.post', return_value=_fake_response(200, {'message': 'Workflow was started'})) as post:
            result = ag.action_generate_agreement()
        url = post.call_args.args[0]
        payload = post.call_args.kwargs['json']
        self.assertEqual(url, 'http://n8n:5678/webhook/generer-convention')
        self.assertEqual(payload['agreement_id'], ag.id)
        self.assertEqual(payload['candidate'], 'Ali Test')
        self.assertEqual(payload['candidate_email'], 'ali@test.tn')
        self.assertEqual(payload['company'], 'Entreprise Test')
        self.assertEqual(payload['start_date'], '2027-02-01')
        self.assertEqual(result['tag'], 'display_notification')
        self.assertEqual(ag.state, 'draft')   # n8n n'a pas confirmé : l'état ne bouge pas

    def test_generate_status_ok_marks_sent(self):
        ag = self._agreement()
        with patch('requests.post', return_value=_fake_response(200, {'status': 'ok'})):
            ag.action_generate_agreement()
        self.assertEqual(ag.state, 'sent')

    def test_generate_missing_fields_answer(self):
        ag = self._agreement()
        answer = {'status': 'missing', 'missing_fields': ['IBAN', 'Tuteur']}
        with patch('requests.post', return_value=_fake_response(200, answer)):
            with self.assertRaises(UserError) as ctx:
                ag.action_generate_agreement()
        self.assertIn('IBAN', str(ctx.exception))

    def test_generate_webhook_errors(self):
        ag = self._agreement()
        with patch('requests.post', side_effect=requests.exceptions.ConnectionError('refusé')):
            with self.assertRaises(UserError) as ctx:
                ag.action_generate_agreement()
        self.assertIn('Impossible de contacter n8n', str(ctx.exception))
        with patch('requests.post', return_value=_fake_response(404)):
            with self.assertRaises(UserError) as ctx:
                ag.action_generate_agreement()
        self.assertIn('404', str(ctx.exception))
        with patch('requests.post', return_value=_fake_response(500, text='boom')):
            with self.assertRaises(UserError):
                ag.action_generate_agreement()

    def test_webhook_url_is_configurable(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'isg_stage_management.n8n_webhook_url', 'http://n8n:5678/webhook-test/generer-convention')
        ag = self._agreement()
        with patch('requests.post', return_value=_fake_response(200, {})) as post:
            ag.action_generate_agreement()
        self.assertTrue(post.call_args.args[0].endswith('/webhook-test/generer-convention'))

    def test_pdf_report_renders(self):
        ag = self._agreement()
        html = self.env['ir.actions.report']._render_qweb_html(
            'isg_stage_management.report_isg_stage_agreement', ag.ids)[0]
        text = html.decode()
        self.assertIn('CONVENTION DE STAGE', text)
        self.assertIn('Entreprise Test', text)
        self.assertIn('Ali Test', text)

    # ---------------- sécurité ----------------
    def test_admin_is_manager(self):
        admin = self.env.ref('base.user_admin')
        self.assertTrue(admin.has_group('isg_stage_management.group_isg_stage_manager'))
        self._agreement().with_user(admin).read(['name'])

    def test_portal_user_sees_only_own_agreements(self):
        other_company = self.env['res.partner'].create({'name': 'Autre SA', 'is_company': True})
        other_job = self.env['hr.job'].create({'name': 'Autre offre', 'partner_company_id': other_company.id})
        other_app = self.env['hr.applicant'].create({'partner_name': 'Zed', 'job_id': other_job.id})
        mine = self._agreement()
        theirs = self._agreement(applicant_id=other_app.id, job_id=other_job.id)

        portal_user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Contact Entreprise', 'login': 'contact_entreprise@test.tn',
            'email': 'contact_entreprise@test.tn',
            'partner_id': self.env['res.partner'].create({
                'name': 'Contact Entreprise', 'parent_id': self.company.id}).id,
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])],
        })
        Agreement = self.env['isg.stage.agreement'].with_user(portal_user)
        visible = Agreement.search([])
        self.assertIn(mine, visible)
        self.assertNotIn(theirs, visible)
        with self.assertRaises(AccessError):
            theirs.with_user(portal_user).read(['name'])
        with self.assertRaises(AccessError):
            mine.with_user(portal_user).write({'subject': 'piratage'})

    def test_student_portal_sees_own_agreement(self):
        student_partner = self.env['res.partner'].create({'name': 'Ali Etudiant', 'email': 'ali@test.tn'})
        self.applicant.partner_id = student_partner
        ag = self._agreement()
        student = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Ali Etudiant', 'login': 'ali@test.tn', 'email': 'ali@test.tn',
            'partner_id': student_partner.id,
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])],
        })
        self.assertEqual(self.env['isg.stage.agreement'].with_user(student).search([]), ag)

    # ---------------- ajouts demandés par le workflow n8n ----------------
    def test_responsable_default_and_in_payload(self):
        ag = self._agreement()
        self.assertEqual(ag.responsable_id, self.env.user)
        self.assertEqual(ag._prepare_webhook_payload()['responsable'], self.env.user.name)

    def test_signed_webhook_called_with_agreement_id(self):
        ag = self._agreement()
        ag.action_mark_sent()
        with patch('requests.post', return_value=_fake_response(200, {})) as post:
            ag.action_mark_signed()
        self.assertEqual(post.call_args.args[0], 'http://n8n:5678/webhook/convention-signee')
        self.assertEqual(post.call_args.kwargs['json']['agreement_id'], ag.id)
        self.assertEqual(ag.state, 'signed')

    def test_signed_webhook_failure_does_not_block_signature(self):
        ag = self._agreement()
        ag.action_mark_sent()
        with patch('requests.post', side_effect=requests.exceptions.ConnectionError('off')):
            ag.action_mark_signed()
        self.assertEqual(ag.state, 'signed')
        self.assertTrue(any('pas pu être prévenu' in (m.body or '') for m in ag.message_ids))

    def test_action_generer_pdf_creates_attachment(self):
        ag = self._agreement()
        result = ag.action_generer_pdf()
        attachment = self.env['ir.attachment'].browse(result['attachment_id'])
        self.assertTrue(attachment.exists())
        self.assertEqual(attachment.res_model, 'isg.stage.agreement')
        self.assertEqual(attachment.res_id, ag.id)
        self.assertTrue(result['filename'].endswith('.pdf'))
        self.assertEqual(ag.attachment_count, 1)

    def test_extracted_skills_field(self):
        self.applicant.isg_extracted_skills = 'Python, Docker, SQL'
        self.assertEqual(self.applicant.isg_extracted_skills, 'Python, Docker, SQL')
