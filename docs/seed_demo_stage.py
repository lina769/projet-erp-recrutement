# -*- coding: utf-8 -*-
"""
Données de démonstration pour le module isg_stage_management.
Peut être relancé sans risque : rien n'est créé en double.

Lancer (depuis la racine du dépôt, Docker démarré, module installé) :

    docker compose exec -T odoo odoo shell -d db_projet --no-http < docs/seed_demo_stage.py

Données FICTIVES uniquement. Comptes portail créés :
    entreprise@demo.tn  / demo1234   (contact de l'entreprise « TechSousse SARL »)
    etudiant@demo.tn    / demo1234   (étudiant Yassine Trabelsi)
"""
Partner = env['res.partner']
Job = env['hr.job']
Applicant = env['hr.applicant']
Skill = env['isg.stage.skill']
Degree = env['hr.recruitment.degree']
Agreement = env['isg.stage.agreement']
tunisia = env.ref('base.tn')


def get_or_create(model, domain, vals):
    rec = model.search(domain, limit=1)
    return rec or model.create(vals)


def skills(*names):
    return Skill.browse([get_or_create(Skill, [('name', '=', n)], {'name': n}).id for n in names])


bachelor = Degree.search([('name', 'ilike', 'Bachelor')], limit=1) or Degree.search([], limit=1)
master = Degree.search([('name', 'ilike', 'Master')], limit=1) or bachelor

# ---------- Entreprises partenaires ----------
techsousse = get_or_create(Partner, [('name', '=', 'TechSousse SARL')], {
    'name': 'TechSousse SARL', 'is_company': True, 'email': 'rh@techsousse.tn',
    'phone': '+216 73 000 111', 'street': '12 avenue Habib Bourguiba',
    'city': 'Sousse', 'zip': '4000', 'country_id': tunisia.id})
digitalis = get_or_create(Partner, [('name', '=', 'Digitalis Tunis')], {
    'name': 'Digitalis Tunis', 'is_company': True, 'email': 'contact@digitalis.tn',
    'city': 'Tunis', 'country_id': tunisia.id})

# ---------- Offres de stage ----------
job_dev = get_or_create(Job, [('name', '=', 'Stage développeur Odoo')], {
    'name': 'Stage développeur Odoo', 'partner_company_id': techsousse.id,
    'isg_city': 'Sousse', 'isg_min_degree_id': bachelor.id})
job_dev.custom_skill_ids = skills('Python', 'Odoo', 'SQL / PostgreSQL')

job_auto = get_or_create(Job, [('name', '=', "Stage automatisation n8n")], {
    'name': 'Stage automatisation n8n', 'partner_company_id': techsousse.id,
    'isg_city': 'Sousse', 'isg_min_degree_id': bachelor.id})
job_auto.custom_skill_ids = skills('n8n / Automatisation', 'Docker', 'Git')

job_mkt = get_or_create(Job, [('name', '=', 'Stage marketing digital')], {
    'name': 'Stage marketing digital', 'partner_company_id': digitalis.id,
    'isg_city': 'Tunis', 'isg_min_degree_id': master.id})
job_mkt.custom_skill_ids = skills('Marketing digital')

# ---------- Candidatures (score recalculé automatiquement) ----------
candidates = [
    # nom, e-mail, offre, compétences, ville, diplôme
    ('Yassine Trabelsi', 'etudiant@demo.tn', job_dev, ('Python', 'Odoo', 'SQL / PostgreSQL'), 'Sousse', master),
    ('Amira Gharbi', 'amira@demo.tn', job_dev, ('Python', 'SQL / PostgreSQL'), 'Monastir', bachelor),
    ('Karim Ben Ali', 'karim@demo.tn', job_dev, ('JavaScript',), 'Tunis', bachelor),
    ('Salma Jlassi', 'salma@demo.tn', job_auto, ('n8n / Automatisation', 'Docker', 'Git'), 'Sousse', bachelor),
    ('Mehdi Ayari', 'mehdi@demo.tn', job_mkt, ('Marketing digital',), 'Tunis', master),
]
applicants = {}
for name, email, job, skill_names, city, degree in candidates:
    app = get_or_create(Applicant, [('partner_name', '=', name), ('job_id', '=', job.id)], {
        'partner_name': name, 'email_from': email, 'job_id': job.id})
    app.write({'custom_skill_ids': [(6, 0, skills(*skill_names).ids)],
               'isg_city': city, 'type_id': degree.id})
    applicants[name] = app

# ---------- Conventions ----------
yassine = applicants['Yassine Trabelsi']
if not Agreement.search([('applicant_id', '=', yassine.id)]):
    Agreement.create({
        'applicant_id': yassine.id, 'subject': "Développement d'un module de gestion des stages",
        'start_date': '2027-02-01', 'end_date': '2027-06-30',
        'supervisor': 'M. Hichem Sassi', 'supervisor_email': 'hichem@techsousse.tn'})
salma = applicants['Salma Jlassi']
if not Agreement.search([('applicant_id', '=', salma.id)]):
    ag = Agreement.create({
        'applicant_id': salma.id, 'subject': "Automatisation des processus RH avec n8n",
        'start_date': '2027-03-01', 'end_date': '2027-07-31',
        'supervisor': 'Mme Rim Khelifi', 'supervisor_email': 'rim@techsousse.tn'})
    ag.action_mark_sent()

# ---------- Comptes portail de démonstration ----------
portal = env.ref('base.group_portal')


def portal_user(login, name, parent=None, partner=None):
    user = env['res.users'].search([('login', '=', login)], limit=1)
    if user:
        return user
    if partner is None:
        partner = Partner.create({'name': name, 'email': login,
                                  'parent_id': parent.id if parent else False})
    return env['res.users'].with_context(no_reset_password=True).create({
        'name': name, 'login': login, 'email': login, 'password': 'demo1234',
        'partner_id': partner.id, 'group_ids': [(6, 0, [portal.id])]})


portal_user('entreprise@demo.tn', 'Contact TechSousse', parent=techsousse)
portal_user('etudiant@demo.tn', 'Yassine Trabelsi', partner=yassine.partner_id or None)
if not yassine.partner_id:
    yassine.partner_id = env['res.users'].search([('login', '=', 'etudiant@demo.tn')]).partner_id

env.cr.commit()
print("OK : données de démonstration prêtes (%d offres, %d candidatures, %d conventions)." % (
    Job.search_count([('partner_company_id', '!=', False)]),
    len(applicants), Agreement.search_count([])))
