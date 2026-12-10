# Contrat Odoo ↔ n8n (module isg_stage_management)

Credential n8n : URL `http://odoo:8069`, base `db_projet`, utilisateur `admin@projet.com`.
Dans le nœud Odoo de n8n, choisir « Custom Resource » et saisir le nom technique du modèle.

## Compétence — `isg.stage.skill`
| Champ | Type | Rôle |
|---|---|---|
| `name` | Char | Nom (ex. Python) |
| `description` | Text | Description |
| `active` | Boolean | Actif |
| `color` | Integer | Couleur |

## Candidature — `hr.applicant` (champs ajoutés)
| Champ | Type | Rôle |
|---|---|---|
| `custom_skill_ids` | Many2many → `isg.stage.skill` | Compétences du candidat (écrire `[[6, 0, [ids]]]`) |
| `isg_extracted_skills` | Text | Compétences extraites du CV (texte libre, écrit par n8n) |
| `isg_city` | Char | Ville du candidat |
| `isg_matching_score` | Float | Score en % (calculé par Odoo, n8n peut l'écraser) |
| `isg_matching_note` | Text | Détail du score |
| `isg_matching_level` | Selection `high`/`medium`/`low` | Calculé : ≥70 / 40-69 / <40 |

Pondération du score (confirmée par la cheffe de projet) : **70 % compétences, 20 % études, 10 % ville**.
Compétences = part des compétences demandées par l'offre que le candidat possède ; études = niveau du candidat ≥ niveau minimum de l'offre (tout ou rien) ; ville = même ville (tout ou rien).
Un critère que l'offre ne définit pas est ignoré (le total est ramené à 100 sur les critères restants).
Champs natifs utiles : `partner_name`, `email_from`, `partner_phone`, `job_id`, `stage_id`, `type_id` (niveau d'études).

## Offre — `hr.job` (champs ajoutés)
`custom_skill_ids` (compétences demandées), `partner_company_id` (entreprise), `isg_min_degree_id` (niveau minimum), `isg_city` (ville).

## Convention — `isg.stage.agreement`
| Champ | Type |
|---|---|
| `name` | Char (référence CONV/2026/0001, automatique) |
| `applicant_id` | Many2one → `hr.applicant` (obligatoire) |
| `job_id` | Many2one → `hr.job` (déduit de la candidature) |
| `partner_company_id` | Many2one → `res.partner` (entreprise de l'offre, lecture seule) |
| `subject` | Char (sujet) |
| `start_date`, `end_date` | Date |
| `duration_days` | Integer (calculé) |
| `supervisor`, `supervisor_email` | Char (encadrant) |
| `responsable_id` | Many2one → `res.users` (Responsable) |
| `state` | Selection : `draft`, `sent`, `signed`, `completed` |
| `sent_date` | Datetime ; `signed_date` : Date |
| `matching_score` | Float (lecture seule, copie du score du candidat) |

## Webhooks appelés PAR Odoo (méthode POST, JSON)
| Déclencheur | URL (workflow ACTIVÉ) | Paramètre système pour la changer |
|---|---|---|
| Bouton « Générer la convention » | `http://n8n:5678/webhook/generer-convention` | `isg_stage_management.n8n_webhook_url` |
| Passage à « Signée » | `http://n8n:5678/webhook/convention-signee` | `isg_stage_management.n8n_signed_webhook_url` |

Corps JSON : `agreement_id`, `reference`, `state`, `candidate`, `candidate_email`, `candidate_phone`,
`candidate_city`, `candidate_degree`, `company`, `company_email`, `company_phone`, `company_address`,
`job`, `job_id`, `subject`, `start_date`, `end_date`, `duration_days`, `supervisor`, `supervisor_email`,
`responsable`, `responsable_email`, `matching_score`, `odoo_url` (+ `signed_date` pour « Signée »).

Réponse attendue du webhook « générer » (nœud « Respond to Webhook ») :
- `{"status": "ok"}` : Odoo passe la convention à « Envoyée ».
- `{"status": "missing", "missing_fields": ["..."]}` : Odoo affiche la liste à l'utilisateur.
- Toute autre réponse 200 : Odoo ne change pas l'état (n8n l'écrit lui-même).
Webhook « signée » : Odoo ne lit pas la réponse (si n8n est éteint, la signature est quand même enregistrée).
Mode test n8n : remplacer `/webhook/` par `/webhook-test/` dans le paramètre système.

## Méthodes appelables depuis n8n (RPC `execute_kw` / nœud Odoo)
- `isg.stage.agreement.action_generer_pdf(ids)` : génère le PDF d'Odoo, le joint à la convention et retourne `{"attachment_id": 12, "filename": "CONV-2026-0001.pdf"}`.
- `isg.stage.agreement.action_mark_sent / action_mark_signed / action_mark_completed (ids)`.
- `hr.applicant.action_isg_recompute_matching(ids)` : recalcule le score.
